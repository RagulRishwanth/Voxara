"use client";

import React, { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Globe, KeyRound, Plus, ShieldCheck, UserCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { CustomerModal } from "@/components/CustomerModal";
import { MeetingNumberPill } from "@/components/ui/Badges";
import { VoiceRecorder } from "@/components/VoiceRecorder";
import { api } from "@/lib/api";
import type { ApiKeysListResponse, Customer, Meeting } from "@/lib/types";

const LANGUAGES = [
  { code: "ta-IN", label: "Tamil + English (Code-mix) — Default" },
  { code: "en-IN", label: "English (India)" },
  { code: "hi-IN", label: "Hindi + English (Code-mix)" },
  { code: "te-IN", label: "Telugu + English (Code-mix)" },
  { code: "kn-IN", label: "Kannada + English (Code-mix)" },
  { code: "ml-IN", label: "Malayalam + English (Code-mix)" },
  { code: "mr-IN", label: "Marathi + English (Code-mix)" },
  { code: "unknown", label: "Auto-detect Indian Language" },
];

function RecordMeetingInner() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialCustomerId = searchParams.get("customerId") || "";

  const [customers, setCustomers] = useState<Customer[]>([]);
  const [selectedCustomerId, setSelectedCustomerId] = useState(initialCustomerId);
  const [meetingTitle, setMeetingTitle] = useState("Insurance Consultation");
  const [language, setLanguage] = useState("ta-IN");
  const [consentConfirmed, setConsentConfirmed] = useState(false);
  const [customerModalOpen, setCustomerModalOpen] = useState(false);

  // Session readiness is purely client-side until audio is actually submitted,
  // so cancelling or leaving without recording NEVER creates an empty ghost meeting.
  const [sessionConfirmed, setSessionConfirmed] = useState(false);
  const [activeMeeting, setActiveMeeting] = useState<Meeting | null>(null);
  const [sessionError, setSessionError] = useState<string | null>(null);
  const [loadingCustomers, setLoadingCustomers] = useState(true);
  const [apiKeys, setApiKeys] = useState<ApiKeysListResponse | null>(null);

  useEffect(() => {
    api
      .getApiKeys()
      .then((res) => setApiKeys(res))
      .catch(() => {});
  }, []);

  const loadCustomers = useCallback(async () => {
    setLoadingCustomers(true);
    try {
      const list = await api.listCustomers();
      setCustomers(list);
      if (initialCustomerId && list.some((c) => c.id === initialCustomerId)) {
        setSelectedCustomerId(initialCustomerId);
      } else if (!selectedCustomerId && list.length === 1) {
        setSelectedCustomerId(list[0].id);
      }
    } catch {
      // handled in UI if empty
    } finally {
      setLoadingCustomers(false);
    }
  }, [initialCustomerId, selectedCustomerId]);

  useEffect(() => {
    loadCustomers();
  }, [loadCustomers]);

  const selectedCustomer = customers.find((c) => c.id === selectedCustomerId);

  const canCreateSession = Boolean(selectedCustomerId && meetingTitle.trim() && consentConfirmed);

  const handleConfirmSession = () => {
    if (!selectedCustomerId) {
      setSessionError("Please select an existing customer or add a new customer first.");
      return;
    }
    if (!meetingTitle.trim()) {
      setSessionError("Please enter a meeting title.");
      return;
    }
    if (!consentConfirmed) {
      setSessionError("Please confirm explicit customer consent before recording.");
      return;
    }
    setSessionError(null);
    setSessionConfirmed(true);
  };

  const handleCancelSession = async () => {
    if (activeMeeting) {
      try {
        await api.deleteMeeting(activeMeeting.id);
      } catch {
        // non-fatal
      }
      setActiveMeeting(null);
    }
    setSessionConfirmed(false);
  };

  const handleSubmitAudio = async (
    blob: Blob,
    filename: string,
    durationSeconds: number,
    onProgress: (pct: number) => void
  ) => {
    if (!selectedCustomerId) {
      throw new Error("Please select a customer before submitting.");
    }
    if (!consentConfirmed) {
      throw new Error("Customer recording consent must be confirmed.");
    }

    // Create the meeting record ONLY once real audio is ready to upload
    // (reusing activeMeeting if retrying a failed upload so no duplicate number is created).
    let meeting = activeMeeting;
    if (!meeting) {
      meeting = await api.createMeeting({
        customer_id: selectedCustomerId,
        title: meetingTitle.trim() || "Insurance Consultation",
        language,
        consent_confirmed: true,
      });
      setActiveMeeting(meeting);
    }

    await api.uploadRecording(meeting.id, blob, filename, durationSeconds, true, onProgress);

    await api.processMeeting(meeting.id, {
      auto_generate_report: true,
    });

    router.push(`/meetings/${meeting.id}/processing`);
  };

  const nextPreviewNumber = selectedCustomer
    ? String((selectedCustomer.last_meeting_number ?? selectedCustomer.meetings_count ?? 0) + 1).padStart(2, "0")
    : null;
  const sessionLocked = sessionConfirmed || Boolean(activeMeeting);
  const displayMeetingNum = activeMeeting?.meeting_number_display || nextPreviewNumber;

  return (
    <AppShell
      title={
        sessionLocked && selectedCustomer && displayMeetingNum
          ? `${selectedCustomer.name} — Meeting ${displayMeetingNum}`
          : "New Meeting"
      }
      subtitle={
        sessionLocked && displayMeetingNum
          ? `Ready to Record • Meeting ${displayMeetingNum}`
          : "Capture conversation with automatic meeting numbering"
      }
    >
      <div className="max-w-2xl mx-auto space-y-5">
        {/* Per-User API Key Readiness Notice */}
        {apiKeys && (!apiKeys.sarvam.configured || !apiKeys.gemini.configured) && (
          <Link
            href="/settings/api-keys"
            className="flex items-start justify-between gap-3 rounded-2xl bg-tint border border-accent-2/60 p-4 text-xs hover:border-accent transition-colors"
          >
            <div className="flex items-start gap-2.5">
              <KeyRound className="h-4.5 w-4.5 text-accent shrink-0 mt-0.5" />
              <div className="space-y-0.5">
                <p className="font-bold text-ink">
                  {!apiKeys.sarvam.configured && !apiKeys.gemini.configured
                    ? "Sarvam AI & Google Gemini API keys are not configured"
                    : !apiKeys.sarvam.configured
                    ? "Sarvam AI API key not configured (needed for transcription)"
                    : "Google Gemini API key not configured (needed for AI analysis)"}
                </p>
                <p className="text-muted">
                  You can still record safely — your audio will be preserved until you add your keys in Settings → API Configuration.
                </p>
              </div>
            </div>
            <span className="font-extrabold text-accent shrink-0">Configure →</span>
          </Link>
        )}

        {/* Active Meeting Identity Banner (shown once consent is confirmed; DB record created only on upload) */}
        {sessionLocked && displayMeetingNum && (
          <div className="rounded-2xl bg-tint border border-accent-2/50 p-4 flex flex-wrap items-center justify-between gap-3 shadow-xs">
            <div className="flex items-center gap-3 min-w-0">
              <MeetingNumberPill numberDisplay={displayMeetingNum} />
              <div className="min-w-0">
                <p className="text-sm font-extrabold text-ink truncate">
                  {selectedCustomer?.name || activeMeeting?.customer_name} — Meeting {displayMeetingNum}
                </p>
                <p className="text-xs text-muted truncate">{activeMeeting?.title || meetingTitle}</p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full bg-surface border border-line px-2.5 py-1 text-[11px] font-bold text-accent">
              <CheckCircle2 className="h-3.5 w-3.5" />
              Ready to Record
            </span>
          </div>
        )}

        {/* Step 1: Meeting Setup Card */}
        <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-4">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-bold text-ink flex items-center gap-2">
              <UserCheck className="h-4 w-4 text-accent" />
              <span>1. Meeting Details</span>
            </h2>
            {!sessionLocked && (
              <button
                type="button"
                onClick={() => setCustomerModalOpen(true)}
                className="inline-flex items-center gap-1 rounded-lg bg-tint px-3 py-1.5 text-xs font-bold text-accent hover:bg-indigo-100"
              >
                <Plus className="h-3.5 w-3.5" />
                <span>New Customer</span>
              </button>
            )}
          </div>

          <div className="space-y-3.5">
            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">
                Select Customer <span className="text-rose-500">*</span>
              </label>
              <select
                value={selectedCustomerId}
                onChange={(e) => {
                  setSelectedCustomerId(e.target.value);
                  setSessionError(null);
                }}
                disabled={loadingCustomers || sessionLocked}
                className="vx-input px-3.5 disabled:opacity-60"
              >
                <option value="">
                  {loadingCustomers ? "Loading customers..." : "— Choose a customer —"}
                </option>
                {customers.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                    {c.location ? ` (${c.location})` : ""}
                    {c.meetings_count > 0 ? ` • ${c.meetings_count} prior meeting${c.meetings_count === 1 ? "" : "s"}` : " • New"}
                  </option>
                ))}
              </select>
              {selectedCustomer && !sessionLocked && nextPreviewNumber && (
                <p className="mt-1.5 text-xs text-accent font-medium">
                  Next automatic number for {selectedCustomer.name}: <strong>Meeting {nextPreviewNumber}</strong>
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label className="block text-xs font-semibold text-ink mb-1.5">
                  Meeting Title <span className="text-rose-500">*</span>
                </label>
                <input
                  type="text"
                  value={meetingTitle}
                  disabled={sessionLocked}
                  onChange={(e) => setMeetingTitle(e.target.value)}
                  placeholder="e.g. Policy Requirement Discussion"
                  className="vx-input px-3.5 disabled:opacity-60"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-ink mb-1.5 flex items-center gap-1">
                  <Globe className="h-3.5 w-3.5 text-muted" />
                  <span>Conversation Language</span>
                </label>
                <select
                  value={language}
                  disabled={sessionLocked}
                  onChange={(e) => setLanguage(e.target.value)}
                  className="vx-input px-3.5 disabled:opacity-60"
                >
                  {LANGUAGES.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          </div>
        </section>

        {/* Step 2: Explicit Customer Recording Consent */}
        <section
          className={`rounded-2xl border p-5 transition-colors ${
            consentConfirmed
              ? "bg-tint/70 border-accent-2"
              : "bg-amber-50/60 dark:bg-amber-950/20 border-amber-200 dark:border-amber-900/80"
          }`}
        >
          <div className="flex items-start gap-3">
            <div
              className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
                consentConfirmed
                  ? "btn-brand text-white"
                  : "bg-amber-100 dark:bg-amber-900/60 text-amber-700 dark:text-amber-300"
              }`}
            >
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div className="space-y-3 flex-1">
              <div>
                <h2 className="text-sm font-bold text-ink">
                  2. Customer Recording Consent Required
                </h2>
                <p className="text-xs text-muted leading-relaxed mt-1">
                  Inform the customer clearly that this consultation will be audio-recorded and processed securely to prepare accurate meeting notes and policy recommendations. A meeting number is only saved once audio is submitted.
                </p>
              </div>

              <label className="flex items-start gap-3 rounded-xl bg-card border border-line p-3 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consentConfirmed}
                  disabled={sessionLocked}
                  onChange={(e) => setConsentConfirmed(e.target.checked)}
                  className="mt-0.5 h-5 w-5 rounded border-line text-accent focus:ring-accent"
                />
                <span className="text-xs sm:text-sm font-semibold text-ink">
                  I confirm that the customer has explicitly consented to recording and AI-assisted documentation of this meeting.
                </span>
              </label>

              {sessionError && (
                <div className="flex items-start gap-2 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3 text-xs text-rose-700 dark:text-rose-300">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>{sessionError}</span>
                </div>
              )}

              {!sessionLocked && (
                <button
                  type="button"
                  disabled={!canCreateSession}
                  onClick={handleConfirmSession}
                  className="w-full h-12 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-sm font-bold shadow-sm hover:opacity-95 disabled:opacity-50"
                >
                  <span>
                    Continue to Recorder
                    {nextPreviewNumber ? ` (Meeting ${nextPreviewNumber})` : ""}
                  </span>
                </button>
              )}
            </div>
          </div>
        </section>

        {/* Step 3: Voice Recorder (enabled once consent is confirmed; meeting saved on upload) */}
        <VoiceRecorder
          customerName={selectedCustomer?.name || ""}
          customerId={selectedCustomerId}
          meetingTitle={activeMeeting?.title || meetingTitle}
          meetingNumberDisplay={sessionLocked ? displayMeetingNum : null}
          language={language}
          consentConfirmed={consentConfirmed}
          disabledReason={
            !sessionLocked
              ? "Confirm customer consent and click 'Continue to Recorder' above to start recording."
              : null
          }
          onSubmitAudio={handleSubmitAudio}
          onCancelSession={handleCancelSession}
        />
      </div>

      <CustomerModal
        open={customerModalOpen}
        onClose={() => setCustomerModalOpen(false)}
        onSaved={(created) => {
          setCustomers((prev) => [created, ...prev]);
          setSelectedCustomerId(created.id);
          setActiveMeeting(null);
        }}
      />
    </AppShell>
  );
}

export default function RecordPage() {
  return (
    <Suspense
      fallback={
        <AppShell title="New Meeting" subtitle="Loading recorder...">
          <div className="max-w-2xl mx-auto h-64 rounded-2xl bg-tint/60 animate-pulse" />
        </AppShell>
      }
    >
      <RecordMeetingInner />
    </Suspense>
  );
}
