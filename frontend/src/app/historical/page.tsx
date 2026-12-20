"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { History } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatCrores, formatMultiple, formatPct } from "@/lib/formatters";

interface HistLabResponse {
  count: number;
  positive_rate_pct: number | null;
  average_open_return_pct: number | null;
  records: Array<{
    slug: string;
    company_name: string;
    sector: string;
    industry: string;
    board_type: string;
    listing_date: string;
    exchange_selected: string;
    issue_price: number;
    listing_open_price: number;
    listing_open_return_pct: number;
    outcome_class: string;
    issue_size_cr: number | null;
    qib_x: number | null;
    total_x: number | null;
    pe_ratio: number | null;
    data_quality_status: string;
  }>;
}

export default function HistoricalLabPage() {
  const [sector, setSector] = useState("");
  const [boardType, setBoardType] = useState("");
  const [outcomeClass, setOutcomeClass] = useState("");
  const [year, setYear] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["historical-lab", sector, boardType, outcomeClass, year],
    queryFn: () => {
      const params = new URLSearchParams();
      if (sector) params.set("sector", sector);
      if (boardType) params.set("board_type", boardType);
      if (outcomeClass) params.set("outcome_class", outcomeClass);
      if (year) params.set("year", year);
      return apiFetch<HistLabResponse>(`/model-performance/historical-lab?${params.toString()}`);
    },
  });

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
          <History className="h-6 w-6 text-[#4F8CFF]" />
          Historical IPO Research Lab (2015–2025)
        </h1>
        <p className="text-xs text-[var(--text-secondary)] mt-1">
          Explore historical listing returns across sectors, market cycles, and subscription patterns. Benchmark rows carry explicit quality status labels.
        </p>
      </div>

      <div className="surface-card rounded-xl p-4 flex flex-wrap gap-3 text-xs">
        <select value={sector} onChange={(e) => setSector(e.target.value)} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-1.5">
          <option value="">All Sectors</option>
          {["Technology", "Financial Services", "Healthcare", "Industrials", "Consumer", "Energy & Infra", "Chemicals", "Logistics"].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select value={boardType} onChange={(e) => setBoardType(e.target.value)} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-1.5">
          <option value="">All Boards</option>
          <option value="mainboard">Mainboard</option>
          <option value="sme">SME</option>
        </select>
        <select value={outcomeClass} onChange={(e) => setOutcomeClass(e.target.value)} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-1.5">
          <option value="">All Outcomes</option>
          <option value="positive">Positive Listing</option>
          <option value="negative">Negative Listing</option>
          <option value="flat">Flat Listing</option>
        </select>
        <select value={year} onChange={(e) => setYear(e.target.value)} className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-1.5">
          <option value="">All Years (2015–2025)</option>
          {[2025, 2024, 2023, 2022, 2021, 2020, 2019, 2018, 2017, 2016, 2015].map((y) => (
            <option key={y} value={String(y)}>{y}</option>
          ))}
        </select>
      </div>

      {data && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <div className="surface-card rounded-xl p-4">
            <div className="text-xs text-[var(--text-secondary)]">Matching Listings</div>
            <div className="mt-1 font-mono-num text-2xl font-bold">{data.count}</div>
          </div>
          <div className="surface-card rounded-xl p-4">
            <div className="text-xs text-[var(--text-secondary)]">Positive Listing Rate</div>
            <div className="mt-1 font-mono-num text-2xl font-bold text-[#00E5A0]">{formatPct(data.positive_rate_pct)}</div>
          </div>
          <div className="surface-card rounded-xl p-4">
            <div className="text-xs text-[var(--text-secondary)]">Average Listing Open Return</div>
            <div className="mt-1 font-mono-num text-2xl font-bold text-[#4F8CFF]">{formatPct(data.average_open_return_pct, true)}</div>
          </div>
        </div>
      )}

      {isLoading ? (
        <div className="h-64 animate-pulse rounded-xl bg-white/5" />
      ) : (
        <div className="surface-card rounded-xl overflow-x-auto">
          <table className="w-full text-left text-xs whitespace-nowrap">
            <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)] text-[var(--text-secondary)]">
              <tr>
                <th className="p-3">Company</th>
                <th className="p-3">Sector</th>
                <th className="p-3">Board / Exch</th>
                <th className="p-3">Listing Date</th>
                <th className="p-3">Issue → Open</th>
                <th className="p-3">Open Return</th>
                <th className="p-3">Issue Size</th>
                <th className="p-3">QIB / Total</th>
                <th className="p-3">Quality Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)] font-mono-num">
              {(data?.records ?? []).map((r) => (
                <tr key={r.slug} className="hover:bg-white/[0.03]">
                  <td className="p-3 font-sans font-medium">{r.company_name}</td>
                  <td className="p-3 font-sans text-[var(--text-secondary)]">{r.sector}</td>
                  <td className="p-3 uppercase">{r.board_type} • {r.exchange_selected}</td>
                  <td className="p-3">{r.listing_date}</td>
                  <td className="p-3">₹{r.issue_price} → ₹{r.listing_open_price}</td>
                  <td className={`p-3 font-bold ${r.listing_open_return_pct > 0 ? "text-[#00E5A0]" : r.listing_open_return_pct < 0 ? "text-[#FF5263]" : "text-[#FFB547]"}`}>
                    {formatPct(r.listing_open_return_pct, true)}
                  </td>
                  <td className="p-3">{formatCrores(r.issue_size_cr)}</td>
                  <td className="p-3">{formatMultiple(r.qib_x)} / {formatMultiple(r.total_x)}</td>
                  <td className="p-3 font-sans text-[11px] text-[#FFB547]">{r.data_quality_status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
