from __future__ import annotations

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class ORMBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class IPODateOut(ORMBase):
    rhp_filing_date: Optional[date] = None
    anchor_date: Optional[date] = None
    open_date: Optional[date] = None
    close_date: Optional[date] = None
    allotment_date: Optional[date] = None
    refund_date: Optional[date] = None
    demat_credit_date: Optional[date] = None
    listing_date: Optional[date] = None


class FinancialStatementOut(ORMBase):
    fiscal_year: str
    period_months: int
    revenue: Optional[float] = None
    revenue_growth_pct: Optional[float] = None
    ebitda: Optional[float] = None
    ebitda_margin_pct: Optional[float] = None
    pat: Optional[float] = None
    pat_margin_pct: Optional[float] = None
    total_assets: Optional[float] = None
    total_liabilities: Optional[float] = None
    total_debt: Optional[float] = None
    net_worth: Optional[float] = None
    operating_cash_flow: Optional[float] = None
    free_cash_flow: Optional[float] = None
    eps: Optional[float] = None
    source: str
    units: str
    data_quality_status: str
    is_verified: bool
    observation_timestamp: datetime
    retrieval_timestamp: datetime


class FinancialRatioOut(ORMBase):
    fiscal_year: str
    debt_to_equity: Optional[float] = None
    roe_pct: Optional[float] = None
    roce_pct: Optional[float] = None
    pe_ratio: Optional[float] = None
    peer_median_pe: Optional[float] = None
    pb_ratio: Optional[float] = None
    ev_ebitda: Optional[float] = None
    ocf_to_pat_ratio: Optional[float] = None
    revenue_cagr_3y_pct: Optional[float] = None
    pat_cagr_3y_pct: Optional[float] = None


class SubscriptionSnapshotOut(ORMBase):
    day_number: int
    snapshot_stage: str
    qib_x: float
    nii_x: float
    retail_x: float
    employee_x: Optional[float] = None
    total_x: float
    retail_applications_count: Optional[int] = None
    observation_timestamp: datetime
    source: str
    data_quality_status: str


class RiskFactorOut(ORMBase):
    id: str
    category: str
    severity: str
    title: str
    explanation_en: str
    explanation_hinglish: Optional[str] = None
    evidence_text: str
    source_reference: str
    is_verified: bool


class HistoricalListingOut(ORMBase):
    exchange_selected: str
    listing_date: date
    issue_price: float
    listing_open_price: float
    listing_close_price: Optional[float] = None
    listing_open_return_pct: float
    listing_close_return_pct: Optional[float] = None
    outcome_class: str


class CompanyOut(ORMBase):
    id: str
    name: str
    slug: str
    logo_url: Optional[str] = None
    industry: str
    sector: str
    incorporation_date: Optional[date] = None
    promoters: List[str]
    business_description: str
    business_model: str
    competitive_advantages: List[str]
    major_competitors: List[Dict[str, Any]]
    revenue_sources: List[Dict[str, Any]]
    headquarters: Optional[str] = None
    website: Optional[str] = None
    is_simulated_demo: bool


class IPOListItemOut(BaseModel):
    id: str
    slug: str
    company_name: str
    logo_url: Optional[str] = None
    industry: str
    sector: str
    board_type: str
    status: str
    exchange: str
    open_date: Optional[date] = None
    close_date: Optional[date] = None
    allotment_date: Optional[date] = None
    listing_date: Optional[date] = None
    price_band_low: Optional[float] = None
    price_band_high: Optional[float] = None
    final_issue_price: Optional[float] = None
    lot_size: Optional[int] = None
    min_investment: Optional[float] = None
    total_issue_size_cr: Optional[float] = None
    anchor_allocated: Optional[bool] = None
    data_updated_label: Optional[str] = None
    source_provider: Optional[str] = None
    last_synced_at: Optional[datetime] = None
    data_freshness_status: str = "not_available"  # fresh | delayed | unavailable | not_available
    qib_x: Optional[float] = None
    nii_x: Optional[float] = None
    retail_x: Optional[float] = None
    total_x: Optional[float] = None
    financial_strength_score: Optional[float] = None
    valuation_indicator: Optional[str] = None
    risk_level: Optional[str] = None
    research_prob_positive: Optional[float] = None
    research_mode_locked: bool = True
    is_simulated_demo: bool
    listing_open_return_pct: Optional[float] = None


class IPODetailOut(ORMBase):
    id: str
    slug: str
    symbol_nse: Optional[str] = None
    symbol_bse: Optional[str] = None
    board_type: str
    status: str
    exchange: str
    price_band_low: Optional[float] = None
    price_band_high: Optional[float] = None
    final_issue_price: Optional[float] = None
    face_value: Optional[float] = None
    lot_size: Optional[int] = None
    min_investment: Optional[float] = None
    total_issue_size_cr: Optional[float] = None
    fresh_issue_cr: Optional[float] = None
    ofs_cr: Optional[float] = None
    promoter_holding_pre_pct: Optional[float] = None
    promoter_holding_post_pct: Optional[float] = None
    registrar: Optional[str] = None
    lead_managers: List[str]
    purpose_of_ipo: List[Dict[str, Any]]
    rhp_url: Optional[str] = None
    qib_reservation_pct: float
    nii_reservation_pct: float
    retail_reservation_pct: float
    anchor_allocated: Optional[bool] = None
    data_updated_label: Optional[str] = None
    financial_strength_score: Optional[float] = None
    valuation_indicator: Optional[str] = None
    risk_level: Optional[str] = None
    is_simulated_demo: bool
    is_published: bool
    company: CompanyOut
    dates: Optional[IPODateOut] = None
    financial_statements: List[FinancialStatementOut]
    financial_ratios: List[FinancialRatioOut]
    subscription_snapshots: List[SubscriptionSnapshotOut]
    risk_factors: List[RiskFactorOut]
    historical_listing: Optional[HistoricalListingOut] = None


class DashboardSummaryOut(BaseModel):
    total_upcoming_ipos: int
    currently_open_ipos: int
    listing_this_week: int
    avg_historical_listing_gain_pct: Optional[float] = None
    historical_positive_listing_rate_pct: Optional[float] = None
    market_sentiment: str
    nifty_50_close: Optional[float] = None
    nifty_30d_return_pct: Optional[float] = None
    india_vix: Optional[float] = None
    data_mode: str  # simulated_demo | live_research
    sample_size_historical: int


class IPONewsItemOut(BaseModel):
    id: str
    ipo_slug: Optional[str] = None
    company_name: Optional[str] = None
    sector: Optional[str] = None
    category: str
    headline: str
    summary: Optional[str] = None
    source: str
    source_url: Optional[str] = None
    sentiment_score: float
    publication_timestamp: Optional[datetime] = None
    observation_timestamp: datetime
