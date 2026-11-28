"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  ArrowLeft,
  Check,
  Copy,
  Edit3,
  Loader2,
  RefreshCw,
  Save,
  Search,
  Sparkles,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import type { TranscriptRecord } from "@/lib/types";

function highlightText(text: string, query: string) {
  if (!query.trim()) return text;
  const escaped = query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const parts = text.split(new RegExp(`(${escaped})`, "gi"));
  return parts.map((part, idx) =>
    part.toLowerCase() === query.toLowerCase() ? (
      <mark key={idx} className="rounded bg-amber-200 dark:bg-amber-700/70 px-0.5 text-ink">
        {part}
      </mark>
    ) : (
      <React.Fragment key={idx}>{part}</React.Fragment>
    )
  );
}

export default function TranscriptPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const meetingId = params?.id;

  const [transcript, setTranscript] = useState<TranscriptRecord | null>(null);
  const [editedText, setEditedText] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [copied, setCopied] = useState<"orig" | "edited" | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const loadTranscript = useCallback(async () => {
    if (!meetingId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await api.getTranscript(meetingId);
      setTranscript(data);
      setEditedText(data.edited_transcript || data.original_transcript);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load transcript.");
    } finally {
      setLoading(false);
    }
  }, [meetingId]);

  useEffect(() => {
    loadTranscript();
  }, [loadTranscript]);

  const matchCount = useMemo(() => {
    if (!searchQuery.trim() || !transcript) return 0;
    const escaped = searchQuery.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const source = transcript.edited_transcript || transcript.original_transcript;
    return (source.match(new RegExp(escaped, "gi")) || []).length;
  }, [searchQuery, transcript]);

  const handleCopy = async (text: string, which: "orig" | "edited") => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(which);
      setTimeout(() => setCopied(null), 2000);
    } catch {
      // ignore
    }
  };

  const handleSave = async (reanalyze: boolean) => {
    if (!meetingId || !editedText.trim()) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await api.updateTranscript(meetingId, editedText.trim(), reanalyze);
      setTranscript(updated);
      setIsEditing(false);
      if (reanalyze) {
        router.push(`/meetings/${meetingId}/processing`);
      } else {
        setSavedNotice("Agent-corrected transcript saved.");
        setTimeout(() => setSavedNotice(null), 3000);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save transcript.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell
      title="Meeting Transcript"
      subtitle={transcript ? `${transcript.provider} • ${transcript.language_code} (${transcript.transcription_mode})` : "Speech Recognition"}
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-2">
          <Link
            href={`/meetings/${meetingId}`}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-ink dark:hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Intelligence</span>
          </Link>
        </div>

        {/* Search Bar */}
        <div className="relative">
          <Search className="h-4.5 w-4.5 text-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search Tamil or English terms inside transcript..."
            className="w-full h-11 rounded-2xl border border-line bg-card pl-11 pr-24 text-sm focus:border-accent focus:outline-none"
          />
          {searchQuery.trim() && (
            <span className="absolute right-3.5 top-1/2 -translate-y-1/2 text-xs font-bold text-accent">
              {matchCount} match{matchCount === 1 ? "" : "es"}
            </span>
          )}
        </div>

        {error && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-4 text-xs text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {savedNotice && (
          <div className="rounded-xl bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 p-3 text-xs font-semibold text-emerald-700 dark:text-emerald-300">
            {savedNotice}
          </div>
        )}

        {loading || !transcript ? (
          <div className="h-52 rounded-2xl bg-tint/60 animate-pulse" />
        ) : (
          <div className="space-y-4">
            {/* Analysis Source Indicator */}
            <div className="rounded-xl bg-tint/80 border border-line px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-semibold text-indigo-900 dark:text-indigo-200">
                Transcript used for Gemini analysis:{" "}
                <strong>
                  {transcript.analysis_transcript_source === "edited"
                    ? "Advisor-Corrected Transcript"
                    : transcript.analysis_transcript_source === "normalized"
                    ? "Normalized Transcript"
                    : "Original Sarvam Transcript"}
                </strong>
              </span>
              <span className="text-[11px] text-accent">
                Independent to this meeting only
              </span>
            </div>

            {/* Original Transcript Card */}
            <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="inline-flex items-center rounded-full bg-tint/70 px-2.5 py-0.5 text-[11px] font-bold text-ink">
                    Original Transcript (Immutable Provider Output)
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => handleCopy(transcript.original_transcript, "orig")}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-xs font-semibold text-muted hover:bg-tint"
                >
                  {copied === "orig" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                  <span>{copied === "orig" ? "Copied" : "Copy"}</span>
                </button>
              </div>
              <div className="font-tamil text-sm leading-7 text-ink whitespace-pre-wrap rounded-xl bg-surface p-4 border border-line">
                {highlightText(transcript.original_transcript, searchQuery)}
              </div>
            </section>

            {/* Agent-Corrected Transcript Card */}
            <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="inline-flex items-center rounded-full bg-tint px-2.5 py-0.5 text-[11px] font-bold text-accent">
                    Agent-Corrected Transcript
                  </span>
                  {!transcript.edited_transcript && !isEditing && (
                    <span className="text-xs text-muted">No edits made yet</span>
                  )}
                </div>

                <div className="flex items-center gap-2">
                  {transcript.edited_transcript && !isEditing && (
                    <button
                      type="button"
                      onClick={() => handleCopy(transcript.edited_transcript || "", "edited")}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-xs font-semibold"
                    >
                      {copied === "edited" ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                      <span>{copied === "edited" ? "Copied" : "Copy"}</span>
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => setIsEditing((v) => !v)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-tint px-3 py-1.5 text-xs font-bold text-accent"
                  >
                    <Edit3 className="h-3.5 w-3.5" />
                    <span>{isEditing ? "Cancel Edit" : "Edit Transcript"}</span>
                  </button>
                </div>
              </div>

              {isEditing ? (
                <div className="space-y-3">
                  <textarea
                    rows={8}
                    value={editedText}
                    onChange={(e) => setEditedText(e.target.value)}
                    className="font-tamil w-full rounded-xl border border-accent bg-surface p-4 text-sm leading-7 focus:outline-none focus:ring-2 focus:ring-accent/20"
                  />
                  <div className="flex flex-wrap gap-2.5">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleSave(false)}
                      className="flex-1 min-w-[140px] h-11 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-xs font-bold disabled:opacity-60"
                    >
                      {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
                      <span>Save Corrected Transcript</span>
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => handleSave(true)}
                      className="flex-1 min-w-[180px] h-11 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-xs font-bold disabled:opacity-60"
                    >
                      <Sparkles className="h-4 w-4" />
                      <span>Save & Re-analyse with Gemini</span>
                    </button>
                  </div>
                </div>
              ) : transcript.edited_transcript ? (
                <div className="font-tamil text-sm leading-7 text-ink whitespace-pre-wrap rounded-xl bg-tint/60 p-4 border border-line">
                  {highlightText(transcript.edited_transcript, searchQuery)}
                </div>
              ) : (
                <p className="text-xs text-muted">
                  Tap <strong>Edit Transcript</strong> to fix any domain terminology, names, or amounts while preserving the original transcript above.
                </p>
              )}
            </section>

            {/* Normalized Transcript Card */}
            {transcript.normalized_transcript && (
              <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center rounded-full bg-tint px-2.5 py-0.5 text-[11px] font-bold text-accent">
                    Normalized Transcript (Cleaned Formatting)
                  </span>
                </div>
                <div className="font-tamil text-sm leading-7 text-ink whitespace-pre-wrap rounded-xl bg-surface p-4 border border-line">
                  {highlightText(transcript.normalized_transcript, searchQuery)}
                </div>
              </section>
            )}

            {/* Diarized Segments — shown ONLY if genuinely returned by Sarvam Batch API */}
            {transcript.diarized_segments && transcript.diarized_segments.length > 0 && (
              <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-ink">
                    Provider Speaker Segments (Sarvam Batch Diarization)
                  </h3>
                  <RefreshCw className="h-3.5 w-3.5 text-muted" />
                </div>
                <div className="space-y-2.5">
                  {transcript.diarized_segments.map((seg, i) => (
                    <div
                      key={i}
                      className="rounded-xl bg-surface border border-line p-3 space-y-1"
                    >
                      <div className="flex items-center justify-between text-[11px] font-bold text-accent">
                        <span>{seg.speaker}</span>
                        {seg.start_time_seconds != null && (
                          <span className="font-mono text-muted">
                            {seg.start_time_seconds.toFixed(1)}s
                            {seg.end_time_seconds != null ? ` – ${seg.end_time_seconds.toFixed(1)}s` : ""}
                          </span>
                        )}
                      </div>
                      <p className="font-tamil text-sm text-ink leading-relaxed">
                        {highlightText(seg.text, searchQuery)}
                      </p>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}
