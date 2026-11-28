"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertCircle, Loader2 } from "lucide-react";
import { LogoMark } from "@/components/ui/Logo";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { api } from "@/lib/api";
import { saveSession } from "@/lib/auth";

export default function RegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [agencyName, setAgencyName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setInfo(null);
    try {
      const res = await api.register({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        agency_name: agencyName.trim() || undefined,
        phone: phone.trim() || undefined,
      });
      if (res.access_token) {
        saveSession(res);
        router.push("/");
      } else {
        setInfo(res.message || "Account created! Please check your email and then sign in.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not register account.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-page flex flex-col justify-center px-4 py-10 relative transition-colors">
      <ThemeToggle className="absolute top-5 right-5 h-10 w-10" />

      <div className="w-full max-w-md mx-auto space-y-6">
        <div className="text-center space-y-2">
          <LogoMark size={52} />
          <h1 className="text-2xl font-extrabold tracking-tight text-ink">
            Create Advisor Account
          </h1>
          <p className="text-sm text-muted">
            Your advisor profile automatically appears on generated insight PDF reports.
          </p>
        </div>

        <div className="rounded-3xl bg-card border border-line p-6 shadow-[0_12px_32px_-16px_rgba(35,136,217,0.18)] space-y-4">
          {error && (
            <div className="flex items-start gap-2 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3 text-xs font-medium text-rose-700 dark:text-rose-300">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}
          {info && (
            <div className="rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 p-3 text-xs font-medium text-emerald-700 dark:text-emerald-300">
              {info}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-ink mb-1">
                Full Name *
              </label>
              <input
                type="text"
                required
                suppressHydrationWarning
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Karthik Subramanian"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none"
              />
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">
                  Agency / Practice
                </label>
                <input
                  type="text"
                  suppressHydrationWarning
                  value={agencyName}
                  onChange={(e) => setAgencyName(e.target.value)}
                  placeholder="Belief Insurance Advisory"
                  className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-ink mb-1">
                  Phone
                </label>
                <input
                  type="tel"
                  suppressHydrationWarning
                  value={phone}
                  onChange={(e) => setPhone(e.target.value)}
                  placeholder="+91 98400 12345"
                  className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-ink mb-1">
                Email Address *
              </label>
              <input
                type="email"
                required
                suppressHydrationWarning
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@agency.in"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-ink mb-1">
                Password * (min 6 characters)
              </label>
              <input
                type="password"
                required
                minLength={6}
                suppressHydrationWarning
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              suppressHydrationWarning
              className="btn-brand w-full h-12 inline-flex items-center justify-center gap-2 rounded-xl text-sm font-bold disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>Register &amp; Continue</span>
            </button>
          </form>

          <p className="text-center text-xs text-muted pt-2 border-t border-line">
            Already have an account?{" "}
            <Link href="/login" className="font-bold text-accent hover:underline">
              Sign In
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
