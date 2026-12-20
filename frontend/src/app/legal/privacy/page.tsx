import React from "react";

export default function PrivacyPage() {
  return (
    <div className="mx-auto max-w-3xl px-4 py-10 space-y-4 text-xs leading-relaxed text-[var(--text-secondary)]">
      <h1 className="font-heading text-2xl font-bold text-[var(--text-primary)]">Privacy Policy</h1>
      <p>
        IPO Lens AI collects only essential account details (email, name, language preference) and user-configured watchlists or uploaded research documents to deliver platform functionality.
      </p>
      <p>
        Passwords are salted and hashed with bcrypt. Payment processing uses Razorpay Test Mode; no raw card credentials are stored on IPO Lens AI servers. All administrative actions are logged in immutable audit trails.
      </p>
    </div>
  );
}
