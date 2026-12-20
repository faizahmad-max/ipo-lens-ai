"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { KeyRound, ShieldCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { AuthUser, saveAuthSession } from "@/lib/auth";

export default function AuthPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [errMsg, setErrMsg] = useState<string | null>(null);

  const authMutation = useMutation({
    mutationFn: () => {
      if (mode === "login") {
        return apiFetch<{ access_token: string; user: AuthUser }>("/auth/login", {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
      }
      return apiFetch<{ access_token: string; user: AuthUser }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({ email, full_name: fullName, password, preferred_language: "en" }),
      });
    },
    onSuccess: (res) => {
      saveAuthSession(res.access_token, res.user);
      router.push(res.user.role === "admin" ? "/admin" : "/dashboard");
    },
    onError: (e: Error) => setErrMsg(e.message),
  });

  const googleDemoMutation = useMutation({
    mutationFn: (googleEmail: string) =>
      apiFetch<{ access_token: string; user: AuthUser }>("/auth/google", {
        method: "POST",
        body: JSON.stringify({ id_token_or_email: googleEmail }),
      }),
    onSuccess: (res) => {
      saveAuthSession(res.access_token, res.user);
      router.push("/dashboard");
    },
    onError: (e: Error) => setErrMsg(e.message),
  });

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <div className="surface-card rounded-2xl p-6 space-y-5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#4F8CFF]/15 border border-[#4F8CFF]/30">
            <KeyRound className="h-4 w-4 text-[#4F8CFF]" />
          </div>
          <div>
            <h1 className="font-heading text-lg font-bold">
              {mode === "login" ? "Sign In to IPO Lens AI" : "Create Research Account"}
            </h1>
            <p className="text-xs text-[var(--text-secondary)]">Email & Google OAuth authentication</p>
          </div>
        </div>

        <div className="grid grid-cols-2 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] p-1 text-xs">
          <button
            type="button"
            onClick={() => setMode("login")}
            className={`rounded-md py-1.5 font-medium ${mode === "login" ? "bg-[#4F8CFF] text-white" : "text-[var(--text-secondary)]"}`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => setMode("register")}
            className={`rounded-md py-1.5 font-medium ${mode === "register" ? "bg-[#4F8CFF] text-white" : "text-[var(--text-secondary)]"}`}
          >
            Sign Up
          </button>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            setErrMsg(null);
            authMutation.mutate();
          }}
          className="space-y-3 text-xs"
        >
          {mode === "register" && (
            <div>
              <label className="block text-[var(--text-secondary)] mb-1">Full Name</label>
              <input
                type="text"
                required
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2"
              />
            </div>
          )}
          <div>
            <label className="block text-[var(--text-secondary)] mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2"
            />
          </div>
          <div>
            <label className="block text-[var(--text-secondary)] mb-1">Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] px-3 py-2"
            />
          </div>
          {errMsg && <p className="text-xs text-[#FF5263]">{errMsg}</p>}
          <button
            type="submit"
            disabled={authMutation.isPending}
            className="w-full rounded-lg bg-[#00E5A0] py-2.5 text-xs font-semibold text-[#080B12]"
          >
            {authMutation.isPending ? "Authenticating..." : mode === "login" ? "Sign In" : "Create Account"}
          </button>
        </form>

        <div className="border-t border-[var(--border-subtle)] pt-4 space-y-2">
          <button
            type="button"
            onClick={() => {
              const e = email.trim() || "researcher@ipolens.ai";
              googleDemoMutation.mutate(e);
            }}
            className="w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-secondary)] py-2 text-xs font-medium hover:border-[#4F8CFF]"
          >
            Continue with Google OAuth
          </button>

          <div className="rounded-lg bg-[#4F8CFF]/10 border border-[#4F8CFF]/25 p-3 text-[11px] text-[var(--text-secondary)] space-y-1">
            <div className="flex items-center gap-1 font-semibold text-[#4F8CFF]">
              <ShieldCheck className="h-3.5 w-3.5" /> Local Demo Mode Credentials
            </div>
            <div>Researcher: <code>demo@ipolens.ai</code> / <code>DemoPass#2026</code></div>
            <div>Admin: <code>admin@ipolens.ai</code> / <code>AdminPass#2026</code></div>
          </div>
        </div>
      </div>
    </div>
  );
}
