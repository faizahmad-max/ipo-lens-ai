"use client";

import React, { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { AlertTriangle, ExternalLink, Globe, Search, Send, Sparkles } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppContext } from "@/components/providers/AppProviders";

interface GroundedResponse {
  ok: boolean;
  error_type: string | null;
  status_code: number | null;
  error_message: string | null;
  answer: string | null;
  sources: Array<{ title: string; url: string }>;
  web_search_queries: string[];
  search_entry_point_html: string | null;
  model_used: string;
  grounded: boolean;
  persisted_to_financial_db?: boolean;
}

const SAMPLE_PROMPTS = [
  "Which IPOs are opening this week?",
  "What is the latest subscription information?",
  "What does this company do?",
  "What are the company's financial risks?",
  "Who are its competitors?",
  "What are the latest developments concerning this IPO?",
];

export function GeminiResearchAssistant({ ipoName }: { ipoName?: string }) {
  const { language } = useAppContext();
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<GroundedResponse | null>(null);

  const askMutation = useMutation({
    mutationFn: (q: string) =>
      apiFetch<GroundedResponse>("/research/ask", {
        method: "POST",
        body: JSON.stringify({ query: q, ipo_name: ipoName || null, language }),
      }),
    onSuccess: (data) => setResult(data),
    onError: (e: Error) =>
      setResult({
        ok: false,
        error_type: "request_failed",
        status_code: 500,
        error_message: e.message,
        answer: null,
        sources: [],
        web_search_queries: [],
        search_entry_point_html: null,
        model_used: "gemini",
        grounded: false,
      }),
  });

  return (
    <div className="surface-card rounded-xl p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-subtle)] pb-3">
        <div>
          <h2 className="font-heading text-lg font-bold flex items-center gap-2">
            <Sparkles className="h-5 w-5 text-[#4F8CFF]" />
            Gemini AI Research Assistant (Google Search Grounded)
          </h2>
          <p className="text-xs text-[var(--text-secondary)] mt-0.5">
            Prioritises NSE, BSE, SEBI & official filings. Responses are ephemeral and never written to the financial database.
          </p>
        </div>
        <span className="inline-flex items-center gap-1 rounded bg-[#4F8CFF]/15 px-2.5 py-1 text-[10px] font-semibold text-[#4F8CFF]">
          <Globe className="h-3 w-3" /> Search Grounding Enabled
        </span>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {SAMPLE_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => {
              setQuery(p);
              askMutation.mutate(p);
            }}
            className="rounded-full border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-1 text-[11px] text-[var(--text-secondary)] hover:border-[#4F8CFF] hover:text-[var(--text-primary)] transition-colors"
          >
            {p}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (query.trim().length >= 3) askMutation.mutate(query.trim());
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            ipoName
              ? `Ask about ${ipoName} (subscription, risks, competitors, SEBI filings)...`
              : "Ask an Indian IPO research question..."
          }
          className="flex-1 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3.5 py-2 text-xs focus:outline-none focus:border-[#4F8CFF]"
        />
        <button
          type="submit"
          disabled={askMutation.isPending || query.trim().length < 3}
          className="inline-flex items-center gap-1.5 rounded-lg bg-[#4F8CFF] px-4 py-2 text-xs font-semibold text-white disabled:opacity-50"
        >
          <Send className="h-3.5 w-3.5" />
          {askMutation.isPending ? "Researching..." : "Ask Gemini"}
        </button>
      </form>

      {result && !result.ok && (
        <div className="rounded-lg border border-[#FF5263]/40 bg-[#FF5263]/10 p-4 text-xs space-y-1">
          <div className="flex items-center gap-1.5 font-semibold text-[#FF5263]">
            <AlertTriangle className="h-4 w-4" />
            {result.error_type === "quota_exceeded"
              ? "Gemini API Quota Limit Exceeded (429)"
              : result.error_type === "authentication_failed"
              ? "Gemini Authentication Failed"
              : "Gemini Research Unavailable"}
          </div>
          <p className="text-[var(--text-secondary)]">{result.error_message}</p>
        </div>
      )}

      {result && result.ok && (
        <div className="surface-panel rounded-xl p-4 space-y-4">
          <div className="flex items-center justify-between text-[10px] text-[var(--text-secondary)]">
            <span>Model: <span className="font-mono-num text-[var(--text-primary)]">{result.model_used}</span></span>
            <span className="text-[#00E5A0]">Grounded • Not stored in financial DB</span>
          </div>

          <div className="text-xs leading-relaxed whitespace-pre-line text-[var(--text-primary)]">
            {result.answer}
          </div>

          {result.web_search_queries.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-[10px] text-[var(--text-secondary)]">
              <Search className="h-3 w-3 text-[#4F8CFF]" />
              <span>Queries:</span>
              {result.web_search_queries.map((q) => (
                <span key={q} className="rounded bg-white/5 px-2 py-0.5 font-mono-num">{q}</span>
              ))}
            </div>
          )}

          {result.sources.length > 0 && (
            <div className="border-t border-[var(--border-subtle)] pt-3 space-y-1.5">
              <div className="text-[11px] font-semibold uppercase text-[#00E5A0]">Grounded Source Citations</div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {result.sources.map((src) => (
                  <a
                    key={src.url}
                    href={src.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center justify-between gap-2 rounded border border-[var(--border-subtle)] bg-[var(--bg-card)] px-3 py-2 text-[11px] hover:border-[#4F8CFF]"
                  >
                    <span className="truncate text-[var(--text-primary)]">{src.title}</span>
                    <ExternalLink className="h-3 w-3 shrink-0 text-[#4F8CFF]" />
                  </a>
                ))}
              </div>
            </div>
          )}

          {result.search_entry_point_html && (
            <div className="border-t border-[var(--border-subtle)] pt-3">
              <div className="text-[10px] text-[var(--text-secondary)] mb-1">Google Search Suggestions</div>
              <div
                className="overflow-x-auto"
                dangerouslySetInnerHTML={{ __html: result.search_entry_point_html }}
              />
            </div>
          )}
        </div>
      )}
    </div>
  );
}
