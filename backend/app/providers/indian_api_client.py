from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import APILog, Company, DataSource, HistoricalListing, IPO, IPODate
from app.providers.base import IndianMarketCalendar, ProviderResult, UsagePermissions
from app.services.ingestion_service import compute_listing_return
from app.services.live_sync_service import _parse_date_safe, _safe_float, _slugify


class IndianAPIClient:
    """Dedicated IndianAPI client (`https://stock.indianapi.in/ipo`) for live IPO & historical records."""

    name = "indianapi"
    BASE_URL = "https://stock.indianapi.in"

    def __init__(self, timeout_seconds: float = 15.0) -> None:
        self.timeout_seconds = timeout_seconds
        self.settings = get_settings()

    def _record_log(
        self,
        db: Session,
        endpoint: str,
        status_code: Optional[int],
        success: bool,
        latency_ms: float,
        error_message: Optional[str] = None,
    ) -> None:
        db.add(
            APILog(
                provider="indianapi",
                endpoint=endpoint,
                method="GET",
                status_code=status_code,
                success=success,
                latency_ms=latency_ms,
                error_message=error_message,
            )
        )
        ds = db.query(DataSource).filter(DataSource.name.ilike("%IndianAPI%")).first()
        if ds:
            ds.api_quota_used = (ds.api_quota_used or 0) + 1
            ds.last_sync_at = datetime.now(timezone.utc)
            ds.last_status = "connected" if success else ("rate_limited" if status_code == 429 else "error")
            ds.last_error = error_message
        db.commit()

    def fetch_ipos(self, db: Session) -> ProviderResult:
        """Fetch Indian IPO catalog from documented `GET https://stock.indianapi.in/ipo`."""
        if not self.settings.INDIANAPI_KEY:
            return ProviderResult(
                success=False,
                provider="indianapi",
                error="INDIANAPI_KEY is not configured in server environment.",
                status_code=None,
                source_url=f"{self.BASE_URL}/ipo",
            )

        url = f"{self.BASE_URL}/ipo"
        headers = {"x-api-key": self.settings.INDIANAPI_KEY, "Accept": "application/json"}
        t0 = time.monotonic()
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                resp = client.get(url, headers=headers)
            latency = round((time.monotonic() - t0) * 1000.0, 2)

            if resp.status_code in {401, 403}:
                msg = f"IndianAPI authentication failed (HTTP {resp.status_code}). Check INDIANAPI_KEY."
                self._record_log(db, "/ipo", resp.status_code, False, latency, msg)
                return ProviderResult(success=False, provider="indianapi", status_code=resp.status_code, error=msg, source_url=url)
            if resp.status_code == 429:
                msg = "IndianAPI quota / rate limit exceeded (HTTP 429)."
                self._record_log(db, "/ipo", 429, False, latency, msg)
                return ProviderResult(success=False, provider="indianapi", status_code=429, error=msg, source_url=url)
            if not resp.is_success:
                msg = f"IndianAPI HTTP {resp.status_code}: {resp.text[:250]}"
                self._record_log(db, "/ipo", resp.status_code, False, latency, msg)
                return ProviderResult(success=False, provider="indianapi", status_code=resp.status_code, error=msg, source_url=url)

            self._record_log(db, "/ipo", resp.status_code, True, latency)
            return ProviderResult(
                success=True,
                provider="indianapi",
                data=resp.json(),
                status_code=resp.status_code,
                source_url=url,
                permissions=UsagePermissions(
                    internal_research=True,
                    historical_storage=True,
                    ml_training=True,
                    public_display=True,
                    commercial_redistribution=self.settings.ENABLE_COMMERCIAL_REDISTRIBUTION,
                ),
            )
        except httpx.RequestError as exc:
            latency = round((time.monotonic() - t0) * 1000.0, 2)
            self._record_log(db, "/ipo", None, False, latency, str(exc))
            return ProviderResult(success=False, provider="indianapi", error=str(exc), source_url=url)

    def test_connection(self, db: Session) -> Dict[str, Any]:
        if not self.settings.INDIANAPI_KEY:
            return {
                "provider": "indianapi",
                "configured": False,
                "connected": False,
                "error_type": "not_configured",
                "error": "INDIANAPI_KEY is empty in server environment.",
            }
        res = self.fetch_ipos(db)
        return {
            "provider": "indianapi",
            "configured": True,
            "connected": res.success,
            "status_code": res.status_code,
            "error_type": "rate_limited" if res.status_code == 429 else ("authentication_failed" if res.status_code in {401, 403} else ("api_error" if not res.success else None)),
            "error": res.error,
        }


