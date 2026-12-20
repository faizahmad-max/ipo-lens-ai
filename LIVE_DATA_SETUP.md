# Live Data Refresh & Operations Guide

## 1. Switching from Demo Mode to Live Production Mode
In `.env`:
```env
DATA_MODE=live
DEMO_MODE=false
ENABLE_BACKGROUND_SCHEDULER=true
ENABLE_PUBLIC_PREDICTIONS=false
ENABLE_GMP=false
ENABLE_COMMERCIAL_REDISTRIBUTION=false
```
When `DATA_MODE=live` and `DEMO_MODE=false`, simulated demo datasets are **not** seeded and no fabricated financial figures are generated.

## 2. Automated Refresh Schedule (`Asia/Kolkata`)
APScheduler runs inside the backend (`backend/app/workers/scheduler.py`) and skips unnecessary market/bidding calls on weekends and Indian exchange holidays:
- **Open IPOs & Live Subscription:** Every 5 minutes (during IPO bidding hours `10:00–17:15 IST`)
- **Market Indices (Nifty 50, Sensex, Bank Nifty, India VIX):** Every 60 seconds (during `09:15–15:35 IST`)
- **Financial News & NLP Sentiment:** Every 15 minutes
- **Upcoming & Closed IPOs:** Every 30 minutes
- **Listed IPOs:** Every 60 minutes
- **Historical Reconciliation & Backfill:** Every 24 hours

## 3. Data Status Indicators
- **GREEN (`Fresh Verified`):** Updated within the active freshness threshold.
- **AMBER (`Delayed / Stale`):** Last verified data is older than threshold or token expired; `LIVE` badge is suppressed.
- **RED (`Source Unavailable`):** Provider unreachable with no cached record.
- **GREY (`Not Available`):** Metric not disclosed or awaiting RHP extraction.
