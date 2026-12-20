from __future__ import annotations

import hashlib
import hmac
import json


def test_auth_watchlist_billing_test_mode_and_compliance_gate(client):
    # Register new user
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "qa_investor@example.com",
            "full_name": "QA Investor",
            "password": "StrongPassword#2026",
            "preferred_language": "hinglish",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Toggle watchlist
    wl = client.post("/api/v1/watchlists/toggle", json={"ipo_id": "vayuvega-aerospace-sim"}, headers=headers)
    assert wl.status_code == 200
    assert wl.json()["watchlisted"] is True

    # Billing plans should show regulated features locked by default
    plans = client.get("/api/v1/billing/plans").json()
    pro = next(p for p in plans if p["code"] == "pro")
    assert pro["price_inr_monthly"] == 199
    assert pro["regulated_features_locked"] is True

    # Create test-mode checkout order & verify
    chk = client.post("/api/v1/billing/checkout", json={"plan_code": "pro"}, headers=headers)
    assert chk.status_code == 200
    order = chk.json()
    assert order["is_test_mode"] is True

    ver = client.post(
        "/api/v1/billing/verify",
        json={
            "razorpay_order_id": order["order_id"],
            "razorpay_payment_id": "pay_test_123456",
            "razorpay_signature": "test_mode_verified",
            "plan_code": "pro",
        },
        headers=headers,
    )
    assert ver.status_code == 200
    assert ver.json()["plan_code"] == "pro"

    # Webhook signature validation rejects tampered payload
    bad_wh = client.post("/api/v1/billing/webhook", content=b'{"event":"payment.captured"}', headers={"x-razorpay-signature": "bad"})
    assert bad_wh.status_code == 400

    payload = b'{"event":"payment.captured"}'
    sig = hmac.new(b"sandbox_webhook_secret", payload, hashlib.sha256).hexdigest()
    good_wh = client.post("/api/v1/billing/webhook", content=payload, headers={"x-razorpay-signature": sig})
    assert good_wh.status_code == 200

    # Regular user cannot access admin endpoints
    adm = client.get("/api/v1/admin/overview", headers=headers)
    assert adm.status_code == 403
