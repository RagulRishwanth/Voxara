"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Calendar,
  CheckCircle2,
  Clock,
  Download,
  FileText,
  Languages,
  RefreshCw,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { IntelligenceEditor } from "@/components/IntelligenceEditor";
import { MeetingProductAnalysisCard } from "@/components/MeetingProductAnalysisCard";
import { MeetingNumberPill, StatusBadge } from "@/components/ui/Badges";
import { api } from "@/lib/api";
import { formatDateTime, formatDuration, getStoredUser } from "@/lib/auth";
import type {
  ApprovalStatus,
  CustomerIntelligence,
  MeetingDetailResponse,
  MeetingProductAnalysisResponse,
  PrivacyMode,
} from "@/lib/types";

export default function MeetingIntelligencePage() {
  const params = useParams<{ id: string }>();
  const meetingId = params?.id;

  const [detail, setDetail] = useState<MeetingDetailResponse | null>(null);
  const [productAnalysis, setProductAnalysis] = useState<MeetingProductAnalysisResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [generatingPdf, setGeneratingPdf] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const loadDetail = useCallback(async () => {
    if (!meetingId) return;
    setLoading(true);
    setError(null);
    try {
      const [data, prodData] = await Promise.all([
        api.getMeeting(meetingId),
        api.getMeetingProductAnalysis(meetingId).catch(() => null),
      ]);
      setDetail(data);
      setProductAnalysis(prodData);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load meeting intelligence.");
    } finally {
      setLoading(false);
    }
  }, [meetingId]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 3500);
  };

  const handleSave = async (updated: CustomerIntelligence, approvalStatus: ApprovalStatus) => {
    if (!meetingId) return;
    setSaving(true);
    setError(null);
    try {
      const approved = approvalStatus === "approved" || approvalStatus === "finalised";
      const saved = await api.updateIntelligence(meetingId, updated, approved, approvalStatus);
      setDetail((prev) => (prev ? { ...prev, intelligence: saved } : prev));
      showToast(`Saved with status: ${approvalStatus.replace(/_/g, " ")}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save edits.");
    } finally {
      setSaving(false);
    }
  };

  const handleGeneratePdf = async (
    updated: CustomerIntelligence,
    approvalStatus: ApprovalStatus,
    privacyMode: PrivacyMode
  ) => {
    if (!meetingId) return;
    setGeneratingPdf(true);
    setError(null);
    try {
      const approved = approvalStatus === "approved" || approvalStatus === "finalised";
      const saved = await api.updateIntelligence(meetingId, updated, approved, approvalStatus);
      const user = getStoredUser();
      const dual = await api.generateDualReports(meetingId, {
        agent_name: user?.full_name,
        agency_name: user?.agency_name,
        agent_phone: user?.phone,
        agent_email: user?.email,
        privacy_mode: privacyMode,
      });
      const nextReports = [dual.agent_report, dual.customer_report].filter(
        (r): r is NonNullable<typeof r> => Boolean(r)
      );
      setDetail((prev) =>
        prev
          ? {
              ...prev,
              intelligence: saved,
              reports: nextReports.length > 0 ? nextReports : prev.reports,
            }
          : prev
      );
      if (dual.errors && Object.keys(dual.errors).length > 0) {
        const errMsg = Object.entries(dual.errors)
          .map(([k, v]) => `${k} report: ${v}`)
          .join("; ");
        setError(`Partial generation error — ${errMsg}`);
      } else {
        showToast("Agent Report & Customer Report regenerated and ready to download!");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate PDF report.");
    } finally {
      setGeneratingPdf(false);
    }
  };

  const handleMarkWhatsAppSent = async () => {
    const firstFollowup = detail?.followups?.[0];
    if (!firstFollowup) return;
    try {
      await api.updateFollowUp(firstFollowup.id, { status: "sent" });
      loadDetail();
    } catch {
      // non-fatal
    }
  };

  const agentReport = detail?.reports?.find((r) => (r.report_type || "agent") === "agent") || detail?.reports?.[0];
  const customerReport = detail?.reports?.find((r) => r.report_type === "customer");

  return (
    <AppShell
      title={
        detail?.customer?.name && detail?.meeting?.meeting_number_display
          ? `${detail.customer.name} — Meeting ${detail.meeting.meeting_number_display}`
          : detail?.customer?.name || "Meeting Intelligence"
      }
      subtitle={detail?.meeting?.title || "Conversation Insights"}
      headerAction={
        meetingId && (
          <Link
            href={`/meetings/${meetingId}/transcript`}
            className="h-9 px-3 inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface text-xs font-semibold text-ink"
          >
            <Languages className="h-3.5 w-3.5 text-accent" />
            <span>Transcript</span>
          </Link>
        )
      }
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link
            href={detail?.meeting?.customer_id ? `/customers/${detail.meeting.customer_id}` : "/"}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-ink dark:hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back</span>
          </Link>

          {detail?.meeting && (
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
              <MeetingNumberPill numberDisplay={detail.meeting.meeting_number_display} />
              <span className="inline-flex items-center gap-1">
                <Calendar className="h-3.5 w-3.5" />
                {formatDateTime(detail.meeting.meeting_date)}
              </span>
              <span className="inline-flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                {formatDuration(detail.meeting.duration_seconds)}
              </span>
              <StatusBadge status={detail.meeting.processing_status} recordingStatus={detail.meeting.recording_status} />
            </div>
          )}
        </div>

        {toast && (
          <div className="flex items-center gap-2 rounded-xl bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 px-4 py-3 text-xs font-semibold text-emerald-800 dark:text-emerald-200">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{toast}</span>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-2 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-4 text-xs text-rose-700 dark:text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="space-y-4">
            <div className="h-28 rounded-2xl bg-tint/60 animate-pulse" />
            <div className="h-64 rounded-2xl bg-tint/60 animate-pulse" />
          </div>
        ) : detail?.intelligence?.structured_json ? (
          <>
            {/* Quick Tab Bar */}
            <div className="flex items-center gap-2 border-b border-line pb-3">
              <span className="inline-flex items-center gap-1.5 rounded-xl btn-brand text-white px-3.5 py-2 text-xs font-bold">
                Intelligence
              </span>
              <Link
                href={`/meetings/${meetingId}/transcript`}
                className="inline-flex items-center gap-1.5 rounded-xl bg-card border border-line px-3.5 py-2 text-xs font-semibold text-muted hover:border-accent"
              >
                <Languages className="h-3.5 w-3.5" />
                Transcript
              </Link>
              {agentReport && (
                <a
                  href={api.getReportDownloadUrl(agentReport.id, true)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-card border border-line px-3.5 py-2 text-xs font-semibold text-muted hover:border-accent"
                >
                  <FileText className="h-3.5 w-3.5 text-accent" />
                  Preview Agent PDF
                </a>
              )}
              {customerReport && (
                <a
                  href={api.getReportDownloadUrl(customerReport.id, true)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-card border border-line px-3.5 py-2 text-xs font-semibold text-muted hover:border-vx-green"
                >
                  <FileText className="h-3.5 w-3.5 text-vx-green" />
                  Preview Customer PDF
                </a>
              )}
              {detail?.meeting?.audio_downloadable && meetingId && (
                <a
                  href={api.getMeetingAudioDownloadUrl(meetingId)}
                  download
                  className="inline-flex items-center gap-1.5 rounded-xl bg-card border border-line px-3.5 py-2 text-xs font-semibold text-muted hover:border-accent"
                >
                  <Download className="h-3.5 w-3.5 text-accent" />
                  Download Audio
                </a>
              )}
            </div>

            <MeetingProductAnalysisCard data={productAnalysis} />

            <IntelligenceEditor
              initialData={detail.intelligence.structured_json}
              agentApproved={detail.intelligence.agent_approved}
              approvalStatus={detail.intelligence.approval_status || "pending_advisor_review"}
              customerName={detail.customer?.name}
              customerPhone={detail.customer?.phone}
              reportFilename={agentReport?.filename || detail.meeting.latest_report_filename}
              saving={saving}
              generatingPdf={generatingPdf}
              latestReportId={agentReport?.id}
              downloadUrl={agentReport ? api.getReportDownloadUrl(agentReport.id) : null}
              customerReportId={customerReport?.id}
              customerDownloadUrl={customerReport ? api.getReportDownloadUrl(customerReport.id) : null}
              onSave={handleSave}
              onGeneratePdf={handleGeneratePdf}
              onWhatsAppSent={handleMarkWhatsAppSent}
            />
          </>
        ) : (
          <div className="rounded-2xl bg-card border border-line p-8 text-center space-y-3">
            <p className="text-sm font-bold text-ink">
              Intelligence is not ready yet
            </p>
            <p className="text-xs text-muted">
              Current status: <strong>{detail?.meeting?.processing_status || "pending"}</strong>
            </p>
            <div className="flex justify-center gap-3">
              <Link
                href={`/meetings/${meetingId}/processing`}
                className="inline-flex items-center gap-2 rounded-xl btn-brand text-white px-4 py-2.5 text-xs font-bold"
              >
                <RefreshCw className="h-4 w-4" />
                <span>View Processing Status</span>
              </Link>
            </div>
          </div>
        )}
      </div>
    </AppShell>
  );
}
