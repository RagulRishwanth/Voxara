"use client";

import React, { useState } from "react";
import Link from "next/link";
import { ArrowLeft, Loader2, Mail } from "lucide-react";
import { LogoMark } from "@/components/ui/Logo";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { api } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.forgotPassword(email.trim());
      setMessage(res.message);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not process reset request.");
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
            Reset Password
          </h1>
          <p className="text-sm text-muted">
            Enter your advisor email address to receive password reset instructions.
          </p>
        </div>

        <div className="rounded-3xl bg-card border border-line p-6 shadow-[0_12px_32px_-16px_rgba(35,136,217,0.18)] space-y-4">
          {error && (
            <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3 text-xs text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}
          {message && (
            <div className="rounded-xl bg-tint border border-line p-3 text-xs text-ink leading-relaxed">
              {message}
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

            <button
              type="submit"
              disabled={loading}
              suppressHydrationWarning
              className="btn-brand w-full h-12 inline-flex items-center justify-center gap-2 rounded-xl text-sm font-bold disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>Send Reset Link</span>
            </button>
          </form>

          <Link
            href="/login"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-accent"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Sign In</span>
          </Link>
        </div>
      </div>
    </div>
  );
}
