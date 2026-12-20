"use client";

import React, { useState } from "react";
import { AlertTriangle, Building2, ShieldAlert, Sparkles } from "lucide-react";
import { ProbabilityGauge } from "@/components/charts/ProbabilityGauge";
import { ReturnDistributionChart } from "@/components/charts/ReturnDistributionChart";

const SIMULATED_SCENARIOS = [
  {
    id: "vayuvega",
    name: "Vayuvega Aerospace Systems Ltd (Simulated)",
    industry: "Aerospace & Defence Electronics",
    issuePrice: "₹462 – ₹486",
    subscription: "11.94x (Day 2 EOD • QIB 14.60x)",
    financialStrength: "84 / 100",
    historicalComp: "7 comparable listings • 71% positive",
    probPos: 78.0,
    probNeg: 19.0,
    probFlat: 3.0,
    expectedReturn: 16.4,
    risks: ["Top 3 clients = 68% revenue", "118-day receivable cycle"],
    bins: [
      { label: "Loss > 10%", probability_pct: 4.5 },
      { label: "Loss 5% to 10%", probability_pct: 6.2 },
      { label: "Loss 0% to 5%", probability_pct: 8.3 },
      { label: "Flat (0%)", probability_pct: 3.0 },
      { label: "Gain 0% to 5%", probability_pct: 11.0 },
      { label: "Gain 5% to 10%", probability_pct: 16.5 },
      { label: "Gain 10% to 20%", probability_pct: 27.5 },
      { label: "Gain > 20%", probability_pct: 23.0 },
    ],
  },
  {
    id: "deccan",
    name: "Deccan AgriBiotech Ltd (Simulated)",
    industry: "Crop Protection & Bio-Stimulants",
    issuePrice: "₹175 – ₹185",
    subscription: "2.14x (Final • QIB 1.65x)",
    financialStrength: "52 / 100",
    historicalComp: "6 comparable listings • 33% positive",
    probPos: 34.0,
    probNeg: 61.0,
    probFlat: 5.0,
    expectedReturn: -4.8,
    risks: ["Debt-to-Equity 1.04x", "PAT declined FY23 → FY25"],
    bins: [
      { label: "Loss > 10%", probability_pct: 21.0 },
      { label: "Loss 5% to 10%", probability_pct: 22.0 },
      { label: "Loss 0% to 5%", probability_pct: 18.0 },
      { label: "Flat (0%)", probability_pct: 5.0 },
      { label: "Gain 0% to 5%", probability_pct: 15.0 },
      { label: "Gain 5% to 10%", probability_pct: 10.0 },
      { label: "Gain 10% to 20%", probability_pct: 6.0 },
      { label: "Gain > 20%", probability_pct: 3.0 },
    ],
  },
];

export function SimulatedHeroCard() {
  const [idx, setIdx] = useState(0);
  const s = SIMULATED_SCENARIOS[idx];

  return (
    <div className="surface-card rounded-xl p-5 shadow-2xl">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
        <span className="inline-flex items-center gap-1.5 rounded bg-[#FFB547]/15 px-2.5 py-1 text-[11px] font-semibold text-[#FFB547]">
          <Sparkles className="h-3.5 w-3.5" />
          SIMULATED DATA — INTERACTIVE DEMO CARD
        </span>
        <div className="flex gap-1.5">
          {SIMULATED_SCENARIOS.map((item, i) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setIdx(i)}
              className={`rounded px-2.5 py-1 text-[11px] font-medium transition-colors ${
                idx === i
                  ? "bg-[#4F8CFF] text-white"
                  : "border border-[var(--border-subtle)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              Case {i + 1}
            </button>
          ))}
        </div>
      </div>

      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-lg bg-[#4F8CFF]/15 border border-[#4F8CFF]/30">
            <Building2 className="h-5 w-5 text-[#4F8CFF]" />
          </div>
          <div>
            <h3 className="font-heading text-base font-bold text-[var(--text-primary)]">{s.name}</h3>
            <p className="text-xs text-[var(--text-secondary)]">{s.industry}</p>
          </div>
        </div>
        <span className="rounded border border-[var(--border-subtle)] px-2 py-0.5 font-mono-num text-xs text-[var(--text-primary)]">
          {s.issuePrice}
        </span>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2.5 text-xs">
        <div className="rounded-lg bg-[var(--bg-secondary)] p-2.5 border border-[var(--border-subtle)]">
          <div className="text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Subscription Status</div>
          <div className="mt-1 font-mono-num font-semibold text-[var(--text-primary)]">{s.subscription}</div>
        </div>
        <div className="rounded-lg bg-[var(--bg-secondary)] p-2.5 border border-[var(--border-subtle)]">
          <div className="text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Financial Strength</div>
          <div className="mt-1 font-mono-num font-semibold text-[#00E5A0]">{s.financialStrength}</div>
        </div>
        <div className="col-span-2 rounded-lg bg-[var(--bg-secondary)] p-2.5 border border-[var(--border-subtle)]">
          <div className="text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">Historical Comparison</div>
          <div className="mt-1 font-mono-num text-[var(--text-primary)]">{s.historicalComp}</div>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-4 items-center">
        <ProbabilityGauge
          probPositive={s.probPos}
          probNegative={s.probNeg}
          probFlat={s.probFlat}
          expectedReturnPct={s.expectedReturn}
        />
        <div>
          <div className="text-[11px] font-medium text-[var(--text-secondary)] mb-1">
            Simulated 8-Bin Listing Return Distribution (Sum = 100%)
          </div>
          <ReturnDistributionChart bins={s.bins} />
        </div>
      </div>

      <div className="mt-3 rounded-lg bg-[#FF5263]/10 border border-[#FF5263]/25 p-3">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-[#FF5263] mb-1">
          <AlertTriangle className="h-3.5 w-3.5" />
          Simulated Risk Indicators (No GMP Used)
        </div>
        <ul className="space-y-1 text-[11px] text-[var(--text-secondary)]">
          {s.risks.map((r) => (
            <li key={r}>• {r}</li>
          ))}
        </ul>
      </div>

      <div className="mt-3 flex items-center gap-1.5 text-[10px] text-[var(--text-secondary)]">
        <ShieldAlert className="h-3.5 w-3.5 text-[#FFB547] shrink-0" />
        Illustrative simulated values only. Not investment advice or a guaranteed outcome.
      </div>
    </div>
  );
}
