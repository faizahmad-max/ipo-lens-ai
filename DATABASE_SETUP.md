# Database Setup Guide (PostgreSQL, Supabase & SQLite)

## 1. Schema Overview
The backend defines 35 SQLAlchemy models (`backend/app/db/models.py`) including all core tables (`companies`, `ipos`, `ipo_details`, `ipo_events`, `subscription_snapshots`, `historical_listings`, `financial_statements`, `financial_ratios`, `market_snapshots`, `market_indices`, `financial_news`, `news_sentiment`, `prospectus_documents`, `document_citations`, `document_extractions`, `ml_features`, `predictions`, `prediction_outcomes`, `prediction_results`, `data_sources`, `api_logs`, `scheduled_jobs`, `data_quality_reports`, `provider_tokens`, `users`, `watchlists`, `notifications`, `user_subscriptions`, `payments`, `audit_logs`).

## 2. Running Migrations (Windows 11)
```powershell
cd backend
.\.venv\Scripts\python.exe -m alembic upgrade head
```
This applies:
- `0001_initial` — Base normalized schema
- `0002_live_data` — Live integration tables & extended provenance columns

## 3. Enabling Supabase / PostgreSQL Row-Level Security & `pgvector`
On PostgreSQL / Supabase, execute `backend/app/db/rls_policies.sql` in the SQL Editor after running `alembic upgrade head` to enable `pgvector` cosine indexing and strict RLS policies on `users`, `watchlists`, `notifications`, `user_subscriptions`, `payments`, `audit_logs`, `api_logs`, and `provider_tokens`.
