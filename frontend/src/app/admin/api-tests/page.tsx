"use client";

import React from "react";
import Link from "next/link";
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowLeft, CheckCircle2, RefreshCw, ShieldAlert, ShieldCheck, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppContext } from "@/components/providers/AppProviders";

interface ApiTestItem {
  provider: string;
  configured: boolean;
  connected: boolean;
  basic_generation_ok?: boolean;
  grounding_available?: boolean;
  available_models?: string[];
  active_model?: string | null;
  status_code?: number | null;
  token_expired?: boolean;
  error_type?: string | null;
  error?: string | null;
}

interface ApiTestsResponse {
  checked_at: string;
  results: ApiTestItem[];
}

export default function AdminApiTestsPage() {
  const { user } = useAppContext();

  const { data, isLoading, refetch, isFetching } = useQuery({
    queryKey: ["admin-api-tests"],
    queryFn: () => apiFetch<ApiTestsResponse>("/admin/api-tests"),
    enabled: Boolean(user?.role === "admin"),
  });

  const singleTestMutation = useMutation({
    mutationFn: (provider: string) =>
      apiFetch<ApiTestItem>(`/admin/test-connection?provider=${provider}`, { method: "POST" }),
    onSuccess: () => refetch(),
  });

  if (!user || user.role !== "admin") {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center space-y-3">
        <ShieldCheck className="h-8 w-8 text-[#FFB547] mx-auto" />
        <h1 className="font-heading text-xl font-bold">Admin Access Required</h1>
        <Link href="/auth" className="inline-block rounded-lg bg-[#4F8CFF] px-4 py-2 text-xs font-semibold text-white">
          Sign In as Admin
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-[1200px] px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link href="/admin" className="rounded-lg border border-[var(--border-subtle)] p-2 hover:border-[#4F8CFF]">
            <ArrowLeft className="h-4 w-4" />
          </Link>
          <div>
            <h1 className="font-heading text-2xl font-bold">API Connection & Quota Diagnostics</h1>
            <p className="text-xs text-[var(--text-secondary)]">
              Server-side verification of Gemini AI (Search Grounding & RHP), IndianAPI, and Upstox OAuth credentials.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#00E5A0] px-4 py-2 text-xs font-semibold text-[#080B12]"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? "animate-spin" : ""}`} />
          Run All API Tests
        </button>
      </div>

      {isLoading ? (
        <div className="h-48 animate-pulse rounded-xl bg-white/5" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {(data?.results ?? []).map((item) => {
            const fullOk = item.connected && (item.provider !== "gemini" || item.grounding_available);
            const partialOk = item.connected && item.provider === "gemini" && item.basic_generation_ok && !item.grounding_available;

            return (
              <div key={item.provider} className="surface-card rounded-xl p-5 flex flex-col justify-between space-y-4">
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <h2 className="font-heading text-base font-bold uppercase">{item.provider}</h2>
                    {fullOk ? (
                      <span className="inline-flex items-center gap-1 rounded bg-[#00E5A0]/15 px-2 py-0.5 text-[10px] font-semibold text-[#00E5A0]">
                        <CheckCircle2 className="h-3.5 w-3.5" /> Connected
                      </span>
                    ) : partialOk ? (
                      <span className="inline-flex items-center gap-1 rounded bg-[#FFB547]/15 px-2 py-0.5 text-[10px] font-semibold text-[#FFB547]">
                        <ShieldAlert className="h-3.5 w-3.5" /> Partial (Quota Limit)
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded bg-[#FF5263]/15 px-2 py-0.5 text-[10px] font-semibold text-[#FF5263]">
                        <XCircle className="h-3.5 w-3.5" /> {item.configured ? "Failed" : "Not Configured"}
                      </span>
                    )}
                  </div>

                  <div className="surface-panel rounded-lg p-3 text-xs space-y-1 font-mono-num">
                    <div>Configured: {item.configured ? "YES" : "NO"}</div>
                    <div>HTTP Status: {item.status_code ?? "—"}</div>
                    {item.provider === "gemini" && (
                      <>
                        <div>Basic Gen: {item.basic_generation_ok ? "PASS" : "FAIL"}</div>
                        <div>Search Grounding: {item.grounding_available ? "PASS" : "QUOTA/FAIL"}</div>
                        {item.active_model && <div>Model: {item.active_model}</div>}
                      </>
                    )}
                    {item.error_type && <div className="text-[#FFB547]">Error Type: {item.error_type}</div>}
                  </div>

                  {item.error && (
                    <div className="rounded bg-[#FF5263]/10 border border-[#FF5263]/30 p-2.5 text-[11px] text-[#FF5263] break-words">
                      {item.error}
                    </div>
                  )}

                  {item.available_models && item.available_models.length > 0 && (
                    <div className="text-[10px] text-[var(--text-secondary)]">
                      Available models: {item.available_models.join(", ")}
                    </div>
                  )}
                </div>

                <button
                  type="button"
                  onClick={() => singleTestMutation.mutate(item.provider)}
                  className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] py-2 text-xs font-medium hover:border-[#4F8CFF]"
                >
                  Re-test {item.provider.toUpperCase()}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
