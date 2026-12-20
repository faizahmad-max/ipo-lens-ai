from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ProvenanceMixin:
    """Required provenance metadata on every financial and market observation (Section 11 & 16)."""

    source: Mapped[str] = mapped_column(String(255), nullable=False, default="unverified_source")
    source_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    observation_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    publication_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    retrieval_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    last_updated_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
    units: Mapped[str] = mapped_column(String(64), nullable=False, default="INR_CR")
    data_quality_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending_verification"
    )  # verified | provisional | delayed | simulated_demo | flagged | unavailable
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    usage_permissions: Mapped[Dict[str, bool]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {
            "internal_research": True,
            "historical_storage": True,
            "ml_training": True,
            "public_display": False,
            "commercial_redistribution": False,
        },
    )


# 1. users
class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    auth_provider: Mapped[str] = mapped_column(String(32), nullable=False, default="email")  # email | google | supabase
    role: Mapped[str] = mapped_column(String(32), nullable=False, default="user")  # user | researcher | analyst | admin
    preferred_language: Mapped[str] = mapped_column(String(16), nullable=False, default="en")  # en | hinglish
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    watchlists: Mapped[List["Watchlist"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    notifications: Mapped[List["Notification"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    subscriptions: Mapped[List["UserSubscription"]] = relationship(back_populates="user", cascade="all, delete-orphan")


# 2. companies
class Company(Base):
    __tablename__ = "companies"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    cin: Mapped[Optional[str]] = mapped_column(String(64), unique=True, nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    logo_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    industry: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    sector: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    incorporation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    promoters: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    business_description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    business_model: Mapped[str] = mapped_column(Text, nullable=False, default="")
    competitive_advantages: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    major_competitors: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    revenue_sources: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    headquarters: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_simulated_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    ipos: Mapped[List["IPO"]] = relationship(back_populates="company", cascade="all, delete-orphan")


# 3. ipos
class IPO(Base):
    __tablename__ = "ipos"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    company_id: Mapped[str] = mapped_column(ForeignKey("companies.id", ondelete="CASCADE"), nullable=False, index=True)
    external_ipo_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, nullable=True, index=True)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    symbol_nse: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    symbol_bse: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    isin: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    board_type: Mapped[str] = mapped_column(String(16), nullable=False, default="mainboard", index=True)  # mainboard | sme
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="upcoming", index=True
    )  # upcoming | open | closed | listed | withdrawn
    exchange: Mapped[str] = mapped_column(String(32), nullable=False, default="NSE/BSE")
    price_band_low: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    price_band_high: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    final_issue_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    current_market_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    listing_gain_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    face_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lot_size: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    min_investment: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    max_retail_investment: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_issue_size_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fresh_issue_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ofs_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    promoter_holding_pre_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    promoter_holding_post_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    registrar: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    lead_managers: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    purpose_of_ipo: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    rhp_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    drhp_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    source_provider: Mapped[str] = mapped_column(String(64), nullable=False, default="manual")
    source_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    data_quality_status: Mapped[str] = mapped_column(String(32), nullable=False, default="verified")
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    usage_permissions: Mapped[Dict[str, bool]] = mapped_column(
        JSON,
        nullable=False,
        default=lambda: {"internal_research": True, "historical_storage": True, "ml_training": True, "public_display": True, "commercial_redistribution": False},
    )
    qib_reservation_pct: Mapped[float] = mapped_column(Float, nullable=False, default=50.0)
    nii_reservation_pct: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    retail_reservation_pct: Mapped[float] = mapped_column(Float, nullable=False, default=35.0)
    anchor_allocated: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    data_updated_label: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    financial_strength_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    valuation_indicator: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # discount | fair | premium | loss_making
    risk_level: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # low | moderate | elevated | high
    is_simulated_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)

    company: Mapped["Company"] = relationship(back_populates="ipos")
    dates: Mapped[Optional["IPODate"]] = relationship(back_populates="ipo", uselist=False, cascade="all, delete-orphan")
    financial_statements: Mapped[List["FinancialStatement"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")
    financial_ratios: Mapped[List["FinancialRatio"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")
    subscription_snapshots: Mapped[List["SubscriptionSnapshot"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")
    historical_listing: Mapped[Optional["HistoricalListing"]] = relationship(back_populates="ipo", uselist=False, cascade="all, delete-orphan")
    predictions: Mapped[List["Prediction"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")
    risk_factors: Mapped[List["RiskFactor"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")
    prospectus_documents: Mapped[List["ProspectusDocument"]] = relationship(back_populates="ipo", cascade="all, delete-orphan")


# 4. ipo_dates
class IPODate(Base):
    __tablename__ = "ipo_dates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), unique=True, nullable=False)
    rhp_filing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    anchor_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    open_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    close_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    allotment_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    refund_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    demat_credit_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    listing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)

    ipo: Mapped["IPO"] = relationship(back_populates="dates")


# 5. financial_statements
class FinancialStatement(Base, ProvenanceMixin):
    __tablename__ = "financial_statements"
    __table_args__ = (
        UniqueConstraint("ipo_id", "fiscal_year", name="uq_fin_stmt_ipo_fy"),
        Index("ix_fin_stmt_ipo_fy", "ipo_id", "fiscal_year"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False)
    fiscal_year: Mapped[str] = mapped_column(String(16), nullable=False)  # e.g., FY23, FY24, FY25
    period_months: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    revenue: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    revenue_growth_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ebitda: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ebitda_margin_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pat_margin_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_assets: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_liabilities: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_debt: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    net_worth: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    operating_cash_flow: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    free_cash_flow: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    eps: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    cross_validation_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # passed | ambiguous | pending
    ambiguity_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    ipo: Mapped["IPO"] = relationship(back_populates="financial_statements")


# 6. financial_ratios
class FinancialRatio(Base, ProvenanceMixin):
    __tablename__ = "financial_ratios"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    fiscal_year: Mapped[str] = mapped_column(String(16), nullable=False)
    debt_to_equity: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    roe_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    roce_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pe_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    peer_median_pe: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pb_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ev_ebitda: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ocf_to_pat_ratio: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    revenue_cagr_3y_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pat_cagr_3y_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    ipo: Mapped["IPO"] = relationship(back_populates="financial_ratios")


# 7. subscription_snapshots
class SubscriptionSnapshot(Base, ProvenanceMixin):
    __tablename__ = "subscription_snapshots"
    __table_args__ = (Index("ix_sub_snap_ipo_ts", "ipo_id", "observation_timestamp"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False)
    day_number: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_stage: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # day_1_eod | day_2_eod | before_deadline | after_close
    qib_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    nii_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    small_hni_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    big_hni_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    retail_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    employee_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    shareholder_x: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_x: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    shares_offered: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    shares_bid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sub_growth_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    retail_applications_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    ipo: Mapped["IPO"] = relationship(back_populates="subscription_snapshots")


# 8. market_snapshots
class MarketSnapshot(Base, ProvenanceMixin):
    __tablename__ = "market_snapshots"
    __table_args__ = (Index("ix_market_snap_date", "snapshot_date"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    nifty_50_close: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sensex_close: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bank_nifty_close: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nifty_1d_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nifty_5d_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nifty_10d_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nifty_30d_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    rolling_vol_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    india_vix: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fii_net_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    dii_net_cr: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    market_breadth_adv_dec: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recent_ipo_avg_gain_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sentiment_label: Mapped[str] = mapped_column(String(32), nullable=False, default="neutral")
    sentiment_methodology: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


# 9. historical_listings
class HistoricalListing(Base, ProvenanceMixin):
    __tablename__ = "historical_listings"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), unique=True, nullable=False)
    exchange_selected: Mapped[str] = mapped_column(String(16), nullable=False, default="NSE")  # Primary NSE, fallback BSE
    listing_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    issue_price: Mapped[float] = mapped_column(Float, nullable=False)
    listing_open_price: Mapped[float] = mapped_column(Float, nullable=False)
    listing_close_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    listing_open_return_pct: Mapped[float] = mapped_column(Float, nullable=False)
    listing_close_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    return_5d_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    return_30d_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    return_90d_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    outcome_class: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # positive | negative | flat

    ipo: Mapped["IPO"] = relationship(back_populates="historical_listing")


# 10. model_versions
class ModelVersion(Base):
    __tablename__ = "model_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    version_tag: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    algorithm_name: Mapped[str] = mapped_column(String(64), nullable=False)
    board_scope: Mapped[str] = mapped_column(String(16), nullable=False, default="mainboard")
    target_definition: Mapped[str] = mapped_column(String(128), nullable=False)
    uses_gmp: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    artifact_path: Mapped[str] = mapped_column(String(512), nullable=False)
    feature_list: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    hyperparameters: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    training_window_start: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    training_window_end: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_active_production: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    metrics: Mapped[List["ModelMetric"]] = relationship(back_populates="model_version", cascade="all, delete-orphan")


# 11. model_metrics
class ModelMetric(Base):
    __tablename__ = "model_metrics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    model_version_id: Mapped[str] = mapped_column(ForeignKey("model_versions.id", ondelete="CASCADE"), nullable=False, index=True)
    evaluation_type: Mapped[str] = mapped_column(String(32), nullable=False)  # chronological_backtest | walk_forward | live_forward
    forecast_stage: Mapped[str] = mapped_column(String(32), nullable=False, default="after_close")
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    brier_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    log_loss: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    roc_auc: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    precision: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recall: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    f1_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mae_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    interval_coverage_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    calibration_bins: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    baseline_comparison: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    evaluated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    model_version: Mapped["ModelVersion"] = relationship(back_populates="metrics")


# 12. feature_snapshots
class FeatureSnapshot(Base):
    __tablename__ = "feature_snapshots"
    __table_args__ = (Index("ix_feat_snap_ipo_stage", "ipo_id", "forecast_stage"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False)
    forecast_stage: Mapped[str] = mapped_column(String(32), nullable=False)
    as_of_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    features_json: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False)
    data_completeness_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    missing_fields: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 13. predictions (immutable timestamped forecast records)
class Prediction(Base):
    __tablename__ = "predictions"
    __table_args__ = (Index("ix_pred_ipo_stage_ts", "ipo_id", "forecast_stage", "forecast_timestamp"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False)
    model_version_id: Mapped[Optional[str]] = mapped_column(ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True)
    feature_snapshot_id: Mapped[Optional[str]] = mapped_column(ForeignKey("feature_snapshots.id", ondelete="SET NULL"), nullable=True)
    forecast_stage: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # before_open | day_1_eod | day_2_eod | before_deadline | after_close | before_listing
    forecast_mode: Mapped[str] = mapped_column(String(32), nullable=False, default="private_research")  # private_research | simulated_demo | backtest
    forecast_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)
    prob_positive: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    prob_negative: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    prob_flat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    expected_return_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    interval_low_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    interval_high_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    model_uncertainty: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # low | moderate | high | insufficient_evidence
    data_completeness_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    return_distribution_bins: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    shap_contributions: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    status_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    ipo: Mapped["IPO"] = relationship(back_populates="predictions")
    outcome: Mapped[Optional["PredictionOutcome"]] = relationship(back_populates="prediction", uselist=False, cascade="all, delete-orphan")


# 14. prediction_outcomes
class PredictionOutcome(Base):
    __tablename__ = "prediction_outcomes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    prediction_id: Mapped[str] = mapped_column(ForeignKey("predictions.id", ondelete="CASCADE"), unique=True, nullable=False)
    actual_listing_open_price: Mapped[float] = mapped_column(Float, nullable=False)
    actual_listing_return_pct: Mapped[float] = mapped_column(Float, nullable=False)
    actual_outcome_class: Mapped[str] = mapped_column(String(16), nullable=False)
    prediction_error_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    brier_contribution: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    evaluation_bucket: Mapped[str] = mapped_column(String(32), nullable=False, default="live_forward")  # backtest | live_forward
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    prediction: Mapped["Prediction"] = relationship(back_populates="outcome")


# 15. news_sentiment
class NewsSentiment(Base, ProvenanceMixin):
    __tablename__ = "news_sentiment"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[Optional[str]] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=True, index=True)
    sector: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="ipo_update")  # open_ipo | drhp_filing | rhp_filing | subscription | listing | regulatory
    headline: Mapped[str] = mapped_column(String(512), nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=False)  # -1.0 to 1.0
    sentiment_scope: Mapped[str] = mapped_column(String(32), nullable=False, default="company")  # company | sector | macro


# 16. prospectus_documents
class ProspectusDocument(Base):
    __tablename__ = "prospectus_documents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[Optional[str]] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(32), nullable=False, default="RHP")  # DRHP | RHP | Addendum
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_hash_sha256: Mapped[str] = mapped_column(String(128), nullable=False)
    page_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    extraction_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # pending | indexed | failed
    ocr_used: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    extracted_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    uploaded_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    ipo: Mapped[Optional["IPO"]] = relationship(back_populates="prospectus_documents")
    citations: Mapped[List["DocumentCitation"]] = relationship(back_populates="document", cascade="all, delete-orphan")


# 17. document_citations
class DocumentCitation(Base):
    __tablename__ = "document_citations"
    __table_args__ = (Index("ix_doc_cit_doc_page", "document_id", "page_number"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(ForeignKey("prospectus_documents.id", ondelete="CASCADE"), nullable=False)
    page_number: Mapped[int] = mapped_column(Integer, nullable=False)
    section_category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content_text: Mapped[str] = mapped_column(Text, nullable=False)
    tables_json: Mapped[List[Any]] = mapped_column(JSON, nullable=False, default=list)
    embedding_json: Mapped[Optional[List[float]]] = mapped_column(JSON, nullable=True)

    document: Mapped["ProspectusDocument"] = relationship(back_populates="citations")


# 18. risk_factors
class RiskFactor(Base, ProvenanceMixin):
    __tablename__ = "risk_factors"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="moderate")  # low | moderate | high | critical
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    explanation_en: Mapped[str] = mapped_column(Text, nullable=False)
    explanation_hinglish: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    evidence_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)

    ipo: Mapped["IPO"] = relationship(back_populates="risk_factors")


# 19. watchlists
class Watchlist(Base):
    __tablename__ = "watchlists"
    __table_args__ = (UniqueConstraint("user_id", "ipo_id", name="uq_watchlist_user_ipo"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    alert_on_open: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    alert_on_subscription: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    alert_on_listing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="watchlists")


# 20. notifications
class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ipo_id: Mapped[Optional[str]] = mapped_column(ForeignKey("ipos.id", ondelete="SET NULL"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="notifications")


# 21. user_subscriptions
class UserSubscription(Base):
    __tablename__ = "user_subscriptions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    plan_code: Mapped[str] = mapped_column(String(32), nullable=False, default="free")  # free | pro | premium
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")  # active | pending | cancelled | expired
    razorpay_subscription_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    razorpay_plan_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    current_period_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_test_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    user: Mapped["User"] = relationship(back_populates="subscriptions")
    payments: Mapped[List["Payment"]] = relationship(back_populates="subscription", cascade="all, delete-orphan")


# 22. payments
class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    subscription_id: Mapped[Optional[str]] = mapped_column(ForeignKey("user_subscriptions.id", ondelete="SET NULL"), nullable=True)
    razorpay_order_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, index=True)
    razorpay_payment_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    razorpay_signature: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    amount_inr: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="created")  # created | captured | failed | refunded
    invoice_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    is_test_mode: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)

    subscription: Mapped[Optional["UserSubscription"]] = relationship(back_populates="payments")


# 23. audit_logs
class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_created", "created_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    user_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 24. data_sources
class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)  # exchange | regulator | filing | news | market_data
    base_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    license_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    rate_limit_rpm: Mapped[int] = mapped_column(Integer, nullable=False, default=30)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_sync_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str] = mapped_column(String(32), nullable=False, default="idle")
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    api_quota_used: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    api_quota_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=1000)
    token_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 25. ipo_details (extended provider metadata)
class IPODetail(Base):
    __tablename__ = "ipo_details"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), unique=True, nullable=False)
    daily_start_time: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    daily_end_time: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    tick_size: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    minimum_quantity: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cut_off_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    registrar_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    registrar_phone: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    registrar_website: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    investor_categories_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    raw_provider_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)


# 26. ipo_events
class IPOEvent(Base):
    __tablename__ = "ipo_events"
    __table_args__ = (Index("ix_ipo_events_ipo_date", "ipo_id", "event_date"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)  # open | close | allotment | refund | demat | listing | anchor
    event_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_provider: Mapped[str] = mapped_column(String(64), nullable=False, default="exchange")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 27. market_indices
class MarketIndex(Base, ProvenanceMixin):
    __tablename__ = "market_indices"
    __table_args__ = (
        UniqueConstraint("symbol", "trade_date", name="uq_market_index_sym_date"),
        Index("ix_market_index_sym_date", "symbol", "trade_date"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    symbol: Mapped[str] = mapped_column(String(64), nullable=False)  # NIFTY50 | SENSEX | BANKNIFTY | INDIAVIX | SECTOR_*
    instrument_key: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    trade_date: Mapped[date] = mapped_column(Date, nullable=False)
    open_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    high_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    low_price: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    close_price: Mapped[float] = mapped_column(Float, nullable=False)
    change_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


# 28. financial_news (deduplicated licensed financial news store)
class FinancialNews(Base, ProvenanceMixin):
    __tablename__ = "financial_news"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[Optional[str]] = mapped_column(ForeignKey("ipos.id", ondelete="SET NULL"), nullable=True, index=True)
    content_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    related_company: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    sector: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="ipo_news")
    headline: Mapped[str] = mapped_column(String(512), nullable=False)
    summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    article_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    sentiment_label: Mapped[str] = mapped_column(String(16), nullable=False, default="Neutral")  # Positive | Negative | Neutral
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    sentiment_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    nlp_model: Mapped[str] = mapped_column(String(64), nullable=False, default="financial_lexicon_v1")


# 29. document_extractions (structured page-grounded RHP extractions & cross-validation)
class DocumentExtraction(Base):
    __tablename__ = "document_extractions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    document_id: Mapped[str] = mapped_column(ForeignKey("prospectus_documents.id", ondelete="CASCADE"), nullable=False, index=True)
    ipo_id: Mapped[Optional[str]] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=True)
    metric_group: Mapped[str] = mapped_column(String(64), nullable=False)  # financial_3y | business | risks | litigation | objects | competitors
    extracted_payload: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    page_references: Mapped[List[int]] = mapped_column(JSON, nullable=False, default=list)
    extractor_model: Mapped[str] = mapped_column(String(64), nullable=False, default="pymupdf_pdfplumber")
    cross_validation_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    ambiguity_flags: Mapped[List[str]] = mapped_column(JSON, nullable=False, default=list)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_review")  # pending_review | verified | rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 30. ml_features
class MLFeature(Base):
    __tablename__ = "ml_features"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    forecast_stage: Mapped[str] = mapped_column(String(32), nullable=False)
    as_of_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    feature_vector: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    completeness_pct: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 31. prediction_results (immutable post-listing reconciliation)
class PredictionResult(Base):
    __tablename__ = "prediction_results"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    prediction_id: Mapped[str] = mapped_column(ForeignKey("predictions.id", ondelete="CASCADE"), unique=True, nullable=False)
    ipo_id: Mapped[str] = mapped_column(ForeignKey("ipos.id", ondelete="CASCADE"), nullable=False, index=True)
    actual_listing_open_price: Mapped[float] = mapped_column(Float, nullable=False)
    actual_listing_return_pct: Mapped[float] = mapped_column(Float, nullable=False)
    brier_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    log_loss_val: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    within_80_interval: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 32. api_logs
class APILog(Base):
    __tablename__ = "api_logs"
    __table_args__ = (Index("ix_api_logs_created", "created_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    endpoint: Mapped[str] = mapped_column(String(255), nullable=False)
    method: Mapped[str] = mapped_column(String(16), nullable=False, default="GET")
    status_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    success: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 33. scheduled_jobs
class ScheduledJob(Base):
    __tablename__ = "scheduled_jobs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    job_name: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    market_hours_only: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    next_run_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_status: Mapped[str] = mapped_column(String(32), nullable=False, default="idle")  # idle | success | failed | skipped_holiday
    last_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_processed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


# 34. data_quality_reports
class DataQualityReport(Base):
    __tablename__ = "data_quality_reports"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    report_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    total_records: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_financials_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stale_records_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    coverage_summary: Mapped[Dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow)


# 35. provider_tokens (server-side only OAuth token store)
class ProviderToken(Base):
    __tablename__ = "provider_tokens"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_uuid)
    provider: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    token_type: Mapped[str] = mapped_column(String(32), nullable=False, default="Bearer")
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_expired: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow)
