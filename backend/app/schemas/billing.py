from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class PlanOut(BaseModel):
    code: str
    name: str
    price_inr_monthly: int
    features: List[str]
    regulated_features_locked: bool
    lock_reason: Optional[str] = None


class CheckoutOrderRequest(BaseModel):
    plan_code: str


class CheckoutOrderResponse(BaseModel):
    order_id: str
    amount_paise: int
    currency: str = "INR"
    plan_code: str
    razorpay_key_id: str
    is_test_mode: bool = True
    is_simulated_gateway: bool = False
    compliance_notice: str


class PaymentVerifyRequest(BaseModel):
    razorpay_order_id: str
    razorpay_payment_id: str
    razorpay_signature: str
    plan_code: str


class InvoiceOut(BaseModel):
    id: str
    invoice_number: Optional[str] = None
    amount_inr: float
    currency: str
    status: str
    is_test_mode: bool
    created_at: datetime


class SubscriptionStatusOut(BaseModel):
    plan_code: str
    status: str
    is_test_mode: bool
    cancel_at_period_end: bool
    current_period_start: Optional[datetime] = None
    current_period_end: Optional[datetime] = None
    paid_research_enabled: bool
    invoices: List[InvoiceOut]
