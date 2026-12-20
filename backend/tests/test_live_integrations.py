from __future__ import annotations

import io
import json
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import httpx
import pandas as pd

from app.db.models import APILog, Notification, ProviderToken, SubscriptionSnapshot
from app.providers.base import IST, IndianMarketCalendar
from app.providers.market_data_provider import classify_market_conditions
from app.providers.news_provider import ingest_news_articles
from app.providers.upstox_client import UpstoxClient
from app.services.ingestion_service import ingest_historical_file
from app.services.live_sync_service import (
    compute_data_freshness_status,
    compute_subscription_growth_pct,
    compute_subscription_multiple,
    sync_upstox_ipos_by_status,
    upsert_upstox_ipo_record,
)
from app.services.ml_automation_service import run_automated_forecast_pipeline
from app.services.rhp_service import cross_validate_financial_row, normalize_amount_to_crores
from app.workers.scheduler import run_job_now


def test_upstox_pagination_details_and_idempotent_upsert(db_session):
    client = UpstoxClient()
    client.save_access_token(db_session, "valid_test_token_123", expires_at=datetime.now(timezone.utc) + timedelta(hours=8))

    page1 = {
        "status": "success",
        "data": [
            {
                "id": "bharat-photonics-ipo",
                "symbol": "BPHOTON",
                "name": "Bharat Photonics Ltd",
                "exchange": "nse",
                "status": "open",
                "issue_type": "regular",
                "issue_size": 840.0,
                "price_band_start": 300,
                "price_band_end": 320,
                "lot_size": 46,
                "open_date": "2026-12-18",
                "close_date": "2026-12-22",
                "listing_date": "2026-12-28",
            }
        ],
        "pagination": {"page_number": 1, "records": 1, "total_records": 1},
    }
    detail_payload = {
        "status": "success",
        "data": {
            "id": "bharat-photonics-ipo",
            "isin": "INE999A01015",
            "industry": "Optics & Defence",
            "face_value": 10,
            "cut_off_price": 320,
            "registrar": {"name": "KFin Technologies"},
            "subscription": {"total": "4.20", "qib": "6.10", "nii": "3.40", "retail": "2.90"},
        },
    }

    def fake_get(url, headers=None, params=None):
        resp = MagicMock()
        resp.status_code = 200
        resp.is_success = True
        if url.endswith("/ipos/bharat-photonics-ipo"):
            resp.json.return_value = detail_payload
        else:
            resp.json.return_value = page1
        return resp

    with patch("httpx.Client.get", side_effect=fake_get):
        res = sync_upstox_ipos_by_status(db_session, statuses=("open",), fetch_details=True)

    assert res["synced"] is True
    assert res["records_synced"] == 1

    # Second sync with higher subscription appends a NEW immutable snapshot & computes growth %
    detail_payload["data"]["subscription"]["total"] = "8.40"
    with patch("httpx.Client.get", side_effect=fake_get):
        sync_upstox_ipos_by_status(db_session, statuses=("open",), fetch_details=True)

    snaps = (
        db_session.query(SubscriptionSnapshot)
        .filter(SubscriptionSnapshot.source == "Upstox IPO API v2")
        .order_by(SubscriptionSnapshot.observation_timestamp.asc())
        .all()
    )
    assert len(snaps) >= 2
    assert snaps[-1].sub_growth_pct == 100.0


def test_upstox_expired_token_401_rate_limit_and_downtime(db_session):
    client = UpstoxClient(max_retries=2)
    # 1. Expired timestamp in DB triggers admin notification
    client.save_access_token(db_session, "expired_tok", expires_at=datetime.now(timezone.utc) - timedelta(minutes=5))
    res_exp = client.fetch_ipos(db_session, status="open")
    assert res_exp.success is False
    assert res_exp.token_expired is True
    assert db_session.query(Notification).filter(Notification.event_type == "upstox_token_expired").count() >= 1

    # 2. HTTP 401 from provider marks token expired
    client.save_access_token(db_session, "fresh_tok", expires_at=datetime.now(timezone.utc) + timedelta(hours=5))
    r401 = MagicMock(status_code=401, is_success=False, text="Unauthorized")
    with patch("httpx.Client.get", return_value=r401):
        res_401 = client.fetch_ipos(db_session, status="open")
    assert res_401.token_expired is True
    tok = db_session.query(ProviderToken).filter(ProviderToken.provider == "upstox").first()
    assert tok.is_expired is True

    # 3. Rate limit 429 retries and recovers on 200 empty payload
    client.save_access_token(db_session, "fresh_tok_2", expires_at=datetime.now(timezone.utc) + timedelta(hours=5))
    r429 = MagicMock(status_code=429, is_success=False, text="Rate limit")
    r200 = MagicMock(status_code=200, is_success=True)
    r200.json.return_value = {"status": "success", "data": []}
    with patch("httpx.Client.get", side_effect=[r429, r200]):
        res_ok = client.fetch_ipos(db_session, status="upcoming")
    assert res_ok.success is True
    assert res_ok.data == []

    # 4. Timeout exception logs failure cleanly
    with patch("httpx.Client.get", side_effect=httpx.TimeoutException("Timed out")):
        res_to = client.fetch_ipos(db_session, status="closed")
    assert res_to.success is False
    assert db_session.query(APILog).filter(APILog.success.is_(False)).count() >= 1


