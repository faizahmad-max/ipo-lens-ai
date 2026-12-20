from __future__ import annotations

from typing import List, Literal

from pydantic import BaseModel, Field


class AllotmentCalculationRequest(BaseModel):
    category: Literal["retail", "snii", "bnii", "qib"]
    issue_price: float = Field(..., gt=0)
    lot_size: int = Field(..., gt=0)
    lots_applied: int = Field(..., ge=1, le=500)
    category_reserved_shares: int = Field(..., gt=0)
    subscription_multiple: float = Field(..., ge=0)
    valid_applications_count: int | None = Field(default=None, ge=0)


class AllotmentCalculationResponse(BaseModel):
    category: str
    mechanism_used: str
    estimated_allotment_probability_pct: float
    expected_lots_allotted: float
    required_investment_inr: float
    capital_blocked_inr: float
    min_lot_size: int
    shares_per_lot: int
    assumptions: List[str]
    data_availability: str
    limitations: List[str]
    separation_notice: str = (
        "Allotment probability estimates the likelihood of receiving share allotment under "
        "applicable SEBI category rules and is completely independent of listing gain probability."
    )
