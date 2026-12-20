import React from "react";

export default function TermsPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 space-y-4 text-xs leading-relaxed text-[var(--text-secondary)]">
      <h1 className="font-heading text-2xl font-bold text-[var(--text-primary)]">Terms & Conditions</h1>
      <p>
        By accessing IPO Lens AI, you acknowledge that all analytical outputs are for informational and research purposes only. You agree not to redistribute private research outputs or scrape exchange-attributed datasets in violation of source terms.
      </p>
      <p>
        Paid research capabilities remain disabled pending regulatory clearance. Test-mode subscriptions incur zero real-money charges.
      </p>
    </div>
  );
}
