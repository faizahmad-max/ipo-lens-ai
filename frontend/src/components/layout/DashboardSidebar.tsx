"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import {
  Activity,
  BarChart2,
  Bell,
  Bookmark,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Clock,
  CreditCard,
  FileText,
  GitCompare,
  History,
  Layers,
  LayoutDashboard,
  Newspaper,
  Radio,
  Settings,
  Shield,
  TrendingUp,
} from "lucide-react";

const SIDEBAR_ITEMS = [
  { label: "Overview", href: "/dashboard", icon: LayoutDashboard },
  { label: "Upcoming IPOs", href: "/dashboard?status=upcoming", icon: Clock },
  { label: "Open IPOs", href: "/dashboard?status=open", icon: Radio },
  { label: "Closed IPOs", href: "/dashboard?status=closed", icon: Layers },
  { label: "Listed IPOs", href: "/dashboard?status=listed", icon: TrendingUp },
  { label: "SME IPOs", href: "/dashboard?board=sme", icon: Activity },
  { label: "IPO News", href: "/news", icon: Newspaper },
  { label: "Compare IPOs", href: "/compare", icon: GitCompare },
  { label: "AI Research", href: "/rhp-analyzer", icon: FileText },
  { label: "Historical Analysis", href: "/historical", icon: History },
  { label: "Prediction History", href: "/model-performance#ledger", icon: BarChart2 },
  { label: "Model Performance", href: "/model-performance", icon: Shield },
  { label: "IPO Calendar", href: "/calendar", icon: Calendar },
  { label: "Watchlist", href: "/dashboard?tab=watchlist", icon: Bookmark },
  { label: "Alerts", href: "/dashboard?tab=alerts", icon: Bell },
  { label: "Subscription", href: "/pricing", icon: CreditCard },
  { label: "Settings", href: "/auth", icon: Settings },
];

export function DashboardSidebar() {
  const [collapsed, setCollapsed] = useState(false);
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const currentFull = `${pathname}${searchParams.toString() ? `?${searchParams.toString()}` : ""}`;

  return (
    <aside
      className={`hidden lg:flex flex-col border-r border-[var(--border-subtle)] bg-[var(--bg-secondary)] transition-all duration-200 ${
        collapsed ? "w-16" : "w-56"
      }`}
    >
      <div className="flex items-center justify-between px-3 py-3 border-b border-[var(--border-subtle)]">
        {!collapsed && <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">Terminal Nav</span>}
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          className="rounded p-1 text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
          aria-label="Toggle sidebar"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <nav className="flex-1 space-y-0.5 p-2 overflow-y-auto">
        {SIDEBAR_ITEMS.map((item) => {
          const active = currentFull === item.href || (item.href === "/dashboard" && currentFull === "/dashboard");
          const Icon = item.icon;
          return (
            <Link
              key={item.label}
              href={item.href}
              title={item.label}
              className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium transition-colors ${
                active
                  ? "bg-[#4F8CFF]/15 text-[#4F8CFF]"
                  : "text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{item.label}</span>}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
