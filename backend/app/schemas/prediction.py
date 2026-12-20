from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ReturnBinOut(BaseModel):
    label: str
    min_pct: Optional[float] = None
    max_pct: Optional[float] = None
    probability_pct: float


class ShapFactorOut(BaseModel):
    feature: str
    display_name: str
    direction: str  # positive | negative | neutral
    contribution: float
    explanation_en: str
    explanation_hinglish: str


class PredictionOut(BaseModel):
    ipo_id: str
    ipo_slug: str
    forecast_stage: str
    forecast_mode: str  # private_research | simulated_demo | backtest
    forecast_timestamp: datetime
    model_version: Optional[str] = None
    uses_gmp: bool = False
    is_restricted: bool = False
    restriction_reason: Optional[str] = None
    prob_positive: Optional[float] = None
    prob_negative: Optional[float] = None
    prob_flat: Optional[float] = None
    expected_return_pct: Optional[float] = None
    interval_low_pct: Optional[float] = None
    interval_high_pct: Optional[float] = None
    model_uncertainty: str
    data_completeness_pct: float
    return_distribution_bins: List[ReturnBinOut] = Field(default_factory=list)
    shap_contributions: List[ShapFactorOut] = Field(default_factory=list)
    summary_en: str
    summary_hinglish: str
    causation_notice: str = (
        "Feature contributions describe statistical model behavior on historical patterns "
        "and do not establish causation or guarantee listing outcomes."
    )


class MarketSimulationRequest(BaseModel):
    ipo_id: str
    forecast_stage: str = "after_close"
    nifty_30d_return_pct: Optional[float] = None
    india_vix: Optional[float] = None
    qib_x: Optional[float] = None
    nii_x: Optional[float] = None
    retail_x: Optional[float] = None


class MarketSimulationResponse(BaseModel):
    is_simulation: bool = True
    baseline_prediction: PredictionOut
    simulated_prediction: PredictionOut
    delta_prob_positive: Optional[float] = None
    delta_expected_return_pct: Optional[float] = None
    notes: str
