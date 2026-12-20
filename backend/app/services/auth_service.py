from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.audit import record_audit_event
from app.core.security import create_access_token, hash_password, verify_password
from app.db.models import User, UserSubscription


def get_user_plan(db: Session, user_id: str) -> str:
    sub = (
        db.query(UserSubscription)
        .filter(UserSubscription.user_id == user_id, UserSubscription.status == "active")
        .first()
    )
    return sub.plan_code if sub else "free"


def register_email_user(
    db: Session,
    email: str,
    full_name: str,
    password: str,
    preferred_language: str = "en",
) -> tuple[User, str]:
    existing = db.query(User).filter(User.email == email.lower().strip()).first()
    if existing:
        raise ValueError("An account with this email already exists.")

    user = User(
        email=email.lower().strip(),
        full_name=full_name.strip(),
        hashed_password=hash_password(password),
        auth_provider="email",
        role="user",
        preferred_language=preferred_language if preferred_language in {"en", "hinglish"} else "en",
        is_email_verified=False,
    )
    db.add(user)
    db.flush()

    db.add(UserSubscription(user_id=user.id, plan_code="free", status="active", is_test_mode=True))
    db.commit()
    db.refresh(user)

    record_audit_event(db, action="user_registered", entity_type="user", entity_id=user.id, user_id=user.id)
    token = create_access_token(subject=user.id, role=user.role, tier="free")
    return user, token


def authenticate_email_user(db: Session, email: str, password: str) -> tuple[User, str, str]:
    user = db.query(User).filter(User.email == email.lower().strip()).first()
    if not user or not user.hashed_password or not verify_password(password, user.hashed_password):
        raise ValueError("Invalid email or password.")
    if not user.is_active:
        raise ValueError("Account is inactive.")

    plan = get_user_plan(db, user.id)
    token = create_access_token(subject=user.id, role=user.role, tier=plan)
    record_audit_event(db, action="user_login", entity_type="user", entity_id=user.id, user_id=user.id)
    return user, plan, token
