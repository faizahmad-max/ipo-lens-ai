from __future__ import annotations

import json
from typing import List

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.audit import record_audit_event
from app.core.compliance import COMPLIANCE_STATE
from app.db.models import Payment, User, UserSubscription
from app.db.session import get_db
from app.schemas.billing import (
    CheckoutOrderRequest,
    CheckoutOrderResponse,
    InvoiceOut,
    PaymentVerifyRequest,
    PlanOut,
    SubscriptionStatusOut,
)
from app.services.billing_service import (
    activate_subscription_after_payment,
    create_razorpay_test_order,
    list_plans,
    verify_webhook_signature,
)

router = APIRouter(prefix="/billing", tags=["Subscriptions & Razorpay Test Mode"])


@router.get("/plans", response_model=List[PlanOut])
def get_plans() -> List[PlanOut]:
    return [PlanOut(**p) for p in list_plans()]


@router.get("/status", response_model=SubscriptionStatusOut)
def get_subscription_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubscriptionStatusOut:
    sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).first()
    invoices = db.query(Payment).filter(Payment.user_id == user.id).order_by(Payment.created_at.desc()).all()
    return SubscriptionStatusOut(
        plan_code=sub.plan_code if sub else "free",
        status=sub.status if sub else "active",
        is_test_mode=sub.is_test_mode if sub else True,
        cancel_at_period_end=sub.cancel_at_period_end if sub else False,
        current_period_start=sub.current_period_start if sub else None,
        current_period_end=sub.current_period_end if sub else None,
        paid_research_enabled=COMPLIANCE_STATE.paid_research_enabled,
        invoices=[
            InvoiceOut(
                id=p.id,
                invoice_number=p.invoice_number,
                amount_inr=p.amount_inr,
                currency=p.currency,
                status=p.status,
                is_test_mode=p.is_test_mode,
                created_at=p.created_at,
            )
            for p in invoices
        ],
    )


@router.post("/checkout", response_model=CheckoutOrderResponse)
def create_checkout(
    payload: CheckoutOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CheckoutOrderResponse:
    try:
        order = create_razorpay_test_order(db, user, payload.plan_code)
        return CheckoutOrderResponse(**order)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/verify")
def verify_payment(
    payload: PaymentVerifyRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    try:
        sub = activate_subscription_after_payment(
            db=db,
            user=user,
            order_id=payload.razorpay_order_id,
            payment_id=payload.razorpay_payment_id,
            signature=payload.razorpay_signature,
            plan_code=payload.plan_code,
        )
        return {"verified": True, "plan_code": sub.plan_code, "status": sub.status, "is_test_mode": True}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/cancel")
def cancel_subscription(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    sub = db.query(UserSubscription).filter(UserSubscription.user_id == user.id).first()
    if not sub:
        return {"cancelled": True, "plan_code": "free"}
    sub.cancel_at_period_end = True
    sub.plan_code = "free"
    sub.status = "cancelled"
    db.commit()
    record_audit_event(db, action="subscription_cancelled", entity_type="user_subscription", entity_id=sub.id, user_id=user.id)
    return {"cancelled": True, "plan_code": sub.plan_code}


@router.post("/webhook")
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str = Header(default=""),
    db: Session = Depends(get_db),
) -> dict:
    raw = await request.body()
    if not verify_webhook_signature(raw, x_razorpay_signature):
        raise HTTPException(status_code=400, detail="Invalid Razorpay webhook HMAC signature.")
    event = json.loads(raw.decode("utf-8"))
    record_audit_event(
        db,
        action="razorpay_webhook_received",
        entity_type="billing_webhook",
        details={"event": event.get("event")},
    )
    return {"received": True}
