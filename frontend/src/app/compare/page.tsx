"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { GitCompare } from "lucide-react";
import { apiFetch, IPOListItem } from "@/lib/api";
import { formatCrores, formatINR, formatMultiple, formatPct } from "@/lib/formatters";

interface CompareDetail {
  id: string;
  slug: string;
  board_type: string;
  status: string;
  price_band_low: number | null;
  price_band_high: number | null;
  lot_size: number | null;
  min_investment: number | null;
  total_issue_size_cr: number | null;
  fresh_issue_cr: number | null;
  ofs_cr: number | null;
  financial_strength_score: number | null;
  valuation_indicator: string | null;
  risk_level: string | null;
  company: { name: string; industry: string; sector: string };
  financial_ratios: Array<{
    pe_ratio: number | null;
    peer_median_pe: number | null;
    debt_to_equity: number | null;
    roe_pct: number | null;
    roce_pct: number | null;
    revenue_cagr_3y_pct: number | null;
  }>;
  subscription_snapshots: Array<{ qib_x: number; nii_x: number; retail_x: number; total_x: number }>;
}

function CompareContent() {
  const searchParams = useSearchParams();
  const initial = searchParams.get("slugs")?.split(",").filter(Boolean).slice(0, 4) ?? [];
  const [selected, setSelected] = useState<string[]>(initial);

  const { data: allIpos = [] } = useQuery({
    queryKey: ["compare-list"],
    queryFn: () => apiFetch<IPOListItem[]>("/ipos?limit=30"),
  });

  useEffect(() => {
    if (selected.length === 0 && allIpos.length >= 2) {
      setSelected(allIpos.slice(0, 3).map((i) => i.slug));
    }
  }, [allIpos, selected.length]);

  const { data: compared = [] } = useQuery({
    queryKey: ["compare-details", selected.join(",")],
    queryFn: () => apiFetch<CompareDetail[]>(`/ipos/compare?slugs=${selected.join(",")}`),
    enabled: selected.length > 0,
  });

  const toggleSlug = (slug: string) => {
    setSelected((prev) =>
      prev.includes(slug) ? prev.filter((s) => s !== slug) : prev.length < 4 ? [...prev, slug] : prev
    );
  };

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
          <GitCompare className="h-6 w-6 text-[#4F8CFF]" />
          Side-by-Side IPO Comparison (Up to 4 IPOs)
        </h1>
        <p className="text-xs text-[var(--text-secondary)] mt-1">
          Select up to 4 IPOs to compare valuation multiples, balance sheet leverage, issue structure, and institutional demand.
        </p>
      </div>

      <div className="surface-card rounded-xl p-4 flex flex-wrap gap-2">
        {allIpos.map((ipo) => {
          const active = selected.includes(ipo.slug);
          return (
            <button
              key={ipo.slug}
              type="button"
              onClick={() => toggleSlug(ipo.slug)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                active
                  ? "bg-[#4F8CFF] text-white"
                  : "border border-[var(--border-subtle)] bg-[var(--bg-secondary)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {ipo.company_name}
            </button>
          );
        })}
      </div>

      {compared.length > 0 && (
        <div className="surface-card rounded-xl overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)]">
              <tr>
                <th className="p-3 text-[var(--text-secondary)]">Metric</th>
                {compared.map((c) => (
                  <th key={c.slug} className="p-3 font-heading font-bold text-sm">
                    {c.company.name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)] font-mono-num">
              {[
                ["Industry", (c: CompareDetail) => c.company.industry],
                ["Status / Board", (c: CompareDetail) => `${c.status.toUpperCase()} (${c.board_type.toUpperCase()})`],
                ["Price Band", (c: CompareDetail) => `₹${c.price_band_low ?? "—"}–₹${c.price_band_high ?? "—"}`],
                ["Min Investment", (c: CompareDetail) => formatINR(c.min_investment)],
                ["Issue Size", (c: CompareDetail) => formatCrores(c.total_issue_size_cr)],
                ["Fresh / OFS", (c: CompareDetail) => `${formatCrores(c.fresh_issue_cr)} / ${formatCrores(c.ofs_cr)}`],
                ["P/E vs Peer Median", (c: CompareDetail) => {
                  const r = c.financial_ratios[c.financial_ratios.length - 1];
                  return r?.pe_ratio ? `${r.pe_ratio.toFixed(1)}x vs ${r.peer_median_pe?.toFixed(1) ?? "—"}x` : "Loss-Making (N/M)";
                }],
                ["3Y Revenue CAGR", (c: CompareDetail) => formatPct(c.financial_ratios[c.financial_ratios.length - 1]?.revenue_cagr_3y_pct)],
                ["ROE / ROCE", (c: CompareDetail) => {
                  const r = c.financial_ratios[c.financial_ratios.length - 1];
                  return `${formatPct(r?.roe_pct)} / ${formatPct(r?.roce_pct)}`;
                }],
                ["Debt / Equity", (c: CompareDetail) => c.financial_ratios[c.financial_ratios.length - 1]?.debt_to_equity?.toFixed(2) ?? "—"],
                ["QIB / Total Sub.", (c: CompareDetail) => {
                  const s = c.subscription_snapshots[c.subscription_snapshots.length - 1];
                  return s ? `${formatMultiple(s.qib_x)} / ${formatMultiple(s.total_x)}` : "Not Open";
                }],
                ["Financial Strength", (c: CompareDetail) => (c.financial_strength_score ? `${c.financial_strength_score}/100` : "—")],
                ["Risk Level", (c: CompareDetail) => (c.risk_level ?? "—").toUpperCase()],
              ].map(([label, getter]) => (
                <tr key={String(label)}>
                  <td className="p-3 font-sans font-medium text-[var(--text-secondary)]">{String(label)}</td>
                  {compared.map((c) => (
                    <td key={c.slug} className="p-3">
                      {(getter as (x: CompareDetail) => string)(c)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export default function ComparePage() {
  return (
    <Suspense fallback={<div className="p-8 text-xs">Loading comparison...</div>}>
      <CompareContent />
    </Suspense>
  );
}
