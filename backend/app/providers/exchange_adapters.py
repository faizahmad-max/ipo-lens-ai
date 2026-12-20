from __future__ import annotations

import time
from typing import Any, Dict, Optional

import httpx
from sqlalchemy.orm import Session

from app.db.models import APILog
from app.providers.base import ProviderResult, UsagePermissions


class AuthorizedExchangeAdapter:
    """Modular adapter interface for licensed NSE Data & Analytics, BSE India, and SEBI RHP feeds.

    Strictly complies with Section 6 & 17:
    - Never bypasses authentication, CAPTCHAs, WAFs, or anti-bot checks.
    - Never reverse-engineers undocumented private endpoints.
    - Supports plugging in licensed API keys / endpoints or importing official exchange files.
    """

    def __init__(self, provider_name: str, base_url: str, api_key: str = "") -> None:
        self.provider_name = provider_name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def check_configured(self, db: Session) -> ProviderResult:
        if not self.api_key:
            return ProviderResult(
                success=False,
                provider=self.provider_name,
                error=(
                    f"{self.provider_name} commercial/licensed feed key not configured. "
                    "Use authorized CSV/Excel/JSON import or configure licensed credentials."
                ),
                status_code=None,
                source_url=self.base_url,
            )

        t0 = time.monotonic()
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.get(
                    self.base_url,
                    headers={"Accept": "application/json", "Authorization": f"Bearer {self.api_key}"},
                )
            latency = round((time.monotonic() - t0) * 1000.0, 2)
            db.add(
                APILog(
                    provider=self.provider_name,
                    endpoint="/health",
                    method="GET",
                    status_code=resp.status_code,
                    success=resp.is_success,
                    latency_ms=latency,
                )
            )
            db.commit()
            return ProviderResult(
                success=resp.is_success,
                provider=self.provider_name,
                status_code=resp.status_code,
                source_url=self.base_url,
                permissions=UsagePermissions(
                    internal_research=True,
                    historical_storage=True,
                    ml_training=True,
                    public_display=True,
                    commercial_redistribution=False,
                ),
            )
        except httpx.RequestError as exc:
            return ProviderResult(success=False, provider=self.provider_name, error=str(exc), source_url=self.base_url)


class SEBIPublicDocumentFetcher:
    """Retrieves publicly accessible SEBI/Exchange RHP PDF documents when explicit URL is provided."""

    def download_prospectus_pdf(self, db: Session, rhp_url: str, max_bytes: int = 25 * 1024 * 1024) -> ProviderResult:
        if not rhp_url.lower().startswith(("https://", "http://")):
            return ProviderResult(success=False, provider="sebi_rhp", error="Invalid prospectus URL.")
        t0 = time.monotonic()
        try:
            with httpx.Client(timeout=20.0, follow_redirects=True) as client:
                resp = client.get(rhp_url, headers={"User-Agent": "IPOLensAI-ResearchBot/1.0"})
            latency = round((time.monotonic() - t0) * 1000.0, 2)
            db.add(
                APILog(
                    provider="sebi_rhp",
                    endpoint=rhp_url[:240],
                    method="GET",
                    status_code=resp.status_code,
                    success=resp.is_success,
                    latency_ms=latency,
                )
            )
            db.commit()
            if not resp.is_success:
                return ProviderResult(success=False, provider="sebi_rhp", status_code=resp.status_code, error=f"HTTP {resp.status_code}")
            content = resp.content
            if len(content) > max_bytes:
                return ProviderResult(success=False, provider="sebi_rhp", error="Prospectus PDF exceeds max upload size limit.")
            return ProviderResult(success=True, provider="sebi_rhp", data=content, status_code=resp.status_code, source_url=rhp_url)
        except httpx.RequestError as exc:
            return ProviderResult(success=False, provider="sebi_rhp", error=str(exc), source_url=rhp_url)
