"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Calendar,
  ChevronRight,
  Clock,
  Download,
  Edit3,
  FileText,
  Mail,
  MapPin,
  MessageCircle,
  Mic,
  Phone,
  Trash2,
  Users,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { CustomerModal } from "@/components/CustomerModal";
import { ApprovedBadge, IntentBadge, MeetingNumberPill, StatusBadge } from "@/components/ui/Badges";
import { api } from "@/lib/api";
import { formatDateShort, formatDateTime, formatDuration } from "@/lib/auth";
import type { CustomerProfileDetail } from "@/lib/types";

export default function CustomerDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [customer, setCustomer] = useState<CustomerProfileDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const loadCustomer = useCallback(async () => {
    if (!params?.id) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.getCustomer(params.id);
      setCustomer(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to load customer profile.");
    } finally {
      setLoading(false);
    }
  }, [params?.id]);

  useEffect(() => {
    loadCustomer();
  }, [loadCustomer]);

  const handleDelete = async () => {
    if (!customer) return;
    if (!window.confirm(`Delete ${customer.name} and all associated meetings, transcripts, and reports?`)) {
      return;
    }
    setDeleting(true);
    try {
      await api.deleteCustomer(customer.id);
      router.push("/customers");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete customer.");
      setDeleting(false);
    }
  };

  return (
    <AppShell
      title={customer?.name || "Customer Profile"}
      subtitle={
        customer
          ? `${customer.meetings_count} Meeting${customer.meetings_count === 1 ? "" : "s"} • ${customer.location || "Client Overview"}`
          : "Client Overview"
      }
      headerAction={
        customer && (
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setEditOpen(true)}
              className="h-9 px-3 inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface text-xs font-semibold"
            >
              <Edit3 className="h-3.5 w-3.5" />
              <span>Edit</span>
            </button>
            <Link
              href={`/record?customerId=${customer.id}`}
              className="h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl btn-brand text-white text-xs font-bold shadow-xs"
            >
              <Mic className="h-3.5 w-3.5" />
              <span>Start New Meeting</span>
            </Link>
          </div>
        )
      }
    >
      <div className="space-y-5">
        <Link
          href="/customers"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-ink dark:hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Customers</span>
        </Link>

        {error && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-4 text-xs text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {loading || !customer ? (
          <div className="h-44 rounded-2xl bg-tint/60 animate-pulse" />
        ) : (
          <>
            {/* Profile Details & Meeting Summary Strip */}
            <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <h2 className="text-lg font-extrabold text-ink">{customer.name}</h2>
                  <p className="text-xs text-muted mt-0.5">Added {formatDateShort(customer.created_at)}</p>
                </div>
                {customer.latest_intent && <IntentBadge level={customer.latest_intent} />}
              </div>

              {/* Relationship Metrics: Total Meetings, First Meeting, Most Recent Meeting */}
              <div className="grid grid-cols-3 gap-2.5">
                <div className="rounded-xl bg-tint border border-line text-ink p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-accent">Total Meetings</p>
                  <p className="text-xl font-extrabold mt-1">{customer.meetings_count}</p>
                </div>
                <div className="rounded-xl bg-surface border border-line p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-muted">First Meeting</p>
                  <p className="text-xs font-bold text-ink mt-1.5">
                    {customer.first_meeting_date ? formatDateShort(customer.first_meeting_date) : "—"}
                  </p>
                </div>
                <div className="rounded-xl bg-surface border border-line p-3">
                  <p className="text-[10px] font-bold uppercase tracking-wider text-muted">Most Recent</p>
                  <p className="text-xs font-bold text-ink mt-1.5">
                    {customer.last_meeting_date ? formatDateShort(customer.last_meeting_date) : "—"}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                <div className="rounded-xl bg-surface p-3">
                  <p className="text-muted font-medium flex items-center gap-1">
                    <Phone className="h-3 w-3" /> Phone
                  </p>
                  <p className="font-semibold text-ink mt-1">
                    {customer.phone || "Not provided"}
                  </p>
                </div>
                <div className="rounded-xl bg-surface p-3">
                  <p className="text-muted font-medium flex items-center gap-1">
                    <Mail className="h-3 w-3" /> Email
                  </p>
                  <p className="font-semibold text-ink mt-1 truncate">
                    {customer.email || "Not provided"}
                  </p>
                </div>
                <div className="rounded-xl bg-surface p-3">
                  <p className="text-muted font-medium flex items-center gap-1">
                    <MapPin className="h-3 w-3" /> Location
                  </p>
                  <p className="font-semibold text-ink mt-1">
                    {customer.location || "Not provided"}
                  </p>
                </div>
                <div className="rounded-xl bg-surface p-3">
                  <p className="text-muted font-medium">Age</p>
                  <p className="font-semibold text-ink mt-1">
                    {customer.age != null ? `${customer.age} yrs` : "Not provided"}
                  </p>
                </div>
                <div className="rounded-xl bg-surface p-3">
                  <p className="text-muted font-medium flex items-center gap-1">
                    <Users className="h-3 w-3" /> Family Size
                  </p>
                  <p className="font-semibold text-ink mt-1">
                    {customer.family_size != null ? `${customer.family_size} members` : "Not provided"}
                  </p>
                </div>
              </div>

              {customer.notes && (
                <div className="rounded-xl bg-surface p-3.5 text-xs text-muted">
                  <p className="font-bold text-muted uppercase tracking-wide text-[10px] mb-1">Advisor Notes</p>
                  <p className="whitespace-pre-wrap leading-relaxed">{customer.notes}</p>
                </div>
              )}
            </section>

            {/* Dedicated Meeting History Section */}
            <section className="space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-ink">
                  Meeting History ({customer.meetings.length})
                </h3>
                <Link
                  href={`/record?customerId=${customer.id}`}
                  className="text-xs font-bold text-accent hover:underline"
                >
                  + Start Meeting {String((customer.last_meeting_number ?? customer.meetings_count) + 1).padStart(2, "0")}
                </Link>
              </div>
              {customer.meetings.length === 0 ? (
                <div className="rounded-2xl bg-card border border-dashed border-line p-6 text-center space-y-2">
                  <p className="text-xs text-muted">No meetings recorded for {customer.name} yet.</p>
                  <Link
                    href={`/record?customerId=${customer.id}`}
                    className="inline-flex items-center gap-1.5 rounded-xl btn-brand text-white px-4 py-2 text-xs font-bold"
                  >
                    <Mic className="h-3.5 w-3.5" />
                    <span>Start Meeting 01</span>
                  </Link>
                </div>
              ) : (
                <div className="space-y-2.5">
                  {customer.meetings.map((m) => (
                    <Link
                      key={m.id}
                      href={m.processing_status === "completed" ? `/meetings/${m.id}` : `/meetings/${m.id}/processing`}
                      className="block rounded-2xl bg-card border border-line p-4 hover:border-accent transition-colors"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <MeetingNumberPill numberDisplay={m.meeting_number_display} />
                            <p className="text-sm font-bold text-ink truncate">
                              {m.title}
                            </p>
                          </div>
                        </div>
                        <ChevronRight className="h-4.5 w-4.5 text-muted shrink-0 mt-0.5" />
                      </div>
                      <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-muted">
                        <span className="inline-flex items-center gap-1">
                          <Calendar className="h-3.5 w-3.5" /> {formatDateTime(m.meeting_date)}
                        </span>
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5" /> {formatDuration(m.duration_seconds)}
                        </span>
                        {m.insurance_type && (
                          <span className="rounded-full bg-tint px-2 py-0.5 text-accent font-medium">
                            {m.insurance_type}
                          </span>
                        )}
                        {m.buying_intent && <IntentBadge level={m.buying_intent} />}
                        <StatusBadge status={m.processing_status} recordingStatus={m.recording_status} />
                        {m.has_report && (
                          <span className="rounded-full bg-tint px-2 py-0.5 font-semibold text-accent">
                            PDF Ready
                          </span>
                        )}
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </section>

            {/* Report History */}
            <section className="space-y-3">
              <h3 className="text-sm font-bold text-ink">
                Report History ({customer.reports.length})
              </h3>
              {customer.reports.length === 0 ? (
                <p className="text-xs text-muted rounded-2xl bg-card border border-line p-4">
                  No PDF intelligence reports generated yet.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {customer.reports.map((r) => (
                    <div
                      key={r.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-card border border-line p-4"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-tint text-accent">
                          <FileText className="h-5 w-5" />
                        </div>
                        <div className="min-w-0 space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <MeetingNumberPill numberDisplay={r.meeting_number_display} />
                            <span
                              className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-bold ${
                                r.report_type === "customer"
                                  ? "bg-vx-green-soft text-vx-green"
                                  : "bg-tint text-accent"
                              }`}
                            >
                              {r.report_type === "customer" ? "Customer Report" : "Agent Report"}
                            </span>
                            <p className="text-sm font-bold text-ink truncate">{r.filename}</p>
                          </div>
                          <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                            <span>{r.meeting_title || "Meeting"} • {formatDateTime(r.generated_at)}</span>
                            <ApprovedBadge status={r.approval_status} />
                          </div>
                        </div>
                      </div>
                      <a
                        href={api.getReportDownloadUrl(r.id)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className={`h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl text-xs font-bold shrink-0 ${
                          r.report_type === "customer"
                            ? "bg-vx-green-soft text-vx-green border border-vx-green/40 hover:opacity-90"
                            : "btn-brand text-white"
                        }`}
                      >
                        <Download className="h-3.5 w-3.5" />
                        <span>{r.report_type === "customer" ? "Download Customer Report" : "Download Agent Report"}</span>
                      </a>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Follow-up History */}
            <section className="space-y-3">
              <h3 className="text-sm font-bold text-ink">
                Follow-up History ({customer.followups.length})
              </h3>
              {customer.followups.length === 0 ? (
                <p className="text-xs text-muted rounded-2xl bg-card border border-line p-4">
                  No WhatsApp follow-ups drafted yet.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {customer.followups.map((f) => (
                    <div
                      key={f.id}
                      className="rounded-2xl bg-card border border-line p-4 space-y-2"
                    >
                      <div className="flex items-center justify-between text-xs">
                        <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-700 dark:text-emerald-400">
                          <MessageCircle className="h-3.5 w-3.5" /> WhatsApp Draft
                        </span>
                        <span className="capitalize rounded-full bg-tint/70 px-2.5 py-0.5 text-[11px] font-semibold">
                          {f.status}
                        </span>
                      </div>
                      <p className="text-xs text-ink whitespace-pre-wrap leading-relaxed">
                        {f.message}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Danger Zone */}
            <div className="pt-4 border-t border-line flex justify-end">
              <button
                type="button"
                disabled={deleting}
                onClick={handleDelete}
                className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 px-4 py-2.5 text-xs font-bold text-rose-700 dark:text-rose-300 hover:bg-rose-100"
              >
                <Trash2 className="h-4 w-4" />
                <span>{deleting ? "Deleting..." : "Delete Customer"}</span>
              </button>
            </div>
          </>
        )}
      </div>

      <CustomerModal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        existingCustomer={customer}
        onSaved={() => loadCustomer()}
      />
    </AppShell>
  );
}
