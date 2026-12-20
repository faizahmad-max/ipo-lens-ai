"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { Calendar } from "lucide-react";
import { apiFetch, IPOListItem } from "@/lib/api";
import { formatCrores, formatDateShort } from "@/lib/formatters";

export default function CalendarPage() {
  const [filter, setFilter] = useState("all");
  const { data: ipos = [], isLoading } = useQuery({
    queryKey: ["calendar-ipos"],
    queryFn: () => apiFetch<IPOListItem[]>("/ipos?limit=50"),
  });

  const filtered = ipos.filter((i) => (filter === "all" ? true : i.status === filter));

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
            <Calendar className="h-6 w-6 text-[#00E5A0]" />
            Indian IPO Milestone Calendar
          </h1>
          <p className="text-xs text-[var(--text-secondary)] mt-1">
            Track opening, closing, allotment, and expected listing dates across Mainboard and SME issues.
          </p>
        </div>

        <div className="flex gap-1.5">
          {["all", "upcoming", "open", "closed", "listed"].map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setFilter(st)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium uppercase ${
                filter === st ? "bg-[#00E5A0] text-[#080B12] font-semibold" : "surface-card text-[var(--text-secondary)]"
              }`}
            >
              {st}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <div className="h-64 animate-pulse rounded-xl bg-white/5" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filtered.map((ipo) => (
            <Link
              key={ipo.id}
              href={`/ipos/${ipo.slug}`}
              className="surface-card rounded-xl p-5 hover:border-[#4F8CFF] transition-colors space-y-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h2 className="font-heading text-sm font-bold">{ipo.company_name}</h2>
                  <p className="text-xs text-[var(--text-secondary)]">{ipo.industry}</p>
                </div>
                <span className="rounded bg-[#4F8CFF]/15 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#4F8CFF]">
                  {ipo.status}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-[11px] font-mono-num">
                <div className="surface-panel rounded p-2">
                  <div className="text-[10px] text-[var(--text-secondary)]">Open Date</div>
                  <div>{formatDateShort(ipo.open_date)}</div>
                </div>
                <div className="surface-panel rounded p-2">
                  <div className="text-[10px] text-[var(--text-secondary)]">Close Date</div>
                  <div>{formatDateShort(ipo.close_date)}</div>
                </div>
                <div className="surface-panel rounded p-2">
                  <div className="text-[10px] text-[var(--text-secondary)]">Listing</div>
                  <div className="text-[#00E5A0]">{formatDateShort(ipo.listing_date)}</div>
                </div>
              </div>
              <div className="flex justify-between text-xs text-[var(--text-secondary)] font-mono-num pt-1 border-t border-[var(--border-subtle)]">
                <span>Band: ₹{ipo.price_band_low ?? "—"}–₹{ipo.price_band_high ?? "—"}</span>
                <span>Size: {formatCrores(ipo.total_issue_size_cr)}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
