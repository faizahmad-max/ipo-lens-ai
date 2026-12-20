# Data Sources, Licensing & Attribution Policy

## 1. Authorized Provider Interfaces
- **Upstox Developer API v2/v3 (`https://api.upstox.com/v2`, `/v3`):** Official OAuth-authenticated IPO listings, IPO details, market quotes (`NSE_INDEX|Nifty 50`, `NSE_INDEX|India VIX`, `NSE_INDEX|Nifty Bank`, `BSE_INDEX|SENSEX`), and historical candles.
- **NSE India (`https://www.nseindia.com/`, `https://data.nseindia.com/primary-market`):** Commercial/licensed NSE Data & Analytics feeds or authorized CSV/Excel imports. The platform never bypasses NSE WAFs, CAPTCHAs, or anti-bot protections.
- **BSE India (`https://www.bseindia.com/`):** Authorized BSE mainboard and BSE SME primary market disclosures.
- **SEBI Public Filings (`https://www.sebi.gov.in/`):** Official DRHP/RHP PDF documents for source-grounded extraction and page-level citations.
- **Licensed News API:** Deduplicated via SHA-256 content hashes and scored via FinBERT / financial-domain NLP.

## 2. Usage Permissions & Zero GMP Policy
Every financial observation stores `usage_permissions`:
- `internal_research`
- `historical_storage`
- `ml_training`
- `public_display`
- `commercial_redistribution` (defaults to `false`)

**Grey Market Premium (GMP)** is permanently disabled (`ENABLE_GMP=false`) across ingestion, ML models, APIs, and UI.
