# Deployment Guide — IPO Lens AI

## 1. Local Development Setup

### Backend (FastAPI + ML Pipeline)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe ml\generate_sample_dataset.py
.\.venv\Scripts\python.exe -m ml.train
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

### Frontend (Next.js)
```powershell
cd frontend
npm install
npm run dev
```
Visit `http://localhost:3000`.

## 2. Production Deployment

- **Frontend (Vercel):** Deploy `frontend/` with `NEXT_PUBLIC_API_BASE_URL=https://api.yourdomain.com/api/v1`. Never place private secrets in `NEXT_PUBLIC_*`.
- **Database (Supabase / Cloud PostgreSQL + pgvector):**
  1. Provision PostgreSQL 16+ with `pgvector`.
  2. Set `DATABASE_URL=postgresql+psycopg://...` and `DEMO_MODE=false`.
  3. Run `alembic upgrade head`.
  4. Apply `backend/app/db/rls_policies.sql` for Row-Level Security and pgvector cosine index.
- **Backend & Workers (Docker):**
  Build `backend/Dockerfile` and run API + Celery worker + Redis (`docker-compose.yml`).
- **Compliance Pre-Flight Checklist:**
  - Confirm `PRIVATE_RESEARCH_MODE=true`, `PUBLIC_FORECASTING_ENABLED=false`, `PAID_RESEARCH_ENABLED=false`, `ALLOW_GMP_FEATURES=false` until legal/SEBI review completes.
  - Configure automated daily backups and error monitoring.
