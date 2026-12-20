from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserRegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)
    preferred_language: str = "en"


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str


class GoogleOAuthRequest(BaseModel):
    id_token_or_email: str
    full_name: Optional[str] = None


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    role: str
    preferred_language: str
    auth_provider: str
    subscription_plan: str = "free"
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class WatchlistToggleRequest(BaseModel):
    ipo_id: str
    notes: Optional[str] = None
    alert_on_open: bool = True
    alert_on_subscription: bool = True
    alert_on_listing: bool = True


class WatchlistItemOut(BaseModel):
    id: str
    ipo_id: str
    ipo_slug: str
    company_name: str
    status: str
    open_date: Optional[str] = None
    close_date: Optional[str] = None
    listing_date: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    ipo_id: Optional[str] = None
    event_type: str
    title: str
    message: str
    is_read: bool
    created_at: datetime
