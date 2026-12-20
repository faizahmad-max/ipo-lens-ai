import React from "react";

export default function MethodologyPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 space-y-5 text-xs leading-relaxed text-[var(--text-secondary)]">
      <h1 className="font-heading text-2xl font-bold text-[var(--text-primary)]">Data Methodology, Sources & Model Limitations</h1>
      <h2 className="font-heading text-base font-bold text-[var(--text-primary)]">1. Target Variable & Exchange Selection</h2>
      <p>
        Listing Open Return (%) = ((Official Listing Opening Price − Final Issue Price) / Final Issue Price) × 100. NSE serves as the primary exchange for dual-listed mainboard IPOs; BSE is selected for BSE-exclusive and BSE SME listings.
      </p>
      <h2 className="font-heading text-base font-bold text-[var(--text-primary)]">2. Zero GMP & Leakage-Free Design</h2>
      <p>
        Grey Market Premium (GMP) is excluded from all default production models. Chronological walk-forward splits and stage-gated feature snapshots ensure Day 1 models never access final subscription or post-listing data.
      </p>
      <h2 className="font-heading text-base font-bold text-[var(--text-primary)]">3. Model Limitations</h2>
      <p>
        Machine learning models extrapolate from historical market regimes and disclosed financials. Regime shifts, sudden macro shocks, or unrecorded qualitative factors can cause realized listing prices to fall outside estimated 80% prediction intervals.
      </p>
      <h2 className="font-heading text-base font-bold text-[var(--text-primary)]">4. Data Source Attribution</h2>
      <p>
        Designed for NSE India, BSE India, SEBI DRHP/RHP filings, and licensed financial feeds. When running in Demo Mode, fictional companies and synthetic benchmarks are explicitly labeled.
      </p>
    </div>
  );
}
