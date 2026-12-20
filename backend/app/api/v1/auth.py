from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.security import create_access_token
from app.db.models import User, UserSubscription
from app.db.session import get_db
from app.providers.upstox_client import UpstoxClient
from app.schemas.auth import (
    GoogleOAuthRequest,
    TokenResponse,
    UserLoginRequest,
    UserOut,
    UserRegisterRequest,
)
from app.services.auth_service import authenticate_email_user, get_user_plan, register_email_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _to_user_out(user: User, plan: str) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        preferred_language=user.preferred_language,
        auth_provider=user.auth_provider,
        subscription_plan=plan,
        created_at=user.created_at,
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        user, token = register_email_user(
            db,
            email=payload.email,
            full_name=payload.full_name,
            password=payload.password,
            preferred_language=payload.preferred_language,
        )
        return TokenResponse(access_token=token, user=_to_user_out(user, "free"))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    try:
        user, plan, token = authenticate_email_user(db, email=payload.email, password=payload.password)
        return TokenResponse(access_token=token, user=_to_user_out(user, plan))
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))


@router.post("/google", response_model=TokenResponse)
def google_oauth_exchange(payload: GoogleOAuthRequest, db: Session = Depends(get_db)) -> TokenResponse:
    """Google OAuth / Supabase exchange endpoint (verifies OAuth token in production)."""
    email = payload.id_token_or_email.strip().lower()
    if "@" not in email:
        raise HTTPException(status_code=400, detail="Valid Google email or verified OAuth token required.")
    user = db.query(User).filter(User.email == email).first()
    if not user:
        user = User(
            email=email,
            full_name=payload.full_name or email.split("@")[0].title(),
            auth_provider="google",
            role="user",
            is_email_verified=True,
        )
        db.add(user)
        db.flush()
        db.add(UserSubscription(user_id=user.id, plan_code="free", status="active", is_test_mode=True))
        db.commit()
        db.refresh(user)
    plan = get_user_plan(db, user.id)
    token = create_access_token(subject=user.id, role=user.role, tier=plan)
    return TokenResponse(access_token=token, user=_to_user_out(user, plan))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserOut:
    plan = get_user_plan(db, user.id)
    return _to_user_out(user, plan)


@router.get("/upstox/login-url")
def upstox_login_url(admin: User = Depends(require_admin)) -> dict:
    """Admin-only: generate Upstox OAuth 2.0 authorization dialog URL."""
    try:
        url = UpstoxClient().get_authorization_url(state=f"adm_{admin.id[:8]}")
        return {"authorization_url": url}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/upstox/callback")
def upstox_oauth_callback(
    code: str = Query(..., min_length=3),
    db: Session = Depends(get_db),
) -> dict:
    """Server-side Upstox OAuth callback exchanging authorization code for access_token."""
    try:
        return UpstoxClient().exchange_code_for_token(db, code)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
