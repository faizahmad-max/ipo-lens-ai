"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, CreditCard, Lock, ShieldAlert } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppContext } from "@/components/providers/AppProviders";
import { formatDateShort } from "@/lib/formatters";

interface Plan {
  code: string;
  name: string;
  price_inr_monthly: number;
  features: string[];
  regulated_features_locked: boolean;
  lock_reason: string | null;
}

interface SubStatus {
  plan_code: string;
  status: string;
  is_test_mode: boolean;
  cancel_at_period_end: boolean;
  paid_research_enabled: boolean;
  invoices: Array<{
    id: string;
    invoice_number: string | null;
    amount_inr: number;
    currency: string;
    status: string;
    is_test_mode: boolean;
    created_at: string;
  }>;
}

export default function PricingPage() {
  const { user } = useAppContext();
  const queryClient = useQueryClient();
  const [msg, setMsg] = useState<string | null>(null);

  const { data: plans = [] } = useQuery({
    queryKey: ["billing-plans"],
    queryFn: () => apiFetch<Plan[]>("/billing/plans"),
  });

  const { data: subStatus } = useQuery({
    queryKey: ["billing-status"],
    queryFn: () => apiFetch<SubStatus>("/billing/status"),
    enabled: Boolean(user),
  });

  const upgradeMutation = useMutation({
    mutationFn: async (planCode: string) => {
      const order = await apiFetch<{
        order_id: string;
        amount_paise: number;
        plan_code: string;
        is_simulated_gateway: boolean;
        compliance_notice: string;
      }>("/billing/checkout", {
        method: "POST",
        body: JSON.stringify({ plan_code: planCode }),
      });

      // In local test-mode sandbox without live Razorpay modal script, simulate verified test checkout
      if (order.is_simulated_gateway) {
        return apiFetch<{ verified: boolean; plan_code: string }>("/billing/verify", {
          method: "POST",
          body: JSON.stringify({
            razorpay_order_id: order.order_id,
            razorpay_payment_id: `pay_test_${Date.now()}`,
            razorpay_signature: "test_mode_verified",
            plan_code: planCode,
          }),
        });
      }
      return order;
    },
    onSuccess: () => {
      setMsg("Test-mode subscription updated. Note: Regulated research features remain disabled pending compliance approval.");
      queryClient.invalidateQueries({ queryKey: ["billing-status"] });
    },
    onError: (e: Error) => setMsg(e.message),
  });

  const cancelMutation = useMutation({
    mutationFn: () => apiFetch("/billing/cancel", { method: "POST" }),
    onSuccess: () => {
      setMsg("Subscription cancelled and reverted to Free Plan.");
      queryClient.invalidateQueries({ queryKey: ["billing-status"] });
    },
  });

  return (
    <div className="mx-auto max-w-[1200px] px-4 py-8 sm:px-6 space-y-6">
      <div>
        <h1 className="font-heading text-2xl font-bold flex items-center gap-2">
          <CreditCard className="h-6 w-6 text-[#00E5A0]" />
          Subscription Plans (Razorpay Test Mode)
        </h1>
        <p className="text-xs text-[var(--text-secondary)] mt-1">
          Test-mode checkout & invoice ledger for integration verification. Paid forecasting remains disabled pending regulatory review.
        </p>
      </div>

      <div className="rounded-lg border border-[#FFB547]/30 bg-[#FFB547]/10 p-4 flex items-start gap-2.5 text-xs text-[var(--text-secondary)]">
        <ShieldAlert className="h-4 w-4 text-[#FFB547] shrink-0 mt-0.5" />
        <span>
          <strong>Compliance Notice:</strong> Paid forecasting and regulated research features remain disabled until applicable SEBI/regulatory clearance. Razorpay runs strictly in Test Mode.
        </span>
      </div>

      {msg && (
        <div className="rounded-lg border border-[#00E5A0]/40 bg-[#00E5A0]/10 p-3 text-xs text-[#00E5A0]">{msg}</div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        {plans.map((p) => {
          const isCurrent = subStatus?.plan_code === p.code;
          return (
            <div key={p.code} className="surface-card rounded-xl p-6 flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between">
                  <h2 className="font-heading text-lg font-bold">{p.name}</h2>
                  {p.regulated_features_locked && (
                    <span className="inline-flex items-center gap-1 rounded bg-[#FFB547]/15 px-2 py-0.5 text-[10px] font-medium text-[#FFB547]">
                      <Lock className="h-3 w-3" /> Gated
                    </span>
                  )}
                </div>
                <div className="mt-3 font-mono-num text-3xl font-bold">
                  ₹{p.price_inr_monthly}
                  <span className="text-xs font-normal text-[var(--text-secondary)]">/month</span>
                </div>
                <ul className="mt-5 space-y-2 text-xs text-[var(--text-secondary)]">
                  {p.features.map((f) => (
                    <li key={f} className="flex items-center gap-2">
                      <Check className="h-3.5 w-3.5 text-[#00E5A0] shrink-0" />
                      <span>{f}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-6">
                {!user ? (
                  <Link href="/auth" className="block w-full rounded-lg bg-[#4F8CFF] py-2.5 text-center text-xs font-semibold text-white">
                    Sign In to Manage Plan
                  </Link>
                ) : isCurrent ? (
                  <div className="space-y-2">
                    <div className="w-full rounded-lg border border-[#00E5A0]/40 bg-[#00E5A0]/10 py-2 text-center text-xs font-semibold text-[#00E5A0]">
                      Current Active Plan (Test Mode)
                    </div>
                    {p.code !== "free" && (
                      <button
                        type="button"
                        onClick={() => cancelMutation.mutate()}
                        className="w-full text-[11px] text-[#FF5263] hover:underline"
                      >
                        Cancel Subscription
                      </button>
                    )}
                  </div>
                ) : p.code === "free" ? (
                  <div className="text-center text-xs text-[var(--text-secondary)] py-2">Default Free Tier</div>
                ) : (
                  <button
                    type="button"
                    onClick={() => upgradeMutation.mutate(p.code)}
                    disabled={upgradeMutation.isPending}
                    className="w-full rounded-lg bg-[#00E5A0] py-2.5 text-xs font-semibold text-[#080B12] hover:bg-[#00cf90]"
                  >
                    {upgradeMutation.isPending ? "Processing Test Order..." : `Test-Mode Checkout (${p.name})`}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {user && subStatus && subStatus.invoices.length > 0 && (
        <div className="surface-card rounded-xl p-5">
          <h3 className="font-heading text-base font-bold mb-3">Test-Mode Invoice History</h3>
          <table className="w-full text-left text-xs font-mono-num">
            <thead className="border-b border-[var(--border-subtle)] text-[var(--text-secondary)]">
              <tr>
                <th className="py-2">Invoice #</th>
                <th className="py-2">Amount</th>
                <th className="py-2">Status</th>
                <th className="py-2">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {subStatus.invoices.map((inv) => (
                <tr key={inv.id}>
                  <td className="py-2">{inv.invoice_number ?? inv.id.slice(0, 10)}</td>
                  <td className="py-2">₹{inv.amount_inr} {inv.currency}</td>
                  <td className="py-2 uppercase text-[#00E5A0]">{inv.status} (Test)</td>
                  <td className="py-2">{formatDateShort(inv.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
