import { getStoredToken } from "@/lib/auth";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000/api/v1";

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers || {});
  if (!headers.has("Content-Type") && !(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
    cache: "no-store",
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore non-json error
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export interface HealthData {
  status: string;
  app_name: string;
  environment: string;
  demo_mode: boolean;
  compliance: {
    private_research_mode: boolean;
    public_forecasting_enabled: boolean;
    paid_research_enabled: boolean;
    allow_gmp_features: boolean;
    demo_mode: boolean;
    disclaimer: string;
  };
}

export interface DashboardSummary {
  total_upcoming_ipos: number;
  currently_open_ipos: number;
  listing_this_week: number;
  avg_historical_listing_gain_pct: number | null;
  historical_positive_listing_rate_pct: number | null;
  market_sentiment: string;
  nifty_50_close: number | null;
  nifty_30d_return_pct: number | null;
  india_vix: number | null;
  data_mode: string;
  sample_size_historical: number;
}

export interface IPOListItem {
  id: string;
  slug: string;
  company_name: string;
  logo_url: string | null;
  industry: string;
  sector: string;
  board_type: string;
  status: string;
  exchange: string;
  open_date: string | null;
  close_date: string | null;
  allotment_date: string | null;
  listing_date: string | null;
  price_band_low: number | null;
  price_band_high: number | null;
  final_issue_price: number | null;
  lot_size: number | null;
  min_investment: number | null;
  total_issue_size_cr: number | null;
  anchor_allocated: boolean | null;
  data_updated_label: string | null;
  source_provider?: string | null;
  last_synced_at?: string | null;
  data_freshness_status?: string;
  qib_x: number | null;
  nii_x: number | null;
  retail_x: number | null;
  total_x: number | null;
  financial_strength_score: number | null;
  valuation_indicator: string | null;
  risk_level: string | null;
  research_prob_positive: number | null;
  research_mode_locked: boolean;
  is_simulated_demo: boolean;
  listing_open_return_pct: number | null;
}

export interface PredictionResult {
  ipo_id: string;
  ipo_slug: string;
  forecast_stage: string;
  forecast_mode: string;
  forecast_timestamp: string;
  model_version: string | null;
  uses_gmp: boolean;
  is_restricted: boolean;
  restriction_reason: string | null;
  prob_positive: number | null;
  prob_negative: number | null;
  prob_flat: number | null;
  expected_return_pct: number | null;
  interval_low_pct: number | null;
  interval_high_pct: number | null;
  model_uncertainty: string;
  data_completeness_pct: number;
  return_distribution_bins: Array<{
    label: string;
    min_pct: number | null;
    max_pct: number | null;
    probability_pct: number;
  }>;
  shap_contributions: Array<{
    feature: string;
    display_name: string;
    direction: string;
    contribution: number;
    explanation_en: string;
    explanation_hinglish: string;
  }>;
  summary_en: string;
  summary_hinglish: string;
  causation_notice: string;
}

export interface SimilarityResult {
  target_ipo_id: string;
  comparable_count: number;
  historical_positive_rate_pct: number | null;
  median_listing_return_pct: number | null;
  average_listing_return_pct: number | null;
  best_historical_return_pct: number | null;
  worst_historical_return_pct: number | null;
  comparables: Array<{
    ipo_id: string;
    company_name: string;
    industry: string;
    listing_date: string;
    issue_size_cr: number;
    pe_ratio: number | null;
    revenue_growth_pct: number | null;
    qib_x: number | null;
    total_x: number | null;
    listing_open_return_pct: number;
    outcome_class: string;
    similarity_score: number;
    matching_reasons: string[];
  }>;
  disclaimer: string;
}

export interface IPONewsItem {
  id: string;
  ipo_slug: string | null;
  company_name: string | null;
  sector: string | null;
  category: string;
  headline: string;
  summary: string | null;
  source: string;
  source_url: string | null;
  sentiment_score: number;
  publication_timestamp: string | null;
  observation_timestamp: string;
}
