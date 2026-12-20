from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

import razorpay
from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.compliance import COMPLIANCE_STATE
from app.core.config import get_settings
from app.db.models import Payment, User, UserSubscription

PLANS: Dict[str, Dict[str, Any]] = {
    "free": {
        "code": "free",
        "name": "Free Plan",
        "price_inr_monthly": 0,
        "features": [
            "IPO calendar",
            "Basic company information",
            "Subscription tracking",
            "Limited historical comparisons",
            "Basic watchlist (up to 5 IPOs)",
        ],
        "regulated_features_locked": False,
    },
    "pro": {
        "code": "pro",
        "name": "Pro Plan",
        "price_inr_monthly": 199,
        "features": [
            "Advanced financial analytics",
            "Historical similarity engine",
            "Detailed RHP analysis",
            "Advanced comparison tools (up to 4 IPOs)",
            "Unlimited watchlist",
            "Document summaries",
        ],
        "regulated_features_locked": True,
    },
    "premium": {
        "code": "premium",
        "name": "Premium Plan",
        "price_inr_monthly": 499,
        "features": [
            "Advanced historical research",
            "Permitted CSV/JSON data exports",
            "Custom analytics",
            "Advanced RHP research assistant",
            "Detailed financial reports",
            "Market scenario simulator",
        ],
        "regulated_features_locked": True,
    },
}


def list_plans() -> List[Dict[str, Any]]:
    paid_enabled = COMPLIANCE_STATE.paid_research_enabled
    result = []
    for p in PLANS.values():
        locked = p["code"] != "free" and not paid_enabled
        result.append({
            **p,
            "regulated_features_locked": locked,
            "lock_reason": (
                "Paid research & regulated forecasting remain disabled pending SEBI/regulatory clearance. "
                "Test-mode billing checkout is available for sandbox verification."
                if locked
                else None
            ),
        })
    return result


def create_razorpay_test_order(db: Session, user: User, plan_code: str) -> Dict[str, Any]:
    if plan_code not in {"pro", "premium"}:
        raise ValueError("Invalid paid plan_code. Choose 'pro' or 'premium'.")

    settings = get_settings()
    plan = PLANS[plan_code]
    amount_paise = plan["price_inr_monthly"] * 100
    is_sim_gateway = False

    if settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET:
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        order = client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "receipt": f"ipolens_{user.id[:8]}_{plan_code}",
            "notes": {"plan_code": plan_code, "user_id": user.id, "mode": "test"},
        })
        order_id = order["id"]
        key_id = settings.RAZORPAY_KEY_ID
    else:
        # Local test-mode sandbox fallback when Razorpay test keys are not configured
        order_id = f"order_test_{secrets.token_hex(8)}"
        key_id = "rzp_test_sandbox_placeholder"
        is_sim_gateway = True

    payment = Payment(
        user_id=user.id,
        razorpay_order_id=order_id,
        amount_inr=float(plan["price_inr_monthly"]),
        currency="INR",
        status="created",
        is_test_mode=True,
    )
    db.add(payment)
    db.commit()

    return {
        "order_id": order_id,
        "amount_paise": amount_paise,
        "currency": "INR",
        "plan_code": plan_code,
        "razorpay_key_id": key_id,
        "is_test_mode": True,
        "is_simulated_gateway": is_sim_gateway,
        "compliance_notice": (
            "Razorpay Test Mode only. Note: Paid regulated forecasting features remain disabled "
            "until regulatory clearance even on test-mode upgraded accounts."
        ),
    }


def verify_razorpay_signature(order_id: str, payment_id: str, signature: str) -> bool:
    settings = get_settings()
    secret = settings.RAZORPAY_KEY_SECRET or "sandbox_test_secret"
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    expected = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def verify_webhook_signature(body_bytes: bytes, signature: str) -> bool:
    settings = get_settings()
    secret = settings.RAZORPAY_WEBHOOK_SECRET or "sandbox_webhook_secret"
    expected = hmac.new(secret.encode("utf-8"), body_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def activate_subscription_after_payment(
    db: Session,
    user: User,
    order_id: str,
    payment_id: str,
    signature: str,
    plan_code: str,
) -> UserSubscription:
    settings = get_settings()
    # Allow explicit test signature verification when real keys set, or HMAC against sandbox_test_secret
    if not verify_razorpay_signature(order_id, payment_id, signature):
        # If running without real keys, allow deterministic test verification only for `order_test_*`
        if not (not settings.RAZORPAY_KEY_SECRET and order_id.startswith("order_test_") and signature == "test_mode_verified"):
            raise ValueError("Invalid Razorpay payment signature.")

    payment = db.query(Payment).filter(Payment.razorpay_order_id == order_id, Payment.user_id == user.id).first()
    if not payment:
        raise ValueError("Payment order record not found.")

    now = datetime.now(timezone.utc)
    sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).first()
    if not sub:
        sub = UserSubscription(user_id=user.id)
        db.add(sub)
        db.flush()

    sub.plan_code = plan_code
    sub.status = "active"
    sub.current_period_start = now
    sub.current_period_end = now + timedelta(days=30)
    sub.cancel_at_period_end = False
    sub.is_test_mode = True

    payment.subscription_id = sub.id
    payment.razorpay_payment_id = payment_id
    payment.razorpay_signature = signature
    payment.status = "captured"
    payment.invoice_number = f"INV-TEST-{now.strftime('%Y%m%d')}-{payment.id[:6].upper()}"

    db.commit()
    db.refresh(sub)

    record_audit_event(
        db,
        action="subscription_activated_test_mode",
        entity_type="user_subscription",
        entity_id=sub.id,
        user_id=user.id,
        details={"plan_code": plan_code, "order_id": order_id},
    )
    return sub
