"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  Calculator,
  Calendar,
  FileText,
  History,
  Info,
  Languages,
  Lock,
  Sliders,
  TrendingUp,
} from "lucide-react";
import { apiFetch, PredictionResult, SimilarityResult } from "@/lib/api";
import { useAppContext } from "@/components/providers/AppProviders";
import { ProbabilityGauge } from "@/components/charts/ProbabilityGauge";
import { ReturnDistributionChart } from "@/components/charts/ReturnDistributionChart";
import { ShapContributionChart } from "@/components/charts/ShapContributionChart";
import { FinancialTrendsChart } from "@/components/charts/FinancialTrendsChart";
import { SubscriptionMomentumChart } from "@/components/charts/SubscriptionMomentumChart";
import { GeminiResearchAssistant } from "@/components/ipo/GeminiResearchAssistant";
import { formatCrores, formatDateShort, formatINR, formatMultiple, formatPct } from "@/lib/formatters";

interface IPODetailData {
  id: string;
  slug: string;
  symbol_nse: string | null;
  symbol_bse: string | null;
  board_type: string;
  status: string;
  exchange: string;
  price_band_low: number | null;
  price_band_high: number | null;
  final_issue_price: number | null;
  face_value: number | null;
  lot_size: number | null;
  min_investment: number | null;
  total_issue_size_cr: number | null;
  fresh_issue_cr: number | null;
  ofs_cr: number | null;
  promoter_holding_pre_pct: number | null;
  promoter_holding_post_pct: number | null;
  registrar: string | null;
  lead_managers: string[];
  purpose_of_ipo: Array<{ object: string; amount_cr: number }>;
  rhp_url: string | null;
  qib_reservation_pct: number;
  nii_reservation_pct: number;
  retail_reservation_pct: number;
  financial_strength_score: number | null;
  valuation_indicator: string | null;
  risk_level: string | null;
  is_simulated_demo: boolean;
  company: {
    name: string;
    logo_url: string | null;
    industry: string;
    sector: string;
    incorporation_date: string | null;
    promoters: string[];
    business_description: string;
    business_model: string;
    competitive_advantages: string[];
    major_competitors: Array<{
      name: string;
      pe_ratio: number | null;
      pb_ratio: number | null;
      ev_ebitda: number | null;
      rev_growth_pct: number | null;
      pat_growth_pct: number | null;
      mcap_cr: number | null;
    }>;
    revenue_sources: Array<{ segment: string; share_pct: number }>;
    headquarters: string | null;
  };
  dates: {
    open_date: string | null;
    close_date: string | null;
    allotment_date: string | null;
    listing_date: string | null;
  } | null;
  financial_statements: Array<{
    fiscal_year: string;
    revenue: number | null;
    revenue_growth_pct: number | null;
    ebitda: number | null;
    ebitda_margin_pct: number | null;
    pat: number | null;
    pat_margin_pct: number | null;
    total_assets: number | null;
    total_liabilities: number | null;
    total_debt: number | null;
    net_worth: number | null;
    operating_cash_flow: number | null;
    free_cash_flow: number | null;
    eps: number | null;
    source: string;
    units: string;
    is_verified: boolean;
  }>;
  financial_ratios: Array<{
    fiscal_year: string;
    debt_to_equity: number | null;
    roe_pct: number | null;
    roce_pct: number | null;
    pe_ratio: number | null;
    peer_median_pe: number | null;
    pb_ratio: number | null;
    ev_ebitda: number | null;
    ocf_to_pat_ratio: number | null;
    revenue_cagr_3y_pct: number | null;
    pat_cagr_3y_pct: number | null;
  }>;
  subscription_snapshots: Array<{
    day_number: number;
    snapshot_stage: string;
    qib_x: number;
    nii_x: number;
    retail_x: number;
    employee_x: number | null;
    total_x: number;
    retail_applications_count: number | null;
    observation_timestamp: string;
  }>;
  risk_factors: Array<{
    id: string;
    category: string;
    severity: string;
    title: string;
    explanation_en: string;
    explanation_hinglish: string | null;
    evidence_text: string;
    source_reference: string;
  }>;
  historical_listing: {
    exchange_selected: string;
    listing_date: string;
    issue_price: number;
    listing_open_price: number;
    listing_close_price: number | null;
    listing_open_return_pct: number;
    outcome_class: string;
  } | null;
}

