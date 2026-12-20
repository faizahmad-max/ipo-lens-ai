# IPO Lens AI — System Architecture

## 1. High-Level Overview

**IPO Lens AI** (*"Invest with Data. Understand the Probability."*) is a modular fintech analytics and ML research platform for Indian Mainboard and SME IPOs.

```
┌─────────────────────────────────────────────────────────────────────────┐
│ Next.js 15 + React + TypeScript + Tailwind + Apache ECharts + TanStack │
│  - Landing Page (Simulated Demo Card, Calendar, Methodology, Pricing)  │
│  - Main Dashboard (8 Summary KPIs, Filterable Table/Cards, Watchlist)  │
│  - Individual IPO Analysis (A–G, Prob Gauge, 8-Bin Dist, SHAP, RHP QA) │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │ HTTPS / REST JSON (Bearer JWT)
┌───────────────────────────────▼─────────────────────────────────────────┐
│ FastAPI Backend + Compliance Gate + Rate Limiter + RBAC + Audit Logs    │
│  - /api/v1/ipos         (Factual & Simulated Demo IPO catalog)          │
│  - /api/v1/predictions  (Private Research / Simulated ML forecasts)     │
│  - /api/v1/similarity   (Standardized KNN historical comparables)       │
│  - /api/v1/allotment    (SEBI category-specific allotment calculator)   │
│  - /api/v1/rhp          (PyMuPDF/pdfplumber + OCR + Grounded Page RAG)  │
│  - /api/v1/billing      (Razorpay test-mode + HMAC webhook validation)  │
│  - /api/v1/admin        (Verification workflow & compliance flags)      │
└───────┬───────────────────────┬───────────────────────┬─────────────────┘
        │                       │                       │
┌───────▼────────┐   ┌──────────▼──────────┐   ┌────────▼────────────────┐
│ PostgreSQL /   │   │ Redis + Celery      │   │ ML Pipeline (Python)    │
│ Supabase +     │   │ Async RHP Indexing  │   │ Baseline, LogReg, RF,   │
│ pgvector + RLS │   │ & Snapshot Workers  │   │ XGB, LGBM, CatBoost, QR │
└────────────────┘   └─────────────────────┘   └─────────────────────────┘
```

## 2. Exchange Selection & Target Variable Policy

- **Primary Listing Return Target:**
  `Listing Open Return (%) = ((Official Listing Opening Price - Final Issue Price) / Final Issue Price) × 100`
- **Exchange Selection Policy:** NSE official listing opening/closing prices are selected as the primary benchmark for dual-listed mainboard IPOs; BSE prices are used when an IPO lists exclusively on BSE (including BSE SME).
- **Secondary Target:** Listing-day closing return (`(Listing Close - Final Issue Price) / Final Issue Price × 100`) is tracked separately and never mixed into the opening return target.
- **Classification:** `positive` (> 0%), `negative` (< 0%), `flat` (= 0%, within ±0.05% tick tolerance when specified).

## 3. Leakage Prevention & Forecast Snapshots

Every prediction is bound to one of six chronological forecast stages:
1. `before_open` — Only RHP fundamentals, valuation, structural features, and pre-open market regime. Subscription features are strictly masked/null.
2. `day_1_eod` — Incorporates Day 1 EOD subscription snapshot only.
3. `day_2_eod` — Incorporates Day 1 + Day 2 EOD subscription snapshots.
4. `before_deadline` — Pre-close Day 3 snapshot before QIB/Retail cut-off.
5. `after_close` — Final disclosed exchange subscription figures post issue close.
6. `before_listing` — Final subscription + market regime up to `T-1` trading day before listing.

**Zero GMP Policy:** Grey Market Premium (GMP) is excluded from all default ML models, database prediction contracts, and production UI surfaces.
