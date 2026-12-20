# IPO Lens AI — Project Progress Checklist

> Tagline: *"Invest with Data. Understand the Probability."*

## Phase Checklist

- [x] **Phase 1:** Project architecture, database schema (24 normalized tables + provenance fields), RLS policies (`rls_policies.sql`), Alembic migrations (`0001_initial`), and Pydantic data contracts
- [x] **Phase 2:** Historical data ingestion, CSV/JSON validation pipeline (`ingestion_service.py`), unit/leakage checks, CSV template (`data/templates/historical_ipos_template.csv`), and clearly labeled Demo Mode dataset (`data/sample/`)
- [x] **Phase 3:** Machine learning pipeline (Historical Base-Rate, Logistic Regression, Random Forest, XGBoost, LightGBM, CatBoost, Quantile Regression), stage-gated leakage-free snapshots, calibration, MLflow logging, and chronological walk-forward backtesting (`backend/ml/train.py`, `backend/ml/backtest.py`)
- [x] **Phase 4:** Complete Next.js 15 + Tailwind + Apache ECharts frontend (Landing page, Dashboard, Individual IPO Analysis, Compare, Calendar, Historical Lab, Model Performance, RHP Analyzer, Allotment Calculator, Pricing, Admin, Legal)
- [x] **Phase 5:** Full frontend-to-backend FastAPI integration via TanStack Query and live/demo/private-research compliance gating
- [x] **Phase 6:** Explainable AI (local SHAP-style attributions + English/Hinglish explanations) and standardized KNN Historical IPO Similarity Engine (`backend/ml/similarity.py`)
- [x] **Phase 7:** AI RHP Document Analyzer (PyMuPDF + pdfplumber + pytesseract OCR fallback + automated red-flag detection + source-grounded RAG with page-level citations)
- [x] **Phase 8:** Authentication (Email + Google OAuth exchange), RBAC, Smart Watchlists, and Factual Event Notifications
- [x] **Phase 9:** Razorpay test-mode subscription billing (`Free ₹0`, `Pro ₹199`, `Premium ₹499`), HMAC signature & webhook verification, invoice history, and compliance feature gating
- [x] **Phase 10:** Backend unit/integration/E2E tests (`pytest`), frontend TypeScript & production build verification, Docker & GitHub Actions CI/CD configuration, and documentation

## Verification Log (Observed Results)

- **Alembic Migration:** `python -m alembic upgrade head` succeeded (`Running upgrade -> 0001_initial`).
- **ML Pipeline & Walk-Forward Backtest:** `python -m ml.train` trained stage-gated bundles (`v1.0.0-mainboard-nogmp`) on the 220-IPO simulated benchmark dataset (`180` mainboard, `40` SME); `after_close` winner `catboost` achieved Brier `0.0811` (vs baseline `0.0818`), Log loss `0.2977`, ROC-AUC `0.6016` (vs baseline `0.4477`), Quantile MAE `12.57%`, 80% PI coverage `60.3%` on `78` unseen chronological test rows.
- **Backend Test Suite:** `python -m pytest -v` — **10 passed in 35.64s** (`test_allotment.py`, `test_api_integration.py`, `test_e2e_workflows.py`, `test_ingestion.py`, `test_ml_leakage_and_pipeline.py`, `test_rhp_citations.py`, `test_security_and_billing.py`).
- **Frontend Typecheck & Production Build:** `npm.cmd run typecheck` (`tsc --noEmit`) exited with code `0`; `npm.cmd run build` (`next build`) exited with code `0` and generated all `18/18` routes cleanly.
