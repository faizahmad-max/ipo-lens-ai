"use client";

import React, { Suspense, useMemo, useState } from "react";
import Link from "next/link";
import { useSearchParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient, keepPreviousData } from "@tanstack/react-query";
import {
  ArrowUpDown,
  Bell,
  Bookmark,
  CheckCircle2,
  Download,
  ExternalLink,
  GitCompare,
  LayoutGrid,
  Lock,
  Newspaper,
  Search,
  Table as TableIcon,
  XCircle,
} from "lucide-react";
import { DashboardSidebar } from "@/components/layout/DashboardSidebar";
import { AnimatedCounter } from "@/components/ui/AnimatedCounter";
import { DataStatusBadge } from "@/components/ui/DataStatusBadge";
import { API_BASE_URL, apiFetch, DashboardSummary, IPOListItem, IPONewsItem } from "@/lib/api";
import { useAppContext } from "@/components/providers/AppProviders";
import { formatCrores, formatDateShort, formatINR, formatMultiple, formatPct } from "@/lib/formatters";

function DashboardContent() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user } = useAppContext();

  const statusParam = searchParams.get("status") || "";
  const boardParam = searchParams.get("board") || "";
  const tabParam = searchParams.get("tab") || "";

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState(statusParam);
  const [boardFilter, setBoardFilter] = useState(boardParam);
  const [viewMode, setViewMode] = useState<"table" | "cards">("table");
  const [sortBy, setSortBy] = useState<"open_date" | "issue_size" | "total_x" | "strength">("open_date");
  const [compareSlugs, setCompareSlugs] = useState<string[]>([]);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  React.useEffect(() => {
    setStatusFilter(statusParam);
    setBoardFilter(boardParam);
  }, [statusParam, boardParam]);

  const { data: summary, isLoading: sumLoading } = useQuery({
    queryKey: ["dashboard-summary"],
    queryFn: () => apiFetch<DashboardSummary>("/ipos/summary"),
    refetchInterval: 60_000,
    placeholderData: keepPreviousData,
  });

  const { data: ipos = [], isLoading: iposLoading } = useQuery({
    queryKey: ["dashboard-ipos", statusFilter, boardFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (statusFilter) params.set("status", statusFilter);
      if (boardFilter) params.set("board_type", boardFilter);
      return apiFetch<IPOListItem[]>(`/ipos?${params.toString()}`);
    },
    refetchInterval: 60_000,
    placeholderData: keepPreviousData,
  });

  const { data: ipoNews = [] } = useQuery({
    queryKey: ["dashboard-news"],
    queryFn: () => apiFetch<IPONewsItem[]>("/news?limit=6"),
    refetchInterval: 300_000,
    placeholderData: keepPreviousData,
  });

  const { data: watchlist = [] } = useQuery({
    queryKey: ["watchlist"],
    queryFn: () => apiFetch<Array<{ ipo_slug: string; company_name: string; status: string; open_date: string | null }>>("/watchlists"),
    enabled: Boolean(user),
  });

  const { data: notifications = [] } = useQuery({
    queryKey: ["notifications"],
    queryFn: () => apiFetch<Array<{ id: string; title: string; message: string; is_read: boolean; created_at: string }>>("/watchlists/notifications"),
    enabled: Boolean(user),
  });

  const watchlistSlugs = useMemo(() => new Set(watchlist.map((w) => w.ipo_slug)), [watchlist]);

  const toggleWatchMutation = useMutation({
    mutationFn: (slug: string) =>
      apiFetch<{ watchlisted: boolean }>("/watchlists/toggle", {
        method: "POST",
        body: JSON.stringify({ ipo_id: slug }),
      }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["watchlist"] });
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      setToastMsg(res.watchlisted ? "Added to Watchlist with factual milestone alerts." : "Removed from Watchlist.");
      setTimeout(() => setToastMsg(null), 3000);
    },
    onError: (err: Error) => {
      setToastMsg(err.message);
      setTimeout(() => setToastMsg(null), 3500);
    },
  });

  const filteredIpos = useMemo(() => {
    const q = search.trim().toLowerCase();
    const arr = ipos.filter((item) => {
      if (!q) return true;
      return item.company_name.toLowerCase().includes(q) || item.industry.toLowerCase().includes(q) || item.sector.toLowerCase().includes(q);
    });
    return [...arr].sort((a, b) => {
      if (sortBy === "issue_size") return (b.total_issue_size_cr ?? 0) - (a.total_issue_size_cr ?? 0);
      if (sortBy === "total_x") return (b.total_x ?? 0) - (a.total_x ?? 0);
      if (sortBy === "strength") return (b.financial_strength_score ?? 0) - (a.financial_strength_score ?? 0);
      const rank: Record<string, number> = { open: 0, upcoming: 1, closed: 2, listed: 3 };
      const rDiff = (rank[a.status] ?? 9) - (rank[b.status] ?? 9);
      if (rDiff !== 0) return rDiff;
      return (b.total_x ?? 0) - (a.total_x ?? 0);
    });
  }, [ipos, search, sortBy]);

  const toggleCompare = (slug: string) => {
    setCompareSlugs((prev) => {
      if (prev.includes(slug)) return prev.filter((s) => s !== slug);
      if (prev.length >= 4) return prev;
      return [...prev, slug];
    });
  };

  const summaryCards = [
    { label: "Total Upcoming IPOs", val: summary?.total_upcoming_ipos, type: "int", color: "text-[#4F8CFF]" },
    { label: "Currently Open IPOs", val: summary?.currently_open_ipos, type: "int", color: "text-[#00E5A0]" },
    { label: "IPOs Listing This Week", val: summary?.listing_this_week, type: "int", color: "text-[#FFB547]" },
    { label: "Avg Historical Listing Gain", val: summary?.avg_historical_listing_gain_pct, type: "pct", color: "text-[#00E5A0]" },
    { label: "Market Sentiment", text: summary?.market_sentiment ?? "Unavailable", color: "text-[#00E5A0] capitalize" },
    { label: "Nifty 50 Benchmark", val: summary?.nifty_50_close, type: "num", color: "text-[var(--text-primary)]" },
    { label: "India VIX", val: summary?.india_vix, type: "dec", color: "text-[#FFB547]" },
    { label: "Hist. Positive Listing Rate", val: summary?.historical_positive_listing_rate_pct, type: "pct", color: "text-[#00E5A0]" },
  ];

  return (
    <div className="flex min-h-[calc(100vh-110px)]">
      <DashboardSidebar />

      <div className="flex-1 p-4 sm:p-6 overflow-x-hidden max-w-[1440px]">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
          <div>
            <h1 className="font-heading text-2xl font-bold">IPO Intelligence Dashboard</h1>
            <p className="text-xs text-[var(--text-secondary)]">
              {summary?.data_mode === "simulated_demo"
                ? "Simulated Demo Dataset active • All companies & metrics clearly labeled"
                : "Verified Live Research Dataset"}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {compareSlugs.length > 0 && (
              <button
                type="button"
                onClick={() => router.push(`/compare?slugs=${compareSlugs.join(",")}`)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F8CFF] px-3 py-1.5 text-xs font-semibold text-white"
              >
                <GitCompare className="h-3.5 w-3.5" />
                Compare ({compareSlugs.length}/4)
              </button>
            )}
            <a
              href={`${API_BASE_URL}/ipos/export/csv${statusFilter ? `?status=${statusFilter}` : ""}`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-1.5 text-xs font-medium hover:border-[#00E5A0]"
            >
              <Download className="h-3.5 w-3.5" />
              Export Permitted CSV
            </a>
          </div>
        </div>

        {toastMsg && (
          <div className="mb-4 rounded-lg border border-[#00E5A0]/40 bg-[#00E5A0]/10 px-4 py-2 text-xs text-[#00E5A0]">
            {toastMsg}
          </div>
        )}

        {/* 8 TOP SUMMARY CARDS */}
        <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-8 gap-3 mb-6">
          {summaryCards.map((c) => (
            <div key={c.label} className="surface-card rounded-xl p-3.5">
              <div className="text-[11px] text-[var(--text-secondary)] truncate">{c.label}</div>
              <div className={`mt-1.5 text-lg font-bold ${c.color}`}>
                {sumLoading ? (
                  <div className="h-6 w-16 animate-pulse rounded bg-white/10" />
                ) : c.text ? (
                  <span className="font-heading text-base">{c.text}</span>
                ) : c.type === "pct" ? (
                  <AnimatedCounter value={c.val} decimals={1} suffix="%" />
                ) : c.type === "dec" ? (
                  <AnimatedCounter value={c.val} decimals={2} />
                ) : c.type === "num" ? (
                  <AnimatedCounter value={c.val} decimals={0} />
                ) : (
                  <AnimatedCounter value={c.val} decimals={0} />
                )}
              </div>
            </div>
          ))}
        </div>

        {/* WATCHLIST / ALERTS PANELS WHEN SELECTED */}
        {tabParam === "watchlist" && (
          <div className="surface-card rounded-xl p-5 mb-6">
            <h2 className="font-heading text-base font-bold mb-3 flex items-center gap-2">
              <Bookmark className="h-4 w-4 text-[#00E5A0]" /> Smart Watchlist
            </h2>
            {!user ? (
              <p className="text-xs text-[var(--text-secondary)]">
                Please <Link href="/auth" className="text-[#4F8CFF] underline">sign in</Link> to save IPOs and receive factual milestone alerts.
              </p>
            ) : watchlist.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">Your watchlist is empty. Click the bookmark icon on any IPO below.</p>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                {watchlist.map((w) => (
                  <Link key={w.ipo_slug} href={`/ipos/${w.ipo_slug}`} className="surface-panel rounded-lg p-3 hover:border-[#00E5A0]">
                    <div className="text-sm font-semibold">{w.company_name}</div>
                    <div className="text-xs text-[var(--text-secondary)] mt-1">Status: {w.status} • Opens {formatDateShort(w.open_date)}</div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        )}

        {tabParam === "alerts" && (
          <div className="surface-card rounded-xl p-5 mb-6">
            <h2 className="font-heading text-base font-bold mb-3 flex items-center gap-2">
              <Bell className="h-4 w-4 text-[#FFB547]" /> Factual Event Notifications
            </h2>
            {!user ? (
              <p className="text-xs text-[var(--text-secondary)]">Sign in to view your IPO event notifications.</p>
            ) : notifications.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">No notifications yet.</p>
            ) : (
              <div className="space-y-2">
                {notifications.map((n) => (
                  <div key={n.id} className="surface-panel rounded-lg p-3 text-xs">
                    <div className="font-semibold text-[var(--text-primary)]">{n.title}</div>
                    <div className="text-[var(--text-secondary)] mt-0.5">{n.message}</div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* FILTER & TOOLBAR */}
        <div className="surface-card rounded-xl p-3.5 mb-5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 flex-1 min-w-[240px]">
            <div className="relative flex-1 max-w-xs">
              <Search className="h-3.5 w-3.5 text-[var(--text-secondary)] absolute left-3 top-2.5" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search company, industry, sector..."
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] pl-8 pr-3 py-1.5 text-xs focus:outline-none focus:border-[#4F8CFF]"
              />
            </div>

            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1.5 text-xs"
            >
              <option value="">All Statuses</option>
              <option value="upcoming">Upcoming</option>
              <option value="open">Open</option>
              <option value="closed">Closed</option>
              <option value="listed">Listed</option>
            </select>

            <select
              value={boardFilter}
              onChange={(e) => setBoardFilter(e.target.value)}
              className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1.5 text-xs"
            >
              <option value="">Mainboard & SME</option>
              <option value="mainboard">Mainboard Only</option>
              <option value="sme">SME Only</option>
            </select>

            <div className="inline-flex items-center gap-1 text-xs text-[var(--text-secondary)]">
              <ArrowUpDown className="h-3.5 w-3.5" />
              <select
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
                className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-2.5 py-1.5 text-xs text-[var(--text-primary)]"
              >
                <option value="open_date">Sort: Open Date</option>
                <option value="total_x">Sort: Subscription</option>
                <option value="issue_size">Sort: Issue Size</option>
                <option value="strength">Sort: Financial Strength</option>
              </select>
            </div>
          </div>

          <div className="flex items-center gap-1 rounded-lg border border-[var(--border-subtle)] p-0.5 bg-[var(--bg-secondary)]">
            <button
              type="button"
              onClick={() => setViewMode("table")}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs ${viewMode === "table" ? "bg-[#4F8CFF] text-white" : "text-[var(--text-secondary)]"}`}
            >
              <TableIcon className="h-3.5 w-3.5" /> Table
            </button>
            <button
              type="button"
              onClick={() => setViewMode("cards")}
              className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-xs ${viewMode === "cards" ? "bg-[#4F8CFF] text-white" : "text-[var(--text-secondary)]"}`}
            >
              <LayoutGrid className="h-3.5 w-3.5" /> Cards
            </button>
          </div>
        </div>

        {/* MAIN TABLE OR CARD GRID */}
        {iposLoading ? (
          <div className="surface-card rounded-xl p-6 space-y-3">
            {[1, 2, 3, 4].map((k) => (
              <div key={k} className="h-12 w-full animate-pulse rounded bg-white/5" />
            ))}
          </div>
        ) : filteredIpos.length === 0 ? (
          <div className="surface-card rounded-xl p-10 text-center text-sm text-[var(--text-secondary)]">
            No IPO records match the selected filters.
          </div>
        ) : viewMode === "table" ? (
          <div className="surface-card rounded-xl overflow-x-auto">
            <table className="w-full text-left text-xs whitespace-nowrap">
              <thead className="border-b border-[var(--border-subtle)] bg-[var(--bg-secondary)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                <tr>
                  <th className="px-3 py-3">Cmp</th>
                  <th className="px-3 py-3">Company</th>
                  <th className="px-3 py-3">Industry</th>
                  <th className="px-3 py-3">Status</th>
                  <th className="px-3 py-3">Open / Close</th>
                  <th className="px-3 py-3">BOA / Listing</th>
                  <th className="px-3 py-3">Price Band</th>
                  <th className="px-3 py-3">Lot / Min Inv.</th>
                  <th className="px-3 py-3">Issue Size</th>
                  <th className="px-3 py-3">Sub (Total / QIB)</th>
                  <th className="px-3 py-3">Anchor</th>
                  <th className="px-3 py-3">Updated</th>
                  <th className="px-3 py-3">Research Prob (+)</th>
                  <th className="px-3 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {filteredIpos.map((ipo) => {
                  const watched = watchlistSlugs.has(ipo.slug);
                  return (
                    <tr key={ipo.id} className="hover:bg-white/[0.03] transition-colors">
                      <td className="px-3 py-3">
                        <input
                          type="checkbox"
                          checked={compareSlugs.includes(ipo.slug)}
                          onChange={() => toggleCompare(ipo.slug)}
                          aria-label={`Compare ${ipo.company_name}`}
                          className="accent-[#4F8CFF]"
                        />
                      </td>
                      <td className="px-3 py-3">
                        <Link href={`/ipos/${ipo.slug}`} className="flex items-center gap-2.5 group">
                          {ipo.logo_url && (
                            <img src={ipo.logo_url} alt={ipo.company_name} className="h-7 w-7 rounded bg-white/10" />
                          )}
                          <div>
                            <div className="font-semibold text-[var(--text-primary)] group-hover:text-[#00E5A0]">
                              {ipo.company_name}
                            </div>
                            <div className="text-[10px] text-[var(--text-secondary)] uppercase">
                              {ipo.board_type} • {ipo.exchange}
                            </div>
                          </div>
                        </Link>
                      </td>
                      <td className="px-3 py-3 text-[var(--text-secondary)]">{ipo.industry}</td>
                      <td className="px-3 py-3">
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                            ipo.status === "open"
                              ? "bg-[#00E5A0]/15 text-[#00E5A0]"
                              : ipo.status === "upcoming"
                              ? "bg-[#4F8CFF]/15 text-[#4F8CFF]"
                              : ipo.status === "closed"
                              ? "bg-[#FFB547]/15 text-[#FFB547]"
                              : "bg-white/10 text-[var(--text-secondary)]"
                          }`}
                        >
                          {ipo.status}
                        </span>
                      </td>
                      <td className="px-3 py-3 font-mono-num text-[11px] text-[var(--text-secondary)]">
                        <div>O: {formatDateShort(ipo.open_date)}</div>
                        <div>C: {formatDateShort(ipo.close_date)}</div>
                      </td>
                      <td className="px-3 py-3 font-mono-num text-[11px] text-[var(--text-secondary)]">
                        <div>BOA: {formatDateShort(ipo.allotment_date)}</div>
                        <div>L: {formatDateShort(ipo.listing_date)}</div>
                      </td>
                      <td className="px-3 py-3 font-mono-num">
                        ₹{ipo.price_band_low ?? "—"}–₹{ipo.price_band_high ?? "—"}
                      </td>
                      <td className="px-3 py-3 font-mono-num">
                        <div>{ipo.lot_size ?? "—"} sh</div>
                        <div className="text-[10px] text-[var(--text-secondary)]">{formatINR(ipo.min_investment)}</div>
                      </td>
                      <td className="px-3 py-3 font-mono-num">{formatCrores(ipo.total_issue_size_cr)}</td>
                      <td className="px-3 py-3 font-mono-num text-[11px]">
                        <span className="font-bold text-[#00E5A0]">Total {formatMultiple(ipo.total_x)}</span>
                        <div className="text-[10px] text-[var(--text-secondary)]">
                          QIB {formatMultiple(ipo.qib_x)} • N {formatMultiple(ipo.nii_x)} • R {formatMultiple(ipo.retail_x)}
                        </div>
                      </td>
                      <td className="px-3 py-3">
                        {ipo.anchor_allocated === true ? (
                          <CheckCircle2 className="h-4 w-4 text-[#00E5A0]" />
                        ) : ipo.anchor_allocated === false ? (
                          <XCircle className="h-4 w-4 text-[#FF5263]" />
                        ) : (
                          <span className="text-[var(--text-secondary)]">—</span>
                        )}
                      </td>
                      <td className="px-3 py-3 font-mono-num text-[11px]">
                        <div className="text-[#4F8CFF]">{ipo.data_updated_label ?? "—"}</div>
                        <div className="mt-1">
                          <DataStatusBadge status={ipo.data_freshness_status} provider={ipo.source_provider} />
                        </div>
                      </td>
                      <td className="px-3 py-3 font-mono-num">
                        {ipo.research_mode_locked ? (
                          <span className="inline-flex items-center gap-1 text-[10px] text-[#FFB547]">
                            <Lock className="h-3 w-3" /> Restricted
                          </span>
                        ) : ipo.research_prob_positive !== null ? (
                          <span className="font-bold text-[#00E5A0]">{ipo.research_prob_positive.toFixed(1)}%</span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-3 py-3 text-right">
                        <div className="inline-flex items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => (user ? toggleWatchMutation.mutate(ipo.slug) : setToastMsg("Sign in to bookmark IPOs."))}
                            className={`rounded border p-1.5 ${watched ? "border-[#00E5A0] text-[#00E5A0]" : "border-[var(--border-subtle)] text-[var(--text-secondary)]"}`}
                            title="Toggle Watchlist"
                          >
                            <Bookmark className="h-3.5 w-3.5" />
                          </button>
                          <Link
                            href={`/ipos/${ipo.slug}`}
                            className="inline-flex items-center gap-1 rounded bg-[#4F8CFF]/15 border border-[#4F8CFF]/30 px-2.5 py-1 text-[11px] font-medium text-[#4F8CFF] hover:bg-[#4F8CFF] hover:text-white transition-colors"
                          >
                            View Analysis <ExternalLink className="h-3 w-3" />
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {filteredIpos.map((ipo) => (
              <div key={ipo.id} className="surface-card rounded-xl p-4 flex flex-col justify-between">
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <h3 className="font-heading text-sm font-bold">{ipo.company_name}</h3>
                      <p className="text-xs text-[var(--text-secondary)]">{ipo.industry}</p>
                    </div>
                    <span className="rounded-full bg-[#4F8CFF]/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#4F8CFF]">
                      {ipo.status}
                    </span>
                  </div>
                  <div className="mt-4 grid grid-cols-3 gap-2 text-xs">
                    <div className="surface-panel rounded p-2">
                      <div className="text-[10px] text-[var(--text-secondary)]">Price Band</div>
                      <div className="font-mono-num font-semibold">₹{ipo.price_band_low}–{ipo.price_band_high}</div>
                    </div>
                    <div className="surface-panel rounded p-2">
                      <div className="text-[10px] text-[var(--text-secondary)]">Issue Size</div>
                      <div className="font-mono-num font-semibold">{formatCrores(ipo.total_issue_size_cr)}</div>
                    </div>
                    <div className="surface-panel rounded p-2">
                      <div className="text-[10px] text-[var(--text-secondary)]">Research P(+)</div>
                      <div className="font-mono-num font-semibold text-[#00E5A0]">
                        {ipo.research_prob_positive !== null ? formatPct(ipo.research_prob_positive) : "Locked"}
                      </div>
                    </div>
                  </div>
                </div>
                <div className="mt-4 flex items-center justify-between pt-3 border-t border-[var(--border-subtle)]">
                  <div className="flex items-center gap-2">
                    <label className="inline-flex items-center gap-1.5 text-xs text-[var(--text-secondary)]">
                      <input
                        type="checkbox"
                        checked={compareSlugs.includes(ipo.slug)}
                        onChange={() => toggleCompare(ipo.slug)}
                        className="accent-[#4F8CFF]"
                      />
                      Compare
                    </label>
                    <DataStatusBadge status={ipo.data_freshness_status} provider={ipo.source_provider} />
                  </div>
                  <Link href={`/ipos/${ipo.slug}`} className="text-xs font-semibold text-[#00E5A0] hover:underline">
                    Full Analysis →
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* IPO NEWS SECTION IN DASHBOARD */}
        <section className="mt-8 surface-card rounded-xl p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-heading text-base font-bold flex items-center gap-2">
              <Newspaper className="h-4 w-4 text-[#00E5A0]" />
              Latest Indian IPO News & Regulatory Filings
            </h2>
            <Link href="/news" className="text-xs font-medium text-[#4F8CFF] hover:underline">
              View All IPO News →
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-3">
            {ipoNews.map((n) => (
              <div key={n.id} className="surface-panel rounded-lg p-3.5 flex flex-col justify-between space-y-2">
                <div>
                  <div className="flex items-center justify-between text-[10px] mb-1">
                    <span className="uppercase font-semibold text-[#4F8CFF]">{n.category.replace("_", " ")}</span>
                    <span className="font-mono-num text-[var(--text-secondary)]">
                      {formatDateShort(n.publication_timestamp ?? n.observation_timestamp)}
                    </span>
                  </div>
                  <div className="text-xs font-semibold text-[var(--text-primary)] leading-snug">{n.headline}</div>
                  {n.summary && (
                    <p className="mt-1 text-[11px] text-[var(--text-secondary)] line-clamp-2">{n.summary}</p>
                  )}
                </div>
                <div className="flex items-center justify-between text-[10px] text-[var(--text-secondary)] pt-1 border-t border-[var(--border-subtle)]">
                  <span>{n.source}</span>
                  {n.ipo_slug && (
                    <Link href={`/ipos/${n.ipo_slug}`} className="text-[#00E5A0] font-semibold hover:underline">
                      Open Analysis →
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </div>
  );
}

export default function DashboardPage() {
  return (
    <Suspense fallback={<div className="p-8 text-xs text-[var(--text-secondary)]">Loading terminal dashboard...</div>}>
      <DashboardContent />
    </Suspense>
  );
}
