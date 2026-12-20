from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict


class ComplianceFlagUpdateRequest(BaseModel):
    private_research_mode: Optional[bool] = None
    public_forecasting_enabled: Optional[bool] = None
    paid_research_enabled: Optional[bool] = None
    demo_mode: Optional[bool] = None


class ManualVerificationRequest(BaseModel):
    entity_type: str  # ipo | financial_statement | risk_factor
    entity_id: str
    action: str  # approve | reject
    notes: Optional[str] = None


class AdminIPOUpsertRequest(BaseModel):
    company_name: str
    slug: str
    industry: str
    sector: str
    board_type: str = "mainboard"
    status: str = "upcoming"
    exchange: str = "NSE/BSE"
    price_band_low: Optional[float] = None
    price_band_high: Optional[float] = None
    lot_size: Optional[int] = None
    total_issue_size_cr: Optional[float] = None
    fresh_issue_cr: Optional[float] = None
    ofs_cr: Optional[float] = None
    business_description: str = ""


class IngestionSummaryOut(BaseModel):
    total_rows: int
    inserted_ipos: int
    updated_ipos: int
    rejected_rows: int
    warnings: List[str]
    errors: List[str]


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    user_id: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details: Dict[str, Any]
    created_at: datetime
