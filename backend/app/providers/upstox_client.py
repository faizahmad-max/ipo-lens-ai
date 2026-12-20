from __future__ import annotations

import asyncio
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import quote, urlencode

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import APILog, DataSource, Notification, ProviderToken, User
from app.providers.base import BaseIPODataProvider, IndianMarketCalendar, ProviderResult, UsagePermissions


class UpstoxTokenExpiredError(Exception):
    """Raised when the Upstox OAuth access token is missing or expired (daily 03:30 AM IST)."""


class UpstoxClient(BaseIPODataProvider):
    """Official Upstox Developer API v2/v3 client with OAuth 2.0, pagination, retries, and audit logging."""

    name = "upstox"
    MAX_RECORDS_PER_PAGE = 30

    def __init__(self, timeout_seconds: float = 15.0, max_retries: int = 3) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.settings = get_settings()

    def get_authorization_url(self, state: str = "ipolens_oauth") -> str:
        """Build Step-1 OAuth authorization dialog URL per Upstox docs."""
        if not self.settings.UPSTOX_API_KEY:
            raise ValueError("UPSTOX_API_KEY is not configured in server environment.")
        params = urlencode({
            "client_id": self.settings.UPSTOX_API_KEY,
            "redirect_uri": self.settings.UPSTOX_REDIRECT_URI,
            "response_type": "code",
            "state": state,
        })
        return f"{self.settings.UPSTOX_BASE_URL}/login/authorization/dialog?{params}"

    def exchange_code_for_token(self, db: Session, code: str) -> Dict[str, Any]:
        """Exchange single-use authorization code for an access token (Step 2 OAuth)."""
        if not self.settings.UPSTOX_API_KEY or not self.settings.UPSTOX_API_SECRET:
            raise ValueError("UPSTOX_API_KEY and UPSTOX_API_SECRET must be configured.")

        url = f"{self.settings.UPSTOX_BASE_URL}/login/authorization/token"
        payload = {
            "code": code,
            "client_id": self.settings.UPSTOX_API_KEY,
            "client_secret": self.settings.UPSTOX_API_SECRET,
            "redirect_uri": self.settings.UPSTOX_REDIRECT_URI,
            "grant_type": "authorization_code",
        }
        headers = {
            "accept": "application/json",
            "Content-Type": "application/x-www-form-urlencoded",
        }
        t0 = time.monotonic()
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, data=payload, headers=headers)
        latency = round((time.monotonic() - t0) * 1000.0, 2)

        self._record_api_log(
            db,
            endpoint="/v2/login/authorization/token",
            method="POST",
            status_code=resp.status_code,
            success=resp.is_success,
            latency_ms=latency,
            error_message=None if resp.is_success else resp.text[:400],
        )

        if not resp.is_success:
            raise ValueError(f"Upstox OAuth token exchange failed ({resp.status_code}): {resp.text[:300]}")

        body = resp.json()
        access_token = body.get("access_token")
        if not access_token:
            raise ValueError("Upstox response did not include access_token.")

        expires_at = IndianMarketCalendar.next_upstox_expiry_ist()
        self.save_access_token(db, access_token, expires_at=expires_at)
        return {"connected": True, "expires_at": expires_at.isoformat()}

    def save_access_token(
        self,
        db: Session,
        access_token: str,
        expires_at: Optional[datetime] = None,
    ) -> ProviderToken:
        exp = expires_at or IndianMarketCalendar.next_upstox_expiry_ist()
        row = db.query(ProviderToken).filter(ProviderToken.provider == "upstox").first()
        if not row:
            row = ProviderToken(
                provider="upstox",
                access_token=access_token,
                expires_at=exp,
                is_expired=False,
            )
            db.add(row)
        else:
            row.access_token = access_token
            row.expires_at = exp
            row.is_expired = False

        ds = db.query(DataSource).filter(DataSource.name.ilike("%Upstox%")).first()
        if ds:
            ds.token_expires_at = exp
            ds.last_status = "connected"
            ds.last_error = None
        db.commit()
        db.refresh(row)
        return row

    def get_active_token(self, db: Session) -> str:
        """Retrieve valid server-side Upstox token, checking daily 03:30 AM IST expiry."""
        row = db.query(ProviderToken).filter(ProviderToken.provider == "upstox").first()
        now = datetime.now(timezone.utc)
        if row:
            if row.is_expired or (row.expires_at and row.expires_at.replace(tzinfo=timezone.utc) <= now):
                row.is_expired = True
                db.commit()
                self._notify_admin_token_expired(db, "Upstox access token expired at 03:30 AM IST schedule.")
                raise UpstoxTokenExpiredError("Upstox access token has expired. Re-authenticate via Admin OAuth.")
            return row.access_token

        env_token = self.settings.UPSTOX_ACCESS_TOKEN
        if env_token:
            return env_token
        raise UpstoxTokenExpiredError("Upstox access token is not configured.")

    def _notify_admin_token_expired(self, db: Session, reason: str) -> None:
        ds = db.query(DataSource).filter(DataSource.name.ilike("%Upstox%")).first()
        if ds:
            ds.last_status = "token_expired"
            ds.last_error = reason
        admins = db.query(User).filter(User.role == "admin").all()
        for adm in admins:
            recent = (
                db.query(Notification)
                .filter(Notification.user_id == adm.id, Notification.event_type == "upstox_token_expired", Notification.is_read.is_(False))
                .first()
            )
            if not recent:
                db.add(
                    Notification(
                        user_id=adm.id,
                        event_type="upstox_token_expired",
                        title="Upstox API Token Expired",
                        message=f"{reason} Displaying last verified IPO records until re-authenticated.",
                    )
                )
        db.commit()

    def _record_api_log(
        self,
        db: Session,
        endpoint: str,
        method: str,
        status_code: Optional[int],
        success: bool,
        latency_ms: float,
        error_message: Optional[str] = None,
    ) -> None:
        db.add(
            APILog(
                provider="upstox",
                endpoint=endpoint,
                method=method,
                status_code=status_code,
                success=success,
                latency_ms=latency_ms,
                error_message=error_message,
            )
        )
        ds = db.query(DataSource).filter(DataSource.name.ilike("%Upstox%")).first()
        if ds:
            ds.api_quota_used = (ds.api_quota_used or 0) + 1
            ds.last_sync_at = datetime.now(timezone.utc)
            ds.last_status = "connected" if success else ("token_expired" if status_code == 401 else "error")
            ds.last_error = error_message
        db.commit()

    def _request_with_retry(
        self,
        db: Session,
        url: str,
        endpoint_label: str,
        params: Optional[Dict[str, Any]] = None,
    ) -> ProviderResult:
        try:
            token = self.get_active_token(db)
        except UpstoxTokenExpiredError as exc:
            return ProviderResult(success=False, provider="upstox", error=str(exc), status_code=401, token_expired=True, source_url=url)

        headers = {
            "Accept": "application/json",
            "Authorization": f"Bearer {token}",
        }

        last_err = None
        last_status = None
        for attempt in range(self.max_retries):
            t0 = time.monotonic()
            try:
                with httpx.Client(timeout=self.timeout_seconds) as client:
                    resp = client.get(url, headers=headers, params=params)
                latency = round((time.monotonic() - t0) * 1000.0, 2)
                last_status = resp.status_code

                if resp.status_code == 401:
                    row = db.query(ProviderToken).filter(ProviderToken.provider == "upstox").first()
                    if row:
                        row.is_expired = True
                        db.commit()
                    self._notify_admin_token_expired(db, "Upstox returned HTTP 401 Unauthorized.")
                    self._record_api_log(db, endpoint_label, "GET", 401, False, latency, "Token expired / 401 Unauthorized")
                    return ProviderResult(
                        success=False,
                        provider="upstox",
                        error="Upstox access token expired or unauthorized (401).",
                        status_code=401,
                        token_expired=True,
                        source_url=url,
                    )

                if resp.status_code in {429, 500, 502, 503, 504} and attempt < self.max_retries - 1:
                    time.sleep(0.4 * (2 ** attempt))
                    continue

                if not resp.is_success:
                    err_txt = resp.text[:300]
                    self._record_api_log(db, endpoint_label, "GET", resp.status_code, False, latency, err_txt)
                    return ProviderResult(
                        success=False,
                        provider="upstox",
                        error=f"Upstox API HTTP {resp.status_code}: {err_txt}",
                        status_code=resp.status_code,
                        source_url=url,
                    )

                self._record_api_log(db, endpoint_label, "GET", resp.status_code, True, latency)
                return ProviderResult(
                    success=True,
                    provider="upstox",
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
            except (httpx.TimeoutException, httpx.RequestError) as exc:
                latency = round((time.monotonic() - t0) * 1000.0, 2)
                last_err = str(exc)
                if attempt < self.max_retries - 1:
                    time.sleep(0.4 * (2 ** attempt))
                    continue
                self._record_api_log(db, endpoint_label, "GET", last_status, False, latency, last_err)

        return ProviderResult(success=False, provider="upstox", error=last_err or "Request failed", status_code=last_status, source_url=url)

    def test_connection(self, db: Session) -> ProviderResult:
        return self.fetch_ipos(db, status="open", issue_type=None, max_pages=1)

    def fetch_ipos(
        self,
        db: Session,
        status: str = "open",
        issue_type: Optional[str] = None,
        max_pages: int = 10,
    ) -> ProviderResult:
        """Paginated fetch from official Upstox `GET /v2/ipos` endpoint."""
        url = f"{self.settings.UPSTOX_BASE_URL}/ipos"
        all_records: List[Dict[str, Any]] = []
        for page in range(1, max_pages + 1):
            params: Dict[str, Any] = {
                "status": status,
                "page_number": page,
                "records": self.MAX_RECORDS_PER_PAGE,
            }
            if issue_type:
                params["issue_type"] = issue_type

            res = self._request_with_retry(db, url, f"/v2/ipos?status={status}", params=params)
            if not res.success:
                return res

            payload = res.data or {}
            items = payload.get("data") or []
            if not isinstance(items, list):
                break
            all_records.extend(items)

            pagination = payload.get("pagination") or {}
            total_records = pagination.get("total_records")
            if len(items) < self.MAX_RECORDS_PER_PAGE:
                break
            if total_records is not None and len(all_records) >= int(total_records):
                break

        return ProviderResult(
            success=True,
            provider="upstox",
            data=all_records,
            status_code=200,
            source_url=url,
        )

    def fetch_ipo_details(self, db: Session, external_id: str) -> ProviderResult:
        """Fetch comprehensive IPO details from official `GET /v2/ipos/{ipo_id}`."""
        url = f"{self.settings.UPSTOX_BASE_URL}/ipos/{quote(external_id, safe='')}"
        res = self._request_with_retry(db, url, f"/v2/ipos/{external_id}")
        if not res.success:
            return res
        return ProviderResult(
            success=True,
            provider="upstox",
            data=(res.data or {}).get("data"),
            status_code=res.status_code,
            source_url=url,
        )

    def fetch_market_quotes(self, db: Session, instrument_keys: List[str]) -> ProviderResult:
        """Fetch live market quotes from official `GET /v3/market-quote/quotes`."""
        url = f"{self.settings.UPSTOX_V3_BASE_URL}/market-quote/quotes"
        joined = ",".join(instrument_keys)
        res = self._request_with_retry(db, url, "/v3/market-quote/quotes", params={"instrument_key": joined})
        if not res.success:
            return res
        return ProviderResult(
            success=True,
            provider="upstox",
            data=(res.data or {}).get("data"),
            status_code=res.status_code,
            source_url=url,
        )

    def fetch_historical_candles(
        self,
        db: Session,
        instrument_key: str,
        unit: str,
        interval: int,
        to_date: str,
        from_date: str,
    ) -> ProviderResult:
        """Fetch historical OHLC candles from official `GET /v3/historical-candle/...`."""
        encoded_key = quote(instrument_key, safe="")
        url = f"{self.settings.UPSTOX_V3_BASE_URL}/historical-candle/{encoded_key}/{unit}/{interval}/{to_date}/{from_date}"
        res = self._request_with_retry(db, url, f"/v3/historical-candle/{instrument_key}")
        if not res.success:
            return res
        return ProviderResult(
            success=True,
            provider="upstox",
            data=((res.data or {}).get("data") or {}).get("candles", []),
            status_code=res.status_code,
            source_url=url,
        )
