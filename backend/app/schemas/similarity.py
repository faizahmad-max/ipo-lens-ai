from __future__ import annotations

from datetime import date
from typing import List, Optional

from pydantic import BaseModel


class ComparableIPOOut(BaseModel):
    ipo_id: str
    company_name: str
    industry: str
    listing_date: date
    issue_size_cr: float
    pe_ratio: Optional[float] = None
    revenue_growth_pct: Optional[float] = None
    qib_x: Optional[float] = None
    total_x: Optional[float] = None
    listing_open_return_pct: float
    outcome_class: str
    similarity_score: float
    matching_reasons: List[str]


class SimilarityResponseOut(BaseModel):
    target_ipo_id: str
    comparable_count: int
    historical_positive_rate_pct: Optional[float] = None
    median_listing_return_pct: Optional[float] = None
    average_listing_return_pct: Optional[float] = None
    best_historical_return_pct: Optional[float] = None
    worst_historical_return_pct: Optional[float] = None
    comparables: List[ComparableIPOOut]
    disclaimer: str = (
        "Historical similarity identifies statistical neighbors across structural, financial, "
        "valuation, and subscription features. Past listing outcomes do not guarantee future results."
    )
