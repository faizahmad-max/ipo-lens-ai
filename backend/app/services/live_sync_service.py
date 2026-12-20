from __future__ import annotations

import math
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import (
    Company,
    DataSource,
    HistoricalListing,
    IPO,
    IPODate,
    IPODetail,
    IPOEvent,
    Prediction,
    PredictionOutcome,
    PredictionResult,
    SubscriptionSnapshot,
)
from app.providers.base import IndianMarketCalendar
from app.providers.upstox_client import UpstoxClient
from app.services.ingestion_service import compute_listing_return


def _slugify(val: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", val.strip().lower()).strip("-")
    return s or "ipo-item"


def _parse_date_safe(val: Any) -> Optional[date]:
    if not val:
        return None
    try:
        return date.fromisoformat(str(val).strip()[:10])
    except ValueError:
        return None


def _safe_float(val: Any) -> Optional[float]:
    if val is None or val == "":
        return None
    try:
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    except (TypeError, ValueError):
        return None


def compute_subscription_multiple(shares_bid: Optional[int], shares_offered: Optional[int]) -> Optional[float]:
    """Subscription Multiple = Valid Shares Bid For / Shares Available (zero/null safe)."""
    if shares_bid is None or shares_offered is None or shares_offered <= 0 or shares_bid < 0:
        return None
    return round(shares_bid / shares_offered, 4)


def compute_subscription_growth_pct(current_x: Optional[float], previous_x: Optional[float]) -> Optional[float]:
    """Subscription Growth (%) = ((Current - Previous) / Previous) * 100 (zero/null safe)."""
    if current_x is None or previous_x is None or previous_x <= 0:
        return None
    return round(((current_x - previous_x) / previous_x) * 100.0, 2)


def compute_data_freshness_status(
    last_updated: Optional[datetime],
    provider_error: bool = False,
    max_fresh_minutes: int = 20,
    max_stale_minutes: int = 240,
) -> str:
    """Return 4-tier status: fresh (GREEN) | delayed (AMBER) | unavailable (RED) | not_available (GREY)."""
    if provider_error and last_updated is None:
        return "unavailable"
    if last_updated is None:
        return "not_available"
    ref = last_updated if last_updated.tzinfo else last_updated.replace(tzinfo=timezone.utc)
    age_minutes = (datetime.now(timezone.utc) - ref).total_seconds() / 60.0
    if provider_error:
        return "delayed"
    if age_minutes <= max_fresh_minutes:
        return "fresh"
    if age_minutes <= max_stale_minutes:
        return "delayed"
    return "delayed"


def reconcile_listed_predictions(db: Session, ipo: IPO, listing_price: float, issue_price: float) -> None:
    """Compare stored predictions against actual official listing price (Section 14)."""
    if issue_price <= 0 or listing_price <= 0:
        return
    ret_pct, outcome_cls = compute_listing_return(issue_price, listing_price)
    y_true = 1.0 if ret_pct > 0.05 else 0.0

    preds = db.query(Prediction).filter(Prediction.ipo_id == ipo.id).all()
    for p in preds:
        if p.prob_positive is None:
            continue
        prob_p = max(1e-5, min(1.0 - 1e-5, p.prob_positive / 100.0))
        brier = round((prob_p - y_true) ** 2, 5)
        ll = round(-(y_true * math.log(prob_p) + (1.0 - y_true) * math.log(1.0 - prob_p)), 5)
        err_pct = round(ret_pct - (p.expected_return_pct or 0.0), 2) if p.expected_return_pct is not None else None
        in_80 = (
            bool(p.interval_low_pct <= ret_pct <= p.interval_high_pct)
            if (p.interval_low_pct is not None and p.interval_high_pct is not None)
            else None
        )

        if not db.query(PredictionOutcome).filter(PredictionOutcome.prediction_id == p.id).first():
            db.add(
                PredictionOutcome(
                    prediction_id=p.id,
                    actual_listing_open_price=listing_price,
                    actual_listing_return_pct=ret_pct,
                    actual_outcome_class=outcome_cls,
                    prediction_error_pct=err_pct,
                    brier_contribution=brier,
                    evaluation_bucket="live_forward" if not ipo.is_simulated_demo else "backtest",
                )
            )
        if not db.query(PredictionResult).filter(PredictionResult.prediction_id == p.id).first():
            db.add(
                PredictionResult(
                    prediction_id=p.id,
                    ipo_id=ipo.id,
                    actual_listing_open_price=listing_price,
                    actual_listing_return_pct=ret_pct,
                    brier_score=brier,
                    log_loss_val=ll,
                    within_80_interval=in_80,
                )
            )


def upsert_upstox_ipo_record(
    db: Session,
    item: Dict[str, Any],
    detail: Optional[Dict[str, Any]] = None,
    source_url: Optional[str] = None,
) -> Optional[IPO]:
    """Idempotently upsert one Upstox IPO item + optional detail payload without inventing missing fields."""
    ext_id = str(item.get("id") or "").strip()
    name = str(item.get("name") or (detail or {}).get("name") or "").strip()
    if not ext_id or not name:
        return None

    merged = {**item, **(detail or {})}
    now = datetime.now(timezone.utc)
    slug = _slugify(ext_id)
    symbol = (merged.get("symbol") or "").strip() or None
    exchange_raw = str(merged.get("listing_exchange") or merged.get("exchange") or "NSE/BSE").upper()
    issue_type = str(merged.get("issue_type") or "regular").lower()
    board_type = "sme" if issue_type == "sme" else "mainboard"
    status = str(merged.get("status") or "upcoming").lower()
    industry = str(merged.get("industry") or "Unclassified").strip()

    ipo = db.query(IPO).filter((IPO.external_ipo_id == ext_id) | (IPO.slug == slug)).first()
    company = ipo.company if ipo else db.query(Company).filter(Company.slug == slug).first()
    if not company:
        company = Company(
            name=name,
            slug=slug,
            logo_url=f"https://api.dicebear.com/9.x/initials/svg?seed={slug}",
            industry=industry,
            sector=industry,
            is_simulated_demo=False,
        )
        db.add(company)
        db.flush()
    elif industry != "Unclassified" and company.industry in {"", "Unclassified"}:
        company.industry = industry

    min_p = _safe_float(merged.get("minimum_price") or merged.get("price_band_start"))
    max_p = _safe_float(merged.get("maximum_price") or merged.get("price_band_end"))
    lot_size = int(merged["lot_size"]) if merged.get("lot_size") else None
    cut_off = _safe_float(merged.get("cut_off_price"))
    issue_size = _safe_float(merged.get("issue_size"))
    listing_price = _safe_float(merged.get("listing_price"))
    face_value = _safe_float(merged.get("face_value"))

    ref_price = cut_off or max_p or min_p
    min_inv = round(ref_price * lot_size, 2) if (ref_price and lot_size) else None
    max_retail = None
    if min_inv and min_inv > 0:
        max_lots = max(1, int(200000 // min_inv))
        max_retail = round(max_lots * min_inv, 2)

    reg_obj = merged.get("registrar") if isinstance(merged.get("registrar"), dict) else {}
    registrar_name = reg_obj.get("name") if reg_obj else (merged.get("registrar") if isinstance(merged.get("registrar"), str) else None)

    listing_gain_pct = None
    if listing_price and ref_price and ref_price > 0:
        listing_gain_pct, _ = compute_listing_return(ref_price, listing_price)

    if not ipo:
        ipo = IPO(
            company_id=company.id,
            external_ipo_id=ext_id,
            slug=slug,
            symbol_nse=symbol if "NSE" in exchange_raw else None,
            symbol_bse=symbol if "BSE" in exchange_raw else None,
            isin=merged.get("isin"),
            board_type=board_type,
            status=status,
            exchange=exchange_raw,
            price_band_low=min_p,
            price_band_high=max_p,
            final_issue_price=cut_off if status in {"closed", "listed"} else None,
            listing_gain_pct=listing_gain_pct,
            face_value=face_value,
            lot_size=lot_size,
            min_investment=min_inv,
            max_retail_investment=max_retail,
            total_issue_size_cr=issue_size,
            registrar=registrar_name,
            rhp_url=merged.get("rhp_url"),
            drhp_url=merged.get("drhp_url"),
            source_provider="upstox",
            source_url=source_url,
            data_quality_status="verified",
            last_synced_at=now,
            data_updated_label=IndianMarketCalendar.now_ist().strftime("%d-%b %H:%M"),
            is_simulated_demo=False,
            is_published=True,
        )
        db.add(ipo)
        db.flush()
    else:
        ipo.external_ipo_id = ext_id
        ipo.status = status
        ipo.board_type = board_type
        ipo.exchange = exchange_raw or ipo.exchange
        ipo.isin = merged.get("isin") or ipo.isin
        ipo.price_band_low = min_p if min_p is not None else ipo.price_band_low
        ipo.price_band_high = max_p if max_p is not None else ipo.price_band_high
        ipo.lot_size = lot_size or ipo.lot_size
        ipo.min_investment = min_inv if min_inv is not None else ipo.min_investment
        ipo.max_retail_investment = max_retail if max_retail is not None else ipo.max_retail_investment
        ipo.total_issue_size_cr = issue_size if issue_size is not None else ipo.total_issue_size_cr
        ipo.face_value = face_value if face_value is not None else ipo.face_value
        ipo.registrar = registrar_name or ipo.registrar
        ipo.rhp_url = merged.get("rhp_url") or ipo.rhp_url
        ipo.drhp_url = merged.get("drhp_url") or ipo.drhp_url
        ipo.listing_gain_pct = listing_gain_pct if listing_gain_pct is not None else ipo.listing_gain_pct
        ipo.source_provider = "upstox"
        ipo.source_url = source_url
        ipo.data_quality_status = "verified"
        ipo.last_synced_at = now
        ipo.data_updated_label = IndianMarketCalendar.now_ist().strftime("%d-%b %H:%M")

    # Dates & Events
    open_dt = _parse_date_safe(merged.get("bidding_start_date") or merged.get("open_date"))
    close_dt = _parse_date_safe(merged.get("bidding_end_date") or merged.get("close_date"))
    list_dt = _parse_date_safe(merged.get("listing_date"))
    if not ipo.dates:
        db.add(IPODate(ipo_id=ipo.id, open_date=open_dt, close_date=close_dt, listing_date=list_dt))
    else:
        ipo.dates.open_date = open_dt or ipo.dates.open_date
        ipo.dates.close_date = close_dt or ipo.dates.close_date
        ipo.dates.listing_date = list_dt or ipo.dates.listing_date

    # Extended IPODetail record
    det_row = db.query(IPODetail).filter(IPODetail.ipo_id == ipo.id).first()
    if not det_row:
        det_row = IPODetail(ipo_id=ipo.id)
        db.add(det_row)
    det_row.daily_start_time = merged.get("daily_start_time")
    det_row.daily_end_time = merged.get("daily_end_time")
    det_row.tick_size = _safe_float(merged.get("tick_size"))
    det_row.minimum_quantity = int(merged["minimum_quantity"]) if merged.get("minimum_quantity") else None
    det_row.cut_off_price = cut_off
    det_row.registrar_email = reg_obj.get("email")
    det_row.registrar_phone = reg_obj.get("phone")
    det_row.registrar_website = reg_obj.get("website")
    det_row.investor_categories_json = merged.get("investors") or []
    det_row.raw_provider_payload = merged

    # Append-only Subscription Snapshot (never overwrite history!)
    sub_obj = merged.get("subscription") if isinstance(merged.get("subscription"), dict) else {}
    total_x = _safe_float(sub_obj.get("total"))
    if total_x is not None:
        qib_x = _safe_float(sub_obj.get("qib")) or 0.0
        nii_x = _safe_float(sub_obj.get("nii") or sub_obj.get("hni")) or 0.0
        ret_x = _safe_float(sub_obj.get("retail") or sub_obj.get("ind")) or 0.0
        emp_x = _safe_float(sub_obj.get("employee"))
        sh_x = _safe_float(sub_obj.get("shareholder"))

        prev_snap = (
            db.query(SubscriptionSnapshot)
            .filter(SubscriptionSnapshot.ipo_id == ipo.id)
            .order_by(SubscriptionSnapshot.observation_timestamp.desc())
            .first()
        )
        changed = (
            not prev_snap
            or abs(prev_snap.total_x - total_x) > 1e-4
            or abs(prev_snap.qib_x - qib_x) > 1e-4
        )
        if changed:
            day_num = 1
            if open_dt:
                day_num = max(1, min(5, (date.today() - open_dt).days + 1))
            growth_pct = compute_subscription_growth_pct(total_x, prev_snap.total_x if prev_snap else None)
            db.add(
                SubscriptionSnapshot(
                    ipo_id=ipo.id,
                    day_number=day_num,
                    snapshot_stage="after_close" if status in {"closed", "listed"} else f"day_{min(day_num, 2)}_eod",
                    qib_x=qib_x,
                    nii_x=nii_x,
                    retail_x=ret_x,
                    employee_x=emp_x,
                    shareholder_x=sh_x,
                    total_x=total_x,
                    sub_growth_pct=growth_pct,
                    is_confirmed=(status in {"closed", "listed"}),
                    source="Upstox IPO API v2",
                    source_url=source_url,
                    observation_timestamp=now,
                    retrieval_timestamp=now,
                    units="SUBSCRIPTION_MULTIPLE_X",
                    data_quality_status="verified",
                    is_verified=True,
                )
            )

    # Listed outcome + prediction reconciliation
    if status == "listed" and listing_price and ref_price and ref_price > 0 and list_dt:
        open_ret, outcome_cls = compute_listing_return(ref_price, listing_price)
        if not ipo.historical_listing:
            db.add(
                HistoricalListing(
                    ipo_id=ipo.id,
                    exchange_selected="NSE" if "NSE" in exchange_raw else "BSE",
                    listing_date=list_dt,
                    issue_price=ref_price,
                    listing_open_price=listing_price,
                    listing_open_return_pct=open_ret,
                    outcome_class=outcome_cls,
                    source="Upstox IPO API v2",
                    source_url=source_url,
                    observation_timestamp=now,
                    retrieval_timestamp=now,
                    units="INR_AND_PCT",
                    data_quality_status="verified",
                    is_verified=True,
                )
            )
        reconcile_listed_predictions(db, ipo, listing_price, ref_price)

    return ipo


def sync_upstox_ipos_by_status(
    db: Session,
    statuses: Tuple[str, ...] = ("open", "upcoming", "closed", "listed"),
    fetch_details: bool = True,
) -> Dict[str, Any]:
    """Synchronize live Indian IPOs from Upstox API v2 across requested lifecycle stages."""
    client = UpstoxClient()
    synced_count = 0
    errors: List[str] = []
    token_expired = False

    for st in statuses:
        list_res = client.fetch_ipos(db, status=st)
        if not list_res.success:
            if list_res.token_expired:
                token_expired = True
            errors.append(f"{st}: {list_res.error}")
            continue

        records = list_res.data or []
        for item in records:
            ext_id = str(item.get("id") or "").strip()
            detail_payload = None
            if fetch_details and ext_id:
                det_res = client.fetch_ipo_details(db, ext_id)
                if det_res.success and isinstance(det_res.data, dict):
                    detail_payload = det_res.data
            ipo = upsert_upstox_ipo_record(db, item, detail=detail_payload, source_url=list_res.source_url)
            if ipo:
                synced_count += 1

    db.commit()
    return {
        "synced": len(errors) == 0 or synced_count > 0,
        "records_synced": synced_count,
        "token_expired": token_expired,
        "errors": errors,
    }