const STAGES = [
  { id: "before_open", label: "Before Open" },
  { id: "day_1_eod", label: "Day 1 EOD" },
  { id: "day_2_eod", label: "Day 2 EOD" },
  { id: "before_deadline", label: "Before Deadline" },
  { id: "after_close", label: "After Close" },
  { id: "before_listing", label: "Before Listing" },
];

export default function IPOAnalysisPage() {
  const params = useParams<{ slug: string }>();
  const slug = params.slug;
  const { language, setLanguage } = useAppContext();

  const [forecastStage, setForecastStage] = useState("after_close");
  const [simNifty, setSimNifty] = useState(3.0);
  const [simVix, setSimVix] = useState(14.0);
  const [simQib, setSimQib] = useState(25.0);
  const [simResult, setSimResult] = useState<{
    simulated_prediction: PredictionResult;
    delta_prob_positive: number | null;
    delta_expected_return_pct: number | null;
  } | null>(null);

  const { data: ipo, isLoading } = useQuery({
    queryKey: ["ipo-detail", slug],
    queryFn: () => apiFetch<IPODetailData>(`/ipos/${slug}`),
  });

  const { data: prediction } = useQuery({
    queryKey: ["ipo-pred", slug, forecastStage],
    queryFn: () => apiFetch<PredictionResult>(`/predictions/${slug}?forecast_stage=${forecastStage}`),
    enabled: Boolean(ipo),
  });

  const { data: similarity } = useQuery({
    queryKey: ["ipo-sim", slug],
    queryFn: () => apiFetch<SimilarityResult>(`/similarity/${slug}`),
    enabled: Boolean(ipo),
  });

  const simMutation = useMutation({
    mutationFn: () =>
      apiFetch<{
        simulated_prediction: PredictionResult;
        delta_prob_positive: number | null;
        delta_expected_return_pct: number | null;
      }>("/predictions/simulate", {
        method: "POST",
        body: JSON.stringify({
          ipo_id: slug,
          forecast_stage: forecastStage,
          nifty_30d_return_pct: simNifty,
          india_vix: simVix,
          qib_x: simQib,
        }),
      }),
    onSuccess: (res) => setSimResult(res),
  });

  if (isLoading) {
    return (
      <div className="mx-auto max-w-[1440px] p-6 space-y-4">
        <div className="h-24 animate-pulse rounded-xl bg-white/5" />
        <div className="h-96 animate-pulse rounded-xl bg-white/5" />
      </div>
    );
  }

  if (!ipo) {
    return (
      <div className="mx-auto max-w-[1440px] p-10 text-center">
        <p className="text-sm text-[var(--text-secondary)]">IPO record not found or unavailable in current mode.</p>
        <Link href="/dashboard" className="mt-4 inline-block text-xs text-[#4F8CFF] underline">
          Return to Dashboard
        </Link>
      </div>
    );
  }

  const latestRatio = ipo.financial_ratios[ipo.financial_ratios.length - 1];
  const latestSub = ipo.subscription_snapshots[ipo.subscription_snapshots.length - 1];
  const hasRatioData = Boolean(latestRatio);
  const isLossMaking = hasRatioData && (latestRatio?.pe_ratio === null || latestRatio?.pe_ratio === undefined);
  const activePred = simResult?.simulated_prediction ?? prediction;

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-6 sm:px-6 space-y-8">
      {/* TOP BREADCRUMB + HEADER */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link href="/dashboard" className="rounded-lg border border-[var(--border-subtle)] p-2 hover:border-[#4F8CFF]">
            <ArrowLeft className="h-4 w-4" />
          </Link>
          {ipo.company.logo_url && (
            <img src={ipo.company.logo_url} alt={ipo.company.name} className="h-11 w-11 rounded-lg bg-white/10" />
          )}
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="font-heading text-2xl font-bold">{ipo.company.name}</h1>
              <span className="rounded-full bg-[#4F8CFF]/15 px-2.5 py-0.5 text-[11px] font-semibold uppercase text-[#4F8CFF]">
                {ipo.status}
              </span>
              {ipo.is_simulated_demo && (
                <span className="rounded-full bg-[#FFB547]/15 px-2.5 py-0.5 text-[11px] font-semibold text-[#FFB547]">
                  SIMULATED DEMO
                </span>
              )}
            </div>
            <p className="text-xs text-[var(--text-secondary)]">
              {ipo.company.industry} • {ipo.company.sector} • {ipo.exchange} ({ipo.board_type.toUpperCase()})
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setLanguage(language === "en" ? "hinglish" : "en")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 text-xs font-medium"
          >
            <Languages className="h-3.5 w-3.5 text-[#4F8CFF]" />
            Explanation: {language === "en" ? "English" : "Hinglish"}
          </button>
          <Link
            href="/allotment-calculator"
            className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 text-xs font-medium hover:border-[#00E5A0]"
          >
            <Calculator className="h-3.5 w-3.5 text-[#00E5A0]" />
            Allotment Calculator
          </Link>
        </div>
      </div>

      {/* SECTION C — AI PROBABILITY ENGINE & EXPLAINABLE AI */}
      <section className="surface-card rounded-xl p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--border-subtle)] pb-4 mb-5">
          <div>
            <h2 className="font-heading text-lg font-bold flex items-center gap-2">
              <TrendingUp className="h-5 w-5 text-[#00E5A0]" />
              Section C — AI Listing Probability Engine (Zero GMP)
            </h2>
            <p className="text-xs text-[var(--text-secondary)] mt-0.5">
              Snapshot-gated statistical estimate using fundamentals, peer valuation, macro regime, and disclosed demand up to selected stage.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {STAGES.map((st) => (
              <button
                key={st.id}
                type="button"
                onClick={() => {
                  setSimResult(null);
                  setForecastStage(st.id);
                }}
                className={`rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  forecastStage === st.id
                    ? "bg-[#4F8CFF] text-white"
                    : "border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {st.label}
              </button>
            ))}
          </div>
        </div>

        {!activePred ? (
          <div className="h-48 animate-pulse rounded-lg bg-white/5" />
        ) : activePred.is_restricted ? (
          <div className="rounded-lg border border-[#FFB547]/40 bg-[#FFB547]/10 p-6 text-center space-y-2">
            <Lock className="h-6 w-6 text-[#FFB547] mx-auto" />
            <div className="font-heading text-sm font-bold text-[#FFB547]">Private Research Mode Restricted</div>
            <p className="text-xs text-[var(--text-secondary)] max-w-xl mx-auto">{activePred.restriction_reason}</p>
          </div>
        ) : activePred.prob_positive === null ? (
          <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-6 text-center">
            <p className="text-sm font-medium text-[var(--text-primary)]">{activePred.summary_en}</p>
          </div>
        ) : (
          <div className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
              <div className="lg:col-span-4 surface-panel rounded-xl p-4">
                <ProbabilityGauge
                  probPositive={activePred.prob_positive}
                  probNegative={activePred.prob_negative ?? 0}
                  probFlat={activePred.prob_flat ?? 0}
                  expectedReturnPct={activePred.expected_return_pct}
                />
                <div className="mt-4 space-y-1.5 border-t border-[var(--border-subtle)] pt-3 text-[11px] text-[var(--text-secondary)]">
                  <div className="flex justify-between">
                    <span>80% Prediction Interval:</span>
                    <span className="font-mono-num text-[var(--text-primary)]">
                      {formatPct(activePred.interval_low_pct, true)} to {formatPct(activePred.interval_high_pct, true)}
                    </span>
                  </div>
                  <div className="flex justify-between">
                    <span>Model Uncertainty:</span>
                    <span className="font-mono-num uppercase text-[#FFB547]">{activePred.model_uncertainty}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Data Completeness:</span>
                    <span className="font-mono-num text-[var(--text-primary)]">{activePred.data_completeness_pct}%</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Model Version:</span>
                    <span className="font-mono-num text-[var(--text-primary)]">{activePred.model_version}</span>
                  </div>
                  <div className="flex justify-between">
                    <span>Forecast Timestamp:</span>
                    <span className="font-mono-num">{new Date(activePred.forecast_timestamp).toLocaleString("en-IN")}</span>
                  </div>
                </div>
              </div>

              <div className="lg:col-span-8 space-y-4">
                <div className="surface-panel rounded-xl p-4">
                  <div className="flex items-center justify-between mb-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                      8-Bin Estimated Listing Return Distribution (Sum = 100%)
                    </h3>
                    {simResult && (
                      <span className="rounded bg-[#FFB547]/15 px-2 py-0.5 text-[10px] font-semibold text-[#FFB547]">
                        HYPOTHETICAL SIMULATION ({simResult.delta_prob_positive !== null ? `${simResult.delta_prob_positive > 0 ? "+" : ""}${simResult.delta_prob_positive} pp` : ""})
                      </span>
                    )}
                  </div>
                  <ReturnDistributionChart bins={activePred.return_distribution_bins} />
                </div>

                <div className="surface-panel rounded-xl p-4">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)] mb-2">
                    Explainable AI Summary ({language === "en" ? "English" : "Hinglish"})
                  </h3>
                  <p className="text-xs leading-relaxed text-[var(--text-primary)]">
                    {language === "en" ? activePred.summary_en : activePred.summary_hinglish}
                  </p>
                  <p className="mt-2 text-[11px] text-[var(--text-secondary)] italic">{activePred.causation_notice}</p>
                </div>
              </div>
            </div>

            {/* SHAP CONTRIBUTIONS + MARKET SIMULATOR */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
              <div className="lg:col-span-7 surface-panel rounded-xl p-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)] mb-2">
                  SHAP / Local Feature Contributions
                </h3>
                <ShapContributionChart contributions={activePred.shap_contributions} />
                <div className="mt-3 grid grid-cols-1 sm:grid-cols-2 gap-2 text-[11px]">
                  {activePred.shap_contributions.slice(0, 4).map((sc) => (
                    <div key={sc.feature} className="rounded border border-[var(--border-subtle)] bg-[var(--bg-card)] p-2">
                      <div className={`font-semibold ${sc.direction === "positive" ? "text-[#00E5A0]" : "text-[#FF5263]"}`}>
                        {sc.display_name} ({sc.contribution > 0 ? "+" : ""}{sc.contribution})
                      </div>
                      <div className="text-[var(--text-secondary)] mt-0.5">
                        {language === "en" ? sc.explanation_en : sc.explanation_hinglish}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div className="lg:col-span-5 surface-panel rounded-xl p-4 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)] flex items-center gap-1.5">
                    <Sliders className="h-3.5 w-3.5 text-[#4F8CFF]" />
                    Market Condition Simulator
                  </h3>
                  {simResult && (
                    <button
                      type="button"
                      onClick={() => setSimResult(null)}
                      className="text-[11px] text-[#4F8CFF] hover:underline"
                    >
                      Reset to Actual
                    </button>
                  )}
                </div>
                <p className="text-[11px] text-[var(--text-secondary)]">
                  Explore hypothetical macro and institutional demand shifts to observe model sensitivity.
                </p>

                <div className="space-y-3 text-xs">
                  <div>
                    <div className="flex justify-between mb-1">
                      <span>Nifty 30-Day Return</span>
                      <span className="font-mono-num">{simNifty}%</span>
                    </div>
                    <input
                      type="range"
                      min={-12}
                      max={15}
                      step={0.5}
                      value={simNifty}
                      onChange={(e) => setSimNifty(Number(e.target.value))}
                      className="w-full accent-[#4F8CFF]"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between mb-1">
                      <span>India VIX</span>
                      <span className="font-mono-num">{simVix}</span>
                    </div>
                    <input
                      type="range"
                      min={10}
                      max={35}
                      step={0.5}
                      value={simVix}
                      onChange={(e) => setSimVix(Number(e.target.value))}
                      className="w-full accent-[#FFB547]"
                    />
                  </div>
                  <div>
                    <div className="flex justify-between mb-1">
                      <span>Hypothetical QIB Subscription</span>
                      <span className="font-mono-num">{simQib}x</span>
                    </div>
                    <input
                      type="range"
                      min={0.5}
                      max={120}
                      step={0.5}
                      value={simQib}
                      onChange={(e) => setSimQib(Number(e.target.value))}
                      className="w-full accent-[#00E5A0]"
                    />
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => simMutation.mutate()}
                  disabled={simMutation.isPending}
                  className="w-full rounded-lg bg-[#4F8CFF] py-2 text-xs font-semibold text-white hover:bg-[#3e7af0] transition-colors"
                >
                  {simMutation.isPending ? "Running Sensitivity..." : "Run Hypothetical Simulation"}
                </button>
              </div>
            </div>
          </div>
        )}
      </section>

      {/* SECTION A & B — COMPANY OVERVIEW & IPO DETAILS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section className="lg:col-span-7 surface-card rounded-xl p-6 space-y-4">
          <h2 className="font-heading text-lg font-bold">Section A — Company Overview & Business Model</h2>
          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{ipo.company.business_description}</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
            <div className="surface-panel rounded-lg p-3">
              <div className="text-[var(--text-secondary)]">Incorporation Date</div>
              <div className="mt-1 font-mono-num font-semibold">{formatDateShort(ipo.company.incorporation_date)}</div>
            </div>
            <div className="surface-panel rounded-lg p-3">
              <div className="text-[var(--text-secondary)]">Promoters</div>
              <div className="mt-1 font-semibold">{ipo.company.promoters.join(", ") || "Unavailable"}</div>
            </div>
          </div>
          <div>
            <h3 className="text-xs font-semibold uppercase text-[var(--text-secondary)] mb-1.5">Business Model</h3>
            <p className="text-xs text-[var(--text-primary)] leading-relaxed">{ipo.company.business_model}</p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
            <div>
              <h3 className="font-semibold text-[var(--text-secondary)] mb-1.5">Competitive Advantages</h3>
              <ul className="space-y-1 text-[var(--text-primary)]">
                {ipo.company.competitive_advantages.map((a) => (
                  <li key={a}>• {a}</li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="font-semibold text-[var(--text-secondary)] mb-1.5">Revenue Sources & Objects of Issue</h3>
              <ul className="space-y-1 text-[var(--text-primary)]">
                {ipo.company.revenue_sources.map((rs) => (
                  <li key={rs.segment}>• {rs.segment}: <span className="font-mono-num">{rs.share_pct}%</span></li>
                ))}
                {ipo.purpose_of_ipo.map((p) => (
                  <li key={p.object} className="text-[#4F8CFF]">• Use: {p.object} ({formatCrores(p.amount_cr)})</li>
                ))}
              </ul>
            </div>
          </div>
        </section>

        <section className="lg:col-span-5 surface-card rounded-xl p-6 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-lg font-bold">Section B — IPO Issue Details</h2>
            {ipo.rhp_url && (
              <Link href={ipo.rhp_url} className="inline-flex items-center gap-1 text-xs text-[#4F8CFF] hover:underline">
                <FileText className="h-3.5 w-3.5" /> RHP Docs
              </Link>
            )}
          </div>
          <div className="grid grid-cols-2 gap-2.5 text-xs">
            {[
              ["Price Band", `₹${ipo.price_band_low ?? "—"} – ₹${ipo.price_band_high ?? "—"}`],
              ["Face Value", ipo.face_value ? `₹${ipo.face_value}` : "—"],
              ["Lot Size", ipo.lot_size ? `${ipo.lot_size} Shares` : "—"],
              ["Min Investment", formatINR(ipo.min_investment)],
              ["Total Issue Size", formatCrores(ipo.total_issue_size_cr)],
              ["Fresh Issue / OFS", `${formatCrores(ipo.fresh_issue_cr)} / ${formatCrores(ipo.ofs_cr)}`],
              ["Promoter Pre / Post", `${ipo.promoter_holding_pre_pct ?? "—"}% → ${ipo.promoter_holding_post_pct ?? "—"}%`],
              ["Registrar", ipo.registrar ?? "Unavailable"],
            ].map(([k, v]) => (
              <div key={String(k)} className="surface-panel rounded-lg p-2.5">
                <div className="text-[10px] text-[var(--text-secondary)]">{k}</div>
                <div className="mt-0.5 font-mono-num font-semibold text-[var(--text-primary)] truncate">{v}</div>
              </div>
            ))}
          </div>
          <div className="surface-panel rounded-lg p-3 text-xs space-y-1">
            <div className="flex items-center gap-1.5 font-semibold text-[#4F8CFF] mb-1">
              <Calendar className="h-3.5 w-3.5" /> Important Dates
            </div>
            <div className="grid grid-cols-2 gap-1 font-mono-num text-[11px]">
              <div>Open: {formatDateShort(ipo.dates?.open_date)}</div>
              <div>Close: {formatDateShort(ipo.dates?.close_date)}</div>
              <div>Allotment: {formatDateShort(ipo.dates?.allotment_date)}</div>
              <div>Listing: {formatDateShort(ipo.dates?.listing_date)}</div>
            </div>
          </div>
          <div className="text-[11px] text-[var(--text-secondary)]">
            Lead Managers: <span className="text-[var(--text-primary)]">{ipo.lead_managers.join(", ") || "Unavailable"}</span>
          </div>
        </section>
      </div>

      {/* SECTION D — 3-YEAR FINANCIAL ANALYSIS */}
      <section className="surface-card rounded-xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-heading text-lg font-bold">Section D — 3-Year Restated Financial Analysis</h2>
          <span className="text-[11px] text-[var(--text-secondary)]">
            Source: {ipo.financial_statements[0]?.source ?? "Pending RHP Extraction"} • Units: ₹ Crores
          </span>
        </div>

        {ipo.financial_statements.length === 0 ? (
          <div className="surface-panel rounded-lg p-6 text-center text-xs text-[var(--text-secondary)]">
            Restated 3-year financial statements have not yet been extracted from the official RHP for this IPO.{" "}
            <Link href="/rhp-analyzer" className="text-[#4F8CFF] underline">
              Upload the official RHP PDF in AI RHP Analyzer
            </Link>{" "}
            to extract financials and risk disclosures.
          </div>
        ) : (
          <>
            <FinancialTrendsChart statements={ipo.financial_statements} />

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs font-mono-num">
            <thead className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
              <tr>
                <th className="py-2 pr-4">Fiscal Year</th>
                <th className="py-2 pr-4">Revenue</th>
                <th className="py-2 pr-4">Rev Growth</th>
                <th className="py-2 pr-4">EBITDA (Margin)</th>
                <th className="py-2 pr-4">PAT (Margin)</th>
                <th className="py-2 pr-4">Assets / Liab</th>
                <th className="py-2 pr-4">Debt / Net Worth</th>
                <th className="py-2 pr-4">OCF / FCF</th>
                <th className="py-2">EPS</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {ipo.financial_statements.map((fs) => (
                <tr key={fs.fiscal_year}>
                  <td className="py-2.5 pr-4 font-bold">{fs.fiscal_year}</td>
                  <td className="py-2.5 pr-4">{formatCrores(fs.revenue)}</td>
                  <td className="py-2.5 pr-4 text-[#00E5A0]">{formatPct(fs.revenue_growth_pct, true)}</td>
                  <td className="py-2.5 pr-4">{formatCrores(fs.ebitda)} ({formatPct(fs.ebitda_margin_pct)})</td>
                  <td className={`py-2.5 pr-4 ${(fs.pat ?? 0) < 0 ? "text-[#FF5263]" : ""}`}>
                    {formatCrores(fs.pat)} ({formatPct(fs.pat_margin_pct)})
                  </td>
                  <td className="py-2.5 pr-4">{formatCrores(fs.total_assets)} / {formatCrores(fs.total_liabilities)}</td>
                  <td className="py-2.5 pr-4">{formatCrores(fs.total_debt)} / {formatCrores(fs.net_worth)}</td>
                  <td className="py-2.5 pr-4">{formatCrores(fs.operating_cash_flow)} / {formatCrores(fs.free_cash_flow)}</td>
                  <td className="py-2.5">₹{fs.eps ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
          </>
        )}

        {latestRatio && (
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 text-xs pt-2">
            {[
              ["Debt / Equity", latestRatio.debt_to_equity?.toFixed(2) ?? "—"],
              ["ROE", formatPct(latestRatio.roe_pct)],
              ["ROCE", formatPct(latestRatio.roce_pct)],
              ["3Y Revenue CAGR", formatPct(latestRatio.revenue_cagr_3y_pct)],
              ["OCF / PAT", latestRatio.ocf_to_pat_ratio?.toFixed(2) ?? "N/A"],
            ].map(([k, v]) => (
              <div key={String(k)} className="surface-panel rounded-lg p-3">
                <div className="text-[10px] text-[var(--text-secondary)]">{k}</div>
                <div className="mt-1 font-mono-num text-sm font-bold">{v}</div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* SECTION E & F — VALUATION & SUBSCRIPTION ANALYSIS */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="surface-card rounded-xl p-6 space-y-4">
          <h2 className="font-heading text-lg font-bold">Section E — Peer Valuation Analysis</h2>
          {!hasRatioData ? (
            <div className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-3 text-xs text-[var(--text-secondary)]">
              IPO valuation ratios (P/E, P/B, EV/EBITDA) are pending RHP financial extraction.
            </div>
          ) : isLossMaking ? (
            <div className="rounded-lg border border-[#FFB547]/40 bg-[#FFB547]/10 p-3 text-xs text-[#FFB547]">
              <strong>Loss-Making Issuer Notice:</strong> Trailing PAT is negative; P/E ratio is non-meaningful and omitted. Evaluate EV/Sales, P/B, and cash burn trajectory instead.
            </div>
          ) : (
            <div className="grid grid-cols-4 gap-2.5 text-xs">
              <div className="surface-panel rounded-lg p-2.5">
                <div className="text-[10px] text-[var(--text-secondary)]">IPO P/E</div>
                <div className="font-mono-num text-sm font-bold text-[#00E5A0]">{latestRatio?.pe_ratio?.toFixed(1)}x</div>
              </div>
              <div className="surface-panel rounded-lg p-2.5">
                <div className="text-[10px] text-[var(--text-secondary)]">Peer Median P/E</div>
                <div className="font-mono-num text-sm font-bold">{latestRatio?.peer_median_pe?.toFixed(1) ?? "—"}x</div>
              </div>
              <div className="surface-panel rounded-lg p-2.5">
                <div className="text-[10px] text-[var(--text-secondary)]">P/B Ratio</div>
                <div className="font-mono-num text-sm font-bold">{latestRatio?.pb_ratio?.toFixed(1) ?? "—"}x</div>
              </div>
              <div className="surface-panel rounded-lg p-2.5">
                <div className="text-[10px] text-[var(--text-secondary)]">EV / EBITDA</div>
                <div className="font-mono-num text-sm font-bold">{latestRatio?.ev_ebitda?.toFixed(1) ?? "—"}x</div>
              </div>
            </div>
          )}

          {ipo.company.major_competitors.length === 0 ? (
            <div className="surface-panel rounded-lg p-4 text-xs text-[var(--text-secondary)]">
              Peer comparison multiples are pending RHP peer-benchmark extraction.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-mono-num">
                <thead className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
                  <tr>
                    <th className="py-2">Peer Company</th>
                    <th className="py-2">P/E</th>
                    <th className="py-2">P/B</th>
                    <th className="py-2">EV/EBITDA</th>
                    <th className="py-2">Rev Gr.</th>
                    <th className="py-2">MCap</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {ipo.company.major_competitors.map((peer) => (
                    <tr key={peer.name}>
                      <td className="py-2 font-sans font-medium">{peer.name}</td>
                      <td className="py-2">{peer.pe_ratio ? `${peer.pe_ratio}x` : "—"}</td>
                      <td className="py-2">{peer.pb_ratio ? `${peer.pb_ratio}x` : "—"}</td>
                      <td className="py-2">{peer.ev_ebitda ? `${peer.ev_ebitda}x` : "—"}</td>
                      <td className="py-2">{formatPct(peer.rev_growth_pct)}</td>
                      <td className="py-2">{formatCrores(peer.mcap_cr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <p className="text-[11px] text-[var(--text-secondary)]">
            Limitation: Listed peers may differ in scale, product mix, and balance sheet leverage.
          </p>
        </section>

        <section className="surface-card rounded-xl p-6 space-y-4">
          <h2 className="font-heading text-lg font-bold">Section F — Subscription Momentum</h2>
          {ipo.subscription_snapshots.length === 0 ? (
            <div className="surface-panel rounded-lg p-6 text-center text-xs text-[var(--text-secondary)]">
              Subscription bidding has not yet opened for this IPO.
            </div>
          ) : (
            <>
              <div className="grid grid-cols-4 gap-2.5 text-xs">
                <div className="surface-panel rounded-lg p-2.5">
                  <div className="text-[10px] text-[var(--text-secondary)]">QIB</div>
                  <div className="font-mono-num text-sm font-bold text-[#00E5A0]">{formatMultiple(latestSub?.qib_x)}</div>
                </div>
                <div className="surface-panel rounded-lg p-2.5">
                  <div className="text-[10px] text-[var(--text-secondary)]">NII</div>
                  <div className="font-mono-num text-sm font-bold text-[#4F8CFF]">{formatMultiple(latestSub?.nii_x)}</div>
                </div>
                <div className="surface-panel rounded-lg p-2.5">
                  <div className="text-[10px] text-[var(--text-secondary)]">Retail</div>
                  <div className="font-mono-num text-sm font-bold text-[#FFB547]">{formatMultiple(latestSub?.retail_x)}</div>
                </div>
                <div className="surface-panel rounded-lg p-2.5">
                  <div className="text-[10px] text-[var(--text-secondary)]">Total</div>
                  <div className="font-mono-num text-sm font-bold">{formatMultiple(latestSub?.total_x)}</div>
                </div>
              </div>
              <SubscriptionMomentumChart snapshots={ipo.subscription_snapshots} />
            </>
          )}
        </section>
      </div>

      {/* SECTION G — EVIDENCE-BACKED RISK ANALYSIS */}
      <section className="surface-card rounded-xl p-6 space-y-4">
        <h2 className="font-heading text-lg font-bold flex items-center gap-2">
          <AlertTriangle className="h-5 w-5 text-[#FF5263]" />
          Section G — Financial Red Flags & Risk Analysis
        </h2>
        {ipo.risk_factors.length === 0 ? (
          <div className="surface-panel rounded-lg p-5 text-xs text-[var(--text-secondary)]">
            No RHP risk factors extracted yet. Upload the official prospectus PDF in the{" "}
            <Link href="/rhp-analyzer" className="text-[#4F8CFF] underline">AI RHP Analyzer</Link>{" "}
            to automatically detect red flags with page-level citations.
          </div>
        ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {ipo.risk_factors.map((rf) => (
            <div key={rf.id} className="surface-panel rounded-xl p-4 space-y-2 border-l-4 border-l-[#FF5263]">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-bold text-[var(--text-primary)]">{rf.title}</span>
                <span className="rounded bg-[#FF5263]/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#FF5263]">
                  {rf.severity}
                </span>
              </div>
              <p className="text-xs text-[var(--text-secondary)] leading-relaxed">
                {language === "hinglish" && rf.explanation_hinglish ? rf.explanation_hinglish : rf.explanation_en}
              </p>
              <div className="rounded bg-[var(--bg-card)] p-2 text-[11px] text-[var(--text-secondary)]">
                <strong className="text-[var(--text-primary)]">Evidence:</strong> &ldquo;{rf.evidence_text}&rdquo;
                <div className="mt-1 text-[10px] text-[#4F8CFF]">Source: {rf.source_reference}</div>
              </div>
            </div>
          ))}
        </div>
        )}
      </section>

      {/* HISTORICAL IPO SIMILARITY ENGINE */}
      <section className="surface-card rounded-xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-heading text-lg font-bold flex items-center gap-2">
            <History className="h-5 w-5 text-[#4F8CFF]" />
            Historical IPO Similarity Engine
          </h2>
          {similarity && (
            <span className="text-xs font-mono-num text-[var(--text-secondary)]">
              {similarity.comparable_count} Nearest Comparables • Positive Rate:{" "}
              <strong className="text-[#00E5A0]">{formatPct(similarity.historical_positive_rate_pct)}</strong> • Median Return:{" "}
              <strong className="text-[#4F8CFF]">{formatPct(similarity.median_listing_return_pct, true)}</strong>
            </span>
          )}
        </div>

        {similarity && similarity.comparables.length > 0 && (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="surface-panel rounded-lg p-3">
                <div className="text-[10px] text-[var(--text-secondary)]">Average Listing Return</div>
                <div className="font-mono-num text-sm font-bold">{formatPct(similarity.average_listing_return_pct, true)}</div>
              </div>
              <div className="surface-panel rounded-lg p-3">
                <div className="text-[10px] text-[var(--text-secondary)]">Median Listing Return</div>
                <div className="font-mono-num text-sm font-bold">{formatPct(similarity.median_listing_return_pct, true)}</div>
              </div>
              <div className="surface-panel rounded-lg p-3">
                <div className="text-[10px] text-[var(--text-secondary)]">Best Historical Outcome</div>
                <div className="font-mono-num text-sm font-bold text-[#00E5A0]">{formatPct(similarity.best_historical_return_pct, true)}</div>
              </div>
              <div className="surface-panel rounded-lg p-3">
                <div className="text-[10px] text-[var(--text-secondary)]">Worst Historical Outcome</div>
                <div className="font-mono-num text-sm font-bold text-[#FF5263]">{formatPct(similarity.worst_historical_return_pct, true)}</div>
              </div>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
                  <tr>
                    <th className="py-2">Comparable IPO</th>
                    <th className="py-2">Listing Date</th>
                    <th className="py-2">Issue Size</th>
                    <th className="py-2">QIB (x)</th>
                    <th className="py-2">Listing Return</th>
                    <th className="py-2">Similarity</th>
                    <th className="py-2">Selection Rationale</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--border-subtle)]">
                  {similarity.comparables.map((c) => (
                    <tr key={c.ipo_id}>
                      <td className="py-2 font-medium">{c.company_name}</td>
                      <td className="py-2 font-mono-num">{c.listing_date}</td>
                      <td className="py-2 font-mono-num">{formatCrores(c.issue_size_cr)}</td>
                      <td className="py-2 font-mono-num">{formatMultiple(c.qib_x)}</td>
                      <td className={`py-2 font-mono-num font-bold ${c.listing_open_return_pct >= 0 ? "text-[#00E5A0]" : "text-[#FF5263]"}`}>
                        {formatPct(c.listing_open_return_pct, true)}
                      </td>
                      <td className="py-2 font-mono-num text-[#4F8CFF]">{c.similarity_score}%</td>
                      <td className="py-2 text-[var(--text-secondary)]">{c.matching_reasons.join("; ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center gap-1.5 text-[11px] text-[var(--text-secondary)]">
              <Info className="h-3.5 w-3.5 shrink-0" />
              {similarity.disclaimer}
            </div>
          </>
        )}
      </section>

      <GeminiResearchAssistant ipoName={ipo.company.name} />
    </div>
  );
}
