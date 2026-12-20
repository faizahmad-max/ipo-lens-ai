import React from "react";

export default function DisclosuresPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 space-y-5 text-xs leading-relaxed text-[var(--text-secondary)]">
      <h1 className="font-heading text-2xl font-bold text-[var(--text-primary)]">Financial Risk Disclosures</h1>
      <p>
        IPO Lens AI is a statistical research and educational analytics platform. It is <strong className="text-[var(--text-primary)]">NOT registered with SEBI</strong> as an Investment Adviser, Research Analyst, or Portfolio Manager.
      </p>
      <p>
        All probability estimates, expected return intervals, historical similarity matches, and RHP summaries are generated for analytical exploration only. They never constitute buy, sell, apply, or avoid advice and never guarantee listing gains or capital preservation.
      </p>
      <p>
        Equity and SME IPO investments carry market, liquidity, and business risks. Always consult a SEBI-registered financial advisor and review the official Red Herring Prospectus (RHP) before making investment decisions.
      </p>
      <p>Grievance & Compliance Contact: compliance@ipolens.ai</p>
    </div>
  );
}
