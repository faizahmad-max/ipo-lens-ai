from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DEMO_MODE"] = "true"
os.environ["DATABASE_URL"] = "sqlite:///./test_ipo_lens.db"

from app.core.config import get_settings

get_settings.cache_clear()

from app.db.base import Base
from app.db.session import engine as app_engine, get_db
from app.main import app
from app.services.demo_seed_service import seed_demo_environment
from app.services.real_ipo_sync_service import sync_verified_open_ipos_and_news

TEST_DB_PATH = Path("./test_ipo_lens.db")


@pytest.fixture(scope="session")
def test_engine():
    app_engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()
    engine = create_engine("sqlite:///./test_ipo_lens.db", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionTesting()
    seed_demo_environment(db)
    sync_verified_open_ipos_and_news(db)
    db.close()
    yield engine
    engine.dispose()
    app_engine.dispose()
    if TEST_DB_PATH.exists():
        try:
            TEST_DB_PATH.unlink()
        except PermissionError:
            pass


@pytest.fixture()
def db_session(test_engine):
    SessionTesting = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    db = SessionTesting()
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
