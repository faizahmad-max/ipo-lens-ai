"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart2, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { CalibrationChart } from "@/components/charts/CalibrationChart";
import { EChartWrapper } from "@/components/charts/EChartWrapper";
import { formatPct } from "@/lib/formatters";

interface ModelPerfResponse {
  available: boolean;
  version_tag?: string;
  board_scope?: string;
  dataset_type?: string;
  selected_stage?: string;
  available_stages?: string[];
  distinction_notice?: string;
  backtest?: {
    winning_model: string;
    ensemble_adopted: boolean;
    sample_size_total: number;
    sample_size_unseen_test: number;
    quantile_metrics: { mae_return_pct: number; interval_coverage_80pct: number };
    baseline_comparison: {
      baseline_brier: number;
      winning_brier: number;
      brier_improvement: number;
      baseline_roc_auc: number;
      winning_roc_auc: number;
    };
    models: Record<
      string,
      {
        sample_size: number;
        brier_score: number;
        log_loss: number;
        roc_auc: number;
        precision: number;
        recall: number;
        f1_score: number;
        calibration_bins: Array<{ predicted_prob_mean: number; observed_positive_rate: number }>;
      }
    >;
    yearly_performance: Array<{ year: string; count: number; actual_positive_rate: number; mean_pred_prob: number; brier_score: number }>;
    sector_performance: Array<{ sector: string; count: number; actual_positive_rate: number; mean_pred_prob: number }>;
    probability_bucket_analysis: Array<{ bucket: string; count: number; predicted_avg_pct: number; actual_positive_pct: number }>;
    data_drift: { drifted_feature_count: number; top_drifted_features: Array<{ feature: string; standardized_shift: number }> };
    historical_records: Array<{
      company_name: string;
      slug: string;
      sector: string;
      listing_date: string;
      issue_price: number;
      actual_listing_open_price: number;
      actual_listing_return_pct: number;
      predicted_prob_positive_pct: number;
      predicted_interval_low_pct: number;
      predicted_expected_return_pct: number;
      predicted_interval_high_pct: number;
      prediction_error_pct: number;
      evaluation_type: string;
    }>;
  };
  live_forward_records?: Array<{
    ipo_name: string;
    forecast_timestamp: string;
    forecast_stage: string;
    predicted_prob_positive: number | null;
    actual_listing_open_price: number;
    actual_listing_return_pct: number;
    prediction_error_pct: number | null;
  }>;
}

