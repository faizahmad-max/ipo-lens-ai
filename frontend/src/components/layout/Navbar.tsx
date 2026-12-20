"use client";

import React, { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Activity, Menu, Moon, Sun, X, Languages, ShieldCheck } from "lucide-react";
import { useAppContext } from "@/components/providers/AppProviders";

const NAV_LINKS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/dashboard?status=upcoming", label: "Upcoming IPOs" },
  { href: "/dashboard?status=open", label: "Ongoing IPOs" },
  { href: "/dashboard?status=listed", label: "Listed IPOs" },
  { href: "/news", label: "IPO News" },
  { href: "/compare", label: "IPO Comparison" },
  { href: "/historical", label: "Historical Analytics" },
  { href: "/model-performance", label: "Model Performance" },
  { href: "/pricing", label: "Pricing" },
];

export function Navbar() {
  const pathname = usePathname();
  const { theme, toggleTheme, language, setLanguage, user, logout } = useAppContext();
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-50 border-b border-[var(--border-subtle)] bg-[var(--bg-primary)]/95 backdrop-blur-sm">
      <div className="mx-auto flex max-w-[1440px] items-center justify-between px-4 py-3 sm:px-6">
        <div className="flex items-center gap-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#00E5A0]/15 border border-[#00E5A0]/40">
              <Activity className="h-4 w-4 text-[#00E5A0]" />
            </div>
            <div className="leading-tight">
              <span className="font-heading text-base font-bold tracking-tight text-[var(--text-primary)]">
                IPO Lens <span className="text-[#00E5A0]">AI</span>
              </span>
              <span className="hidden sm:block text-[10px] uppercase tracking-wider text-[var(--text-secondary)]">
                Quantitative IPO Research
              </span>
            </div>
          </Link>

          <nav className="hidden xl:flex items-center gap-1">
            {NAV_LINKS.map((item) => {
              const active = pathname === item.href.split("?")[0] && !item.href.includes("?");
              return (
                <Link
                  key={item.label}
                  href={item.href}
                  className={`rounded-md px-2.5 py-1.5 text-xs font-medium transition-colors ${
                    active
                      ? "bg-[#4F8CFF]/15 text-[#4F8CFF]"
                      : "text-[var(--text-secondary)] hover:text-[var(--text-primary)] hover:bg-white/5"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setLanguage(language === "en" ? "hinglish" : "en")}
            title="Toggle English / Hinglish AI Explanations"
            className="hidden sm:inline-flex items-center gap-1.5 rounded-md border border-[var(--border-subtle)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            <Languages className="h-3.5 w-3.5 text-[#4F8CFF]" />
            <span>{language === "en" ? "EN" : "Hinglish"}</span>
          </button>

          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle color theme"
            className="rounded-md border border-[var(--border-subtle)] p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>

          {user ? (
            <div className="hidden sm:flex items-center gap-2">
              {user.role === "admin" && (
                <Link
                  href="/admin"
                  className="inline-flex items-center gap-1 rounded-md border border-[#FFB547]/40 bg-[#FFB547]/10 px-2.5 py-1.5 text-xs font-medium text-[#FFB547]"
                >
                  <ShieldCheck className="h-3.5 w-3.5" />
                  Admin
                </Link>
              )}
              <Link
                href="/dashboard"
                className="rounded-md bg-[var(--bg-card)] border border-[var(--border-subtle)] px-3 py-1.5 text-xs font-medium text-[var(--text-primary)]"
              >
                {user.full_name.split(" ")[0]} ({user.subscription_plan})
              </Link>
              <button
                type="button"
                onClick={logout}
                className="rounded-md px-2.5 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[#FF5263]"
              >
                Logout
              </button>
            </div>
          ) : (
            <div className="hidden sm:flex items-center gap-2">
              <Link
                href="/auth"
                className="rounded-md px-3 py-1.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                Login
              </Link>
              <Link
                href="/dashboard"
                className="rounded-md bg-[#00E5A0] px-3.5 py-1.5 text-xs font-semibold text-[#080B12] hover:bg-[#00cf90] transition-colors"
              >
                Get Started
              </Link>
            </div>
          )}

          <button
            type="button"
            onClick={() => setMobileOpen((v) => !v)}
            className="xl:hidden rounded-md border border-[var(--border-subtle)] p-1.5 text-[var(--text-secondary)]"
            aria-label="Toggle Menu"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="xl:hidden border-t border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-4 py-3 space-y-1">
          {NAV_LINKS.map((item) => (
            <Link
              key={item.label}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className="block rounded-md px-3 py-2 text-sm text-[var(--text-secondary)] hover:bg-white/5 hover:text-[var(--text-primary)]"
            >
              {item.label}
            </Link>
          ))}
          <div className="pt-2 flex items-center gap-2 border-t border-[var(--border-subtle)]">
            <Link
              href="/auth"
              onClick={() => setMobileOpen(false)}
              className="flex-1 text-center rounded-md border border-[var(--border-subtle)] py-2 text-xs font-medium"
            >
              {user ? "Account" : "Login"}
            </Link>
            <Link
              href="/dashboard"
              onClick={() => setMobileOpen(false)}
              className="flex-1 text-center rounded-md bg-[#00E5A0] py-2 text-xs font-semibold text-[#080B12]"
            >
              Get Started
            </Link>
          </div>
        </div>
      )}
    </header>
  );
}
