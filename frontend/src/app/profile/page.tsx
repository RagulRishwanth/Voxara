"use client";

import React, { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Building2,
  CheckCircle2,
  KeyRound,
  LogIn,
  LogOut,
  Mail,
  Moon,
  Phone,
  ShieldCheck,
  Sun,
  User,
} from "lucide-react";
import { ApiKeyConfigSection } from "@/components/ApiKeyConfigSection";
import { AppShell } from "@/components/AppShell";
import { useTheme } from "@/components/ThemeProvider";
import { clearSession, getStoredUser } from "@/lib/auth";
import type { AgentUser } from "@/lib/types";

function ProfileSettingsInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialTab = searchParams.get("tab") === "account" ? "account" : "api-keys";

  const { theme, setTheme } = useTheme();
  const [activeTab, setActiveTab] = useState<"api-keys" | "account">(initialTab);
  const [user, setUser] = useState<AgentUser | null>(null);

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  useEffect(() => {
    const t = searchParams.get("tab");
    if (t === "api-keys" || t === "account") {
      setActiveTab(t);
    }
  }, [searchParams]);

  const handleSignOut = () => {
    clearSession();
    setUser(null);
    router.push("/login");
  };

  return (
    <AppShell title="Settings" subtitle="API Configuration, Advisor Profile & Appearance">
      <div className="max-w-3xl mx-auto space-y-5">
        {/* Settings Section Switcher */}
        <div className="flex items-center gap-1.5 rounded-2xl bg-card border border-line p-1.5 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)]">
          <button
            type="button"
            onClick={() => setActiveTab("api-keys")}
            className={`flex-1 h-10 inline-flex items-center justify-center gap-2 rounded-xl text-xs sm:text-sm font-bold transition-colors ${
              activeTab === "api-keys"
                ? "btn-brand"
                : "text-muted hover:text-ink"
            }`}
          >
            <KeyRound className="h-4 w-4" />
            <span>API Configuration</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("account")}
            className={`flex-1 h-10 inline-flex items-center justify-center gap-2 rounded-xl text-xs sm:text-sm font-bold transition-colors ${
              activeTab === "account"
                ? "btn-brand"
                : "text-muted hover:text-ink"
            }`}
          >
            <User className="h-4 w-4" />
            <span>Advisor Profile &amp; Theme</span>
          </button>
        </div>

        {/* TAB 1: Settings -> API Configuration */}
        {activeTab === "api-keys" && <ApiKeyConfigSection />}

        {/* TAB 2: Advisor Account, Theme & Privacy */}
        {activeTab === "account" && (
          <div className="space-y-5">
            {/* Advisor Account Card */}
            <section className="rounded-2xl bg-card border border-line p-5 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] space-y-4">
              <div className="flex items-center gap-4">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-accent to-accent-2 text-white shadow-sm">
                  <User className="h-7 w-7" />
                </div>
                <div className="min-w-0">
                  <h2 className="text-base font-extrabold text-ink truncate">
                    {user?.full_name || "Advisor Profile"}
                  </h2>
                  <p className="text-xs text-muted">
                    {user?.auth_mode === "supabase"
                      ? "Authenticated via Supabase Auth"
                      : "Authenticated Advisor Session"}
                  </p>
                </div>
              </div>

              {user && (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs pt-1">
                  <div className="rounded-xl bg-surface border border-line p-3">
                    <p className="text-muted flex items-center gap-1">
                      <Mail className="h-3 w-3" /> Email
                    </p>
                    <p className="font-semibold text-ink mt-1 truncate">{user.email}</p>
                  </div>
                  <div className="rounded-xl bg-surface border border-line p-3">
                    <p className="text-muted flex items-center gap-1">
                      <Building2 className="h-3 w-3" /> Agency
                    </p>
                    <p className="font-semibold text-ink mt-1 truncate">
                      {user.agency_name || "Insurance Advisory"}
                    </p>
                  </div>
                  <div className="rounded-xl bg-surface border border-line p-3">
                    <p className="text-muted flex items-center gap-1">
                      <Phone className="h-3 w-3" /> Phone
                    </p>
                    <p className="font-semibold text-ink mt-1 truncate">
                      {user.phone || "Not provided"}
                    </p>
                  </div>
                </div>
              )}

              {/* Appearance Selector */}
              <div className="pt-3 border-t border-line space-y-2.5">
                <p className="text-xs font-bold uppercase tracking-wider text-muted">
                  Application Theme
                </p>
                <div className="grid grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() => setTheme("light")}
                    className={`h-11 px-4 inline-flex items-center justify-center gap-2 rounded-xl border text-xs font-bold transition-colors ${
                      theme === "light"
                        ? "bg-tint border-accent text-accent"
                        : "bg-surface border-line text-muted"
                    }`}
                  >
                    <Sun className="h-4 w-4" />
                    <span>Light Mode (Default)</span>
                  </button>
                  <button
                    type="button"
                    onClick={() => setTheme("dark")}
                    className={`h-11 px-4 inline-flex items-center justify-center gap-2 rounded-xl border text-xs font-bold transition-colors ${
                      theme === "dark"
                        ? "bg-tint border-accent text-accent"
                        : "bg-surface border-line text-muted"
                    }`}
                  >
                    <Moon className="h-4 w-4" />
                    <span>Dark Mode</span>
                  </button>
                </div>
              </div>

              <div className="pt-2 flex flex-wrap gap-3">
                {user ? (
                  <button
                    type="button"
                    onClick={handleSignOut}
                    className="h-11 px-4 inline-flex items-center gap-2 rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 text-xs font-bold text-rose-700 dark:text-rose-300"
                  >
                    <LogOut className="h-4 w-4" />
                    <span>Sign Out</span>
                  </button>
                ) : (
                  <Link
                    href="/login"
                    className="btn-brand h-11 px-5 inline-flex items-center gap-2 rounded-xl text-xs font-bold"
                  >
                    <LogIn className="h-4 w-4" />
                    <span>Sign In / Register</span>
                  </Link>
                )}
              </div>
            </section>

            {/* Security & Privacy Guardrails */}
            <section className="rounded-2xl bg-card border border-line p-5 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] space-y-3">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-5 w-5 text-accent" />
                <h3 className="text-sm font-bold text-ink">
                  Privacy &amp; Compliance Guardrails
                </h3>
              </div>
              <ul className="space-y-2 text-xs text-muted">
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="h-4 w-4 text-accent shrink-0 mt-0.5" />
                  <span>Explicit customer consent is mandatory before any recording or audio upload can begin.</span>
                </li>
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="h-4 w-4 text-accent shrink-0 mt-0.5" />
                  <span>Your Sarvam AI and Gemini API keys are encrypted server-side per user and never exposed to browser storage or frontend code.</span>
                </li>
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="h-4 w-4 text-accent shrink-0 mt-0.5" />
                  <span>Raw customer audio is automatically deleted after successful pipeline completion unless retention is explicitly enabled.</span>
                </li>
                <li className="flex items-start gap-2">
                  <CheckCircle2 className="h-4 w-4 text-accent shrink-0 mt-0.5" />
                  <span>WhatsApp follow-up drafts always require manual advisor approval and are never sent automatically.</span>
                </li>
              </ul>
            </section>
          </div>
        )}
      </div>
    </AppShell>
  );
}

export default function ProfilePage() {
  return (
    <Suspense
      fallback={
        <AppShell title="Settings" subtitle="Loading settings...">
          <div className="max-w-3xl mx-auto h-56 rounded-2xl bg-tint/50 animate-pulse" />
        </AppShell>
      }
    >
      <ProfileSettingsInner />
    </Suspense>
  );
}
