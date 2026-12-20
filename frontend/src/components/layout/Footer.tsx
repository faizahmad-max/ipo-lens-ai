import React from "react";
import Link from "next/link";
import { ShieldAlert } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-[var(--border-subtle)] bg-[var(--bg-secondary)] mt-16">
      <div className="mx-auto max-w-[1440px] px-4 py-10 sm:px-6">
        <div className="mb-8 rounded-lg border border-[#FFB547]/30 bg-[#FFB547]/5 p-4 flex items-start gap-3">
          <ShieldAlert className="h-5 w-5 text-[#FFB547] shrink-0 mt-0.5" />
          <div className="text-xs leading-relaxed text-[var(--text-secondary)]">
            <span className="font-semibold text-[#FFB547]">Regulatory & Risk Disclosure:</span>{" "}
            IPO Lens AI is an educational and quantitative research platform. It is{" "}
            <strong className="text-[var(--text-primary)]">not SEBI-registered</strong> as an Investment Adviser or
            Research Analyst. Statistical probabilities, historical similarities, and ML outputs do not constitute
            investment advice or buy/sell/apply/avoid recommendations, and never guarantee listing prices or returns.
            Grey Market Premium (GMP) is strictly excluded from our models and platform.
          </div>
        </div>

        <div className="grid grid-cols-2 gap-8 md:grid-cols-4 text-xs">
          <div>
            <h4 className="font-heading font-semibold text-[var(--text-primary)] mb-3">IPO Lens AI</h4>
            <p className="text-[var(--text-secondary)] leading-relaxed">
              &ldquo;Invest with Data. Understand the Probability.&rdquo;
            </p>
            <p className="mt-2 text-[var(--text-secondary)]">
              Grievance Officer: compliance@ipolens.ai
            </p>
          </div>
          <div>
            <h4 className="font-heading font-semibold text-[var(--text-primary)] mb-3">Platform</h4>
            <ul className="space-y-2 text-[var(--text-secondary)]">
              <li><Link href="/dashboard" className="hover:text-[#00E5A0]">Main Dashboard</Link></li>
              <li><Link href="/calendar" className="hover:text-[#00E5A0]">IPO Calendar</Link></li>
              <li><Link href="/compare" className="hover:text-[#00E5A0]">IPO Comparison</Link></li>
              <li><Link href="/allotment-calculator" className="hover:text-[#00E5A0]">Allotment Calculator</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="font-heading font-semibold text-[var(--text-primary)] mb-3">Research Tools</h4>
            <ul className="space-y-2 text-[var(--text-secondary)]">
              <li><Link href="/historical" className="hover:text-[#00E5A0]">Historical Research Lab</Link></li>
              <li><Link href="/model-performance" className="hover:text-[#00E5A0]">Model Performance</Link></li>
              <li><Link href="/rhp-analyzer" className="hover:text-[#00E5A0]">AI RHP Analyzer</Link></li>
              <li><Link href="/pricing" className="hover:text-[#00E5A0]">Subscription Plans</Link></li>
            </ul>
          </div>
          <div>
            <h4 className="font-heading font-semibold text-[var(--text-primary)] mb-3">Compliance & Legal</h4>
            <ul className="space-y-2 text-[var(--text-secondary)]">
              <li><Link href="/legal/disclosures" className="hover:text-[#00E5A0]">Risk Disclosures</Link></li>
              <li><Link href="/legal/methodology" className="hover:text-[#00E5A0]">Data Methodology & Sources</Link></li>
              <li><Link href="/legal/privacy" className="hover:text-[#00E5A0]">Privacy Policy</Link></li>
              <li><Link href="/legal/terms" className="hover:text-[#00E5A0]">Terms & Conditions</Link></li>
            </ul>
          </div>
        </div>

        <div className="mt-8 pt-6 border-t border-[var(--border-subtle)] flex flex-col sm:flex-row items-center justify-between gap-3 text-[11px] text-[var(--text-secondary)]">
          <span>© {new Date().getFullYear()} IPO Lens AI. Quantitative Indian IPO Research Platform.</span>
          <span>Data Attribution: NSE India • BSE India • SEBI Filings • RHP Documents (Demo Mode uses labeled simulated entities)</span>
        </div>
      </div>
    </footer>
  );
}
