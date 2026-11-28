"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import {
  Calendar,
  Download,
  ExternalLink,
  FileText,
  Filter,
  Loader2,
  RefreshCw,
  Shield,
  Trash2,
  UserCheck,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ApprovedBadge, IntentBadge, MeetingNumberPill } from "@/components/ui/Badges";
import { api } from "@/lib/api";
import { formatDateTime, getStoredUser } from "@/lib/auth";
import type { Customer, ReportItem, ReportType } from "@/lib/types";

interface GroupedMeetingReports {
  meeting_id: string;
  primary: ReportItem;
  agentReport?: ReportItem;
  customerReport?: ReportItem;
}

export default function ReportsPage() {
  const [reports, setReports] = useState<ReportItem[]>([]);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyMeetingId, setBusyMeetingId] = useState<string | null>(null);

  // Filters: Customer, Meeting Number, Date, Buying Intent, Report Approval Status
  const [customerId, setCustomerId] = useState("");
  const [meetingNumber, setMeetingNumber] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [buyingIntent, setBuyingIntent] = useState("");
  const [approvalStatus, setApprovalStatus] = useState("");

  useEffect(() => {
    api
      .listCustomers()
      .then((list) => setCustomers(list))
      .catch(() => {});
  }, []);

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listReports({
        customer_id: customerId || undefined,
        meeting_number: meetingNumber ? Number(meetingNumber) : undefined,
        date_from: dateFrom || undefined,
        buying_intent: buyingIntent || undefined,
        approval_status: approvalStatus || undefined,
      });
      setReports(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load reports.");
    } finally {
      setLoading(false);
    }
  }, [customerId, meetingNumber, dateFrom, buyingIntent, approvalStatus]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  // Group Agent + Customer PDFs under the same meeting card so the advisor never confuses them
  const groupedMeetings = useMemo<GroupedMeetingReports[]>(() => {
    const map = new Map<string, GroupedMeetingReports>();
    for (const r of reports) {
      const existing = map.get(r.meeting_id);
      const isCustomer = r.report_type === "customer";
      if (!existing) {
        map.set(r.meeting_id, {
          meeting_id: r.meeting_id,
          primary: r,
          agentReport: isCustomer ? undefined : r,
          customerReport: isCustomer ? r : undefined,
        });
      } else {
        if (isCustomer) {
          existing.customerReport = existing.customerReport || r;
        } else {
          existing.agentReport = existing.agentReport || r;
          existing.primary = r;
        }
      }
    }
    return Array.from(map.values());
  }, [reports]);

  const handleRegenerateBoth = async (meetingId: string) => {
    setBusyMeetingId(meetingId);
    setError(null);
    try {
      const user = getStoredUser();
      const dual = await api.generateDualReports(meetingId, {
        agent_name: user?.full_name,
        agency_name: user?.agency_name,
        agent_phone: user?.phone,
        agent_email: user?.email,
        privacy_mode: "internal",
      });
      if (dual.errors && Object.keys(dual.errors).length > 0) {
        const msg = Object.entries(dual.errors)
          .map(([k, v]) => `${k}: ${v}`)
          .join("; ");
        setError(`Partial report generation error — ${msg}`);
      }
      await loadReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not regenerate reports.");
    } finally {
      setBusyMeetingId(null);
    }
  };

  const handleGenerateSingle = async (meetingId: string, reportType: ReportType) => {
    setBusyMeetingId(meetingId);
    setError(null);
    try {
      const user = getStoredUser();
      await api.generateReport(meetingId, {
        agent_name: user?.full_name,
        agency_name: user?.agency_name,
        agent_phone: user?.phone,
        agent_email: user?.email,
        privacy_mode: reportType === "customer" ? "shareable" : "internal",
        report_type: reportType,
      });
      await loadReports();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Could not generate ${reportType} report.`);
    } finally {
      setBusyMeetingId(null);
    }
  };

  const handleDeleteMeetingReports = async (group: GroupedMeetingReports) => {
    const label = `${group.primary.customer_name || "Customer"} — Meeting ${group.primary.meeting_number_display}`;
    if (!window.confirm(`Delete all PDF reports for ${label}?`)) {
      return;
    }
    setBusyMeetingId(group.meeting_id);
    setError(null);
    try {
      const targets = [group.agentReport, group.customerReport].filter(
        (r): r is ReportItem => Boolean(r)
      );
      await Promise.all(targets.map((r) => api.deleteReport(r.id)));
      setReports((prev) => prev.filter((item) => item.meeting_id !== group.meeting_id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete report.");
    } finally {
      setBusyMeetingId(null);
    }
  };

  const hasFilters = Boolean(customerId || meetingNumber || dateFrom || buyingIntent || approvalStatus);

  return (
    <AppShell
      title="Reports"
      subtitle="Dual Agent & Customer Consultation PDFs"
      onRefresh={loadReports}
      refreshing={loading}
    >
      <div className="space-y-4">
        {/* Filter Bar */}
        <section className="vx-card p-4 sm:p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-muted flex items-center gap-1.5">
              <Filter className="h-3.5 w-3.5 text-accent" />
              <span>Filter Reports</span>
            </span>
            {hasFilters && (
              <button
                type="button"
                onClick={() => {
                  setCustomerId("");
                  setMeetingNumber("");
                  setDateFrom("");
                  setBuyingIntent("");
                  setApprovalStatus("");
                }}
                className="text-xs font-semibold text-accent hover:underline"
              >
                Reset Filters
              </button>
            )}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            <select
              aria-label="Filter by customer"
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
              className="col-span-2 sm:col-span-1 h-10 rounded-xl border border-line bg-surface px-2.5 text-xs"
            >
              <option value="">All Customers</option>
              {customers.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>

            <input
              type="number"
              min={1}
              value={meetingNumber}
              onChange={(e) => setMeetingNumber(e.target.value)}
              placeholder="Meeting # (e.g. 1)"
              className="h-10 rounded-xl border border-line bg-surface px-2.5 text-xs"
            />

            <input
              type="date"
              aria-label="From date"
              value={dateFrom}
              onChange={(e) => setDateFrom(e.target.value)}
              className="h-10 rounded-xl border border-line bg-surface px-2.5 text-xs"
            />

            <select
              aria-label="Filter by buying intent"
              value={buyingIntent}
              onChange={(e) => setBuyingIntent(e.target.value)}
              className="h-10 rounded-xl border border-line bg-surface px-2.5 text-xs"
            >
              <option value="">All Intents</option>
              <option value="high">High Intent</option>
              <option value="medium">Medium Intent</option>
              <option value="low">Low Intent</option>
            </select>

            <select
              aria-label="Filter by approval status"
              value={approvalStatus}
              onChange={(e) => setApprovalStatus(e.target.value)}
              className="h-10 rounded-xl border border-line bg-surface px-2.5 text-xs"
            >
              <option value="">All Statuses</option>
              <option value="pending_advisor_review">Pending Review</option>
              <option value="advisor_reviewed">Advisor Reviewed</option>
              <option value="approved">Approved</option>
              <option value="finalised">Finalised</option>
            </select>
          </div>
        </section>

        {error && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3.5 text-xs text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {loading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="h-36 rounded-2xl bg-tint/60 animate-pulse" />
            ))}
          </div>
        ) : groupedMeetings.length === 0 ? (
          <div className="vx-card border-dashed p-8 text-center space-y-3">
            <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-tint text-accent">
              <FileText className="h-6 w-6" />
            </div>
            <div>
              <p className="text-sm font-bold text-ink">
                {hasFilters ? "No reports match your filters" : "No PDF reports generated yet"}
              </p>
              <p className="text-xs text-muted mt-1">
                {hasFilters
                  ? "Try adjusting or resetting your filter selections."
                  : "Complete a meeting recording to automatically generate both an Agent Report and a Customer Report."}
              </p>
            </div>
            {!hasFilters && (
              <Link
                href="/record"
                className="inline-flex items-center gap-2 rounded-xl btn-brand text-white px-4 py-2.5 text-xs font-bold"
              >
                Start New Meeting
              </Link>
            )}
          </div>
        ) : (
          <div className="space-y-3.5">
            {groupedMeetings.map((group) => {
              const r = group.primary;
              const isBusy = busyMeetingId === group.meeting_id;
              return (
                <div key={group.meeting_id} className="vx-card p-5 space-y-4">
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-3 min-w-0">
                      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-tint text-accent">
                        <FileText className="h-5 w-5" />
                      </div>
                      <div className="min-w-0 space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <MeetingNumberPill numberDisplay={r.meeting_number_display} />
                          <Link
                            href={`/meetings/${r.meeting_id}`}
                            className="text-sm font-bold text-ink hover:text-accent truncate"
                          >
                            {r.customer_name || "Customer"} — Meeting {r.meeting_number_display}
                          </Link>
                        </div>
                        <p className="text-xs font-medium text-muted truncate">
                          {r.meeting_title || "Insurance Consultation"}
                        </p>
                        <div className="flex flex-wrap items-center gap-2 pt-0.5 text-xs text-muted">
                          <span className="inline-flex items-center gap-1">
                            <Calendar className="h-3.5 w-3.5" />
                            {formatDateTime(r.meeting_date || r.generated_at)}
                          </span>
                          {r.insurance_type && (
                            <span className="rounded-full bg-tint px-2.5 py-0.5 text-accent font-medium">
                              {r.insurance_type}
                            </span>
                          )}
                          {r.buying_intent && <IntentBadge level={r.buying_intent} />}
                          <ApprovedBadge status={r.approval_status} />
                        </div>
                      </div>
                    </div>

                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleDeleteMeetingReports(group)}
                      aria-label="Delete reports"
                      className="h-9 px-2.5 inline-flex items-center gap-1 rounded-xl text-xs font-semibold text-rose-600 dark:text-rose-400 hover:bg-rose-50 dark:hover:bg-rose-950/50 disabled:opacity-50 shrink-0"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      <span className="hidden sm:inline">Delete</span>
                    </button>
                  </div>

                  {/* Dual PDF Download Row — Visually Distinct Agent vs Customer Reports */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-3 border-t border-line">
                    {/* PDF A: Agent Report (Internal) */}
                    <div className="rounded-xl bg-surface border border-line p-3 flex flex-wrap items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
                          <Shield className="h-3.5 w-3.5 text-accent shrink-0" />
                          <span>Agent Report</span>
                          <span className="rounded-full bg-tint px-2 py-0.5 text-[10px] font-semibold text-accent">
                            Internal
                          </span>
                        </div>
                        <p className="text-[11px] text-muted truncate mt-0.5 font-mono">
                          {group.agentReport?.filename || "Not generated yet"}
                        </p>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {group.agentReport ? (
                          <>
                            <a
                              href={api.getReportDownloadUrl(group.agentReport.id, true)}
                              target="_blank"
                              rel="noopener noreferrer"
                              aria-label="Preview Agent Report"
                              className="h-8 w-8 inline-flex items-center justify-center rounded-lg border border-line bg-card text-muted hover:text-accent"
                            >
                              <ExternalLink className="h-3.5 w-3.5" />
                            </a>
                            <a
                              href={api.getReportDownloadUrl(group.agentReport.id)}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="h-8 px-3 inline-flex items-center gap-1.5 rounded-lg btn-brand text-white text-xs font-bold"
                            >
                              <Download className="h-3.5 w-3.5" />
                              <span>Download Agent Report</span>
                            </a>
                          </>
                        ) : (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleGenerateSingle(group.meeting_id, "agent")}
                            className="h-8 px-3 inline-flex items-center gap-1.5 rounded-lg border border-accent/40 bg-tint text-accent text-xs font-bold disabled:opacity-50"
                          >
                            {isBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                            <span>Generate Agent PDF</span>
                          </button>
                        )}
                      </div>
                    </div>

                    {/* PDF B: Customer Report (Customer-Facing) */}
                    <div className="rounded-xl bg-surface border border-line p-3 flex flex-wrap items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 text-xs font-bold text-ink">
                          <UserCheck className="h-3.5 w-3.5 text-vx-green shrink-0" />
                          <span>Customer Report</span>
                          <span className="rounded-full bg-vx-green-soft px-2 py-0.5 text-[10px] font-semibold text-vx-green">
                            Customer-Safe
                          </span>
                        </div>
                        <p className="text-[11px] text-muted truncate mt-0.5 font-mono">
                          {group.customerReport?.filename || "Not generated yet"}
                        </p>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {group.customerReport ? (
                          <>
                            <a
                              href={api.getReportDownloadUrl(group.customerReport.id, true)}
                              target="_blank"
                              rel="noopener noreferrer"
                              aria-label="Preview Customer Report"
                              className="h-8 w-8 inline-flex items-center justify-center rounded-lg border border-line bg-card text-muted hover:text-vx-green"
                            >
                              <ExternalLink className="h-3.5 w-3.5" />
                            </a>
                            <a
                              href={api.getReportDownloadUrl(group.customerReport.id)}
                              target="_blank"
                              rel="noopener noreferrer"
                              className="h-8 px-3 inline-flex items-center gap-1.5 rounded-lg bg-vx-green-soft border border-vx-green/40 text-vx-green text-xs font-bold hover:opacity-90"
                            >
                              <Download className="h-3.5 w-3.5" />
                              <span>Download Customer Report</span>
                            </a>
                          </>
                        ) : (
                          <button
                            type="button"
                            disabled={isBusy}
                            onClick={() => handleGenerateSingle(group.meeting_id, "customer")}
                            className="h-8 px-3 inline-flex items-center gap-1.5 rounded-lg bg-vx-green-soft border border-vx-green/40 text-vx-green text-xs font-bold disabled:opacity-50"
                          >
                            {isBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                            <span>Generate Customer PDF</span>
                          </button>
                        )}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center justify-end">
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleRegenerateBoth(group.meeting_id)}
                      className="h-8 px-3 inline-flex items-center gap-1.5 rounded-lg border border-line text-xs font-semibold text-muted hover:text-ink hover:bg-surface disabled:opacity-50"
                    >
                      {isBusy ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
                      <span>Regenerate Both PDFs</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}
