# Compliance, Methodology & Regulatory Disclosures

## 1. Regulatory Posture & Feature Gating

- **Not SEBI Registered:** IPO Lens AI is **not** registered with the Securities and Exchange Board of India (SEBI) as an Investment Adviser (IA) or Research Analyst (RA).
- **Private Research Mode (Default):** `PRIVATE_RESEARCH_MODE=true`, `PUBLIC_FORECASTING_ENABLED=false`, and `PAID_RESEARCH_ENABLED=false` by default. Public forecasting and paid regulated research features remain disabled until formal legal and regulatory clearance.
- **No Investment Advice:** The platform never generates buy, sell, apply, or avoid recommendations, and never guarantees listing prices or returns.
- **No GMP:** Grey Market Premium (GMP) figures are unregulated, unverified, and excluded by design.

## 2. Factual vs. Simulated vs. Model Output Separation

Every API response and UI component explicitly tags data provenance:
- **Factual / Verified:** Exchange-disclosed dates, price bands, subscription multiples, and audited RHP financial statements (`is_verified=true`).
- **Simulated Demo (`DEMO_MODE=true`):** Clearly labeled fictional companies and synthetic historical samples for evaluating the UI and ML pipeline without paid APIs.
- **Model-Generated Forecasts:** Probabilistic research estimates accompanied by 8-bin return distributions, prediction intervals, data completeness %, forecast timestamp, model version, and uncertainty tier.
- **Insufficient Evidence Guard:** If required inputs fall below minimum completeness thresholds or no calibrated artifact exists, the system displays: *"Insufficient historical evidence to generate a reliable estimate."*

## 3. Data Provenance Contract

Every observation row in `financial_statements`, `financial_ratios`, `subscription_snapshots`, `market_snapshots`, `historical_listings`, `news_sentiment`, and `risk_factors` records:
- `source`
- `observation_timestamp`
- `publication_timestamp`
- `retrieval_timestamp`
- `units`
- `data_quality_status`
- `is_verified` (manual admin verification flag)
