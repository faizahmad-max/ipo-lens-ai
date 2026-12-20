"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Newspaper, Search } from "lucide-react";
import { apiFetch, IPONewsItem } from "@/lib/api";
import { formatDateShort } from "@/lib/formatters";

const CATEGORIES = [
  { id: "", label: "All News" },
  { id: "open_ipo", label: "Open IPOs" },
  { id: "subscription", label: "Subscription Updates" },
  { id: "drhp_filing", label: "SEBI DRHP Filings" },
  { id: "sme", label: "SME IPOs" },
];

export default function IPONewsPage() {
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");

  const { data: news = [], isLoading } = useQuery({
    queryKey: ["ipo-news", category, search],
    queryFn: () => {
      const params = new URLSearchParams();
      if (category) params.set("category", category);
      if (search.trim()) params.set("search", search.trim());
      return apiFetch<IPONewsItem[]>(`/news?${params.toString()}`);
    },
  });

  return (
    <div className="mx-auto max-w-[1440px] px-4 py-8 sm:px-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
            <Newspaper className="h-6 w-6 text-[#00E5A0]" />
            Indian IPO News & SEBI Filing Feed
          </h1>
          <p className="text-xs text-[var(--text-secondary)] mt-1">
            Verified primary market updates covering active bidding, subscription milestones, anchor allocations, and SEBI DRHP/RHP filings.
          </p>
        </div>

        <div className="relative w-full sm:w-72">
          <Search className="h-3.5 w-3.5 text-[var(--text-secondary)] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search IPO news, company, SEBI..."
            className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] pl-8 pr-3 py-1.5 text-xs focus:outline-none focus:border-[#4F8CFF]"
          />
        </div>
      </div>

      <div className="flex flex-wrap gap-2">
        {CATEGORIES.map((c) => (
          <button
            key={c.id}
            type="button"
            onClick={() => setCategory(c.id)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
              category === c.id
                ? "bg-[#4F8CFF] text-white"
                : "surface-card text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {c.label}
          </button>
        ))}
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {[1, 2, 3, 4, 5, 6].map((k) => (
            <div key={k} className="h-44 animate-pulse rounded-xl bg-white/5" />
          ))}
        </div>
      ) : news.length === 0 ? (
        <div className="surface-card rounded-xl p-10 text-center text-xs text-[var(--text-secondary)]">
          No IPO news articles match your current filter.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {news.map((item) => {
            const toneColor =
              item.sentiment_score >= 0.25
                ? "text-[#00E5A0] bg-[#00E5A0]/15"
                : item.sentiment_score <= -0.15
                ? "text-[#FF5263] bg-[#FF5263]/15"
                : "text-[#FFB547] bg-[#FFB547]/15";
            const toneLabel =
              item.sentiment_score >= 0.25 ? "Constructive" : item.sentiment_score <= -0.15 ? "Cautious" : "Neutral";

            return (
              <article key={item.id} className="surface-card rounded-xl p-5 flex flex-col justify-between space-y-4">
                <div className="space-y-2.5">
                  <div className="flex items-center justify-between gap-2 text-[10px]">
                    <span className="rounded bg-[#4F8CFF]/15 px-2 py-0.5 font-semibold uppercase text-[#4F8CFF]">
                      {item.category.replace("_", " ")}
                    </span>
                    <span className={`rounded px-2 py-0.5 font-semibold ${toneColor}`}>{toneLabel}</span>
                  </div>
                  <h2 className="font-heading text-sm font-bold leading-snug text-[var(--text-primary)]">
                    {item.headline}
                  </h2>
                  {item.summary && (
                    <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{item.summary}</p>
                  )}
                </div>

                <div className="pt-3 border-t border-[var(--border-subtle)] flex items-center justify-between text-[11px] text-[var(--text-secondary)]">
                  <div>
                    <div className="font-medium text-[var(--text-primary)]">{item.source}</div>
                    <div className="font-mono-num text-[10px]">
                      {formatDateShort(item.publication_timestamp ?? item.observation_timestamp)}
                    </div>
                  </div>
                  {item.ipo_slug && (
                    <Link
                      href={`/ipos/${item.ipo_slug}`}
                      className="inline-flex items-center gap-1 rounded bg-[#00E5A0]/15 px-2.5 py-1 font-semibold text-[#00E5A0] hover:bg-[#00E5A0] hover:text-[#080B12] transition-colors"
                    >
                      View IPO <ArrowUpRight className="h-3 w-3" />
                    </Link>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