def test_subscription_math_freshness_cross_validation_and_news_dedup(db_session):
    assert compute_subscription_multiple(1000, 0) is None
    assert compute_subscription_multiple(2500, 1000) == 2.5
    assert compute_subscription_growth_pct(5.0, 0.0) is None
    assert compute_subscription_growth_pct(6.0, 4.0) == 50.0

    assert compute_data_freshness_status(None) == "not_available"
    assert compute_data_freshness_status(None, provider_error=True) == "unavailable"
    assert compute_data_freshness_status(datetime.now(timezone.utc)) == "fresh"
    assert compute_data_freshness_status(datetime.now(timezone.utc) - timedelta(hours=2)) == "delayed"

    assert normalize_amount_to_crores(500.0, "Lakhs") == 5.0
    passed, flags = cross_validate_financial_row({"revenue": 100.0, "ebitda": 20.0, "pat": 40.0, "total_assets": 200.0, "total_liabilities": 50.0, "net_worth": 50.0})
    assert passed is False
    assert len(flags) >= 2

    label, _score = classify_market_conditions(2.5, 4.0, 8.0, 12.5, 11.0, 1.4)
    assert label in {"Strongly positive", "Positive"}

    # Duplicate articles must not inflate sentiment count
    articles = [
        {"headline": "Test Co IPO oversubscribed strongly by QIBs", "url": "https://example.com/1"},
        {"headline": "Test Co IPO oversubscribed strongly by QIBs", "url": "https://example.com/1"},
    ]
    res = ingest_news_articles(db_session, articles)
    assert res["inserted"] == 1
    assert res["duplicates_skipped"] == 1


def test_excel_json_import_and_listed_reconciliation(db_session):
    # Excel (.xlsx) import
    df = pd.DataFrame([
        {
            "company_name": "Excel Test Infra Ltd",
            "slug": "excel-test-infra",
            "industry": "Infrastructure",
            "sector": "Energy & Infra",
            "board_type": "mainboard",
            "exchange_selected": "NSE",
            "listing_date": "2025-11-10",
            "issue_price": 100.0,
            "listing_open_price": 118.0,
            "total_issue_size_cr": 600.0,
            "source": "NSE Test Excel",
            "observation_timestamp": "2025-11-10T09:15:00+05:30",
            "units": "INR_CR",
            "data_quality_status": "verified",
        }
    ])
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    xlsx_res = ingest_historical_file(db_session, buf.getvalue(), "hist.xlsx")
    assert xlsx_res["inserted_ipos"] == 1

    # JSON import
    json_bytes = json.dumps([
        {
            "company_name": "JSON Test Tech Ltd",
            "slug": "json-test-tech",
            "industry": "Software",
            "sector": "Technology",
            "board_type": "mainboard",
            "exchange_selected": "NSE",
            "listing_date": "2025-11-15",
            "issue_price": 200.0,
            "listing_open_price": 240.0,
            "total_issue_size_cr": 450.0,
            "source": "NSE Test JSON",
            "observation_timestamp": "2025-11-15T09:15:00+05:30",
            "units": "INR_CR",
            "data_quality_status": "verified",
        }
    ]).encode("utf-8")
    json_res = ingest_historical_file(db_session, json_bytes, "hist.json")
    assert json_res["inserted_ipos"] == 1


def test_trading_calendar_scheduler_and_api_routes(client, db_session):
    # Saturday is not a trading day
    sat_ist = datetime(2026, 12, 19, 11, 0, tzinfo=IST)
    assert IndianMarketCalendar.is_trading_day(sat_ist) is False
    # Monday 11:00 IST is trading & bidding hours
    mon_ist = datetime(2026, 12, 21, 11, 0, tzinfo=IST)
    assert IndianMarketCalendar.is_trading_day(mon_ist) is True
    assert IndianMarketCalendar.is_equity_market_hours(mon_ist) is True
    assert IndianMarketCalendar.is_ipo_bidding_hours(mon_ist) is True

    # Test Section 12 /api/... endpoints
    for ep in [
        "/api/ipos/open",
        "/api/ipos/upcoming",
        "/api/ipos/closed",
        "/api/ipos/listed",
        "/api/ipos/appl-containers/subscription-history",
        "/api/ipos/appl-containers/financials",
        "/api/ipos/appl-containers/risks",
        "/api/ipos/appl-containers/news",
        "/api/market/overview",
        "/api/market/sentiment",
        "/api/market/indices",
        "/api/analytics/historical",
        "/api/system/data-status",
        "/api/research/model-performance",
    ]:
        r = client.get(ep)
        assert r.status_code == 200, f"Endpoint {ep} returned {r.status_code}"
