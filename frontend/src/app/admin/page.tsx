"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Cpu, Database, Download, KeyRound, RefreshCw, ShieldCheck, Upload } from "lucide-react";
import { API_BASE_URL, apiFetch } from "@/lib/api";
import { useAppContext } from "@/components/providers/AppProviders";
import { DataStatusBadge } from "@/components/ui/DataStatusBadge";

interface SystemHealth {
  database_healthy: boolean;
  compliance_flags: {
    private_research_mode: boolean;
    public_forecasting_enabled: boolean;
    paid_research_enabled: boolean;
    allow_gmp_features: boolean;
    demo_mode: boolean;
  };
  upstox_token: {
    configured: boolean;
    is_expired: boolean;
    expires_at: string | null;
  };
  providers: Array<{
    id: string;
    name: string;
    source_type: string;
    is_enabled: boolean;
    last_status: string;
    last_error: string | null;
    api_quota_used: number;
    api_quota_limit: number;
    token_expires_at: string | null;
    last_sync_at: string | null;
    freshness: string;
  }>;
  scheduled_jobs: Array<{
    job_name: string;
    interval_seconds: number;
    market_hours_only: boolean;
    last_run_at: string | null;
    next_run_at: string | null;
    last_status: string;
    last_error: string | null;
    consecutive_failures: number;
    records_processed: number;
  }>;
  counts: {
    total_ipos: number;
    historical_records: number;
    missing_financials: number;
    stale_records: number;
    failed_api_requests: number;
    pending_document_reviews: number;
  };
  models: Array<{
    version_tag: string;
    algorithm_name: string;
    board_scope: string;
    is_active_production: boolean;
    created_at: string;
  }>;
}

interface APILogItem {
  id: string;
  provider: string;
  endpoint: string;
  method: string;
  status_code: number | null;
  success: boolean;
  latency_ms: number | null;
  error_message: string | null;
  created_at: string;
}

