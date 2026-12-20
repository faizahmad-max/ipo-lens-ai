"use client";

import React, { createContext, useContext, useEffect, useState } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { AuthUser, clearAuthSession, getStoredUser } from "@/lib/auth";

interface AppCtx {
  theme: "dark" | "light";
  toggleTheme: () => void;
  language: "en" | "hinglish";
  setLanguage: (lang: "en" | "hinglish") => void;
  user: AuthUser | null;
  logout: () => void;
}

const AppContext = createContext<AppCtx>({
  theme: "dark",
  toggleTheme: () => {},
  language: "en",
  setLanguage: () => {},
  user: null,
  logout: () => {},
});

export function useAppContext() {
  return useContext(AppContext);
}

export function AppProviders({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            retry: 1,
          },
        },
      })
  );

  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [language, setLanguage] = useState<"en" | "hinglish">("en");
  const [user, setUser] = useState<AuthUser | null>(null);

  useEffect(() => {
    setUser(getStoredUser());
    const syncAuth = () => setUser(getStoredUser());
    window.addEventListener("ipolens-auth-changed", syncAuth);
    return () => window.removeEventListener("ipolens-auth-changed", syncAuth);
  }, []);

  const toggleTheme = () => {
    setTheme((prev) => {
      const next = prev === "dark" ? "light" : "dark";
      if (typeof document !== "undefined") {
        document.documentElement.classList.toggle("light", next === "light");
      }
      return next;
    });
  };

  const logout = () => {
    clearAuthSession();
    setUser(null);
  };

  return (
    <QueryClientProvider client={queryClient}>
      <AppContext.Provider value={{ theme, toggleTheme, language, setLanguage, user, logout }}>
        {children}
      </AppContext.Provider>
    </QueryClientProvider>
  );
}
