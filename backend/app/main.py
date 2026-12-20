from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.rate_limit import enforce_rate_limit
from app.core.security import hash_password
from app.db.base import Base
from app.db import models  # noqa: F401
from app.db.models import DataSource, User, UserSubscription
from app.db.session import SessionLocal, engine
from app.services.demo_seed_service import seed_demo_environment
from app.services.real_ipo_sync_service import sync_verified_open_ipos_and_news
from app.workers.scheduler import start_background_scheduler, stop_background_scheduler


def _ensure_official_data_sources(db) -> None:
    defaults = [
        ("Google Gemini API (Search Grounding & RHP)", "ai_research", "https://generativelanguage.googleapis.com", "Official google-genai SDK with Google Search Grounding (ephemeral; not stored in financial DB).", 60),
        ("IndianAPI Stock & IPO Feed", "exchange", "https://stock.indianapi.in/ipo", "Dedicated financial data API for live & historical IPO records (requires INDIANAPI_KEY).", 60),
        ("Upstox Developer API v2/v3", "exchange", "https://api.upstox.com/v2", "Official OAuth 2.0 IPO & Market Quote feed; tokens expire daily at 03:30 AM IST.", 60),
        ("NSE India Official Feed", "exchange", "https://www.nseindia.com", "Commercial/licensed NSE Data & Analytics primary market feed.", 20),
        ("BSE India Official Feed", "exchange", "https://www.bseindia.com", "Authorized BSE / BSE SME primary market feed.", 20),
        ("SEBI Public RHP Filings", "regulator", "https://www.sebi.gov.in", "Official DRHP/RHP filings with rate-limited retrieval.", 10),
        ("Licensed Financial News API", "news", "https://newsapi.org/v2", "Licensed financial news & FinBERT/NLP sentiment feed.", 30),
    ]
    for name, stype, burl, notes, rpm in defaults:
        if not db.query(DataSource).filter(DataSource.name == name).first():
            db.add(DataSource(name=name, source_type=stype, base_url=burl, license_notes=notes, rate_limit_rpm=rpm, is_enabled=True, last_status="idle"))
    db.commit()


def _ensure_admin_account(db) -> None:
    if not db.query(User).filter(User.role == "admin").first():
        admin_user = User(
            email="admin@ipolens.ai",
            full_name="Compliance Admin",
            hashed_password=hash_password("AdminPass#2026"),
            auth_provider="email",
            role="admin",
            preferred_language="en",
            is_email_verified=True,
        )
        db.add(admin_user)
        db.flush()
        db.add(UserSubscription(user_id=admin_user.id, plan_code="premium", status="active", is_test_mode=True))
        db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        _ensure_official_data_sources(db)
        _ensure_admin_account(db)
        if not settings.is_live_mode and (settings.DEMO_MODE or settings.USE_MOCK_DATA):
            seed_demo_environment(db)
            sync_verified_open_ipos_and_news(db)
    finally:
        db.close()
    start_background_scheduler()
    yield
    stop_background_scheduler()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="IPO Lens AI API",
        version="2.0.0",
        description=(
            "Quantitative Indian IPO Intelligence, Official Upstox Developer API Integration & "
            "Explainable ML Research Platform. (Zero GMP policy; Private Research Mode default)"
        ),
        lifespan=lifespan,
        dependencies=[Depends(enforce_rate_limit)],
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Mount both /api/v1 (existing UI) and /api (Section 12 REST specification)
    app.include_router(api_router, prefix="/api/v1")
    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
