from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.db.models import FinancialStatement, IPO
from app.providers.indian_api_client import sync_indianapi_ipos
from app.services.gemini_research_service import run_grounded_financial_research


def test_gemini_grounded_research_returns_citations_and_does_not_persist_to_db(client, db_session, monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test_key_placeholder")
    from app.core.config import get_settings
    get_settings.cache_clear()

    fake_resp = SimpleNamespace(
        text="Carlsberg India IPO is open from Dec 17 to Dec 21, 2026 per SEBI RHP.",
        candidates=[
            SimpleNamespace(
                grounding_metadata=SimpleNamespace(
                    web_search_queries=["Carlsberg India IPO NSE SEBI"],
                    grounding_chunks=[
                        SimpleNamespace(web=SimpleNamespace(title="SEBI Public Issues", uri="https://www.sebi.gov.in/filings")),
                        SimpleNamespace(web=SimpleNamespace(title="NSE India IPO", uri="https://www.nseindia.com/market-data")),
                    ],
                    search_entry_point=SimpleNamespace(rendered_content="<div>Google Search Chip</div>"),
                )
            )
        ],
    )

    before_ipo_count = db_session.query(IPO).count()
    before_fs_count = db_session.query(FinancialStatement).count()

    with patch("app.services.gemini_research_service.genai.Client") as mock_cls:
        mock_cls.return_value.models.generate_content.return_value = fake_resp
        res = client.post("/api/v1/research/ask", json={"query": "Which IPOs are opening this week?"})

    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["grounded"] is True
    assert body["persisted_to_financial_db"] is False
    assert len(body["sources"]) == 2
    assert body["search_entry_point_html"] == "<div>Google Search Chip</div>"

    # Must NEVER automatically store Google Search grounded responses in financial DB
    assert db_session.query(IPO).count() == before_ipo_count
    assert db_session.query(FinancialStatement).count() == before_fs_count

    get_settings.cache_clear()


def test_indianapi_sync_and_missing_key_handling(db_session, monkeypatch):
    monkeypatch.setenv("INDIANAPI_KEY", "")
    from app.core.config import get_settings
    get_settings.cache_clear()
    res_missing = sync_indianapi_ipos(db_session)
    assert res_missing["synced"] is False
    assert "INDIANAPI_KEY" in res_missing["error"]

    monkeypatch.setenv("INDIANAPI_KEY", "test_indianapi_key")
    get_settings.cache_clear()

    mock_resp = MagicMock(status_code=200, is_success=True)
    mock_resp.json.return_value = {
        "upcoming": [
            {
                "symbol": "TESTINDAPI",
                "name": "IndianAPI Test Tech Ltd",
                "min_price": 210,
                "max_price": 225,
                "lot_size": 65,
                "issue_size": 450.0,
                "bidding_start_date": "2026-12-23",
                "bidding_end_date": "2026-12-26",
            }
        ]
    }
    with patch("httpx.Client.get", return_value=mock_resp):
        res_ok = sync_indianapi_ipos(db_session)
    assert res_ok["synced"] is True
    assert res_ok["records_synced"] == 1
    assert db_session.query(IPO).filter(IPO.slug == "testindapi").first() is not None
    get_settings.cache_clear()
