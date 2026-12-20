from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized environment-based configuration for IPO Lens AI."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "IPO Lens AI"
    APP_ENV: str = "development"
    DEBUG: bool = False
    DATA_MODE: str = "live"  # "live" | "demo"
    USE_MOCK_DATA: bool = False
    DEMO_MODE: bool = False

    # Regulatory & Compliance Feature Flags
    PRIVATE_RESEARCH_MODE: bool = True
    ENABLE_PUBLIC_PREDICTIONS: bool = False
    PUBLIC_FORECASTING_ENABLED: bool = False
    PAID_RESEARCH_ENABLED: bool = False
    ENABLE_GMP: bool = False
    ALLOW_GMP_FEATURES: bool = False
    ENABLE_COMMERCIAL_REDISTRIBUTION: bool = False

    # Upstox Developer API v2/v3
    UPSTOX_API_KEY: str = ""
    UPSTOX_API_SECRET: str = ""
    UPSTOX_ACCESS_TOKEN: str = ""
    UPSTOX_REDIRECT_URI: str = "http://localhost:8000/api/auth/upstox/callback"
    UPSTOX_BASE_URL: str = "https://api.upstox.com/v2"
    UPSTOX_V3_BASE_URL: str = "https://api.upstox.com/v3"

    # Database
    DATABASE_URL: str = "sqlite:///./ipo_lens_dev.db"

    # Auth & Supabase
    SUPABASE_URL: str = ""
    SUPABASE_ANON_KEY: str = ""
    SUPABASE_SERVICE_ROLE_KEY: str = ""
    JWT_SECRET: str = ""
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-change-in-production-64-chars-minimum"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    GOOGLE_OAUTH_CLIENT_ID: str = ""
    GOOGLE_OAUTH_CLIENT_SECRET: str = ""

    # Redis & Celery / APScheduler
    REDIS_URL: str = "redis://localhost:6379/0"
    CELERY_BROKER_URL: str = "redis://localhost:6379/0"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/1"
    ENABLE_BACKGROUND_SCHEDULER: bool = True

    # Document Intelligence / Market / News APIs
    GEMINI_API_KEY: str = ""
    INDIANAPI_KEY: str = ""
    OPENAI_API_KEY: str = ""
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    LLM_MODEL: str = "gemini-3.1-flash-lite"
    NEWS_API_KEY: str = ""
    MARKET_DATA_API_KEY: str = ""

    # Razorpay Test Mode
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    RAZORPAY_TEST_MODE: bool = True

    # Security / CORS / Limits
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"
    RATE_LIMIT_PER_MINUTE: int = 120
    MAX_UPLOAD_SIZE_MB: int = 25
    UPLOAD_DIR: str = "./uploads"

    @property
    def effective_jwt_secret(self) -> str:
        return self.JWT_SECRET or self.JWT_SECRET_KEY

    @property
    def is_live_mode(self) -> bool:
        return self.DATA_MODE.lower() == "live" and not self.DEMO_MODE and not self.USE_MOCK_DATA

    @property
    def effective_public_forecasting(self) -> bool:
        return self.ENABLE_PUBLIC_PREDICTIONS or self.PUBLIC_FORECASTING_ENABLED

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def is_sqlite(self) -> bool:
        return self.DATABASE_URL.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
