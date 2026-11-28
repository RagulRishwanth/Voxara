"use client";

import React, { useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  FileCheck2,
  HelpCircle,
  Loader2,
  Plus,
  Quote,
  Save,
  Shield,
  Sparkles,
  Target,
  TrendingUp,
  User,
  UserCheck,
  X,
} from "lucide-react";
import { formatINR } from "@/lib/auth";
import type {
  ApprovalStatus,
  BuyingIntentLevel,
  CustomerIntelligence,
  PriorityLevel,
  PrivacyMode,
} from "@/lib/types";
import { ApprovedBadge, IntentBadge, PriorityBadge } from "./ui/Badges";
import { WhatsAppCard } from "./WhatsAppCard";

const EVIDENCE_LABELS: Record<string, string> = {
  explicitly_stated: "Explicitly stated",
  contextually_inferred: "Contextually inferred",
  requires_confirmation: "Requires confirmation",
};

interface IntelligenceEditorProps {
  initialData: CustomerIntelligence;
  agentApproved: boolean;
  approvalStatus: ApprovalStatus;
  customerName?: string | null;
  customerPhone?: string | null;
  reportFilename?: string | null;
  saving: boolean;
  generatingPdf: boolean;
  latestReportId?: string | null;
  downloadUrl?: string | null;
  customerReportId?: string | null;
  customerDownloadUrl?: string | null;
  onSave: (updated: CustomerIntelligence, approvalStatus: ApprovalStatus) => Promise<void>;
  onGeneratePdf: (
    updated: CustomerIntelligence,
    approvalStatus: ApprovalStatus,
    privacyMode: PrivacyMode
  ) => Promise<void>;
  onWhatsAppSent?: () => void;
}

