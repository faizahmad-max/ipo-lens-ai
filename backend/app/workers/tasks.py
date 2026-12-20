from __future__ import annotations

from app.db.session import SessionLocal
from app.services.ingestion_service import ingest_historical_csv
from app.workers.celery_app import celery_app


@celery_app.task(name="tasks.async_ingest_csv")
def async_ingest_csv_task(csv_text: str, actor_user_id: str | None = None) -> dict:
    db = SessionLocal()
    try:
        return ingest_historical_csv(db, csv_text, actor_user_id=actor_user_id)
    finally:
        db.close()