def sync_indianapi_ipos(db: Session) -> Dict[str, Any]:
    """Normalize and upsert live/historical IPO records returned by `stock.indianapi.in/ipo`."""
    client = IndianAPIClient()
    res = client.fetch_ipos(db)
    if not res.success:
        return {"synced": False, "error": res.error, "status_code": res.status_code, "records_synced": 0}

    payload = res.data
    items: List[Dict[str, Any]] = []
    if isinstance(payload, list):
        items = payload
    elif isinstance(payload, dict):
        # IndianAPI may return bucketed keys (`upcoming`, `active`/`open`, `listed`, `closed`) or `data`
        if isinstance(payload.get("data"), list):
            items = payload["data"]
        else:
            for bucket_key, mapped_status in [("upcoming", "upcoming"), ("active", "open"), ("open", "open"), ("closed", "closed"), ("listed", "listed")]:
                arr = payload.get(bucket_key)
                if isinstance(arr, list):
                    for entry in arr:
                        if isinstance(entry, dict):
                            items.append({**entry, "_bucket_status": mapped_status})

    now = datetime.now(timezone.utc)
    synced = 0
    for raw in items:
        name = str(raw.get("name") or raw.get("company_name") or "").strip()
        if not name:
            continue
        slug = _slugify(str(raw.get("symbol") or name))
        status = str(raw.get("status") or raw.get("_bucket_status") or "upcoming").lower()
        if status == "active":
            status = "open"
        is_sme = bool(raw.get("is_sme")) or "sme" in str(raw.get("exchange") or "").lower()
        board_type = "sme" if is_sme else "mainboard"

        company = db.query(Company).filter(Company.slug == slug).first()
        if not company:
            company = Company(
                name=name,
                slug=slug,
                logo_url=f"https://api.dicebear.com/9.x/initials/svg?seed={slug}",
                industry=str(raw.get("industry") or "Unclassified"),
                sector=str(raw.get("sector") or "Unclassified"),
                is_simulated_demo=False,
            )
            db.add(company)
            db.flush()

        min_p = _safe_float(raw.get("min_price") or raw.get("price_band_low"))
        max_p = _safe_float(raw.get("max_price") or raw.get("price_band_high"))
        issue_p = _safe_float(raw.get("issue_price"))
        list_p = _safe_float(raw.get("listing_price"))
        lot_sz = int(raw["lot_size"]) if raw.get("lot_size") else None
        ref_p = issue_p or max_p or min_p
        min_inv = round(ref_p * lot_sz, 2) if (ref_p and lot_sz) else None

        ipo = db.query(IPO).filter(IPO.slug == slug).first()
        if not ipo:
            ipo = IPO(
                company_id=company.id,
                slug=slug,
                symbol_nse=raw.get("symbol"),
                board_type=board_type,
                status=status,
                exchange=str(raw.get("exchange") or "NSE/BSE"),
                price_band_low=min_p,
                price_band_high=max_p,
                final_issue_price=issue_p,
                lot_size=lot_sz,
                min_investment=min_inv,
                total_issue_size_cr=_safe_float(raw.get("issue_size")),
                rhp_url=raw.get("document_url") or raw.get("rhp_url"),
                source_provider="indianapi",
                source_url=res.source_url,
                data_quality_status="verified",
                last_synced_at=now,
                data_updated_label=IndianMarketCalendar.now_ist().strftime("%d-%b %H:%M"),
                is_simulated_demo=False,
                is_published=True,
            )
            db.add(ipo)
            db.flush()
        else:
            ipo.status = status
            ipo.price_band_low = min_p if min_p is not None else ipo.price_band_low
            ipo.price_band_high = max_p if max_p is not None else ipo.price_band_high
            ipo.final_issue_price = issue_p if issue_p is not None else ipo.final_issue_price
            ipo.lot_size = lot_sz or ipo.lot_size
            ipo.min_investment = min_inv if min_inv is not None else ipo.min_investment
            ipo.source_provider = "indianapi"
            ipo.last_synced_at = now
            ipo.data_updated_label = IndianMarketCalendar.now_ist().strftime("%d-%b %H:%M")

        open_dt = _parse_date_safe(raw.get("bidding_start_date") or raw.get("open_date"))
        close_dt = _parse_date_safe(raw.get("bidding_end_date") or raw.get("close_date"))
        list_dt = _parse_date_safe(raw.get("listing_date"))
        if not ipo.dates:
            db.add(IPODate(ipo_id=ipo.id, open_date=open_dt, close_date=close_dt, listing_date=list_dt))
        else:
            ipo.dates.open_date = open_dt or ipo.dates.open_date
            ipo.dates.close_date = close_dt or ipo.dates.close_date
            ipo.dates.listing_date = list_dt or ipo.dates.listing_date

        if status == "listed" and list_p and ref_p and ref_p > 0 and list_dt and not ipo.historical_listing:
            ret_pct, cls_name = compute_listing_return(ref_p, list_p)
            db.add(
                HistoricalListing(
                    ipo_id=ipo.id,
                    exchange_selected="NSE",
                    listing_date=list_dt,
                    issue_price=ref_p,
                    listing_open_price=list_p,
                    listing_open_return_pct=ret_pct,
                    outcome_class=cls_name,
                    source="IndianAPI",
                    source_url=res.source_url,
                    observation_timestamp=now,
                    retrieval_timestamp=now,
                    units="INR_AND_PCT",
                    data_quality_status="verified",
                    is_verified=True,
                )
            )
        synced += 1

    db.commit()
    return {"synced": True, "records_synced": synced}
