from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ProvenanceMeta(BaseModel):
    source: str
    observation_timestamp: datetime
    publication_timestamp: Optional[datetime] = None
    retrieval_timestamp: datetime
    units: str
    data_quality_status: str
    is_verified: bool


class ComplianceMetadata(BaseModel):
    private_research_mode: bool
    public_forecasting_enabled: bool
    paid_research_enabled: bool
    allow_gmp_features: bool = False
    demo_mode: bool
    disclaimer: str = Field(
        default=(
            "Statistical research only. Not SEBI-registered investment advice. "
            "No guaranteed returns. Grey Market Premium (GMP) is excluded."
        )
    )


class HealthResponse(BaseModel):
    status: str
    app_name: str
    environment: str
    demo_mode: bool
    compliance: ComplianceMetadata
    timestamp: datetime
