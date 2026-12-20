from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_optional_user
from app.db.models import IPO, MarketSnapshot, NewsSentiment, User
from app.db.session import get_db
from app.schemas.prediction import MarketSimulationRequest, MarketSimulationResponse, PredictionOut
from app.services.prediction_service import generate_ipo_prediction

router = APIRouter(prefix="/predictions", tags=["ML Prediction Engine & Simulator"])


@router.get("/{slug}", response_model=PredictionOut)
def get_ipo_prediction(
    slug: str,
    forecast_stage: str = Query(default="after_close"),
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
) -> PredictionOut:
    ipo = (
        db.query(IPO)
        .options(
            joinedload(IPO.company),
            joinedload(IPO.financial_statements),
            joinedload(IPO.financial_ratios),
            joinedload(IPO.subscription_snapshots),
            joinedload(IPO.risk_factors),
        )
        .filter(IPO.slug == slug)
        .first()
    )
    if not ipo:
        raise HTTPException(status_code=404, detail=f"IPO '{slug}' not found.")

    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    latest_sent = db.query(NewsSentiment).filter(NewsSentiment.ipo_id == ipo.id).first()
    role = user.role if user else "anonymous"

    res = generate_ipo_prediction(ipo, latest_mkt, latest_sent, forecast_stage=forecast_stage, user_role=role)
    return PredictionOut(**res)


@router.post("/simulate", response_model=MarketSimulationResponse)
def simulate_market_conditions(
    payload: MarketSimulationRequest,
    db: Session = Depends(get_db),
    user: Optional[User] = Depends(get_optional_user),
) -> MarketSimulationResponse:
    ipo = (
        db.query(IPO)
        .options(
            joinedload(IPO.company),
            joinedload(IPO.financial_statements),
            joinedload(IPO.financial_ratios),
            joinedload(IPO.subscription_snapshots),
            joinedload(IPO.risk_factors),
        )
        .filter((IPO.id == payload.ipo_id) | (IPO.slug == payload.ipo_id))
        .first()
    )
    if not ipo:
        raise HTTPException(status_code=404, detail="IPO not found for simulation.")

    latest_mkt = db.query(MarketSnapshot).order_by(MarketSnapshot.snapshot_date.desc()).first()
    latest_sent = db.query(NewsSentiment).filter(NewsSentiment.ipo_id == ipo.id).first()
    role = user.role if user else "anonymous"

    base = generate_ipo_prediction(ipo, latest_mkt, latest_sent, forecast_stage=payload.forecast_stage, user_role=role)
    overrides = {
        "nifty_30d_return_pct": payload.nifty_30d_return_pct,
        "india_vix": payload.india_vix,
        "qib_x": payload.qib_x,
        "nii_x": payload.nii_x,
        "retail_x": payload.retail_x,
    }
    sim = generate_ipo_prediction(
        ipo, latest_mkt, latest_sent, forecast_stage=payload.forecast_stage, user_role=role, overrides=overrides
    )

    d_prob = (
        round(sim["prob_positive"] - base["prob_positive"], 1)
        if sim["prob_positive"] is not None and base["prob_positive"] is not None
        else None
    )
    d_ret = (
        round(sim["expected_return_pct"] - base["expected_return_pct"], 2)
        if sim["expected_return_pct"] is not None and base["expected_return_pct"] is not None
        else None
    )

    return MarketSimulationResponse(
        is_simulation=True,
        baseline_prediction=PredictionOut(**base),
        simulated_prediction=PredictionOut(**sim),
        delta_prob_positive=d_prob,
        delta_expected_return_pct=d_ret,
        notes="Hypothetical market & subscription stress simulation. Output illustrates model sensitivity, not guaranteed returns.",
    )
