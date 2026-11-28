"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2, Lock, Mail, Sparkles } from "lucide-react";
import { useTheme } from "@/components/ThemeProvider";
import { LogoMark } from "@/components/ui/Logo";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { api } from "@/lib/api";
import { saveSession } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const { syncFromServer } = useTheme();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [authMode, setAuthMode] = useState<"supabase" | "dev">("dev");

  useEffect(() => {
    api
      .getAuthConfig()
      .then((cfg) => setAuthMode(cfg.auth_mode))
      .catch(() => setAuthMode("dev"));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const res = await api.login(email.trim(), password);
      saveSession(res);
      await syncFromServer();
      const params = new URLSearchParams(window.location.search);
      const next = params.get("next");
      router.push(next && next.startsWith("/") ? next : "/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in.");
    } finally {
      setLoading(false);
    }
  };

  const fillDemoAgent = () => {
    setEmail("agent@insurevoice.in");
    setPassword("InsureVoice@2026");
  };

  return (
    <div className="min-h-screen bg-page flex flex-col justify-center px-4 py-10 relative transition-colors">
      <ThemeToggle className="absolute top-5 right-5 h-10 w-10" />

      <div className="w-full max-w-md mx-auto space-y-6">
        <div className="text-center space-y-2">
          <LogoMark size={56} />
          <h1 className="text-2xl font-extrabold tracking-tight text-ink">
            Welcome to Voxara
          </h1>
          <p className="text-sm text-muted">
            Intelligence behind voice.
          </p>
        </div>

        <div className="vx-card p-6 sm:p-7 space-y-5">
          {authMode === "dev" && (
            <div className="rounded-2xl bg-tint/80 border border-line p-3.5 text-xs text-ink space-y-2">
              <div className="flex items-center gap-1.5 font-bold text-accent">
                <Sparkles className="h-3.5 w-3.5" />
                <span>Local Development Mode Active</span>
              </div>
              <p className="text-muted">
                Sign in with the local demo advisor or register your own advisor profile.
              </p>
              <button
                type="button"
                suppressHydrationWarning
                onClick={fillDemoAgent}
                className="btn-brand inline-flex items-center rounded-lg px-3 py-1.5 font-bold"
              >
                Fill Demo Advisor Credentials
              </button>
            </div>
          )}

          {error && (
            <div className="flex items-start gap-2 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3 text-xs font-medium text-rose-700 dark:text-rose-300">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">
                Email Address
              </label>
              <div className="relative">
                <Mail className="h-4 w-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  suppressHydrationWarning
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="agent@insurevoice.in"
                  className="vx-input pl-10 pr-3.5"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label className="block text-xs font-semibold text-ink">
                  Password
                </label>
                <Link
                  href="/forgot-password"
                  className="text-xs font-semibold text-accent hover:underline"
                >
                  Forgot password?
                </Link>
              </div>
              <div className="relative">
                <Lock className="h-4 w-4 text-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="password"
                  required
                  minLength={6}
                  suppressHydrationWarning
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="vx-input pl-10 pr-3.5"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              suppressHydrationWarning
              className="btn-brand w-full h-12 inline-flex items-center justify-center gap-2 rounded-xl text-sm font-bold disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>Sign In</span>
            </button>
          </form>

          <div className="pt-2 border-t border-line flex items-center justify-between text-xs text-muted">
            <span>New to Voxara?</span>
            <Link href="/register" className="font-bold text-accent hover:underline">
              Create Advisor Account
            </Link>
          </div>
        </div>

        <p className="text-center text-xs text-muted">
          Sign in with your authorized advisor profile to access customers, recordings, and reports.
        </p>
      </div>
    </div>
  );
}
