"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Circle,
  KeyRound,
  Loader2,
  RefreshCw,
  ShieldAlert,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import type { MeetingStatusResponse } from "@/lib/types";

export default function MeetingProcessingPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const meetingId = params?.id;

  const [statusData, setStatusData] = useState<MeetingStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);

  const pollStatus = useCallback(async () => {
    if (!meetingId) return;
    try {
      const data = await api.getMeetingStatus(meetingId);
      setStatusData(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not check meeting processing status.");
    }
  }, [meetingId]);

  useEffect(() => {
    pollStatus();
    const interval = setInterval(() => {
      pollStatus();
    }, 2000);
    return () => clearInterval(interval);
  }, [pollStatus]);

  useEffect(() => {
    if (statusData?.processing_status === "completed") {
      const t = setTimeout(() => {
        router.push(`/meetings/${meetingId}`);
      }, 1200);
      return () => clearTimeout(t);
    }
  }, [statusData?.processing_status, meetingId, router]);

  const handleRetry = async () => {
    if (!meetingId) return;
    setRetrying(true);
    setError(null);
    try {
      const res = await api.processMeeting(meetingId, {
        auto_generate_report: true,
        force_retranscribe: statusData?.failed_stage === "transcribing",
      });
      setStatusData(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Retry request failed.");
    } finally {
      setRetrying(false);
    }
  };

  const isFailed = statusData?.processing_status === "failed";
  const isCompleted = statusData?.processing_status === "completed";
  const isApiKeyIssue = Boolean(
    isFailed &&
      statusData?.error_message &&
      /api key|api configuration|not configured/i.test(statusData.error_message)
  );

  return (
    <AppShell title="Processing Meeting" subtitle="Live AI pipeline status">
      <div className="max-w-xl mx-auto space-y-5">
        <div className="rounded-3xl bg-card border border-line p-6 shadow-[0_8px_24px_-12px_rgba(16,27,46,0.08)] space-y-6">
          {/* Status Header */}
          <div className="text-center space-y-2">
            <div
              className={`mx-auto flex h-16 w-16 items-center justify-center rounded-2xl ${
                isFailed
                  ? "bg-rose-50 dark:bg-rose-950/60 text-rose-600 dark:text-rose-400"
                  : isCompleted
                  ? "bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400"
                  : "bg-tint text-accent"
              }`}
            >
              {isFailed ? (
                <AlertTriangle className="h-8 w-8" />
              ) : isCompleted ? (
                <CheckCircle2 className="h-8 w-8" />
              ) : (
                <Loader2 className="h-8 w-8 animate-spin" />
              )}
            </div>

            <h2 className="text-lg font-extrabold text-ink">
              {isFailed
                ? isApiKeyIssue
                  ? "API Key Required to Continue"
                  : "Processing Paused — Error Encountered"
                : isCompleted
                ? "Meeting Intelligence Ready!"
                : "Analysing Your Customer Conversation"}
            </h2>
            <p className="text-xs sm:text-sm text-muted">
              {isFailed
                ? "Your recording, meeting number, and completed stages are safely preserved. Configure your key or tap Retry — no duplicate meeting will be created."
                : isCompleted
                ? "Opening your Meeting Intelligence dashboard..."
                : "Real-time updates from Sarvam AI (Saaras v4), Google Gemini, and ReportLab PDF engine."}
            </p>
          </div>

          {error && (
            <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3.5 text-xs text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          {/* Genuine 6-step Progress List */}
          <div className="space-y-2.5">
            {(statusData?.steps || []).map((step, idx) => {
              const isDone = step.status === "completed";
              const isActive = step.status === "in_progress";
              const isStepFailed = step.status === "failed";

              return (
                <div
                  key={step.key}
                  className={`flex items-center justify-between gap-3 rounded-2xl border px-4 py-3.5 transition-colors ${
                    isStepFailed
                      ? "bg-rose-50/80 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800"
                      : isActive
                      ? "bg-tint/80 border-accent-2"
                      : isDone
                      ? "bg-surface border-line"
                      : "bg-card border-line/60 opacity-70"
                  }`}
                >
                  <div className="flex items-center gap-3 min-w-0">
                    {isDone ? (
                      <CheckCircle2 className="h-5 w-5 text-emerald-600 dark:text-emerald-400 shrink-0" />
                    ) : isActive ? (
                      <Loader2 className="h-5 w-5 text-accent animate-spin shrink-0" />
                    ) : isStepFailed ? (
                      <ShieldAlert className="h-5 w-5 text-rose-600 dark:text-rose-400 shrink-0" />
                    ) : (
                      <Circle className="h-5 w-5 text-line shrink-0" />
                    )}
                    <p className="text-xs sm:text-sm font-semibold text-ink truncate">
                      {idx + 1}. {step.label}
                    </p>
                  </div>
                  <span
                    className={`text-[11px] font-bold uppercase tracking-wide shrink-0 ${
                      isDone
                        ? "text-emerald-700 dark:text-emerald-400"
                        : isActive
                        ? "text-accent"
                        : isStepFailed
                        ? "text-rose-700 dark:text-rose-300"
                        : "text-muted"
                    }`}
                  >
                    {isDone ? "Done" : isActive ? "Running" : isStepFailed ? "Failed" : "Waiting"}
                  </span>
                </div>
              );
            })}
          </div>

          {/* Failure Box + Direct API Configuration Link + Retry */}
          {isFailed && (
            <div className="rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 p-4 space-y-3">
              <div className="text-xs text-rose-800 dark:text-rose-200 space-y-1">
                <p className="font-bold">
                  Failed Stage: {statusData?.failed_stage?.replace(/_/g, " ") || "Unknown"}
                </p>
                <p className="leading-relaxed break-words">
                  {statusData?.error_message || "An unexpected error occurred during processing."}
                </p>
              </div>
              <div className="flex flex-wrap gap-2.5">
                {isApiKeyIssue && (
                  <Link
                    href="/settings/api-keys"
                    className="btn-brand flex-1 h-11 px-4 inline-flex items-center justify-center gap-2 rounded-xl text-xs font-bold"
                  >
                    <KeyRound className="h-4 w-4" />
                    <span>Configure API Keys</span>
                  </Link>
                )}
                <button
                  type="button"
                  disabled={retrying}
                  onClick={handleRetry}
                  className={`${
                    isApiKeyIssue
                      ? "h-11 px-4 border border-line bg-card text-ink"
                      : "btn-brand flex-1 h-11"
                  } inline-flex items-center justify-center gap-2 rounded-xl text-xs font-bold disabled:opacity-60`}
                >
                  <RefreshCw className={`h-4 w-4 ${retrying ? "animate-spin" : ""}`} />
                  <span>{retrying ? "Retrying..." : "Retry Processing"}</span>
                </button>
                {statusData?.has_transcript && (
                  <Link
                    href={`/meetings/${meetingId}/transcript`}
                    className="h-11 px-4 inline-flex items-center justify-center rounded-xl border border-line bg-card text-xs font-bold text-ink"
                  >
                    View Transcript
                  </Link>
                )}
                {statusData?.has_intelligence && (
                  <Link
                    href={`/meetings/${meetingId}`}
                    className="h-11 px-4 inline-flex items-center justify-center rounded-xl border border-line bg-card text-xs font-bold text-ink"
                  >
                    View Insights
                  </Link>
                )}
              </div>
            </div>
          )}

          {isCompleted && (
            <Link
              href={`/meetings/${meetingId}`}
              className="btn-brand w-full h-12 inline-flex items-center justify-center gap-2 rounded-xl text-sm font-bold"
            >
              <span>Open Meeting Intelligence</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
          )}
        </div>
      </div>
    </AppShell>
  );
}
