"use client";

import React from "react";
import { useQuery } from "@tanstack/react-query";
import { Lock, FlaskConical, ShieldCheck } from "lucide-react";
import { apiFetch, HealthData } from "@/lib/api";

export function ModeBanner() {
  const { data } = useQuery({
    queryKey: ["health"],
    queryFn: () => apiFetch<HealthData>("/health"),
    staleTime: 60_000,
  });

  if (!data) return null;

  return (
    <div className="border-b border-[var(--border-subtle)] bg-[#101520] px-4 py-1.5 text-[11px]">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-2 text-[var(--text-secondary)]">
        <div className="flex flex-wrap items-center gap-3">
          {data.demo_mode ? (
            <span className="inline-flex items-center gap-1.5 rounded bg-[#4F8CFF]/15 px-2 py-0.5 font-medium text-[#4F8CFF]">
              <FlaskConical className="h-3 w-3" />
              DEMO MODE — Fictional Companies & Simulated Data
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded bg-[#00E5A0]/15 px-2 py-0.5 font-medium text-[#00E5A0]">
              <ShieldCheck className="h-3 w-3" />
              Verified Research Mode
            </span>
          )}
          {data.compliance.private_research_mode && (
            <span className="inline-flex items-center gap-1 text-[#FFB547]">
              <Lock className="h-3 w-3" />
              Private Research Mode Active • Public Forecasting & Paid Research Disabled Pending Regulatory Review
            </span>
          )}
        </div>
        <span className="font-mono-num text-[10px] text-[var(--text-secondary)]">
          GMP Policy: EXCLUDED • Not SEBI Registered
        </span>
      </div>
    </div>
  );
}
