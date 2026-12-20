# IPO Lens AI — API Documentation

Base URL: `/api/v1` (Interactive OpenAPI docs available at `/docs` when FastAPI is running).

## Health & Compliance
- `GET /health` — Returns service health, `demo_mode`, and compliance flags (`private_research_mode`, `public_forecasting_enabled`, `paid_research_enabled`, `allow_gmp_features: false`).

## IPOs & Dashboard
- `GET /ipos/summary` — Top 8 dashboard KPIs (upcoming, open, listing this week, avg historical gain, positive rate, Nifty 50, India VIX, sentiment).
- `GET /ipos` — Filterable IPO listing (`status`, `board_type`, `sector`, `search`, `limit`).
- `GET /ipos/{slug}` — Full IPO detail (Sections A–G: company, details, 3-year financials, ratios, subscription history, risk factors with evidence, listing outcome).
- `GET /ipos/compare?slugs=slug1,slug2,...` — Side-by-side comparison of up to 4 IPOs.
- `GET /ipos/export/csv` — Permitted factual CSV export.

## ML Prediction & Simulator (Zero GMP)
- `GET /predictions/{slug}?forecast_stage=after_close` — Stage-gated probability (`Before Open`, `Day 1 EOD`, `Day 2 EOD`, `Before Deadline`, `After Close`, `Before Listing`), 8-bin distribution summing to 100%, 80% prediction interval, uncertainty tier, and SHAP drivers in English + Hinglish.
- `POST /predictions/simulate` — Hypothetical Market Condition Simulator (`nifty_30d_return_pct`, `india_vix`, `qib_x`, `nii_x`, `retail_x`).

## Historical Similarity & Model Performance
- `GET /similarity/{slug}?top_k=6` — Standardized nearest-neighbor comparable IPOs with positive rate, median/avg/best/worst returns, and matching rationale.
- `GET /model-performance?stage=after_close` — Chronological walk-forward backtest metrics (Brier, LogLoss, ROC-AUC, Calibration bins, Quantile MAE/PI coverage, yearly/sector/bucket slices) separated from live forward-tested predictions.
- `GET /model-performance/historical-lab` — Filterable historical IPO research query (`sector`, `board_type`, `outcome_class`, `year`).

## AI RHP Document Analyzer
- `GET /rhp/documents` — List indexed RHP/DRHP documents.
- `POST /rhp/upload` — Multipart upload (`.pdf`, `.txt`, max 25 MB) with PyMuPDF/pdfplumber + OCR fallback + automated red-flag detection.
- `POST /rhp/ask` — Source-grounded Q&A returning strict page-level citations or explicit unavailability.

## Allotment Probability Calculator
- `POST /allotment/calculate` — SEBI category-specific allotment odds (`retail`, `snii`, `bnii`, `qib`).

## Auth, Watchlist & Billing (Test Mode)
- `POST /auth/register`, `POST /auth/login`, `POST /auth/google`, `GET /auth/me`
- `GET /watchlists`, `POST /watchlists/toggle`, `GET /watchlists/notifications`
- `GET /billing/plans`, `GET /billing/status`, `POST /billing/checkout`, `POST /billing/verify`, `POST /billing/cancel`, `POST /billing/webhook`

## Admin & Verification (Admin Role Required)
- `GET /admin/overview`, `POST /admin/compliance-flags`, `POST /admin/ipos`, `POST /admin/verify-entity`, `POST /admin/ingest-csv`, `GET /admin/audit-logs`
