# Historical IPO CSV Import Specification

Columns supported by `/api/v1/admin/ingest-csv` and `backend/ml/train.py`:

| Column | Type | Required | Description |
|---|---|---|---|
| `company_name` | string | Yes | Legal or issuer name |
| `slug` | string | Yes | URL-safe unique identifier |
| `industry` | string | Yes | Sub-industry classification |
| `sector` | string | Yes | Broad sector |
| `board_type` | enum | Yes | `mainboard` or `sme` |
| `exchange_selected` | enum | Yes | `NSE` or `BSE` |
| `listing_date` | YYYY-MM-DD | Yes | Official listing date |
| `open_date` | YYYY-MM-DD | No | Issue open date |
| `close_date` | YYYY-MM-DD | No | Issue close date |
| `issue_price` | float | Yes | Final issue price (INR) |
| `listing_open_price` | float | Yes | Official opening price on selected exchange (INR) |
| `listing_close_price` | float | No | Official closing price on listing day (INR) |
| `total_issue_size_cr` | float | Yes | Total issue size (INR Crores) |
| `fresh_issue_cr` | float | No | Fresh issue component (INR Crores) |
| `ofs_cr` | float | No | Offer for sale component (INR Crores) |
| `promoter_holding_pre_pct` | float | No | Pre-IPO promoter stake (%) |
| `promoter_holding_post_pct` | float | No | Post-IPO promoter stake (%) |
| `company_age_years` | float | No | Years since incorporation |
| `revenue_cagr_3y_pct` | float | No | 3-year revenue CAGR (%) |
| `pat_growth_pct` | float | No | Latest YoY PAT growth (%) |
| `ebitda_margin_pct` | float | No | Latest EBITDA margin (%) |
| `debt_to_equity` | float | No | Debt-to-equity ratio |
| `roe_pct` | float | No | Return on Equity (%) |
| `roce_pct` | float | No | Return on Capital Employed (%) |
| `eps_growth_pct` | float | No | YoY EPS growth (%) |
| `ocf_to_pat_ratio` | float | No | Operating Cash Flow / PAT |
| `ipo_pe_ratio` | float | No | Implied P/E at upper band / issue price (null if loss-making) |
| `peer_median_pe` | float | No | Listed peer median P/E |
| `pb_ratio` | float | No | Price-to-Book ratio |
| `ev_ebitda` | float | No | EV/EBITDA multiple |
| `qib_day1_x` | float | No | QIB subscription Day 1 EOD |
| `qib_day2_x` | float | No | QIB subscription Day 2 EOD |
| `qib_final_x` | float | No | Final QIB subscription |
| `nii_final_x` | float | No | Final NII subscription |
| `retail_final_x` | float | No | Final Retail subscription |
| `nifty_5d_return_pct` | float | No | Nifty 50 5-day return prior to snapshot |
| `nifty_10d_return_pct` | float | No | Nifty 50 10-day return prior to snapshot |
| `nifty_30d_return_pct` | float | No | Nifty 50 30-day return prior to snapshot |
| `india_vix` | float | No | India VIX prior to snapshot |
| `sector_30d_return_pct` | float | No | Sector index 30-day return |
| `market_breadth_adv_dec` | float | No | Advance/Decline ratio |
| `recent_ipo_avg_gain_pct` | float | No | Trailing 10-IPO average listing return (%) |
| `lead_manager_hist_pos_rate` | float | No | Historical positive rate of BRLMs (prior to listing_date only) |
| `news_sentiment_score` | float | No | News sentiment (-1 to +1) |
| `sector_sentiment_score` | float | No | Sector sentiment (-1 to +1) |
| `rhp_risk_score` | float | No | Extracted RHP risk severity index (0 to 1) |
| `source` | string | Yes | Data source attribution |
| `observation_timestamp` | ISO-8601 | Yes | Observation timestamp |
| `publication_timestamp` | ISO-8601 | No | Official filing/publication timestamp |
| `units` | string | Yes | e.g., `INR_CR_AND_X` |
| `data_quality_status` | string | Yes | `verified`, `provisional`, `simulated_demo` |
