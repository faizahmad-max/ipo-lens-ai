from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Callable

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import ScheduledJob
from app.db.session import SessionLocal
from app.providers.base import IST, IndianMarketCalendar
from app.providers.market_data_provider import sync_live_market_indices
from app.providers.news_provider import sync_licensed_financial_news
from app.services.live_sync_service import sync_upstox_ipos_by_status

logger = logging.getLogger("ipo_lens.scheduler")

_scheduler: BackgroundScheduler | None = None

JOB_DEFINITIONS = [
    ("sync_upcoming_ipos", 1800, False),          # Every 30 minutes
    ("sync_open_ipos_subscription", 300, True),   # Every 5 minutes (bidding hours)
    ("sync_closed_ipos", 1800, False),            # Every 30 minutes
    ("sync_listed_ipos", 3600, False),            # Every 60 minutes
    ("sync_market_indices", 60, True),            # Every 60 seconds (market hours)
    ("sync_financial_news", 900, False),          # Every 15 minutes
    ("sync_historical_daily", 86400, False),      # Every 24 hours
]


def ensure_scheduled_jobs_initialized(db: Session) -> None:
    now = datetime.now(timezone.utc)
    for name, interval_s, mkt_only in JOB_DEFINITIONS:
        job = db.query(ScheduledJob).filter(ScheduledJob.job_name == name).first()
        if not job:
            db.add(
                ScheduledJob(
                    job_name=name,
                    interval_seconds=interval_s,
                    market_hours_only=mkt_only,
                    next_run_at=now + timedelta(seconds=interval_s),
                    last_status="idle",
                )
            )
    db.commit()


def _execute_tracked_job(
    job_name: str,
    interval_seconds: int,
    market_hours_only: bool,
    runner: Callable[[Session], dict],
    force: bool = False,
) -> dict:
    db = SessionLocal()
    now = datetime.now(timezone.utc)
    try:
        ensure_scheduled_jobs_initialized(db)
        row = db.query(ScheduledJob).filter(ScheduledJob.job_name == job_name).first()
        if not force and market_hours_only:
            in_window = (
                IndianMarketCalendar.is_ipo_bidding_hours()
                if "ipo" in job_name
                else IndianMarketCalendar.is_equity_market_hours()
            )
            if not in_window:
                if row:
                    row.last_status = "skipped_off_hours"
                    row.next_run_at = now + timedelta(seconds=interval_seconds)
                    db.commit()
                return {"skipped": True, "reason": "Outside IST trading/bidding hours or market holiday."}

        res = runner(db)
        ok = bool(res.get("synced", True)) and not res.get("errors")
        if row:
            row.last_run_at = now
            row.next_run_at = now + timedelta(seconds=interval_seconds)
            row.last_status = "success" if ok else "failed"
            row.last_error = "; ".join(res.get("errors", [])) or res.get("error")
            row.consecutive_failures = 0 if ok else (row.consecutive_failures + 1)
            row.records_processed = int(res.get("records_synced", res.get("inserted", 0)))
            db.commit()
        return res
    except Exception as exc:
        logger.exception("Scheduled job %s failed: %s", job_name, exc)
        row = db.query(ScheduledJob).filter(ScheduledJob.job_name == job_name).first()
        if row:
            row.last_run_at = now
            row.next_run_at = now + timedelta(seconds=interval_seconds)
            row.last_status = "failed"
            row.last_error = str(exc)
            row.consecutive_failures += 1
            db.commit()
        return {"synced": False, "error": str(exc)}
    finally:
        db.close()


def run_job_now(job_name: str) -> dict:
    mapping: dict[str, tuple[int, bool, Callable[[Session], dict]]] = {
        "sync_upcoming_ipos": (1800, False, lambda db: sync_upstox_ipos_by_status(db, ("upcoming",))),
        "sync_open_ipos_subscription": (300, True, lambda db: sync_upstox_ipos_by_status(db, ("open",))),
        "sync_closed_ipos": (1800, False, lambda db: sync_upstox_ipos_by_status(db, ("closed",))),
        "sync_listed_ipos": (3600, False, lambda db: sync_upstox_ipos_by_status(db, ("listed",))),
        "sync_market_indices": (60, True, sync_live_market_indices),
        "sync_financial_news": (900, False, sync_licensed_financial_news),
        "sync_historical_daily": (86400, False, lambda db: sync_upstox_ipos_by_status(db, ("listed",), fetch_details=True)),
    }
    if job_name not in mapping:
        raise ValueError(f"Unknown job: {job_name}")
    interval_s, mkt_only, fn = mapping[job_name]
    return _execute_tracked_job(job_name, interval_s, mkt_only, fn, force=True)


def start_background_scheduler() -> None:
    global _scheduler
    settings = get_settings()
    if not settings.ENABLE_BACKGROUND_SCHEDULER or _scheduler is not None:
        return

    db = SessionLocal()
    try:
        ensure_scheduled_jobs_initialized(db)
    finally:
        db.close()

    sched = BackgroundScheduler(timezone=IST)
    sched.add_job(lambda: _execute_tracked_job("sync_upcoming_ipos", 1800, False, lambda d: sync_upstox_ipos_by_status(d, ("upcoming",))), "interval", seconds=1800, id="sync_upcoming_ipos", replace_existing=True)
    sched.add_job(lambda: _execute_tracked_job("sync_open_ipos_subscription", 300, True, lambda d: sync_upstox_ipos_by_status(d, ("open",))), "interval", seconds=300, id="sync_open_ipos_subscription", replace_existing=True)
    sched.add_job(lambda: _execute_tracked_job("sync_closed_ipos", 1800, False, lambda d: sync_upstox_ipos_by_status(d, ("closed",))), "interval", seconds=1800, id="sync_closed_ipos", replace_existing=True)
    sched.add_job(lambda: _execute_tracked_job("sync_listed_ipos", 3600, False, lambda d: sync_upstox_ipos_by_status(d, ("listed",))), "interval", seconds=3600, id="sync_listed_ipos", replace_existing=True)
    sched.add_job(lambda: _execute_tracked_job("sync_market_indices", 60, True, sync_live_market_indices), "interval", seconds=60, id="sync_market_indices", replace_existing=True)
    sched.add_job(lambda: _execute_tracked_job("sync_financial_news", 900, False, sync_licensed_financial_news), "interval", seconds=900, id="sync_financial_news", replace_existing=True)
    sched.add_job(lambda: _execute_tracked_job("sync_historical_daily", 86400, False, lambda d: sync_upstox_ipos_by_status(d, ("listed",))), "interval", seconds=86400, id="sync_historical_daily", replace_existing=True)
    sched.start()
    _scheduler = sched


def stop_background_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
