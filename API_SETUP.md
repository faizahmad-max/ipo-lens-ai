# API Setup Guide (Windows 11 & Production)

Follow these steps to obtain and configure each external API key on the server. **Never commit `.env` or expose private keys in `NEXT_PUBLIC_*` frontend variables.**

## 1. Upstox Developer API (Required for Live IPOs & Market Indices)
1. Sign in to the [Upstox Developer Console](https://account.upstox.com/developer/apps).
2. Click **New App** and enter:
   - App Name: `IPO Lens AI`
   - Redirect URI: `http://localhost:8000/api/auth/upstox/callback` (use your HTTPS domain in production)
3. Copy your **API Key** (`UPSTOX_API_KEY`) and **API Secret** (`UPSTOX_API_SECRET`) into `.env`.
4. Start the backend server, sign in as Admin (`/auth`), open `/admin`, and click **Connect Upstox OAuth**.
   - Upstox standard tokens expire daily at **03:30 AM IST**. When expired, the Admin panel alerts you and displays the last verified records until re-authenticated.

## 2. Supabase / PostgreSQL (Database & Auth)
1. Create a project at [Supabase](https://supabase.com/) (or use local/managed PostgreSQL 16+ with `pgvector`).
2. Copy the PostgreSQL connection string into `DATABASE_URL` (`postgresql+psycopg://postgres:<password>@db.<ref>.supabase.co:5432/postgres`).
3. Copy `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` into `.env` (server-side only).

## 3. Gemini API (`google-genai` — Grounded Research & RHP Extraction)
1. Create an API key in [Google AI Studio](https://aistudio.google.com/).
2. Set `GEMINI_API_KEY=` and `LLM_MODEL=gemini-3.1-flash-lite` in `backend/.env` (server-side only).
3. Ensure your Google AI Studio billing/quota tier supports Google Search Grounding (`types.Tool(google_search=types.GoogleSearch())`); free or exhausted tiers return `429 RESOURCE_EXHAUSTED`, which is surfaced on `/admin/api-tests`. If unset or quota-exhausted, the RHP analyzer falls back to deterministic regex/table extraction and TF-IDF page citations without inventing values.

## 4. IndianAPI (Dedicated Indian IPO Data Feed)
1. Sign up at [IndianAPI](https://indianapi.in/) and copy your API key.
2. Set `INDIANAPI_KEY=` in `backend/.env` (used with `x-api-key` against `https://stock.indianapi.in/ipo`) and ensure `DATA_MODE=live`, `USE_MOCK_DATA=false`, and `DEMO_MODE=false` so no simulated IPOs are seeded.

## 5. Licensed Financial News API (Optional — Live News & Sentiment)
1. Obtain a licensed news key from [NewsAPI](https://newsapi.org/) or your commercial financial news provider.
2. Set `NEWS_API_KEY=` in `.env`.

## 6. Razorpay Test Mode (Optional — Sandbox Billing)
1. Create a Test Mode API Key & Webhook Secret in the [Razorpay Dashboard](https://dashboard.razorpay.com/).
2. Set `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, and `RAZORPAY_WEBHOOK_SECRET` in `.env` with `RAZORPAY_TEST_MODE=true`.
