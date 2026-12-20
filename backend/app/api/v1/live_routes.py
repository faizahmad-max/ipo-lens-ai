from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_optional_user
from app.db.models import (
    DataSource,
    FinancialNews,
    IPO,
    MarketIndex,
    MarketSnapshot,
    NewsSentiment,
    ScheduledJob,
    User,
)
from app.db.session import get_db
from app.providers.base import IndianMarketCalendar
from app.providers.market_data_provider import METHODOLOGY_DOC
from app.services.gemini_research_service import run_grounded_financial_research
from app.services.ingestion_service import generate_data_coverage_report
from app.services.live_sync_service import compute_data_freshness_status
from app.services.prediction_service import extract_ipo_feature_record, generate_ipo_prediction
from ml.similarity import find_similar_historical_ipos

router = APIRouter(tags=["Live Market, Research & System Status"])


def _find_ipo(db: Session, ipo_id_or_slug: str) -> IPO:
    ipo = (
        db.query(IPO)
        .options(
            joinedload(IPO.company),
            joinedload(IPO.dates),
            joinedload(IPO.financial_statements),
            joinedload(IPO.financial_ratios),
            joinedload(IPO.subscription_snapshots),
            joinedload(IPO.risk_factors),
            joinedload(IPO.historical_listing),
        )
        .filter((IPO.id == ipo_id_or_slug) | (IPO.slug == ipo_id_or_slug))
        .first()
    )
    if not ipo:
        raise HTTPException(status_code=404, detail=f"IPO '{ipo_id_or_slug}' not found.")
    return ipo


