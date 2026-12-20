"use client";

import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Calculator, Info } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { formatINR } from "@/lib/formatters";

interface AllotmentResp {
  category: string;
  mechanism_used: string;
  estimated_allotment_probability_pct: number;
  expected_lots_allotted: number;
  required_investment_inr: number;
  capital_blocked_inr: number;
  assumptions: string[];
  data_availability: string;
  limitations: string[];
  separation_notice: string;
}

export default function AllotmentCalculatorPage() {
  const [category, setCategory] = useState<"retail" | "snii" | "bnii" | "qib">("retail");
  const [issuePrice, setIssuePrice] = useState(486);
  const [lotSize, setLotSize] = useState(30);
  const [lotsApplied, setLotsApplied] = useState(1);
  const [reservedShares, setReservedShares] = useState(5000000);
  const [subMultiple, setSubMultiple] = useState(8.45);
  const [validApps, setValidApps] = useState<string>("");

  const calcMutation = useMutation({
    mutationFn: () =>
      apiFetch<AllotmentResp>("/allotment/calculate", {
        method: "POST",
        body: JSON.stringify({
          category,
          issue_price: issuePrice,
          lot_size: lotSize,
          lots_applied: lotsApplied,
          category_reserved_shares: reservedShares,
          subscription_multiple: subMultiple,
          valid_applications_count: validApps ? Number(validApps) : null,
        }),
      }),
  });

  const res = calcMutation.data;

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-8 sm:px-6 space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
          <Calculator className="h-6 w-6 text-[#00E5A0]" />
          IPO Allotment Probability Calculator
        </h1>
        <p className="text-xs text-[var(--text-secondary)] mt-1">
          Uses current SEBI category-specific allotment rules (Retail 1-lot lottery, sNII/bNII quota draws, QIB proportional). Kept strictly separate from listing gain probability.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            calcMutation.mutate();
          }}
          className="lg:col-span-5 surface-card rounded-xl p-5 space-y-3 text-xs"
        >
          <div>
            <label className="block text-[var(--text-secondary)] mb-1">Investor Category</label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value as typeof category)}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2"
            >
              <option value="retail">Retail Individual Investor (&le; ₹2 Lakhs)</option>
              <option value="snii">Small NII (₹2 Lakhs – ₹10 Lakhs)</option>
              <option value="bnii">Big NII (&gt; ₹10 Lakhs)</option>
              <option value="qib">QIB (Proportional Allocation)</option>
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[var(--text-secondary)] mb-1">Issue Price (₹)</label>
              <input type="number" value={issuePrice} onChange={(e) => setIssuePrice(Number(e.target.value))} className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 font-mono-num" />
            </div>
            <div>
              <label className="block text-[var(--text-secondary)] mb-1">Lot Size (Shares)</label>
              <input type="number" value={lotSize} onChange={(e) => setLotSize(Number(e.target.value))} className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 font-mono-num" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-[var(--text-secondary)] mb-1">Lots Applied</label>
              <input type="number" min={1} value={lotsApplied} onChange={(e) => setLotsApplied(Number(e.target.value))} className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 font-mono-num" />
            </div>
            <div>
              <label className="block text-[var(--text-secondary)] mb-1">Subscription Multiple (x)</label>
              <input type="number" step="0.01" value={subMultiple} onChange={(e) => setSubMultiple(Number(e.target.value))} className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 font-mono-num" />
            </div>
          </div>
          <div>
            <label className="block text-[var(--text-secondary)] mb-1">Category Reserved Shares</label>
            <input type="number" value={reservedShares} onChange={(e) => setReservedShares(Number(e.target.value))} className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 font-mono-num" />
          </div>
          <div>
            <label className="block text-[var(--text-secondary)] mb-1">Valid Applications Count (Optional)</label>
            <input type="number" placeholder="Leave blank to derive from multiple" value={validApps} onChange={(e) => setValidApps(e.target.value)} className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2 font-mono-num" />
          </div>
          <button type="submit" className="w-full rounded-lg bg-[#00E5A0] py-2.5 text-xs font-semibold text-[#080B12]">
            {calcMutation.isPending ? "Calculating..." : "Calculate Allotment Odds"}
          </button>
        </form>

        <div className="lg:col-span-7 surface-card rounded-xl p-6 space-y-4">
          {!res ? (
            <div className="text-xs text-[var(--text-secondary)] py-16 text-center">
              Configure category parameters and click &ldquo;Calculate Allotment Odds&rdquo;.
            </div>
          ) : (
            <>
              <div className="text-[11px] font-semibold uppercase text-[#4F8CFF]">{res.mechanism_used}</div>
              <div className="grid grid-cols-3 gap-3">
                <div className="surface-panel rounded-lg p-3">
                  <div className="text-[10px] text-[var(--text-secondary)]">Allotment Probability</div>
                  <div className="mt-1 font-mono-num text-2xl font-bold text-[#00E5A0]">
                    {res.estimated_allotment_probability_pct}%
                  </div>
                </div>
                <div className="surface-panel rounded-lg p-3">
                  <div className="text-[10px] text-[var(--text-secondary)]">Expected Lots</div>
                  <div className="mt-1 font-mono-num text-2xl font-bold">{res.expected_lots_allotted}</div>
                </div>
                <div className="surface-panel rounded-lg p-3">
                  <div className="text-[10px] text-[var(--text-secondary)]">Capital Blocked</div>
                  <div className="mt-1 font-mono-num text-lg font-bold">{formatINR(res.capital_blocked_inr)}</div>
                </div>
              </div>
              <div className="text-xs space-y-2">
                <div className="font-semibold">Assumptions & Data Availability</div>
                <p className="text-[var(--text-secondary)]">{res.data_availability}</p>
                <ul className="space-y-1 text-[var(--text-secondary)]">
                  {res.assumptions.map((a) => <li key={a}>• {a}</li>)}
                </ul>
                <div className="font-semibold pt-2">Limitations</div>
                <ul className="space-y-1 text-[var(--text-secondary)]">
                  {res.limitations.map((l) => <li key={l}>• {l}</li>)}
                </ul>
              </div>
              <div className="flex items-start gap-2 rounded bg-[#4F8CFF]/10 p-3 text-[11px] text-[var(--text-secondary)]">
                <Info className="h-4 w-4 text-[#4F8CFF] shrink-0" />
                <span>{res.separation_notice}</span>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
