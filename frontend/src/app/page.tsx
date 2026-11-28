"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  BarChart3,
  Bell,
  Calendar,
  Check,
  ChevronRight,
  Clock,
  FileText,
  Flame,
  KeyRound,
  Mic,
  Search,
  UserPlus,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { CustomerModal } from "@/components/CustomerModal";
import { IntentBadge, MeetingNumberPill, StatusBadge } from "@/components/ui/Badges";
import { Eyebrow, Pill } from "@/components/ui/primitives";
import { Waveform } from "@/components/ui/Waveform";
import { api } from "@/lib/api";
import { formatDateShort, formatDuration, getStoredUser } from "@/lib/auth";
import type { DashboardSummary } from "@/lib/types";

export default function DashboardPage() {
  const router = useRouter();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [customerModalOpen, setCustomerModalOpen] = useState(false);

  const [greeting, setGreeting] = useState("Welcome");

  useEffect(() => {
    const hour = new Date().getHours();
    const part = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
    const first = (getStoredUser()?.full_name || "").trim().split(/\s+/)[0];
    setGreeting(first ? `${part}, ${first}` : part);
  }, []);

  const [searchQuery, setSearchQuery] = useState("");
  const [intentFilter, setIntentFilter] = useState<string>("all");
  const [statusFilter, setStatusFilter] = useState<string>("all");

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getDashboard();
      setSummary(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const filteredMeetings = useMemo(() => {
    const list = summary?.recent_meetings || [];
    return list.filter((m) => {
      if (intentFilter !== "all" && (m.buying_intent || "").toLowerCase() !== intentFilter) {
        return false;
      }
      if (statusFilter === "cancelled") {
        if (m.recording_status !== "cancelled") return false;
      } else if (statusFilter !== "all" && m.processing_status !== statusFilter) {
        return false;
      }
      if (searchQuery.trim()) {
        const q = searchQuery.trim().toLowerCase();
        const hay = `${m.customer_name || ""} meeting ${m.meeting_number_display} ${m.title} ${m.insurance_type || ""}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [summary?.recent_meetings, intentFilter, statusFilter, searchQuery]);

  const maxWeekly = Math.max(1, ...(summary?.weekly_activity || []).map((w) => w.count));

  const handleMarkFollowUpDone = async (followupId: string) => {
    try {
      await api.updateFollowUp(followupId, { status: "completed" });
      loadDashboard();
    } catch {
      // ignore
    }
  };

  const missingApiKeys =
    summary && (!summary.ai_status.sarvam_configured || !summary.ai_status.gemini_configured);

  return (
    <AppShell
      title={greeting}
      subtitle="Here is what needs your attention today"
      onRefresh={loadDashboard}
      refreshing={loading}
    >
      <div className="space-y-6">
        {error && (
          <div className="flex items-start gap-2.5 rounded-2xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-4 text-sm text-rose-700 dark:text-rose-300">
            <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Backend Connection Issue</p>
              <p className="text-xs mt-0.5">{error}</p>
            </div>
          </div>
        )}

        {/* API Keys Setup Prompt (shown subtly when user has not configured Sarvam or Gemini yet) */}
        {missingApiKeys && (
          <Link
            href="/profile?tab=api-keys"
            className="flex items-center justify-between gap-3 rounded-2xl bg-tint border border-accent-2/50 px-4 py-3 text-xs hover:border-accent transition-colors"
          >
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-surface text-accent">
                <KeyRound className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <p className="font-bold text-ink">
                  Configure your Sarvam AI &amp; Google Gemini API keys
                </p>
                <p className="text-muted truncate">
                  {!summary.ai_status.sarvam_configured && !summary.ai_status.gemini_configured
                    ? "Connect your personal API keys in Settings → API Configuration to transcribe and analyse meetings."
                    : !summary.ai_status.sarvam_configured
                    ? "Sarvam AI key required for speech-to-text transcription."
                    : "Google Gemini key required for AI conversation intelligence."}
                </p>
              </div>
            </div>
            <span className="text-[11px] font-extrabold text-accent shrink-0">
              Configure →
            </span>
          </Link>
        )}

        {/* Hero: eyebrow, headline, waveform, primary action */}
        <section
          className="vx-card relative overflow-hidden p-6 sm:p-8"
          style={{ background: "radial-gradient(90% 140% at 100% 0%, var(--vx-hero-a), var(--vx-card) 60%)" }}
        >
          <div className="flex flex-col nav:flex-row nav:items-center justify-between gap-6">
            <div className="min-w-0">
              <Eyebrow>
                <span className="h-1.5 w-1.5 rounded-full bg-vx-green" />
                Record → Transcribe → Analyse
              </Eyebrow>
              <h2 className="font-display text-[26px] sm:text-[28px] font-bold leading-tight mt-4 mb-2">
                Turn every conversation into insight.
              </h2>
              <p className="text-sm text-muted max-w-[520px] leading-relaxed">
                Each meeting is numbered automatically, transcribed cleanly, and turned into a branded insight report
                with Gemini-grounded analysis.
              </p>
              <div className="mt-5 max-w-full overflow-hidden">
                <Waveform bars={40} />
              </div>
            </div>

            <Link
              href="/record"
              className="btn-brand inline-flex items-center justify-center gap-2.5 rounded-[16px] px-6 py-4 text-[15px] font-semibold shrink-0 transition active:scale-[0.98]"
            >
              <Mic className="h-[18px] w-[18px]" />
              <span>Start new meeting</span>
            </Link>
          </div>
        </section>

        {/* Dashboard Metrics (Clean 2-Column Mobile Grid / 4-Column Desktop, Real DB Numbers) */}
        <section className="grid grid-cols-2 nav:grid-cols-4 gap-3.5">
          <Link
            href="/customers"
            className="rounded-2xl bg-card border border-line p-4 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] hover:border-accent transition-colors"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-muted">Total Customers</span>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-tint text-accent">
                <Users className="h-4.5 w-4.5" />
              </div>
            </div>
            <p className="mt-3 text-2xl sm:text-3xl font-extrabold tracking-tight text-ink">
              {loading ? "—" : summary?.total_customers ?? 0}
            </p>
          </Link>

          <button
            type="button"
            onClick={() => {
              setIntentFilter("all");
              setStatusFilter("all");
            }}
            className="text-left rounded-2xl bg-card border border-line p-4 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] hover:border-accent transition-colors"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-muted">Total Meetings</span>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-tint text-accent">
                <Mic className="h-4.5 w-4.5" />
              </div>
            </div>
            <p className="mt-3 text-2xl sm:text-3xl font-extrabold tracking-tight text-ink">
              {loading ? "—" : summary?.total_meetings ?? 0}
            </p>
          </button>

          <a
            href="#pending-followups"
            className="rounded-2xl bg-card border border-line p-4 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] hover:border-accent transition-colors"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-muted">Pending Follow-ups</span>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-vx-amber-soft text-accent">
                <Bell className="h-4.5 w-4.5" />
              </div>
            </div>
            <p className="mt-3 text-2xl sm:text-3xl font-extrabold tracking-tight text-ink">
              {loading ? "—" : summary?.pending_followups ?? 0}
            </p>
          </a>

          <button
            type="button"
            onClick={() => setIntentFilter((prev) => (prev === "high" ? "all" : "high"))}
            className={`text-left rounded-2xl border p-4 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] transition-colors ${
              intentFilter === "high"
                ? "bg-tint border-accent ring-2 ring-accent/20"
                : "bg-card border-line hover:border-accent"
            }`}
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-muted">High-Intent Leads</span>
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-vx-green-soft text-vx-green">
                <Flame className="h-4.5 w-4.5" />
              </div>
            </div>
            <div className="mt-3 flex items-baseline justify-between">
              <p className="text-2xl sm:text-3xl font-extrabold tracking-tight text-ink">
                {loading ? "—" : summary?.high_intent_leads ?? 0}
              </p>
              <span className="text-[10px] font-bold text-accent">
                {intentFilter === "high" ? "Filtered ✓" : "Filter"}
              </span>
            </div>
          </button>
        </section>

        {/* Quick Actions + Weekly Meeting Activity */}
        <div className="grid grid-cols-1 nav:grid-cols-2 gap-4">
          <section className="rounded-2xl bg-card border border-line p-5 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] space-y-3.5">
            <h3 className="text-xs font-bold uppercase tracking-wider text-muted">
              Quick Actions
            </h3>
            <div className="flex gap-2.5 overflow-x-auto nav:grid nav:grid-cols-2 nav:gap-3 pb-0.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
              <Link
                href="/record"
                className="flex shrink-0 items-center gap-3 whitespace-nowrap rounded-full nav:rounded-[14px] bg-surface border border-line hover:border-accent p-3.5 text-xs font-bold text-ink transition-colors"
              >
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-tint text-accent">
                  <Mic className="h-4 w-4" />
                </div>
                <span>New Meeting</span>
              </Link>
              <button
                type="button"
                onClick={() => setCustomerModalOpen(true)}
                className="flex shrink-0 items-center gap-3 whitespace-nowrap rounded-full nav:rounded-[14px] bg-surface border border-line hover:border-accent p-3.5 text-xs font-bold text-ink text-left transition-colors"
              >
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-tint text-accent">
                  <UserPlus className="h-4 w-4" />
                </div>
                <span>Add Customer</span>
              </button>
              <Link
                href="/customers"
                className="flex shrink-0 items-center gap-3 whitespace-nowrap rounded-full nav:rounded-[14px] bg-surface border border-line hover:border-accent p-3.5 text-xs font-bold text-ink transition-colors"
              >
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-tint text-accent">
                  <Users className="h-4 w-4" />
                </div>
                <span>Customers</span>
              </Link>
              <Link
                href="/reports"
                className="flex shrink-0 items-center gap-3 whitespace-nowrap rounded-full nav:rounded-[14px] bg-surface border border-line hover:border-accent p-3.5 text-xs font-bold text-ink transition-colors"
              >
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-tint text-accent">
                  <FileText className="h-4 w-4" />
                </div>
                <span>Reports</span>
              </Link>
            </div>
          </section>

          {/* Real 7-Day Weekly Meeting Activity */}
          <section className="rounded-2xl bg-card border border-line p-5 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] space-y-3">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-muted flex items-center gap-1.5">
                <BarChart3 className="h-3.5 w-3.5 text-accent" />
                <span>Weekly Activity (7 Days)</span>
              </h3>
              <span className="text-xs font-bold text-ink">
                {(summary?.weekly_activity || []).reduce((acc, w) => acc + w.count, 0)} meetings
              </span>
            </div>
            <div className="grid grid-cols-7 gap-2 items-end h-24 pt-2">
              {(summary?.weekly_activity || []).map((day) => {
                const pct = Math.max(10, Math.round((day.count / maxWeekly) * 100));
                return (
                  <div key={day.date} className="flex flex-col items-center gap-1 h-full justify-end">
                    <span className="text-[10px] font-bold text-muted">
                      {day.count > 0 ? day.count : ""}
                    </span>
                    <div className="w-full max-w-[28px] flex-1 flex items-end">
                      <div
                        className={`w-full rounded-t-md transition-all ${
                          day.count > 0
                            ? "bg-gradient-to-t from-accent to-accent-2"
                            : "bg-tint"
                        }`}
                        style={{ height: `${pct}%` }}
                      />
                    </div>
                    <span className="text-[10px] font-medium text-muted">{day.label}</span>
                  </div>
                );
              })}
            </div>
          </section>
        </div>

        {/* Pending Follow-ups Section */}
        {summary?.pending_followup_items && summary.pending_followup_items.length > 0 && (
          <section id="pending-followups" className="space-y-3">
            <h3 className="text-sm font-bold text-ink flex items-center gap-2 px-0.5">
              <Bell className="h-4 w-4 text-accent" />
              <span>Pending Follow-ups ({summary.pending_followups})</span>
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {summary.pending_followup_items.slice(0, 4).map((f) => (
                <div
                  key={f.id}
                  className="rounded-2xl bg-card border border-line p-4 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] flex flex-col justify-between gap-3"
                >
                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <Link
                        href={`/meetings/${f.meeting_id}`}
                        className="text-xs font-bold text-ink hover:text-accent truncate"
                      >
                        {f.customer_name || "Customer"}
                        {f.meeting_number ? ` — Meeting ${String(f.meeting_number).padStart(2, "0")}` : ""}
                      </Link>
                      <Pill tone="amber">Pending</Pill>
                    </div>
                    <p className="text-xs text-muted line-clamp-2 leading-relaxed">
                      {f.message}
                    </p>
                  </div>
                  <div className="flex items-center justify-between pt-2 border-t border-line/70">
                    <Link
                      href={`/meetings/${f.meeting_id}`}
                      className="text-xs font-bold text-accent hover:underline"
                    >
                      Open Meeting →
                    </Link>
                    <button
                      type="button"
                      onClick={() => handleMarkFollowUpDone(f.id)}
                      className="inline-flex items-center gap-1 rounded-[10px] bg-vx-green-soft px-3 py-1.5 text-xs font-semibold text-vx-green hover:brightness-95"
                    >
                      <Check className="h-3 w-3" />
                      Mark Done
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Recent Meetings with Search & Filtering */}
        <section className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 px-0.5">
            <h3 className="text-sm font-bold text-ink">
              Recent Meetings ({filteredMeetings.length} of {summary?.total_meetings ?? 0})
            </h3>
            <Link href="/reports" className="text-xs font-bold text-accent hover:underline">
              All Reports
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5">
            <div className="relative sm:col-span-1">
              <Search className="h-4 w-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search customer, title, or meeting #..."
                className="w-full h-10 rounded-xl border border-line bg-card pl-9 pr-3 text-xs focus:border-accent focus:outline-none"
              />
            </div>
            <select
              value={intentFilter}
              onChange={(e) => setIntentFilter(e.target.value)}
              className="h-10 rounded-xl border border-line bg-card px-3 text-xs font-medium focus:border-accent focus:outline-none"
            >
              <option value="all">All Buying Intents</option>
              <option value="high">High Intent</option>
              <option value="medium">Medium Intent</option>
              <option value="low">Low Intent</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="h-10 rounded-xl border border-line bg-card px-3 text-xs font-medium focus:border-accent focus:outline-none"
            >
              <option value="all">All Statuses</option>
              <option value="completed">Completed</option>
              <option value="failed">Failed</option>
              <option value="cancelled">Cancelled</option>
              <option value="pending">Pending</option>
            </select>
          </div>

          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((n) => (
                <div
                  key={n}
                  className="h-24 rounded-2xl bg-tint/60 animate-pulse"
                />
              ))}
            </div>
          ) : filteredMeetings.length > 0 ? (
            <div className="space-y-3">
              {filteredMeetings.map((m) => {
                const targetHref =
                  m.processing_status === "completed"
                    ? `/meetings/${m.id}`
                    : `/meetings/${m.id}/processing`;

                return (
                  <Link
                    key={m.id}
                    href={targetHref}
                    className="block rounded-2xl bg-card border border-line p-4 shadow-[0_6px_18px_-10px_rgba(16,27,46,0.08)] hover:border-accent transition-colors"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <p className="text-sm font-bold text-ink truncate">
                            {m.customer_name || "Customer"} — Meeting {m.meeting_number_display}
                          </p>
                          <MeetingNumberPill numberDisplay={m.meeting_number_display} />
                        </div>
                        <p className="text-xs text-muted truncate">{m.title}</p>
                      </div>
                      <ChevronRight className="h-4.5 w-4.5 text-muted shrink-0 mt-0.5" />
                    </div>

                    <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
                      <span className="inline-flex items-center gap-1">
                        <Calendar className="h-3.5 w-3.5" />
                        {formatDateShort(m.meeting_date)}
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <Clock className="h-3.5 w-3.5" />
                        {formatDuration(m.duration_seconds)}
                      </span>
                      {m.insurance_type && (
                        <span className="rounded-full bg-tint px-2.5 py-0.5 font-semibold text-accent">
                          {m.insurance_type}
                        </span>
                      )}
                      {m.buying_intent && <IntentBadge level={m.buying_intent} />}
                      <StatusBadge status={m.processing_status} recordingStatus={m.recording_status} />
                    </div>
                  </Link>
                );
              })}
            </div>
          ) : (
            <div className="rounded-2xl bg-card border border-dashed border-line p-8 text-center space-y-3">
              <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-tint text-accent">
                <Mic className="h-6 w-6" />
              </div>
              <div className="space-y-1">
                <p className="text-sm font-bold text-ink">
                  {searchQuery || intentFilter !== "all" || statusFilter !== "all"
                    ? "No meetings match your filters"
                    : "No meetings recorded yet"}
                </p>
                <p className="text-xs text-muted max-w-xs mx-auto">
                  {searchQuery || intentFilter !== "all" || statusFilter !== "all"
                    ? "Try clearing your search or status filter."
                    : "Add your first customer and record a consultation to automatically generate insights and a PDF report."}
                </p>
              </div>
              <Link
                href="/record"
                className="btn-brand inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-bold"
              >
                <Mic className="h-4 w-4" />
                <span>Start First Meeting</span>
              </Link>
            </div>
          )}
        </section>
      </div>

      <CustomerModal
        open={customerModalOpen}
        onClose={() => setCustomerModalOpen(false)}
        onSaved={(customer) => {
          loadDashboard();
          router.push(`/customers/${customer.id}`);
        }}
      />
    </AppShell>
  );
}
