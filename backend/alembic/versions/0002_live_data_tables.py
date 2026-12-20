"""Add live data integration tables and provenance columns.

Revision ID: 0002_live_data
Revises: 0001_initial
Create Date: 2026-12-19
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from app.db.base import Base
from app.db import models  # noqa: F401

revision = "0002_live_data"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # Create any newly added tables (ipo_details, ipo_events, market_indices, financial_news, etc.)
    for table_name, table_obj in Base.metadata.tables.items():
        if table_name not in existing_tables:
            table_obj.create(bind=bind, checkfirst=True)
            continue

        existing_cols = {c["name"] for c in inspector.get_columns(table_name)}
        for col in table_obj.columns:
            if col.name not in existing_cols:
                # Add nullable-safe columns on existing tables
                col_copy = col.copy()
                col_copy.nullable = True
                op.add_column(table_name, col_copy)


def downgrade() -> None:
    for table_name in [
        "provider_tokens",
        "data_quality_reports",
        "scheduled_jobs",
        "api_logs",
        "prediction_results",
        "ml_features",
        "document_extractions",
        "financial_news",
        "market_indices",
        "ipo_events",
        "ipo_details",
    ]:
        op.drop_table(table_name)