export default function AdminPage() {
  const { user } = useAppContext();
  const queryClient = useQueryClient();
  const [importFile, setImportFile] = useState<File | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [newIpo, setNewIpo] = useState({
    company_name: "",
    slug: "",
    industry: "",
    sector: "Technology",
    price_band_low: 100,
    price_band_high: 110,
    total_issue_size_cr: 500,
  });

  const { data: health, error } = useQuery({
    queryKey: ["admin-system-health"],
    queryFn: () => apiFetch<SystemHealth>("/admin/system-health"),
    enabled: Boolean(user?.role === "admin"),
    refetchInterval: 30_000,
  });

  const { data: apiLogs = [] } = useQuery({
    queryKey: ["admin-api-logs"],
    queryFn: () => apiFetch<APILogItem[]>("/admin/api-logs?limit=25"),
    enabled: Boolean(user?.role === "admin"),
  });

  const { data: auditLogs = [] } = useQuery({
    queryKey: ["admin-audits"],
    queryFn: () => apiFetch<Array<{ id: string; action: string; entity_type: string; created_at: string }>>("/admin/audit-logs"),
    enabled: Boolean(user?.role === "admin"),
  });

  const flagMutation = useMutation({
    mutationFn: (flags: Record<string, boolean>) =>
      apiFetch("/admin/compliance-flags", { method: "POST", body: JSON.stringify(flags) }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-system-health"] });
      queryClient.invalidateQueries({ queryKey: ["health"] });
      setStatusMsg("Compliance feature flags updated and audited.");
    },
  });

  const syncMutation = useMutation({
    mutationFn: (scope: string) => apiFetch<Record<string, unknown>>(`/admin/sync?scope=${scope}`, { method: "POST" }),
    onSuccess: (res, scope) => {
      queryClient.invalidateQueries({ queryKey: ["admin-system-health"] });
      queryClient.invalidateQueries({ queryKey: ["admin-api-logs"] });
      setStatusMsg(`Sync (${scope}) completed: ${JSON.stringify(res).slice(0, 180)}`);
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const testConnMutation = useMutation({
    mutationFn: (provider: string) =>
      apiFetch<{ connected: boolean; error?: string; token_expired?: boolean }>(`/admin/test-connection?provider=${provider}`, { method: "POST" }),
    onSuccess: (res, provider) => {
      queryClient.invalidateQueries({ queryKey: ["admin-api-logs"] });
      setStatusMsg(res.connected ? `${provider.toUpperCase()} connection succeeded.` : `${provider.toUpperCase()} connection failed: ${res.error}`);
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const upstoxOAuthMutation = useMutation({
    mutationFn: () => apiFetch<{ authorization_url: string }>("/auth/upstox/login-url"),
    onSuccess: (res) => {
      window.open(res.authorization_url, "_blank", "noopener,noreferrer");
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const retryJobMutation = useMutation({
    mutationFn: (jobName: string) => apiFetch(`/admin/retry-job/${jobName}`, { method: "POST" }),
    onSuccess: (_res, jobName) => {
      queryClient.invalidateQueries({ queryKey: ["admin-system-health"] });
      setStatusMsg(`Triggered job '${jobName}'.`);
    },
  });

  const retrainMutation = useMutation({
    mutationFn: () => apiFetch<{ version_tag: string; winning_model: string }>("/admin/retrain", { method: "POST" }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["admin-system-health"] });
      setStatusMsg(`Retrained ${res.version_tag} (winner: ${res.winning_model}).`);
    },
  });

  const importMutation = useMutation({
    mutationFn: async () => {
      if (!importFile) throw new Error("Choose a CSV, Excel (.xlsx), or JSON file.");
      const form = new FormData();
      form.append("file", importFile);
      return apiFetch<{ total_rows: number; inserted_ipos: number; rejected_rows: number }>("/admin/import", {
        method: "POST",
        body: form,
      });
    },
    onSuccess: (res) => {
      setStatusMsg(`Imported: ${res.inserted_ipos} inserted, ${res.rejected_rows} rejected out of ${res.total_rows} rows.`);
      queryClient.invalidateQueries({ queryKey: ["admin-system-health"] });
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  const createIpoMutation = useMutation({
    mutationFn: () => apiFetch<{ slug: string; is_published: boolean }>("/admin/ipos", { method: "POST", body: JSON.stringify(newIpo) }),
    onSuccess: (res) => {
      setStatusMsg(`Created draft IPO '${res.slug}' (is_published=${res.is_published}, awaiting manual verification).`);
      queryClient.invalidateQueries({ queryKey: ["admin-system-health"] });
    },
    onError: (e: Error) => setStatusMsg(e.message),
  });

  if (!user || user.role !== "admin") {
    return (
      <div className="mx-auto max-w-xl px-4 py-16 text-center space-y-3">
        <ShieldCheck className="h-8 w-8 text-[#FFB547] mx-auto" />
        <h1 className="font-heading text-xl font-bold">Admin Access Required</h1>
        <p className="text-xs text-[var(--text-secondary)]">
          Sign in with an administrator account to manage live API connections, scheduled sync jobs, imports, and compliance flags.
        </p>
        <Link href="/auth" className="inline-block rounded-lg bg-[#4F8CFF] px-4 py-2 text-xs font-semibold text-white">
          Go to Login
        </Link>
      </div>
    );
  }

  if (error) {
    return <div className="p-8 text-xs text-[#FF5263]">Error loading admin panel: {(error as Error).message}</div>;
  }

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
            <ShieldCheck className="h-6 w-6 text-[#FFB547]" />
            Admin Data Operations & Compliance Control Panel
          </h1>
          <p className="text-xs text-[var(--text-secondary)] mt-1">
            Monitor Upstox OAuth status, scheduled jobs, API logs, data coverage, ML training, and regulatory feature flags.
          </p>
        </div>

        <div className="flex flex-wrap gap-2 text-xs">
          <button type="button" onClick={() => syncMutation.mutate("all")} className="inline-flex items-center gap-1.5 rounded-lg bg-[#00E5A0] px-3 py-1.5 font-semibold text-[#080B12]">
            <RefreshCw className="h-3.5 w-3.5" /> Sync All IPOs
          </button>
          <button type="button" onClick={() => testConnMutation.mutate("gemini")} className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F8CFF] px-3 py-1.5 font-semibold text-white">
            Test Gemini API
          </button>
          <Link href="/admin/api-tests" className="inline-flex items-center gap-1.5 rounded-lg border border-[#4F8CFF]/40 bg-[#4F8CFF]/10 px-3 py-1.5 font-semibold text-[#4F8CFF]">
            API Diagnostics Page
          </Link>
          <button type="button" onClick={() => upstoxOAuthMutation.mutate()} className="inline-flex items-center gap-1.5 rounded-lg border border-[#FFB547]/40 bg-[#FFB547]/10 px-3 py-1.5 font-semibold text-[#FFB547]">
            <KeyRound className="h-3.5 w-3.5" /> Connect Upstox OAuth
          </button>
          <button type="button" onClick={() => retrainMutation.mutate()} className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 font-medium">
            <Cpu className="h-3.5 w-3.5 text-[#00E5A0]" /> Retrain ML
          </button>
          <a href={`${API_BASE_URL}/ipos/export/csv`} className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 font-medium">
            <Download className="h-3.5 w-3.5" /> Export CSV
          </a>
        </div>
      </div>

      {statusMsg && (
        <div className="rounded-lg border border-[#00E5A0]/40 bg-[#00E5A0]/10 px-4 py-2 text-xs text-[#00E5A0] break-all">
          {statusMsg}
        </div>
      )}

      {health && (
        <>
          {/* TOP SYSTEM KPIs */}
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs">
            <div className="surface-card rounded-xl p-4">
              <div className="text-[var(--text-secondary)]">Database Health</div>
              <div className="mt-1 font-mono-num text-base font-bold text-[#00E5A0] flex items-center gap-1">
                <Database className="h-4 w-4" /> {health.database_healthy ? "ONLINE" : "DOWN"}
              </div>
            </div>
            <div className="surface-card rounded-xl p-4">
              <div className="text-[var(--text-secondary)]">Total IPOs / Hist.</div>
              <div className="mt-1 font-mono-num text-lg font-bold">{health.counts.total_ipos} / {health.counts.historical_records}</div>
            </div>
            <div className="surface-card rounded-xl p-4">
              <div className="text-[var(--text-secondary)]">Missing Financials</div>
              <div className="mt-1 font-mono-num text-lg font-bold text-[#FFB547]">{health.counts.missing_financials}</div>
            </div>
            <div className="surface-card rounded-xl p-4">
              <div className="text-[var(--text-secondary)]">Failed API Logs</div>
              <div className="mt-1 font-mono-num text-lg font-bold text-[#FF5263]">{health.counts.failed_api_requests}</div>
            </div>
            <div className="surface-card rounded-xl p-4">
              <div className="text-[var(--text-secondary)]">Pending Doc Reviews</div>
              <div className="mt-1 font-mono-num text-lg font-bold text-[#4F8CFF]">{health.counts.pending_document_reviews}</div>
            </div>
            <div className="surface-card rounded-xl p-4">
              <div className="text-[var(--text-secondary)]">Upstox Token</div>
              <div className={`mt-1 font-mono-num text-xs font-bold ${health.upstox_token.is_expired ? "text-[#FF5263]" : "text-[#00E5A0]"}`}>
                {health.upstox_token.configured ? (health.upstox_token.is_expired ? "EXPIRED (03:30 IST)" : "ACTIVE") : "NOT CONFIGURED"}
              </div>
            </div>
          </div>

          {/* CONNECTED API PROVIDERS + SCHEDULED JOBS */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="surface-card rounded-xl p-5 space-y-3">
              <h2 className="font-heading text-base font-bold flex items-center gap-2">
                <Activity className="h-4 w-4 text-[#00E5A0]" /> Connected Data Providers
              </h2>
              <div className="space-y-2 text-xs">
                {health.providers.map((p) => (
                  <div key={p.id} className="surface-panel rounded-lg p-3 flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold">{p.name}</div>
                      <div className="text-[11px] text-[var(--text-secondary)] font-mono-num">
                        Quota: {p.api_quota_used}/{p.api_quota_limit} • Status: {p.last_status}
                      </div>
                    </div>
                    <DataStatusBadge status={p.freshness} provider={p.name} />
                  </div>
                ))}
              </div>
            </div>

            <div className="surface-card rounded-xl p-5 space-y-3">
              <h2 className="font-heading text-base font-bold">Scheduled Refresh Jobs (IST Calendar Aware)</h2>
              <div className="space-y-2 text-xs">
                {health.scheduled_jobs.map((j) => (
                  <div key={j.job_name} className="surface-panel rounded-lg p-2.5 flex items-center justify-between gap-2">
                    <div>
                      <div className="font-mono-num font-semibold">{j.job_name}</div>
                      <div className="text-[10px] text-[var(--text-secondary)] font-mono-num">
                        Every {j.interval_seconds}s • Status: {j.last_status} • Processed: {j.records_processed}
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => retryJobMutation.mutate(j.job_name)}
                      className="rounded border border-[var(--border-subtle)] px-2.5 py-1 text-[11px] hover:border-[#4F8CFF]"
                    >
                      Run Now
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* COMPLIANCE FLAGS + HISTORICAL IMPORT + DRAFT IPO */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="surface-card rounded-xl p-5 space-y-3">
              <h2 className="font-heading text-base font-bold">Compliance Feature Flags</h2>
              {[
                ["private_research_mode", "Private Research Mode (Restrict public forecasts)"],
                ["public_forecasting_enabled", "Public Forecasting Enabled (Requires SEBI clearance)"],
                ["paid_research_enabled", "Paid Research Enabled (Requires regulatory review)"],
                ["demo_mode", "Demo Mode (Simulated benchmark dataset active)"],
              ].map(([key, label]) => {
                const val = health.compliance_flags[key as keyof typeof health.compliance_flags];
                return (
                  <div key={key} className="flex items-center justify-between surface-panel rounded-lg p-3 text-xs">
                    <span>{label}</span>
                    <button
                      type="button"
                      onClick={() => flagMutation.mutate({ [key]: !val })}
                      className={`rounded px-3 py-1 font-mono-num font-semibold ${val ? "bg-[#00E5A0] text-[#080B12]" : "bg-white/10 text-[var(--text-secondary)]"}`}
                    >
                      {val ? "ENABLED" : "DISABLED"}
                    </button>
                  </div>
                );
              })}
            </div>

            <div className="space-y-4">
              <div className="surface-card rounded-xl p-5 space-y-3">
                <h2 className="font-heading text-base font-bold flex items-center gap-2">
                  <Upload className="h-4 w-4 text-[#4F8CFF]" /> Import Historical Dataset (CSV / Excel / JSON)
                </h2>
                <input type="file" accept=".csv,.xlsx,.xls,.json" onChange={(e) => setImportFile(e.target.files?.[0] ?? null)} className="text-xs" />
                <button
                  type="button"
                  onClick={() => importMutation.mutate()}
                  disabled={!importFile || importMutation.isPending}
                  className="rounded-lg bg-[#4F8CFF] px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
                >
                  Validate & Import File
                </button>
              </div>

              <div className="surface-card rounded-xl p-5 space-y-3 text-xs">
                <h2 className="font-heading text-base font-bold">Add Unverified IPO Draft</h2>
                <div className="grid grid-cols-2 gap-2">
                  <input placeholder="Company Name" value={newIpo.company_name} onChange={(e) => setNewIpo({ ...newIpo, company_name: e.target.value })} className="rounded border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1.5" />
                  <input placeholder="Slug" value={newIpo.slug} onChange={(e) => setNewIpo({ ...newIpo, slug: e.target.value })} className="rounded border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1.5" />
                  <input placeholder="Industry" value={newIpo.industry} onChange={(e) => setNewIpo({ ...newIpo, industry: e.target.value })} className="rounded border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1.5" />
                  <input type="number" placeholder="Issue Size (Cr)" value={newIpo.total_issue_size_cr} onChange={(e) => setNewIpo({ ...newIpo, total_issue_size_cr: Number(e.target.value) })} className="rounded border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1.5" />
                </div>
                <button type="button" onClick={() => createIpoMutation.mutate()} className="rounded-lg bg-[#00E5A0] px-4 py-2 font-semibold text-[#080B12]">
                  Save Draft (Pending Verification)
                </button>
              </div>
            </div>
          </div>

          {/* API LOGS & AUDIT TRAIL */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="surface-card rounded-xl p-5">
              <h2 className="font-heading text-base font-bold mb-3">Provider API Request Logs</h2>
              <div className="space-y-1.5 text-xs font-mono-num max-h-64 overflow-y-auto">
                {apiLogs.length === 0 ? (
                  <p className="text-[var(--text-secondary)] font-sans">No provider API requests recorded yet.</p>
                ) : (
                  apiLogs.map((l) => (
                    <div key={l.id} className="flex justify-between surface-panel rounded p-2">
                      <span className={l.success ? "text-[#00E5A0]" : "text-[#FF5263]"}>
                        [{l.provider}] {l.endpoint} ({l.status_code ?? "ERR"})
                      </span>
                      <span className="text-[var(--text-secondary)]">{l.latency_ms ?? 0}ms</span>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="surface-card rounded-xl p-5">
              <h2 className="font-heading text-base font-bold mb-3">Security & Compliance Audit Logs</h2>
              <div className="space-y-1.5 text-xs font-mono-num max-h-64 overflow-y-auto">
                {auditLogs.slice(0, 15).map((a) => (
                  <div key={a.id} className="flex justify-between surface-panel rounded p-2">
                    <span>{a.action} ({a.entity_type})</span>
                    <span className="text-[var(--text-secondary)]">{new Date(a.created_at).toLocaleString("en-IN")}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
