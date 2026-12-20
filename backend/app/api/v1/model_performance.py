from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.db.models import HistoricalListing, IPO, Prediction, PredictionOutcome
from app.db.session import get_db

router = APIRouter(prefix="/model-performance", tags=["Model Performance & Historical Lab"])

ARTIFACTS_DIR = Path(__file__).resolve().parents[3] / "ml" / "artifacts"


@router.get("")
def get_model_performance(
    stage: str = Query(default="after_close"),
    board_scope: str = Query(default="mainboard"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    report_path = ARTIFACTS_DIR / f"evaluation_report_{board_scope}.json"
    if not report_path.exists():
        return {
            "available": False,
            "message": "Insufficient historical evidence or trained backtest artifact unavailable.",
            "stages": {},
            "live_forward_records": [],
        }

    report = json.loads(report_path.read_text(encoding="utf-8"))
    stage_data = report.get("stages", {}).get(stage) or next(iter(report.get("stages", {}).values()), {})

    # Separate immutable live forward-tested outcomes from chronological backtest records
    live_outcomes = (
        db.query(PredictionOutcome)
        .options(joinedload(PredictionOutcome.prediction).joinedload(Prediction.ipo).joinedload(IPO.company))
        .filter(PredictionOutcome.evaluation_bucket == "live_forward")
        .order_by(PredictionOutcome.recorded_at.desc())
        .limit(50)
        .all()
    )
    live_records: List[Dict[str, Any]] = []
    for out in live_outcomes:
        pred = out.prediction
        ipo = pred.ipo if pred else None
        live_records.append({
            "ipo_name": ipo.company.name if ipo and ipo.company else (ipo.slug if ipo else "Unknown"),
            "forecast_timestamp": pred.forecast_timestamp.isoformat() if pred else None,
            "forecast_stage": pred.forecast_stage if pred else None,
            "predicted_prob_positive": pred.prob_positive if pred else None,
            "actual_listing_open_price": out.actual_listing_open_price,
            "actual_listing_return_pct": out.actual_listing_return_pct,
            "prediction_error_pct": out.prediction_error_pct,
            "evaluation_type": "live_forward",
        })

    return {
        "available": True,
        "version_tag": report.get("version_tag"),
        "board_scope": board_scope,
        "uses_gmp": False,
        "trained_at": report.get("trained_at"),
        "dataset_type": report.get("dataset_type"),
        "selected_stage": stage,
        "available_stages": list(report.get("stages", {}).keys()),
        "backtest": stage_data,
        "live_forward_records": live_records,
        "distinction_notice": (
            "Chronological walk-forward backtested results are evaluated strictly on unseen future "
            "listings in the benchmark dataset and are separated from live forward-tested predictions."
        ),
    }


@router.get("/historical-lab")
def query_historical_lab(
    sector: str | None = Query(default=None),
    board_type: str | None = Query(default=None),
    outcome_class: str | None = Query(default=None),
    year: int | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    q = (
        db.query(HistoricalListing)
        .options(joinedload(HistoricalListing.ipo).joinedload(IPO.company), joinedload(HistoricalListing.ipo).joinedload(IPO.subscription_snapshots), joinedload(HistoricalListing.ipo).joinedload(IPO.financial_ratios))
        .order_by(HistoricalListing.listing_date.desc())
    )
    rows = q.all()
    filtered = []
    for h in rows:
        ipo = h.ipo
        comp = ipo.company if ipo else None
        if sector and (not comp or comp.sector.lower() != sector.lower()):
            continue
        if board_type and (not ipo or ipo.board_type.lower() != board_type.lower()):
            continue
        if outcome_class and h.outcome_class.lower() != outcome_class.lower():
            continue
        if year and h.listing_date.year != year:
            continue

        sub = sorted(ipo.subscription_snapshots, key=lambda s: s.day_number)[-1] if ipo and ipo.subscription_snapshots else None
        ratio = ipo.financial_ratios[-1] if ipo and ipo.financial_ratios else None
        filtered.append({
            "slug": ipo.slug if ipo else "",
            "company_name": comp.name if comp else "",
            "sector": comp.sector if comp else "",
            "industry": comp.industry if comp else "",
            "board_type": ipo.board_type if ipo else "mainboard",
            "listing_date": h.listing_date.isoformat(),
            "exchange_selected": h.exchange_selected,
            "issue_price": h.issue_price,
            "listing_open_price": h.listing_open_price,
            "listing_open_return_pct": round(h.listing_open_return_pct, 2),
            "listing_close_return_pct": round(h.listing_close_return_pct, 2) if h.listing_close_return_pct is not None else None,
            "outcome_class": h.outcome_class,
            "issue_size_cr": ipo.total_issue_size_cr if ipo else None,
            "qib_x": sub.qib_x if sub else None,
            "total_x": sub.total_x if sub else None,
            "pe_ratio": ratio.pe_ratio if ratio else None,
            "data_quality_status": h.data_quality_status,
        })
        if len(filtered) >= limit:
            break

    total = len(filtered)
    pos_rate = round(sum(1 for r in filtered if r["outcome_class"] == "positive") / total * 100.0, 1) if total else None
    avg_ret = round(sum(r["listing_open_return_pct"] for r in filtered) / total, 2) if total else None
    return {
        "count": total,
        "positive_rate_pct": pos_rate,
        "average_open_return_pct": avg_ret,
        "records": filtered,
    }
