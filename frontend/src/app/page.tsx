"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowRight,
  BarChart3,
  Calendar,
  Check,
  ChevronDown,
  FileSearch,
  Layers,
  Lock,
  Newspaper,
  ShieldCheck,
  TrendingUp,
} from "lucide-react";
import { SimulatedHeroCard } from "@/components/ipo/SimulatedHeroCard";
import { apiFetch, IPOListItem, IPONewsItem } from "@/lib/api";
import { formatCrores, formatDateShort, formatMultiple } from "@/lib/formatters";

const FAQS = [
  {
    q: "Does IPO Lens AI use Grey Market Premium (GMP)?",
    a: "No. GMP is unregulated, opaque, and excluded by design from all default prediction models, APIs, and UI surfaces.",
  },
  {
    q: "Why are public forecasts and paid research features locked by default?",
    a: "IPO-specific forecasting remains in Private Research Mode until formal regulatory review and compliance clearance are completed.",
  },
  {
    q: "How do you prevent future data leakage in backtesting?",
    a: "Models are trained and evaluated on strict chronological walk-forward splits with stage-gated feature snapshots (Before Open, Day 1 EOD, Day 2 EOD, After Close).",
  },
  {
    q: "Is allotment probability the same as listing gain probability?",
    a: "No. Allotment probability is calculated independently using SEBI category-specific mechanisms (Retail 1-lot lottery, sNII/bNII quota draws, QIB proportional allocation).",
  },
];