@router.get("/ipos/{ipo_id}/financials")
def get_ipo_financials(ipo_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    ipo = _find_ipo(db, ipo_id)
    return {
        "ipo_id": ipo.id,
        "slug": ipo.slug,
        "financial_statements": [
            {
                "fiscal_year": fs.fiscal_year,
                "revenue": fs.revenue,
                "revenue_growth_pct": fs.revenue_growth_pct,
                "ebitda": fs.ebitda,
                "ebitda_margin_pct": fs.ebitda_margin_pct,
                "pat": fs.pat,
                "pat_margin_pct": fs.pat_margin_pct,
                "total_assets": fs.total_assets,
                "total_liabilities": fs.total_liabilities,
                "total_debt": fs.total_debt,
                "net_worth": fs.net_worth,
                "operating_cash_flow": fs.operating_cash_flow,
                "free_cash_flow": fs.free_cash_flow,
                "eps": fs.eps,
                "cross_validation_status": fs.cross_validation_status,
                "ambiguity_notes": fs.ambiguity_notes,
                "source": fs.source,
                "units": fs.units,
                "is_verified": fs.is_verified,
            }
            for fs in sorted(ipo.financial_statements, key=lambda x: x.fiscal_year)
        ],
        "financial_ratios": [
            {
                "fiscal_year": r.fiscal_year,
                "debt_to_equity": r.debt_to_equity,
                "roe_pct": r.roe_pct,
                "roce_pct": r.roce_pct,
                "pe_ratio": r.pe_ratio,
                "peer_median_pe": r.peer_median_pe,
                "pb_ratio": r.pb_ratio,
                "ev_ebitda": r.ev_ebitda,
                "ocf_to_pat_ratio": r.ocf_to_pat_ratio,
            }
            for r in sorted(ipo.financial_ratios, key=lambda x: x.fiscal_year)
        ],
    }


@router.get("/ipos/{ipo_id}/subscription")
def get_ipo_latest_subscription(ipo_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    ipo = _find_ipo(db, ipo_id)
    snaps = sorted(ipo.subscription_snapshots, key=lambda s: s.observation_timestamp)
    if not snaps:
        return {"ipo_id": ipo.id, "available": False, "message": "Data unavailable", "latest": None}
    s = snaps[-1]
    return {
        "ipo_id": ipo.id,
        "available": True,
        "latest": {
            "day_number": s.day_number,
            "snapshot_stage": s.snapshot_stage,
            "qib_x": s.qib_x,
            "nii_x": s.nii_x,
            "small_hni_x": s.small_hni_x,
            "big_hni_x": s.big_hni_x,
            "retail_x": s.retail_x,
            "employee_x": s.employee_x,
            "shareholder_x": s.shareholder_x,
            "total_x": s.total_x,
            "sub_growth_pct": s.sub_growth_pct,
            "is_confirmed": s.is_confirmed,
            "observation_timestamp": s.observation_timestamp,
            "source": s.source,
        },
    }


@router.get("/ipos/{ipo_id}/subscription-history")
def get_ipo_subscription_history(ipo_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    ipo = _find_ipo(db, ipo_id)
    snaps = sorted(ipo.subscription_snapshots, key=lambda s: s.observation_timestamp)
    return {
        "ipo_id": ipo.id,
        "count": len(snaps),
        "history": [
            {
                "day_number": s.day_number,
                "snapshot_stage": s.snapshot_stage,
                "qib_x": s.qib_x,
                "nii_x": s.nii_x,
                "small_hni_x": s.small_hni_x,
                "big_hni_x": s.big_hni_x,
                "retail_x": s.retail_x,
                "employee_x": s.employee_x,
                "shareholder_x": s.shareholder_x,
                "total_x": s.total_x,
                "sub_growth_pct": s.sub_growth_pct,
                "is_confirmed": s.is_confirmed,
                "observation_timestamp": s.observation_timestamp,
                "source": s.source,
            }
            for s in snaps
        ],
    }


@router.get("/ipos/{ipo_id}/risks")
def get_ipo_risks(ipo_id: str, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    ipo = _find_ipo(db, ipo_id)
    return [
        {
            "id": r.id,
            "category": r.category,
            "severity": r.severity,
            "title": r.title,
            "explanation_en": r.explanation_en,
            "explanation_hinglish": r.explanation_hinglish,
            "evidence_text": r.evidence_text,
            "source_reference": r.source_reference,
            "is_verified": r.is_verified,
        }
        for r in ipo.risk_factors
    ]


@router.get("/ipos/{ipo_id}/news")
def get_ipo_news(ipo_id: str, db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    ipo = _find_ipo(db, ipo_id)
    fin_news = (
        db.query(FinancialNews)
        .filter(FinancialNews.ipo_id == ipo.id)
        .order_by(FinancialNews.observation_timestamp.desc())
        .limit(20)
        .all()
    )
    if fin_news:
        return [
            {
                "id": n.id,
                "headline": n.headline,
                "summary": n.summary,
                "url": n.article_url,
                "sentiment_label": n.sentiment_label,
                "sentiment_score": n.sentiment_score,
                "sentiment_confidence": n.sentiment_confidence,
                "source": n.source,
                "published_at": n.publication_timestamp,
            }
            for n in fin_news
        ]
    sent_rows = (
        db.query(NewsSentiment)
        .filter(NewsSentiment.ipo_id == ipo.id)
        .order_by(NewsSentiment.observation_timestamp.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": n.id,
            "headline": n.headline,
            "summary": n.summary,
            "url": n.source_url,
            "sentiment_label": "Positive" if n.sentiment_score >= 0.2 else "Negative" if n.sentiment_score <= -0.2 else "Neutral",
            "sentiment_score": n.sentiment_score,
            "sentiment_confidence": None,
            "source": n.source,
            "published_at": n.publication_timestamp,
        }
        for n in sent_rows
    ]


@router.get("/ipos/{ipo_id}/historical-comparison")
def get_ipo_historical_comparison(ipo_id: str, db: Session = Depends(get_db)) -> Dict[str, Any]:
    ipo = _find_ipo(db, ipo_id)
    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    latest_sent = db.query(NewsSentiment).filter(NewsSentiment.ipo_id == ipo.id).first()
    rec = extract_ipo_feature_record(ipo, latest_mkt, latest_sent)
    industry = ipo.company.industry if ipo.company else "General"
    return find_similar_historical_ipos(rec, ipo.id, industry, top_k=6, board_scope=ipo.board_type)


@router.get("/market/overview")
def market_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    latest = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    indices = db.query(MarketIndex).order_by(MarketIndex.trade_date.desc()).limit(10).all()
    return {
        "available": latest is not None,
        "trading_day": IndianMarketCalendar.is_trading_day(),
        "market_hours": IndianMarketCalendar.is_equity_market_hours(),
        "bidding_hours": IndianMarketCalendar.is_ipo_bidding_hours(),
        "snapshot": {
            "date": latest.snapshot_date.isoformat() if latest else None,
            "nifty_50_close": latest.nifty_50_close if latest else None,
            "sensex_close": latest.sensex_close if latest else None,
            "bank_nifty_close": latest.bank_nifty_close if latest else None,
            "india_vix": latest.india_vix if latest else None,
            "nifty_1d_return_pct": latest.nifty_1d_return_pct if latest else None,
            "nifty_5d_return_pct": latest.nifty_5d_return_pct if latest else None,
            "nifty_10d_return_pct": latest.nifty_10d_return_pct if latest else None,
            "nifty_30d_return_pct": latest.nifty_30d_return_pct if latest else None,
            "rolling_vol_pct": latest.rolling_vol_pct if latest else None,
            "market_breadth_adv_dec": latest.market_breadth_adv_dec if latest else None,
            "sentiment_label": latest.sentiment_label if latest else "unavailable",
            "source": latest.source if latest else None,
            "last_updated": latest.retrieval_timestamp.isoformat() if latest else None,
        },
        "indices": [
            {
                "symbol": i.symbol,
                "trade_date": i.trade_date.isoformat(),
                "close_price": i.close_price,
                "change_pct": i.change_pct,
            }
            for i in indices
        ],
    }


@router.get("/market/sentiment")
def market_sentiment(db: Session = Depends(get_db)) -> Dict[str, Any]:
    latest = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    return {
        "sentiment_label": latest.sentiment_label if latest else "unavailable",
        "india_vix": latest.india_vix if latest else None,
        "nifty_5d_return_pct": latest.nifty_5d_return_pct if latest else None,
        "nifty_10d_return_pct": latest.nifty_10d_return_pct if latest else None,
        "nifty_30d_return_pct": latest.nifty_30d_return_pct if latest else None,
        "rolling_vol_pct": latest.rolling_vol_pct if latest else None,
        "methodology": latest.sentiment_methodology if latest and latest.sentiment_methodology else METHODOLOGY_DOC,
    }


@router.get("/market/indices")
def market_indices(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(MarketIndex).order_by(MarketIndex.trade_date.desc()).limit(60).all()
    return [
        {
            "symbol": r.symbol,
            "instrument_key": r.instrument_key,
            "trade_date": r.trade_date.isoformat(),
            "open_price": r.open_price,
            "high_price": r.high_price,
            "low_price": r.low_price,
            "close_price": r.close_price,
            "change_pct": r.change_pct,
            "source": r.source,
        }
        for r in rows
    ]


@router.get("/analytics/historical")
def analytics_historical(db: Session = Depends(get_db)) -> Dict[str, Any]:
    return generate_data_coverage_report(db)


@router.get("/system/data-status")
def system_data_status(db: Session = Depends(get_db)) -> Dict[str, Any]:
    sources = db.query(DataSource).all()
    jobs = db.query(ScheduledJob).all()
    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    mkt_status = compute_data_freshness_status(latest_mkt.retrieval_timestamp if latest_mkt else None)
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "ist_now": IndianMarketCalendar.now_ist().isoformat(),
        "is_trading_day": IndianMarketCalendar.is_trading_day(),
        "is_equity_market_hours": IndianMarketCalendar.is_equity_market_hours(),
        "is_ipo_bidding_hours": IndianMarketCalendar.is_ipo_bidding_hours(),
        "market_data_freshness": mkt_status,
        "sources": [
            {
                "name": s.name,
                "source_type": s.source_type,
                "is_enabled": s.is_enabled,
                "last_status": s.last_status,
                "last_sync_at": s.last_sync_at,
                "token_expires_at": s.token_expires_at,
                "freshness": compute_data_freshness_status(
                    s.last_sync_at,
                    provider_error=(s.last_status in {"error", "token_expired"}),
                ),
            }
            for s in sources
        ],
        "scheduled_jobs": [
            {
                "job_name": j.job_name,
                "interval_seconds": j.interval_seconds,
                "last_run_at": j.last_run_at,
                "next_run_at": j.next_run_at,
                "last_status": j.last_status,
                "records_processed": j.records_processed,
            }
            for j in jobs
        ],
    }


@router.get("/research/ipos/{ipo_id}/prediction")
def research_ipo_prediction(
    ipo_id: str,
    forecast_stage: str = Query(default="after_close"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
) -> Dict[str, Any]:
    ipo = _find_ipo(db, ipo_id)
    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    latest_sent = db.query(NewsSentiment).filter(NewsSentiment.ipo_id == ipo.id).first()
    role = user.role if user else "anonymous"
    return generate_ipo_prediction(ipo, latest_mkt, latest_sent, forecast_stage=forecast_stage, user_role=role)


@router.get("/research/model-performance")
def research_model_performance(db: Session = Depends(get_db)) -> Dict[str, Any]:
    from app.api.v1.model_performance import get_model_performance

    return get_model_performance(db=db)


class GroundedResearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=1000)
    ipo_name: Optional[str] = Field(default=None, max_length=200)
    language: str = Field(default="en")


@router.post("/research/ask")
def ask_grounded_research_assistant(
    payload: GroundedResearchRequest,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """User-initiated AI financial research using Google Gemini SDK + Google Search Grounding.

    Grounded responses are NEVER automatically stored in the financial database.
    """
    return run_grounded_financial_research(
        db=db,
        query=payload.query,
        ipo_name=payload.ipo_name,
        language=payload.language,
    )
