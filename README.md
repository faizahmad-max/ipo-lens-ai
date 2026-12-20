# IPO Lens AI

> **"Invest with Data. Understand the Probability."**

IPO Lens AI is a production-oriented Indian IPO intelligence, quantitative research, and explainable machine learning platform built with **Next.js, TypeScript, Tailwind CSS, Apache ECharts, FastAPI, SQLAlchemy, PostgreSQL/pgvector, Scikit-learn, XGBoost, LightGBM, CatBoost, SHAP, and PyMuPDF**.

## Key Principles & Regulatory Safeguards

- **Zero Grey Market Premium (GMP):** GMP is excluded from all ML features, ingestion pipelines, APIs, and UI views.
- **Private Research Mode by Default:** Public forecasting (`PUBLIC_FORECASTING_ENABLED=false`) and paid regulated research (`PAID_RESEARCH_ENABLED=false`) remain disabled pending appropriate regulatory review.
- **Leakage-Free Chronological ML:** Walk-forward validation across 6 stage-gated forecast snapshots (`Before Open`, `Day 1 EOD`, `Day 2 EOD`, `Before Deadline`, `After Close`, `Before Listing`).
- **Demo Mode vs Production Separation:** `DEMO_MODE=true` loads clearly labeled fictional companies and a synthetic 2015–2025 benchmark dataset. In production (`DEMO_MODE=false`), zero hardcoded financial values are ever served.
- **No Guaranteed Returns:** Every probability distribution sums to 100%, reports uncertainty and data completeness, and explicitly avoids arbitrary confidence scores or buy/sell/apply advice.

## Project Structure

- `backend/` — FastAPI app, 24-table SQLAlchemy schema, Alembic migrations, ingestion & validation, allotment calculator, RHP PDF/OCR/RAG service, Razorpay test-mode billing, Celery tasks, ML pipeline (`ml/`), and `pytest` suite.
- `frontend/` — Next.js 15 App Router UI with Landing Page, Main Terminal Dashboard, Individual IPO Analysis (Sections A–G + Market Simulator), Compare, Calendar, Historical Lab, Model Performance, RHP Analyzer, Allotment Calculator, Pricing, Admin Panel, and Legal pages.
- `data/` — CSV import template (`data/templates/historical_ipos_template.csv`), verified December 2026 open IPOs & news (`data/real/`), and clearly labeled simulated demo datasets (`data/sample/`).
- `docs/` & Root Setup Guides:
  - [API_SETUP.md](API_SETUP.md) — Obtaining Upstox, Supabase, Gemini, NewsAPI & Razorpay credentials
  - [LIVE_DATA_SETUP.md](LIVE_DATA_SETUP.md) — Live mode, IST scheduler intervals, and freshness indicators
  - [DATABASE_SETUP.md](DATABASE_SETUP.md) — PostgreSQL/Supabase, Alembic migrations (`0001`, `0002`), and RLS
  - [DATA_SOURCES.md](DATA_SOURCES.md) — Official source attribution, licensing, and Zero GMP policy
  - [DEPLOYMENT.md](DEPLOYMENT.md) — Windows 11 local setup, Docker Compose, and cloud deployment

## Quick Verification

```powershell
# 1. Backend tests
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# 2. Frontend typecheck & production build
cd ..\frontend
npm.cmd run typecheck
npm.cmd run build
```
