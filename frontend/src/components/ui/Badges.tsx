"use client";

import React from "react";
import { CheckCircle2, Clock, AlertTriangle, Loader2, ShieldCheck, XCircle } from "lucide-react";

const PILL = "inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold";
const NEUTRAL = `${PILL} bg-surface text-muted border border-line`;
const BLUE = `${PILL} bg-tint text-accent`;
const GREEN = `${PILL} bg-vx-green-soft text-vx-green`;
const AMBER = `${PILL} bg-vx-amber-soft text-vx-amber`;
const RED = `${PILL} bg-rose-50 dark:bg-rose-500/15 text-rose-700 dark:text-rose-300`;

export function IntentBadge({ level }: { level?: string | null }) {
  const norm = (level || "low").toLowerCase();
  if (norm === "high") {
    return (
      <span className={GREEN}>
        <span className="h-1.5 w-1.5 rounded-full bg-vx-green" />
        High Intent
      </span>
    );
  }
  if (norm === "medium") {
    return (
      <span className={AMBER}>
        <span className="h-1.5 w-1.5 rounded-full bg-vx-amber" />
        Medium Intent
      </span>
    );
  }
  return (
    <span className={NEUTRAL}>
      <span className="h-1.5 w-1.5 rounded-full bg-muted" />
      Low Intent
    </span>
  );
}

export function PriorityBadge({ priority }: { priority?: string | null }) {
  const norm = (priority || "medium").toLowerCase();
  if (norm === "high") return <span className={RED}>High Priority</span>;
  if (norm === "low") return <span className={NEUTRAL}>Low Priority</span>;
  return <span className={BLUE}>Medium Priority</span>;
}

export function StatusBadge({ status, recordingStatus }: { status?: string | null; recordingStatus?: string | null }) {
  if ((recordingStatus || "").toLowerCase() === "cancelled") {
    return (
      <span className={NEUTRAL}>
        <XCircle className="h-3.5 w-3.5" />
        Cancelled
      </span>
    );
  }
  const s = (status || "pending").toLowerCase();
  if (s === "completed") {
    return (
      <span className={GREEN}>
        <CheckCircle2 className="h-3.5 w-3.5" />
        Completed
      </span>
    );
  }
  if (s === "failed") {
    return (
      <span className={RED}>
        <AlertTriangle className="h-3.5 w-3.5" />
        Failed
      </span>
    );
  }
  if (["uploading_audio", "transcribing", "analyzing", "extracting_requirements", "generating_insights", "preparing_report"].includes(s)) {
    return (
      <span className={BLUE}>
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Processing
      </span>
    );
  }
  return (
    <span className={AMBER}>
      <Clock className="h-3.5 w-3.5" />
      Pending
    </span>
  );
}

const APPROVAL_STYLES: Record<string, { label: string; cls: string; icon?: boolean }> = {
  ai_generated: { label: "AI Generated", cls: NEUTRAL },
  pending_advisor_review: { label: "Pending Advisor Review", cls: AMBER },
  advisor_reviewed: { label: "Advisor Reviewed", cls: BLUE },
  approved: { label: "Approved", cls: GREEN, icon: true },
  finalised: { label: "Finalised", cls: GREEN, icon: true },
};

export function ApprovedBadge({
  approved,
  status,
}: {
  approved?: boolean;
  status?: string | null;
}) {
  const key = status || (approved ? "approved" : "pending_advisor_review");
  const cfg = APPROVAL_STYLES[key] || APPROVAL_STYLES.pending_advisor_review;
  return (
    <span className={cfg.cls}>
      {cfg.icon && <ShieldCheck className="h-3.5 w-3.5" />}
      {cfg.label}
    </span>
  );
}

export function MeetingNumberPill({ numberDisplay }: { numberDisplay?: string | number | null }) {
  const formatted =
    typeof numberDisplay === "number"
      ? String(numberDisplay).padStart(2, "0")
      : numberDisplay || "01";
  return <span className={`${BLUE} shrink-0 tracking-wide`}>Meeting {formatted}</span>;
}
