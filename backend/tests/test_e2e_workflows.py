from __future__ import annotations


def test_e2e_simulator_rhp_http_and_admin_verification_flow(client):
    # 1. Market Condition Simulator endpoint
    sim_resp = client.post(
        "/api/v1/predictions/simulate",
        json={
            "ipo_id": "deccan-agribiotech-sim",
            "forecast_stage": "after_close",
            "nifty_30d_return_pct": 8.0,
            "india_vix": 12.0,
            "qib_x": 55.0,
        },
    )
    assert sim_resp.status_code == 200
    sdata = sim_resp.json()
    assert sdata["is_simulation"] is True
    assert sdata["simulated_prediction"]["prob_positive"] is not None

    # 2. HTTP RHP upload and source-grounded Q&A
    rhp_bytes = (
        b"OBJECTS OF THE ISSUE\n"
        b"Net Proceeds of INR 310 Cr will fund Bengaluru cleanroom expansion.\n"
        b"\n---PAGE---\n"
        b"INDEBTEDNESS\n"
        b"Total borrowings as of March 31, 2025 stood at INR 92 Cr.\n"
    )
    up = client.post(
        "/api/v1/rhp/upload",
        files={"file": ("test_rhp.txt", rhp_bytes, "text/plain")},
        data={"title": "E2E RHP Doc", "doc_type": "RHP"},
    )
    assert up.status_code == 200
    doc_id = up.json()["id"]

    ask = client.post(
        "/api/v1/rhp/ask",
        json={"document_id": doc_id, "question": "How much debt or borrowings does the company have?", "language": "en"},
    )
    assert ask.status_code == 200
    assert ask.json()["answer_available"] is True
    assert any(c["page_number"] == 2 for c in ask.json()["citations"])

    # 3. Permitted CSV Export excludes GMP
    csv_resp = client.get("/api/v1/ipos/export/csv")
    assert csv_resp.status_code == 200
    assert "gmp" not in csv_resp.text.lower()

    # 4. Admin login + unverified draft IPO + manual verification workflow + audit log check
    adm_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@ipolens.ai", "password": "AdminPass#2026"},
    )
    assert adm_login.status_code == 200
    adm_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}

    draft = client.post(
        "/api/v1/admin/ipos",
        json={
            "company_name": "Verified Real Issuer Test Ltd",
            "slug": "verified-real-issuer-test",
            "industry": "Software",
            "sector": "Technology",
            "total_issue_size_cr": 900.0,
        },
        headers=adm_headers,
    )
    assert draft.status_code == 200
    assert draft.json()["is_published"] is False

    # Anonymous user hits Private Research Mode restriction on non-demo IPO
    priv_pred = client.get("/api/v1/predictions/verified-real-issuer-test")
    assert priv_pred.status_code == 200
    assert priv_pred.json()["is_restricted"] is True

    # Admin verifies & publishes IPO
    ver = client.post(
        "/api/v1/admin/verify-entity",
        json={"entity_type": "ipo", "entity_id": "verified-real-issuer-test", "action": "approve"},
        headers=adm_headers,
    )
    assert ver.status_code == 200
    assert ver.json()["approved"] is True

    audits = client.get("/api/v1/admin/audit-logs", headers=adm_headers)
    assert audits.status_code == 200
    assert len(audits.json()) >= 2