export default function LandingPage() {
  const [openFaq, setOpenFaq] = useState<number | null>(0);

  const { data: ipos = [] } = useQuery({
    queryKey: ["landing-ipos"],
    queryFn: () => apiFetch<IPOListItem[]>("/ipos?limit=20"),
  });

  const { data: ipoNews = [] } = useQuery({
    queryKey: ["landing-news"],
    queryFn: () => apiFetch<IPONewsItem[]>("/news?limit=6"),
  });

  const { data: modelPerf } = useQuery({
    queryKey: ["landing-model-perf"],
    queryFn: () => apiFetch<{ available: boolean; version_tag?: string; dataset_type?: string; backtest?: { winning_model?: string; sample_size_unseen_test?: number; models?: Record<string, { brier_score: number; roc_auc: number; log_loss: number }> } }>("/model-performance"),
  });

  const upcomingIpos = ipos.filter((i) => i.status === "upcoming").slice(0, 4);
  const trendingIpos = [...ipos]
    .filter((i) => i.total_x !== null)
    .sort((a, b) => (b.total_x ?? 0) - (a.total_x ?? 0))
    .slice(0, 4);

  const winnerName = modelPerf?.backtest?.winning_model;
  const winnerStats = winnerName ? modelPerf?.backtest?.models?.[winnerName] : undefined;

  return (
    <div className="mx-auto max-w-[1440px] px-4 sm:px-6">
      {/* HERO SECTION */}
      <section className="py-12 lg:py-16 grid grid-cols-1 lg:grid-cols-12 gap-10 items-center">
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          className="lg:col-span-5 space-y-6"
        >
          <div className="inline-flex items-center gap-2 rounded-full border border-[#00E5A0]/30 bg-[#00E5A0]/10 px-3 py-1 text-xs font-medium text-[#00E5A0]">
            <span>Invest with Data. Understand the Probability.</span>
          </div>

          <h1 className="font-heading text-4xl sm:text-5xl font-bold tracking-tight leading-[1.08] text-[var(--text-primary)]">
            Understand Every IPO Before You Invest.
          </h1>

          <p className="text-base text-[var(--text-secondary)] leading-relaxed">
            Explore Indian IPOs through financial intelligence, historical evidence and explainable machine learning.
            Built without Grey Market Premium (GMP) dependency.
          </p>

          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="/dashboard"
              className="inline-flex items-center gap-2 rounded-lg bg-[#00E5A0] px-5 py-3 text-sm font-semibold text-[#080B12] hover:bg-[#00cf90] transition-colors"
            >
              Explore IPOs
              <ArrowRight className="h-4 w-4" />
            </Link>
            <a
              href="#how-it-works"
              className="inline-flex items-center gap-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-card)] px-5 py-3 text-sm font-medium text-[var(--text-primary)] hover:border-[#4F8CFF] transition-colors"
            >
              See How It Works
            </a>
          </div>

          <div className="grid grid-cols-3 gap-3 pt-2 text-xs">
            <div className="surface-card rounded-lg p-3">
              <div className="text-[var(--text-secondary)]">Forecast Policy</div>
              <div className="mt-1 font-semibold text-[#00E5A0]">Zero GMP</div>
            </div>
            <div className="surface-card rounded-lg p-3">
              <div className="text-[var(--text-secondary)]">Validation</div>
              <div className="mt-1 font-semibold text-[#4F8CFF]">Walk-Forward</div>
            </div>
            <div className="surface-card rounded-lg p-3">
              <div className="text-[var(--text-secondary)]">Compliance</div>
              <div className="mt-1 font-semibold text-[#FFB547]">Research Mode</div>
            </div>
          </div>
        </motion.div>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.1 }}
          className="lg:col-span-7"
        >
          <SimulatedHeroCard />
        </motion.div>
      </section>

      {/* UPCOMING CALENDAR & TRENDING IPOS */}
      <section className="py-10 grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="surface-card rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Calendar className="h-4 w-4 text-[#4F8CFF]" />
              <h2 className="font-heading text-lg font-bold">Upcoming IPO Calendar</h2>
            </div>
            <Link href="/calendar" className="text-xs text-[#4F8CFF] hover:underline">
              Full Calendar →
            </Link>
          </div>
          <div className="space-y-3">
            {upcomingIpos.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">No upcoming IPO records available in current mode.</p>
            ) : (
              upcomingIpos.map((ipo) => (
                <Link
                  key={ipo.id}
                  href={`/ipos/${ipo.slug}`}
                  className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-3 hover:border-[#4F8CFF]/60 transition-colors"
                >
                  <div>
                    <div className="text-sm font-semibold text-[var(--text-primary)]">{ipo.company_name}</div>
                    <div className="text-xs text-[var(--text-secondary)]">
                      {ipo.industry} • Issue Size {formatCrores(ipo.total_issue_size_cr)}
                    </div>
                  </div>
                  <div className="text-right font-mono-num text-xs">
                    <div className="text-[#00E5A0]">Opens {formatDateShort(ipo.open_date)}</div>
                    <div className="text-[var(--text-secondary)]">
                      ₹{ipo.price_band_low ?? "—"}–₹{ipo.price_band_high ?? "—"}
                    </div>
                  </div>
                </Link>
              ))
            )}
          </div>
        </div>

        <div className="surface-card rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <TrendingUp className="h-4 w-4 text-[#00E5A0]" />
              <h2 className="font-heading text-lg font-bold">Active IPOs by Measured Subscription</h2>
            </div>
            <Link href="/dashboard" className="text-xs text-[#00E5A0] hover:underline">
              Explore All →
            </Link>
          </div>
          <div className="space-y-3">
            {trendingIpos.length === 0 ? (
              <p className="text-xs text-[var(--text-secondary)]">Subscription data unavailable in current mode.</p>
            ) : (
              trendingIpos.map((ipo) => (
                <Link
                  key={ipo.id}
                  href={`/ipos/${ipo.slug}`}
                  className="flex items-center justify-between rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-3 hover:border-[#00E5A0]/60 transition-colors"
                >
                  <div>
                    <div className="text-sm font-semibold text-[var(--text-primary)]">{ipo.company_name}</div>
                    <div className="text-xs text-[var(--text-secondary)]">
                      Status: <span className="uppercase">{ipo.status}</span> • QIB {formatMultiple(ipo.qib_x)}
                    </div>
                  </div>
                  <div className="text-right font-mono-num">
                    <div className="text-sm font-bold text-[#00E5A0]">{formatMultiple(ipo.total_x)}</div>
                    <div className="text-[11px] text-[var(--text-secondary)]">Total Demand</div>
                  </div>
                </Link>
              ))
            )}
          </div>
        </div>
      </section>

      {/* IPO NEWS & SEBI FILINGS SECTION */}
      <section className="py-10">
        <div className="surface-card rounded-xl p-6">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Newspaper className="h-4 w-4 text-[#00E5A0]" />
              <h2 className="font-heading text-lg font-bold">IPO News & SEBI Filings</h2>
            </div>
            <Link href="/news" className="text-xs text-[#00E5A0] hover:underline">
              All IPO News →
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {ipoNews.map((n) => (
              <div key={n.id} className="surface-panel rounded-lg p-4 flex flex-col justify-between space-y-2">
                <div>
                  <div className="flex items-center justify-between text-[10px] mb-1.5">
                    <span className="rounded bg-[#4F8CFF]/15 px-2 py-0.5 font-semibold uppercase text-[#4F8CFF]">
                      {n.category.replace("_", " ")}
                    </span>
                    <span className="font-mono-num text-[var(--text-secondary)]">
                      {formatDateShort(n.publication_timestamp ?? n.observation_timestamp)}
                    </span>
                  </div>
                  <h3 className="font-heading text-xs font-bold text-[var(--text-primary)] leading-snug">
                    {n.headline}
                  </h3>
                  {n.summary && (
                    <p className="mt-1.5 text-[11px] text-[var(--text-secondary)] line-clamp-3">{n.summary}</p>
                  )}
                </div>
                <div className="flex items-center justify-between pt-2 border-t border-[var(--border-subtle)] text-[10px] text-[var(--text-secondary)]">
                  <span>{n.source}</span>
                  {n.ipo_slug && (
                    <Link href={`/ipos/${n.ipo_slug}`} className="text-[#00E5A0] font-semibold hover:underline">
                      Analyze →
                    </Link>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* HOW THE PREDICTION ENGINE WORKS */}
      <section id="how-it-works" className="py-12">
        <div className="mb-8">
          <h2 className="font-heading text-2xl sm:text-3xl font-bold">How the Prediction Engine Works</h2>
          <p className="mt-2 text-sm text-[var(--text-secondary)] max-w-2xl">
            Every probability estimate separates factual fundamentals, stage-gated demand, and macro conditions—never future leakage or unverified grey market rumors.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {[
            {
              step: "01",
              title: "Leakage-Free Feature Snapshots",
              desc: "Financial ratios, peer valuation multiples, market regime (Nifty 50, India VIX), and strictly timestamped Day 1 / Day 2 / Final subscription snapshots.",
              icon: Layers,
            },
            {
              step: "02",
              title: "Calibrated Models + Quantile Ranges",
              desc: "Compares Logistic Regression, Random Forest, XGBoost, LightGBM, and CatBoost against historical base rates alongside 10th–90th percentile return intervals.",
              icon: BarChart3,
            },
            {
              step: "03",
              title: "SHAP + Similarity + Page-Cited RHP",
              desc: "Explains model shifts in English and Hinglish, retrieves nearest historical comparables, and audits RHP documents with page-level citations.",
              icon: FileSearch,
            },
          ].map((card) => (
            <div key={card.step} className="surface-card rounded-xl p-6">
              <div className="flex items-center justify-between mb-4">
                <span className="font-mono-num text-xs font-bold text-[#4F8CFF]">STAGE {card.step}</span>
                <card.icon className="h-5 w-5 text-[#00E5A0]" />
              </div>
              <h3 className="font-heading text-base font-bold mb-2">{card.title}</h3>
              <p className="text-xs leading-relaxed text-[var(--text-secondary)]">{card.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* HISTORICAL MODEL PERFORMANCE + RHP AI PREVIEW */}
      <section className="py-10 grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="surface-card rounded-xl p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <h2 className="font-heading text-lg font-bold">Transparent Backtesting Benchmark</h2>
              <span className="rounded bg-[#4F8CFF]/15 px-2 py-0.5 text-[10px] font-medium text-[#4F8CFF]">
                {modelPerf?.dataset_type === "simulated_demo_benchmark" ? "SIMULATED BENCHMARK" : "CHRONOLOGICAL BACKTEST"}
              </span>
            </div>
            <p className="text-xs text-[var(--text-secondary)] mb-5">
              Walk-forward evaluation strictly on unseen chronological test folds. Backtested benchmark results are separated from live forward-tested predictions.
            </p>
            {modelPerf?.available && winnerStats ? (
              <div className="grid grid-cols-3 gap-3 text-center">
                <div className="surface-panel rounded-lg p-3">
                  <div className="text-[11px] text-[var(--text-secondary)]">Best Classifier</div>
                  <div className="mt-1 font-mono-num text-sm font-bold text-[#00E5A0] uppercase">{winnerName}</div>
                </div>
                <div className="surface-panel rounded-lg p-3">
                  <div className="text-[11px] text-[var(--text-secondary)]">Brier Score</div>
                  <div className="mt-1 font-mono-num text-sm font-bold">{winnerStats.brier_score}</div>
                </div>
                <div className="surface-panel rounded-lg p-3">
                  <div className="text-[11px] text-[var(--text-secondary)]">ROC-AUC (Unseen)</div>
                  <div className="mt-1 font-mono-num text-sm font-bold">{winnerStats.roc_auc}</div>
                </div>
              </div>
            ) : (
              <p className="text-xs text-[var(--text-secondary)]">Run ML training pipeline to view chronological metrics.</p>
            )}
          </div>
          <div className="mt-5">
            <Link href="/model-performance" className="text-xs font-semibold text-[#00E5A0] hover:underline">
              Inspect Full Calibration & Walk-Forward Ledger →
            </Link>
          </div>
        </div>

        <div className="surface-card rounded-xl p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 mb-3">
              <FileSearch className="h-5 w-5 text-[#4F8CFF]" />
              <h2 className="font-heading text-lg font-bold">AI Financial Document & RHP Analyser</h2>
            </div>
            <p className="text-xs text-[var(--text-secondary)] leading-relaxed mb-4">
              Upload official RHP/DRHP prospectuses for automated text & table extraction, OCR on scanned pages, financial red-flag detection, and strictly source-grounded Q&A with page-level citations.
            </p>
            <div className="surface-panel rounded-lg p-3 text-xs space-y-1.5">
              <div className="text-[var(--text-secondary)]">Sample Queries Supported:</div>
              <div className="text-[var(--text-primary)]">• &ldquo;Why is the company raising money? (Objects of the Offer)&rdquo;</div>
              <div className="text-[var(--text-primary)]">• &ldquo;What percentage of the IPO is Offer for Sale vs Fresh Issue?&rdquo;</div>
              <div className="text-[var(--text-primary)]">• &ldquo;What pending litigations and customer concentration risks exist?&rdquo;</div>
            </div>
          </div>
          <div className="mt-5">
            <Link href="/rhp-analyzer" className="text-xs font-semibold text-[#4F8CFF] hover:underline">
              Open AI RHP Analyzer →
            </Link>
          </div>
        </div>
      </section>

      {/* FEATURE COMPARISON + PRICING */}
      <section className="py-12">
        <div className="mb-8 text-center">
          <h2 className="font-heading text-2xl sm:text-3xl font-bold">Research Plans & Compliance Gating</h2>
          <p className="mt-2 text-xs text-[var(--text-secondary)]">
            Paid forecasting & regulated research remain disabled pending SEBI/regulatory clearance. Razorpay operates in Test Mode only.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[
            {
              name: "Free Plan",
              price: "₹0",
              sub: "/month",
              locked: false,
              features: [
                "IPO calendar & schedule",
                "Basic company financials",
                "Live subscription tracking",
                "Limited historical comparisons",
                "Basic watchlist (up to 5 IPOs)",
              ],
            },
            {
              name: "Pro Plan",
              price: "₹199",
              sub: "/month",
              locked: true,
              features: [
                "Advanced financial analytics",
                "Historical similarity engine",
                "Detailed RHP risk analysis",
                "Side-by-side 4-IPO comparison",
                "Unlimited watchlist & summaries",
              ],
            },
            {
              name: "Premium Plan",
              price: "₹499",
              sub: "/month",
              locked: true,
              features: [
                "Full Historical Research Lab",
                "Permitted CSV/JSON data exports",
                "Custom analytics & scenario simulator",
                "Advanced RHP research assistant",
                "Detailed financial reports",
              ],
            },
          ].map((plan) => (
            <div key={plan.name} className="surface-card rounded-xl p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <h3 className="font-heading text-lg font-bold">{plan.name}</h3>
                  {plan.locked && (
                    <span className="inline-flex items-center gap-1 rounded bg-[#FFB547]/15 px-2 py-0.5 text-[10px] font-medium text-[#FFB547]">
                      <Lock className="h-3 w-3" /> Pending Clearance
                    </span>
                  )}
                </div>
                <div className="mt-4 flex items-baseline gap-1">
                  <span className="font-mono-num text-3xl font-bold">{plan.price}</span>
                  <span className="text-xs text-[var(--text-secondary)]">{plan.sub}</span>
                </div>
                <ul className="mt-5 space-y-2.5 text-xs text-[var(--text-secondary)]">
                  {plan.features.map((f) => (
                    <li key={f} className="flex items-center gap-2">
                      <Check className="h-3.5 w-3.5 text-[#00E5A0] shrink-0" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <Link
                href="/pricing"
                className="mt-6 block w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] py-2.5 text-center text-xs font-semibold hover:border-[#00E5A0] transition-colors"
              >
                {plan.locked ? "View Sandbox Checkout" : "Start Free"}
              </Link>
            </div>
          ))}
        </div>
      </section>

      {/* FAQ */}
      <section className="py-10 max-w-3xl mx-auto">
        <h2 className="font-heading text-2xl font-bold text-center mb-6">Frequently Asked Questions</h2>
        <div className="space-y-3">
          {FAQS.map((item, idx) => (
            <div key={item.q} className="surface-card rounded-lg">
              <button
                type="button"
                onClick={() => setOpenFaq(openFaq === idx ? null : idx)}
                className="flex w-full items-center justify-between px-4 py-3.5 text-left text-sm font-medium"
              >
                <span>{item.q}</span>
                <ChevronDown className={`h-4 w-4 transition-transform ${openFaq === idx ? "rotate-180" : ""}`} />
              </button>
              {openFaq === idx && (
                <div className="px-4 pb-4 text-xs leading-relaxed text-[var(--text-secondary)]">{item.a}</div>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* NON-FABRICATED COMPLIANCE COMMITMENT */}
      <section className="py-6">
        <div className="surface-card rounded-xl p-5 flex items-start gap-3">
          <ShieldCheck className="h-5 w-5 text-[#00E5A0] shrink-0 mt-0.5" />
          <div className="text-xs text-[var(--text-secondary)] leading-relaxed">
            <strong className="text-[var(--text-primary)]">Research Integrity Pledge:</strong>{" "}
            IPO Lens AI does not publish fabricated user counts, synthetic testimonials, SEBI registration claims, or arbitrary confidence scores. Every chart and statistic displays its data source, completeness, and uncertainty.
          </div>
        </div>
      </section>
    </div>
  );
}