function EditableList({
  items,
  placeholder,
  emptyText,
  onChange,
}: {
  items: string[];
  placeholder: string;
  emptyText: string;
  onChange: (next: string[]) => void;
}) {
  const [draft, setDraft] = useState("");

  const addItem = () => {
    const trimmed = draft.trim();
    if (!trimmed) return;
    onChange([...items, trimmed]);
    setDraft("");
  };

  return (
    <div className="space-y-2.5">
      {items.length === 0 ? (
        <p className="text-xs italic text-muted ">{emptyText}</p>
      ) : (
        <ul className="space-y-2">
          {items.map((item, idx) => (
            <li
              key={`${idx}-${item.slice(0, 12)}`}
              className="flex items-start justify-between gap-2 rounded-xl bg-surface border border-line px-3 py-2 text-sm text-ink"
            >
              <span className="leading-snug">{item}</span>
              <button
                type="button"
                aria-label="Remove item"
                onClick={() => onChange(items.filter((_, i) => i !== idx))}
                className="p-0.5 text-muted hover:text-rose-500 shrink-0"
              >
                <X className="h-4 w-4" />
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <input
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              addItem();
            }
          }}
          placeholder={placeholder}
          className="flex-1 h-10 rounded-xl border border-line bg-surface px-3 text-xs sm:text-sm focus:border-accent focus:outline-none"
        />
        <button
          type="button"
          onClick={addItem}
          className="h-10 px-3 rounded-xl bg-tint/70 hover:bg-tint text-ink text-xs font-semibold inline-flex items-center gap-1"
        >
          <Plus className="h-3.5 w-3.5" />
          Add
        </button>
      </div>
    </div>
  );
}

export function IntelligenceEditor({
  initialData,
  agentApproved,
  approvalStatus: initialApprovalStatus,
  customerName,
  customerPhone,
  reportFilename,
  saving,
  generatingPdf,
  latestReportId,
  downloadUrl,
  customerReportId,
  customerDownloadUrl,
  onSave,
  onGeneratePdf,
  onWhatsAppSent,
}: IntelligenceEditorProps) {
  const [data, setData] = useState<CustomerIntelligence>(initialData);
  const [approvalStatus, setApprovalStatus] = useState<ApprovalStatus>(
    initialApprovalStatus || (agentApproved ? "approved" : "pending_advisor_review")
  );
  const [privacyMode, setPrivacyMode] = useState<PrivacyMode>("internal");
  const [dirty, setDirty] = useState(false);

  const patch = (updater: (prev: CustomerIntelligence) => CustomerIntelligence) => {
    setData((prev) => updater(prev));
    if (approvalStatus === "ai_generated" || approvalStatus === "pending_advisor_review") {
      setApprovalStatus("advisor_reviewed");
    }
    setDirty(true);
  };

  return (
    <div className="space-y-4">
      {/* Top Action, Approval State & Privacy Export Bar */}
      <div className="rounded-2xl bg-card border border-line p-4 sm:p-5 space-y-4 shadow-[0_8px_24px_-12px_rgba(16,27,46,0.08)]">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <IntentBadge level={data.buying_intent.level} />
              <PriorityBadge priority={data.recommended_next_action.priority} />
              <ApprovedBadge status={approvalStatus} />
            </div>
            <p className="text-xs text-muted pt-1">
              Review &amp; edit insights before exporting{" "}
              <strong className="text-accent">{reportFilename || "Customer_Meeting_01.pdf"}</strong>.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Report approval status"
              value={approvalStatus}
              onChange={(e) => {
                setApprovalStatus(e.target.value as ApprovalStatus);
                setDirty(true);
              }}
              className="h-10 rounded-xl bg-surface border border-line px-3 text-xs font-semibold text-ink focus:border-accent focus:outline-none"
            >
              <option value="pending_advisor_review">Pending Advisor Review</option>
              <option value="advisor_reviewed">Advisor Reviewed</option>
              <option value="approved">Approved</option>
              <option value="finalised">Finalised</option>
            </select>

            <select
              aria-label="PDF privacy mode"
              value={privacyMode}
              onChange={(e) => setPrivacyMode(e.target.value as PrivacyMode)}
              className="h-10 rounded-xl bg-surface border border-line px-3 text-xs font-semibold text-accent focus:border-accent focus:outline-none"
            >
              <option value="internal">Internal PDF (Full Contact)</option>
              <option value="shareable">Shareable PDF (Masked Contact)</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap gap-2.5 pt-2 border-t border-line">
          <button
            type="button"
            disabled={saving}
            onClick={async () => {
              await onSave(data, approvalStatus);
              setDirty(false);
            }}
            className="h-10 px-4 inline-flex items-center justify-center gap-2 rounded-xl bg-surface hover:bg-tint border border-line text-xs font-bold text-ink disabled:opacity-60"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4 text-accent" />}
            <span>{dirty ? "Save Changes" : "Saved"}</span>
          </button>

          <button
            type="button"
            disabled={generatingPdf}
            onClick={async () => {
              await onGeneratePdf(data, approvalStatus, privacyMode);
              setDirty(false);
            }}
            className="btn-brand h-10 px-4 inline-flex items-center justify-center gap-2 rounded-xl text-xs font-bold disabled:opacity-60"
          >
            {generatingPdf ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileCheck2 className="h-4 w-4" />}
            <span>{latestReportId || customerReportId ? "Regenerate Both PDFs" : "Generate Agent & Customer PDFs"}</span>
          </button>

          {latestReportId && downloadUrl && (
            <a
              href={downloadUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="h-10 px-4 inline-flex items-center justify-center gap-2 rounded-xl bg-tint border border-accent/40 text-accent hover:opacity-90 text-xs font-bold"
            >
              <Shield className="h-4 w-4" />
              <span>Download Agent Report</span>
            </a>
          )}

          {customerReportId && customerDownloadUrl && (
            <a
              href={customerDownloadUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="h-10 px-4 inline-flex items-center justify-center gap-2 rounded-xl bg-vx-green-soft border border-vx-green/40 text-vx-green hover:opacity-90 text-xs font-bold"
            >
              <UserCheck className="h-4 w-4" />
              <span>Download Customer Report</span>
            </a>
          )}
        </div>
      </div>

      {/* 1. Meeting Summary */}
      <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-tint text-accent">
            <Sparkles className="h-4 w-4" />
          </div>
          <h3 className="text-sm font-bold text-ink">Meeting Summary</h3>
        </div>
        <textarea
          rows={3}
          value={data.meeting_summary || ""}
          onChange={(e) => patch((p) => ({ ...p, meeting_summary: e.target.value || null }))}
          placeholder="Not provided"
          className="w-full rounded-xl border border-line bg-surface p-3 text-sm leading-relaxed focus:border-accent focus:outline-none"
        />
      </section>

      {/* 2. Customer Profile + Insurance Requirements Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Customer Profile Card */}
        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-tint/70 text-ink">
              <User className="h-4 w-4" />
            </div>
            <h3 className="text-sm font-bold text-ink">Customer Profile</h3>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div className="col-span-2">
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                Name
              </label>
              <input
                type="text"
                value={data.customer_profile.name || ""}
                onChange={(e) =>
                  patch((p) => ({ ...p, customer_profile: { ...p.customer_profile, name: e.target.value || null } }))
                }
                placeholder="Not provided"
                className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                Age
              </label>
              <input
                type="number"
                value={data.customer_profile.age ?? ""}
                onChange={(e) =>
                  patch((p) => ({
                    ...p,
                    customer_profile: {
                      ...p.customer_profile,
                      age: e.target.value ? Number(e.target.value) : null,
                    },
                  }))
                }
                placeholder="Not provided"
                className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
              />
            </div>
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                Family Size
              </label>
              <input
                type="number"
                value={data.customer_profile.family_size ?? ""}
                onChange={(e) =>
                  patch((p) => ({
                    ...p,
                    customer_profile: {
                      ...p.customer_profile,
                      family_size: e.target.value ? Number(e.target.value) : null,
                    },
                  }))
                }
                placeholder="Not provided"
                className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
              />
            </div>
            <div className="col-span-2">
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                Location
              </label>
              <input
                type="text"
                value={data.customer_profile.location || ""}
                onChange={(e) =>
                  patch((p) => ({
                    ...p,
                    customer_profile: { ...p.customer_profile, location: e.target.value || null },
                  }))
                }
                placeholder="Not provided"
                className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
              />
            </div>
          </div>
        </section>

        {/* Insurance Requirements Card */}
        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-tint text-accent">
                <Shield className="h-4 w-4" />
              </div>
              <h3 className="text-sm font-bold text-ink">Insurance Requirements</h3>
            </div>
            <span className="text-xs font-bold text-accent">
              {formatINR(data.insurance_requirements.annual_budget_inr)}
            </span>
          </div>

          <div className="space-y-3">
            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                Insurance Type
              </label>
              <input
                type="text"
                value={data.insurance_requirements.insurance_type || ""}
                onChange={(e) =>
                  patch((p) => ({
                    ...p,
                    insurance_requirements: { ...p.insurance_requirements, insurance_type: e.target.value || null },
                  }))
                }
                placeholder="Not provided"
                className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
              />
            </div>

            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                  Annual Budget (INR)
                </label>
                <input
                  type="number"
                  min={0}
                  value={data.insurance_requirements.annual_budget_inr ?? ""}
                  onChange={(e) =>
                    patch((p) => ({
                      ...p,
                      insurance_requirements: {
                        ...p.insurance_requirements,
                        annual_budget_inr: e.target.value ? Number(e.target.value) : null,
                      },
                    }))
                  }
                  placeholder="e.g. 15000"
                  className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                  Waiting Period
                </label>
                <input
                  type="text"
                  value={data.insurance_requirements.waiting_period_preference || ""}
                  onChange={(e) =>
                    patch((p) => ({
                      ...p,
                      insurance_requirements: {
                        ...p.insurance_requirements,
                        waiting_period_preference: e.target.value || null,
                      },
                    }))
                  }
                  placeholder="Not provided"
                  className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
                />
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1">
                Coverage Requirement
              </label>
              <input
                type="text"
                value={data.insurance_requirements.coverage_requirement || ""}
                onChange={(e) =>
                  patch((p) => ({
                    ...p,
                    insurance_requirements: {
                      ...p.insurance_requirements,
                      coverage_requirement: e.target.value || null,
                    },
                  }))
                }
                placeholder="Not provided"
                className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold uppercase tracking-wide text-muted mb-1.5">
                Preferred Policy Features
              </label>
              <EditableList
                items={data.insurance_requirements.preferred_policy_features}
                placeholder="Add preferred policy feature..."
                emptyText="No preferred features specified."
                onChange={(next) =>
                  patch((p) => ({
                    ...p,
                    insurance_requirements: { ...p.insurance_requirements, preferred_policy_features: next },
                  }))
                }
              />
            </div>
          </div>
        </section>
      </div>

      {/* 3. Buying Intent & Recommended Next Action */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3.5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400">
                <TrendingUp className="h-4 w-4" />
              </div>
              <h3 className="text-sm font-bold text-ink">Buying Intent</h3>
            </div>
            <IntentBadge level={data.buying_intent.level} />
          </div>

          <div className="grid grid-cols-3 gap-2">
            {(["low", "medium", "high"] as BuyingIntentLevel[]).map((lvl) => (
              <button
                key={lvl}
                type="button"
                onClick={() => patch((p) => ({ ...p, buying_intent: { ...p.buying_intent, level: lvl } }))}
                className={`h-9 rounded-xl text-xs font-bold capitalize border transition-colors ${
                  data.buying_intent.level === lvl
                    ? "btn-brand text-white border-transparent"
                    : "bg-surface text-muted border-line"
                }`}
              >
                {lvl}
              </button>
            ))}
          </div>

          <textarea
            rows={3}
            value={data.buying_intent.reason || ""}
            onChange={(e) =>
              patch((p) => ({ ...p, buying_intent: { ...p.buying_intent, reason: e.target.value || null } }))
            }
            placeholder="Reason for buying intent classification..."
            className="w-full rounded-xl border border-line bg-surface p-3 text-sm"
          />
        </section>

        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3.5">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-tint text-accent">
                <Target className="h-4 w-4" />
              </div>
              <h3 className="text-sm font-bold text-ink">Recommended Next Action</h3>
            </div>
            <PriorityBadge priority={data.recommended_next_action.priority} />
          </div>

          <div className="grid grid-cols-3 gap-2">
            {(["low", "medium", "high"] as PriorityLevel[]).map((prio) => (
              <button
                key={prio}
                type="button"
                onClick={() =>
                  patch((p) => ({
                    ...p,
                    recommended_next_action: { ...p.recommended_next_action, priority: prio },
                  }))
                }
                className={`h-9 rounded-xl text-xs font-bold capitalize border transition-colors ${
                  data.recommended_next_action.priority === prio
                    ? "btn-brand text-white border-transparent"
                    : "bg-surface text-muted border-line"
                }`}
              >
                {prio}
              </button>
            ))}
          </div>

          <input
            type="text"
            value={data.recommended_next_action.action || ""}
            onChange={(e) =>
              patch((p) => ({
                ...p,
                recommended_next_action: { ...p.recommended_next_action, action: e.target.value || null },
              }))
            }
            placeholder="Suggested next action..."
            className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-sm"
          />

          <textarea
            rows={2}
            value={data.recommended_next_action.reason || ""}
            onChange={(e) =>
              patch((p) => ({
                ...p,
                recommended_next_action: { ...p.recommended_next_action, reason: e.target.value || null },
              }))
            }
            placeholder="Reason..."
            className="w-full rounded-xl border border-line bg-surface p-3 text-sm"
          />

          <input
            type="text"
            value={data.recommended_next_action.suggested_follow_up_timeline || ""}
            onChange={(e) =>
              patch((p) => ({
                ...p,
                recommended_next_action: {
                  ...p.recommended_next_action,
                  suggested_follow_up_timeline: e.target.value || null,
                },
              }))
            }
            placeholder="Follow-up timeline (only when grounded or configured by agent)"
            className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-xs sm:text-sm"
          />
        </section>
      </div>

      {/* 4. Preferences, Concerns, Objections, Missing Info */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-accent" />
            <h3 className="text-sm font-bold text-ink">Customer Preferences</h3>
          </div>
          <EditableList
            items={data.customer_preferences}
            placeholder="Add customer preference..."
            emptyText="No explicit preferences captured."
            onChange={(next) => patch((p) => ({ ...p, customer_preferences: next }))}
          />
        </section>

        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-500" />
            <h3 className="text-sm font-bold text-ink">Customer Concerns</h3>
          </div>
          <EditableList
            items={data.customer_concerns}
            placeholder="Add customer concern..."
            emptyText="No concerns raised during this meeting."
            onChange={(next) => patch((p) => ({ ...p, customer_concerns: next }))}
          />
        </section>

        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-rose-500" />
            <h3 className="text-sm font-bold text-ink">Objections</h3>
          </div>
          <EditableList
            items={data.objections}
            placeholder="Add expressed objection..."
            emptyText="No objections were expressed by the customer."
            onChange={(next) => patch((p) => ({ ...p, objections: next }))}
          />
        </section>

        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <HelpCircle className="h-4 w-4 text-indigo-600 dark:text-indigo-400" />
            <h3 className="text-sm font-bold text-ink">Missing Information to Collect</h3>
          </div>
          <EditableList
            items={data.missing_information}
            placeholder="Add missing detail to ask next..."
            emptyText="No missing discovery details identified."
            onChange={(next) => patch((p) => ({ ...p, missing_information: next }))}
          />
        </section>
      </div>

      {/* 5. Transcript Evidence */}
      {data.evidence && data.evidence.length > 0 && (
        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
          <div className="flex items-center gap-2">
            <Quote className="h-4 w-4 text-accent" />
            <h3 className="text-sm font-bold text-ink">
              Supporting Transcript Evidence
            </h3>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {data.evidence.map((ev, i) => (
              <div
                key={i}
                className="rounded-xl bg-surface border border-line p-3 space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[11px] font-bold uppercase tracking-wide text-accent">
                    {ev.field.replace(/\./g, " › ").replace(/_/g, " ")}
                  </span>
                  <span className="rounded-full bg-surface px-2 py-0.5 text-[10px] font-semibold text-muted border border-line">
                    {EVIDENCE_LABELS[ev.classification || "explicitly_stated"] || "Explicitly stated"}
                  </span>
                </div>
                {ev.quote && (
                  <p className="font-tamil text-xs text-ink leading-relaxed">
                    “{ev.quote}”
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* 6. WhatsApp Follow-up */}
      <WhatsAppCard
        message={data.whatsapp_follow_up.message || ""}
        customerName={customerName || data.customer_profile.name}
        customerPhone={customerPhone}
        onChange={(msg) =>
          patch((p) => ({ ...p, whatsapp_follow_up: { message: msg || null } }))
        }
        onMarkedSent={onWhatsAppSent}
      />

      {/* Explicit Advisor Approval Checkbox */}
      <label className="flex items-start gap-3 rounded-2xl bg-card border border-line p-4 cursor-pointer">
        <input
          type="checkbox"
          checked={approvalStatus === "approved" || approvalStatus === "finalised"}
          onChange={(e) => {
            setApprovalStatus(e.target.checked ? "approved" : "pending_advisor_review");
            setDirty(true);
          }}
          className="mt-1 h-4.5 w-4.5 rounded border-line text-accent focus:ring-accent"
        />
        <div className="text-xs sm:text-sm">
          <p className="font-semibold text-ink flex items-center gap-1.5">
            <ClipboardList className="h-4 w-4 text-accent" />
            Explicitly approve this meeting&apos;s report
          </p>
          <p className="text-muted text-xs mt-0.5">
            Reports remain <strong>Pending Advisor Review</strong> on every PDF page until you explicitly approve or finalise them.
          </p>
        </div>
      </label>
    </div>
  );
}
