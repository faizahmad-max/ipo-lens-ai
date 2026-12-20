# Deployment Guide (Windows 11 Local & Cloud Production)

## 1. Windows 11 Step-by-Step Local Setup

### Prerequisites
- Python 3.11+ (`python --version`)
- Node.js 20+ (`node --version`)

### Backend Setup
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m ml.train
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Frontend Setup (New PowerShell Window)
```powershell
cd frontend
npm.cmd install
npm.cmd run build
npm.cmd run start -- -p 3000 -H 127.0.0.1
```
Open `http://localhost:3000`.

## 2. Docker Compose (PostgreSQL + pgvector + Redis + Celery + FastAPI + Next.js)
```powershell
docker compose up --build
```

## 3. Cloud Production
- **Frontend:** Deploy `frontend/` to Vercel with `NEXT_PUBLIC_API_BASE_URL=https://api.yourdomain.com/api/v1`.
- **Backend & Workers:** Deploy `backend/Dockerfile` to Render, Railway, AWS ECS, or Cloud Run alongside managed PostgreSQL (`pgvector`) and Redis.
- **Compliance Pre-Flight:** Confirm `DATA_MODE=live`, `DEMO_MODE=false`, `ENABLE_PUBLIC_PREDICTIONS=false`, `ENABLE_GMP=false`, and `ENABLE_COMMERCIAL_REDISTRIBUTION=false` until regulatory review completes.
