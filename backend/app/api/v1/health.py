from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.compliance import COMPLIANCE_STATE, NON_ADVISORY_NOTICE
from app.core.config import get_settings
from app.schemas.common import ComplianceMetadata, HealthResponse

router = APIRouter(tags=["Health & Compliance"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        demo_mode=COMPLIANCE_STATE.demo_mode,
        compliance=ComplianceMetadata(
            **COMPLIANCE_STATE.to_dict(),
            disclaimer=NON_ADVISORY_NOTICE,
        ),
        timestamp=datetime.now(timezone.utc),
    )
