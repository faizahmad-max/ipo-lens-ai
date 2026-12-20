"use client";

import React from "react";

export function DataStatusBadge({
  status,
  provider,
}: {
  status?: string | null;
  provider?: string | null;
}) {
  const s = (status || "not_available").toLowerCase();
  const cfg =
    s === "fresh"
      ? { dot: "bg-[#00E5A0]", text: "text-[#00E5A0]", bg: "bg-[#00E5A0]/10 border-[#00E5A0]/30", label: "Fresh Verified" }
      : s === "delayed"
      ? { dot: "bg-[#FFB547]", text: "text-[#FFB547]", bg: "bg-[#FFB547]/10 border-[#FFB547]/30", label: "Delayed / Stale" }
      : s === "unavailable"
      ? { dot: "bg-[#FF5263]", text: "text-[#FF5263]", bg: "bg-[#FF5263]/10 border-[#FF5263]/30", label: "Source Unavailable" }
      : { dot: "bg-[#94A3B8]", text: "text-[#94A3B8]", bg: "bg-white/5 border-[var(--border-subtle)]", label: "Not Available" };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10px] font-medium ${cfg.bg} ${cfg.text}`}
      title={provider ? `Source: ${provider}` : undefined}
    >
      <span className={`h-1.5 w-1.5 rounded-full ${cfg.dot}`} />
      <span>{cfg.label}</span>
    </span>
  );
}