export default function ModelPerformancePage() {
  const [stage, setStage] = useState("after_close");

  const { data, isLoading } = useQuery({
    queryKey: ["model-performance", stage],
    queryFn: () => apiFetch<ModelPerfResponse>(`/model-performance?stage=${stage}`),
  });

  if (isLoading) {
    return <div className="mx-auto max-w-[1440px] p-8"><div className="h-96 animate-pulse rounded-xl bg-white/5" /></div>;
  }

  if (!data?.available || !data.backtest) {
    return (
      <div className="mx-auto max-w-[1440px] p-8 text-center text-sm text-[var(--text-secondary)]">
        Insufficient historical evidence or trained backtest artifact unavailable.
      </div>
    );
  }

  const bt = data.backtest;
  const winner = bt.models[bt.winning_model];

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
            <BarChart2 className="h-6 w-6 text-[#00E5A0]" />
            Model Performance & Chronological Backtesting
          </h1>
          <p className="text-xs text-[var(--text-secondary)] mt-1">
            Version: <span className="font-mono-num text-[var(--text-primary)]">{data.version_tag}</span> • Dataset:{" "}
            <span className="text-[#FFB547] uppercase">{data.dataset_type}</span> • Zero GMP Used
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5">
          {(data.available_stages ?? ["before_open", "day_1_eod", "day_2_eod", "after_close"]).map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStage(st)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
                stage === st ? "bg-[#4F8CFF] text-white" : "surface-card text-[var(--text-secondary)]"
              }`}
            >
              {st.replace("_", " ")}
            </button>
          ))}
        </div>
      </div>

      <div className="rounded-lg border border-[#4F8CFF]/30 bg-[#4F8CFF]/10 p-3.5 text-xs text-[var(--text-secondary)] flex items-start gap-2.5">
        <ShieldCheck className="h-4 w-4 text-[#4F8CFF] shrink-0 mt-0.5" />
        <span>{data.distinction_notice}</span>
      </div>

      {/* KPI ROW */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
        <div className="surface-card rounded-xl p-4">
          <div className="text-[var(--text-secondary)]">Winning Model</div>
          <div className="mt-1 font-mono-num text-base font-bold text-[#00E5A0] uppercase">{bt.winning_model}</div>
        </div>
        <div className="surface-card rounded-xl p-4">
          <div className="text-[var(--text-secondary)]">Unseen Test Sample</div>
          <div className="mt-1 font-mono-num text-base font-bold">{bt.sample_size_unseen_test} / {bt.sample_size_total}</div>
        </div>
        <div className="surface-card rounded-xl p-4">
          <div className="text-[var(--text-secondary)]">Brier vs Baseline</div>
          <div className="mt-1 font-mono-num text-base font-bold">
            {bt.baseline_comparison.winning_brier} <span className="text-[11px] text-[#00E5A0]">(base {bt.baseline_comparison.baseline_brier.toFixed(4)})</span>
          </div>
        </div>
        <div className="surface-card rounded-xl p-4">
          <div className="text-[var(--text-secondary)]">ROC-AUC (Unseen)</div>
          <div className="mt-1 font-mono-num text-base font-bold text-[#4F8CFF]">{winner?.roc_auc}</div>
        </div>
        <div className="surface-card rounded-xl p-4">
          <div className="text-[var(--text-secondary)]">Quantile MAE / 80% Cov.</div>
          <div className="mt-1 font-mono-num text-base font-bold">
            {bt.quantile_metrics.mae_return_pct}% / {bt.quantile_metrics.interval_coverage_80pct}%
          </div>
        </div>
      </div>

      {/* MODEL COMPARISON TABLE */}
      <div className="surface-card rounded-xl p-5 overflow-x-auto">
        <h2 className="font-heading text-base font-bold mb-3">Candidate Model Comparison (Walk-Forward Unseen Folds)</h2>
        <table className="w-full text-left text-xs font-mono-num">
          <thead className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
            <tr>
              <th className="py-2 pr-4">Model</th>
              <th className="py-2 pr-4">Brier Score ↓</th>
              <th className="py-2 pr-4">Log Loss ↓</th>
              <th className="py-2 pr-4">ROC-AUC ↑</th>
              <th className="py-2 pr-4">Precision</th>
              <th className="py-2 pr-4">Recall</th>
              <th className="py-2">F1 Score</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {Object.entries(bt.models).map(([name, m]) => (
              <tr key={name} className={name === bt.winning_model ? "bg-[#00E5A0]/5" : ""}>
                <td className="py-2.5 pr-4 font-sans font-semibold uppercase">
                  {name.replace("_", " ")}{" "}
                  {name === bt.winning_model && <span className="ml-1 text-[10px] text-[#00E5A0]">(Selected)</span>}
                </td>
                <td className="py-2.5 pr-4">{m.brier_score}</td>
                <td className="py-2.5 pr-4">{m.log_loss}</td>
                <td className="py-2.5 pr-4">{m.roc_auc}</td>
                <td className="py-2.5 pr-4">{m.precision}</td>
                <td className="py-2.5 pr-4">{m.recall}</td>
                <td className="py-2.5">{m.f1_score}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* CALIBRATION + BUCKET + YEARLY CHARTS */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="surface-card rounded-xl p-5">
          <h2 className="font-heading text-base font-bold mb-2">Probability Calibration Curve</h2>
          {winner && <CalibrationChart bins={winner.calibration_bins} />}
        </div>

        <div className="surface-card rounded-xl p-5">
          <h2 className="font-heading text-base font-bold mb-2">Probability Bucket Analysis</h2>
          <EChartWrapper
            height={260}
            option={{
              tooltip: { trigger: "axis" },
              legend: { data: ["Predicted Avg %", "Actual Positive %"], textStyle: { color: "#94A3B8", fontSize: 11 } },
              grid: { left: 40, right: 20, top: 36, bottom: 28 },
              xAxis: { type: "category", data: bt.probability_bucket_analysis.map((b) => b.bucket), axisLabel: { color: "#94A3B8", fontSize: 11 } },
              yAxis: { type: "value", axisLabel: { color: "#94A3B8", fontSize: 10, formatter: "{value}%" }, splitLine: { lineStyle: { color: "rgba(148,163,184,0.08)" } } },
              series: [
                { name: "Predicted Avg %", type: "bar", data: bt.probability_bucket_analysis.map((b) => b.predicted_avg_pct), itemStyle: { color: "#4F8CFF" } },
                { name: "Actual Positive %", type: "bar", data: bt.probability_bucket_analysis.map((b) => b.actual_positive_pct), itemStyle: { color: "#00E5A0" } },
              ],
            }}
          />
        </div>
      </div>

      {/* YEARLY & SECTOR BREAKDOWN + DRIFT */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="surface-card rounded-xl p-5">
          <h3 className="font-heading text-sm font-bold mb-3">Yearly Chronological Accuracy</h3>
          <div className="space-y-2 text-xs font-mono-num">
            {bt.yearly_performance.map((y) => (
              <div key={y.year} className="flex justify-between surface-panel rounded p-2">
                <span>{y.year} (n={y.count})</span>
                <span>Act {(y.actual_positive_rate * 100).toFixed(0)}% • Brier {y.brier_score}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="surface-card rounded-xl p-5">
          <h3 className="font-heading text-sm font-bold mb-3">Sector Breakdown</h3>
          <div className="space-y-2 text-xs font-mono-num">
            {bt.sector_performance.map((s) => (
              <div key={s.sector} className="flex justify-between surface-panel rounded p-2">
                <span className="font-sans">{s.sector} (n={s.count})</span>
                <span className="text-[#00E5A0]">{(s.actual_positive_rate * 100).toFixed(0)}% pos</span>
              </div>
            ))}
          </div>
        </div>
        <div className="surface-card rounded-xl p-5">
          <h3 className="font-heading text-sm font-bold mb-3">Data Drift Monitor</h3>
          <p className="text-xs text-[var(--text-secondary)] mb-3">
            Drifted features (&ge; 0.5 SD shift): <strong className="text-[#FFB547]">{bt.data_drift.drifted_feature_count}</strong>
          </p>
          <div className="space-y-1.5 text-xs font-mono-num">
            {bt.data_drift.top_drifted_features.map((d) => (
              <div key={d.feature} className="flex justify-between surface-panel rounded p-2">
                <span>{d.feature}</span>
                <span className="text-[#FFB547]">{d.standardized_shift}σ</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* TRANSPARENT FORECAST LEDGER */}
      <section id="ledger" className="surface-card rounded-xl p-5 overflow-x-auto">
        <div className="flex items-center justify-between mb-3">
          <h2 className="font-heading text-base font-bold">Backtested Historical Forecast Ledger (Includes Wins & Misses)</h2>
          <span className="text-[11px] text-[var(--text-secondary)]">
            Live Forward-Tested Records: {data.live_forward_records?.length ?? 0}
          </span>
        </div>
        <table className="w-full text-left text-xs whitespace-nowrap font-mono-num">
          <thead className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
            <tr>
              <th className="py-2 pr-3">IPO Name</th>
              <th className="py-2 pr-3">Listing Date</th>
              <th className="py-2 pr-3">Pred Prob (+)</th>
              <th className="py-2 pr-3">Pred Interval</th>
              <th className="py-2 pr-3">Issue → Open</th>
              <th className="py-2 pr-3">Actual Return</th>
              <th className="py-2">Error (pp)</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {bt.historical_records.slice(0, 25).map((r) => (
              <tr key={r.slug}>
                <td className="py-2 pr-3 font-sans font-medium">{r.company_name}</td>
                <td className="py-2 pr-3">{r.listing_date}</td>
                <td className="py-2 pr-3 text-[#4F8CFF]">{r.predicted_prob_positive_pct}%</td>
                <td className="py-2 pr-3">
                  {formatPct(r.predicted_interval_low_pct, true)} to {formatPct(r.predicted_interval_high_pct, true)}
                </td>
                <td className="py-2 pr-3">₹{r.issue_price} → ₹{r.actual_listing_open_price}</td>
                <td className={`py-2 pr-3 font-bold ${r.actual_listing_return_pct >= 0 ? "text-[#00E5A0]" : "text-[#FF5263]"}`}>
                  {formatPct(r.actual_listing_return_pct, true)}
                </td>
                <td className="py-2">{r.prediction_error_pct > 0 ? "+" : ""}{r.prediction_error_pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
