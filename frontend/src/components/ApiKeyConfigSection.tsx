"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  AudioLines,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  ExternalLink,
  Eye,
  EyeOff,
  HelpCircle,
  KeyRound,
  Loader2,
  RefreshCw,
  ShieldCheck,
  Sliders,
  Sparkles,
  Trash2,
  WifiOff,
  XCircle,
} from "lucide-react";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/auth";
import type {
  ApiConnectionStatus,
  ApiProvider,
  CustomProviderRole,
  CustomProviderStatus,
  ProviderApiKeyStatus,
} from "@/lib/types";

interface ProviderGuide {
  title: string;
  steps: string[];
  links: { label: string; href: string }[];
  note: string;
}

const PROVIDER_META: Record<
  ApiProvider,
  {
    name: string;
    purpose: string;
    placeholder: string;
    guide: ProviderGuide;
  }
> = {
  sarvam: {
    name: "Sarvam AI",
    purpose: "Speech-to-text transcription of customer conversations.",
    placeholder: "Paste your Sarvam API subscription key (e.g. sk_...)",
    guide: {
      title: "How to get your Sarvam API key",
      steps: [
        "Visit the official Sarvam AI website.",
        "Create an account or sign in.",
        "Open the Sarvam dashboard.",
        "Navigate to API Keys.",
        "Generate a new API subscription key.",
        "Copy the generated key.",
        "Return to Voxara.",
        "Paste the key into the Sarvam API Key field.",
        "Click Save API Key.",
        "Click Test Connection to verify it.",
      ],
      links: [
        { label: "Sarvam Dashboard", href: "https://dashboard.sarvam.ai" },
        {
          label: "Sarvam Authentication Documentation",
          href: "https://docs.sarvam.ai/api-reference/authentication",
        },
        {
          label: "Sarvam Quickstart",
          href: "https://docs.sarvam.ai/api/getting-started/quickstart",
        },
      ],
      note: "Keep your API key private. Do not share it with anyone. Sarvam API usage and applicable charges are associated with your provider account.",
    },
  },
  gemini: {
    name: "Google Gemini",
    purpose:
      "Analysing meeting transcripts, extracting customer requirements, identifying intent, generating meeting summaries and producing structured insights.",
    placeholder: "Paste your Google Gemini API key (e.g. AIza...)",
    guide: {
      title: "How to get your Gemini API key",
      steps: [
        "Visit Google AI Studio.",
        "Sign in using your Google account.",
        "Open the API Keys section.",
        "Select Create API Key.",
        "Create or select a Google Cloud project when prompted.",
        "Copy the generated Gemini API key.",
        "Return to Voxara.",
        "Paste the key into the Gemini API Key field.",
        "Click Save API Key.",
        "Click Test Connection to verify it.",
      ],
      links: [
        { label: "Google AI Studio", href: "https://aistudio.google.com/" },
        {
          label: "Gemini API Documentation",
          href: "https://ai.google.dev/gemini-api/docs/get-started",
        },
      ],
      note: "Keep your Gemini API key private. Gemini API usage and applicable charges are associated with your Google account and API project.",
    },
  },
};

function ConnectionStatusBadge({
  status,
  testing,
}: {
  status: ApiConnectionStatus;
  testing: boolean;
}) {
  if (testing) {
    return (
      <span className="inline-flex items-center gap-1.5 rounded-full bg-tint px-3 py-1 text-[11px] font-bold text-accent ring-1 ring-accent-2/40">
        <Loader2 className="h-3.5 w-3.5 animate-spin" />
        Testing connection
      </span>
    );
  }
  switch (status) {
    case "connected":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 dark:bg-emerald-950/60 px-3 py-1 text-[11px] font-bold text-emerald-700 dark:text-emerald-300 ring-1 ring-emerald-200 dark:ring-emerald-800">
          <CheckCircle2 className="h-3.5 w-3.5" />
          Connected
        </span>
      );
    case "invalid_api_key":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-50 dark:bg-rose-950/60 px-3 py-1 text-[11px] font-bold text-rose-700 dark:text-rose-300 ring-1 ring-rose-200 dark:ring-rose-800">
          <XCircle className="h-3.5 w-3.5" />
          Invalid API key
        </span>
      );
    case "authentication_failed":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-rose-50 dark:bg-rose-950/60 px-3 py-1 text-[11px] font-bold text-rose-700 dark:text-rose-300 ring-1 ring-rose-200 dark:ring-rose-800">
          <AlertCircle className="h-3.5 w-3.5" />
          Authentication failed
        </span>
      );
    case "provider_unavailable":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 dark:bg-amber-950/60 px-3 py-1 text-[11px] font-bold text-amber-700 dark:text-amber-300 ring-1 ring-amber-200 dark:ring-amber-800">
          <AlertCircle className="h-3.5 w-3.5" />
          Provider unavailable
        </span>
      );
    case "connection_error":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-amber-50 dark:bg-amber-950/60 px-3 py-1 text-[11px] font-bold text-amber-700 dark:text-amber-300 ring-1 ring-amber-200 dark:ring-amber-800">
          <WifiOff className="h-3.5 w-3.5" />
          Connection error
        </span>
      );
    case "saved_unverified":
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-tint px-3 py-1 text-[11px] font-bold text-accent ring-1 ring-accent-2/40">
          <Clock className="h-3.5 w-3.5" />
          Saved (Test required)
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-surface px-3 py-1 text-[11px] font-bold text-muted ring-1 ring-line">
          <Clock className="h-3.5 w-3.5" />
          Not configured
        </span>
      );
  }
}

function ProviderKeyCard({
  provider,
  statusData,
  onUpdated,
}: {
  provider: ApiProvider;
  statusData: ProviderApiKeyStatus;
  onUpdated: () => Promise<void>;
}) {
  const meta = PROVIDER_META[provider];
  const [inputKey, setInputKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [editing, setEditing] = useState(!statusData.configured);
  const [guideOpen, setGuideOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err" | "info"; text: string } | null>(null);

  useEffect(() => {
    if (!statusData.configured) {
      setEditing(true);
    }
  }, [statusData.configured]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    const cleaned = inputKey.trim();
    if (!cleaned) {
      setFeedback({ type: "err", text: "Please paste a valid API key before saving." });
      return;
    }
    setSaving(true);
    setFeedback(null);
    try {
      const saved = await api.saveApiKey(provider, cleaned);
      setInputKey("");
      setShowKey(false);
      setEditing(false);
      setFeedback({
        type: "info",
        text: saved.status_message || "API key encrypted and saved. Click Test Connection to verify.",
      });
      await onUpdated();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Could not save API key.",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setFeedback(null);
    try {
      const res = await api.testApiKey(provider, editing && inputKey.trim() ? inputKey.trim() : undefined);
      setFeedback({
        type: res.ok ? "ok" : "err",
        text: res.message,
      });
      await onUpdated();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Connection test failed.",
      });
    } finally {
      setTesting(false);
    }
  };

  const handleRemove = async () => {
    if (!window.confirm(`Remove your saved ${meta.name} API key from Voxara?`)) return;
    setRemoving(true);
    setFeedback(null);
    try {
      await api.deleteApiKey(provider);
      setInputKey("");
      setEditing(true);
      setFeedback({ type: "info", text: `${meta.name} API key removed.` });
      await onUpdated();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Could not remove API key.",
      });
    } finally {
      setRemoving(false);
    }
  };

  return (
    <section className="rounded-2xl bg-card border border-line p-5 sm:p-6 shadow-[0_8px_24px_-12px_rgba(16,27,46,0.08)] space-y-4">
      {/* Header Row */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3.5 min-w-0">
          <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-tint border border-line text-accent">
            {provider === "sarvam" ? <AudioLines className="h-5 w-5" /> : <Sparkles className="h-5 w-5" />}
          </div>
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-base font-extrabold text-ink">{meta.name}</h3>
              {provider === "gemini" && statusData.model_name && (
                <span className="rounded-md bg-surface border border-line px-2 py-0.5 font-mono text-[10px] font-semibold text-muted">
                  Model: {statusData.model_name}
                </span>
              )}
            </div>
            <p className="text-xs text-muted leading-relaxed">{meta.purpose}</p>
          </div>
        </div>
        <ConnectionStatusBadge status={statusData.connection_status} testing={testing} />
      </div>

      {/* Stored Masked Key Summary (NEVER exposes complete key) */}
      {statusData.configured && !editing && (
        <div className="rounded-xl bg-surface border border-line p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-1 min-w-0">
            <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
              Saved Encrypted Key
            </p>
            <p className="font-mono text-sm font-bold text-ink">
              {statusData.masked_key || "************"}
            </p>
            {statusData.last_verified_at && (
              <p className="text-[11px] text-muted">
                Last verified: {formatDateTime(statusData.last_verified_at)}
              </p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={testing}
              onClick={handleTest}
              className="btn-brand h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl text-xs font-bold disabled:opacity-60"
            >
              {testing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              <span>Test Connection</span>
            </button>
            <button
              type="button"
              onClick={() => {
                setEditing(true);
                setFeedback(null);
              }}
              className="h-9 px-3 inline-flex items-center gap-1.5 rounded-xl border border-line bg-card text-xs font-semibold text-ink hover:bg-tint"
            >
              <KeyRound className="h-3.5 w-3.5 text-accent" />
              <span>Update / Replace</span>
            </button>
            <button
              type="button"
              disabled={removing}
              onClick={handleRemove}
              className="h-9 px-3 inline-flex items-center gap-1.5 rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 text-xs font-semibold text-rose-700 dark:text-rose-300 hover:bg-rose-100 disabled:opacity-60"
            >
              {removing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Trash2 className="h-3.5 w-3.5" />}
              <span>Remove</span>
            </button>
          </div>
        </div>
      )}

      {/* Key Input / Replace Form */}
      {editing && (
        <form onSubmit={handleSave} className="space-y-3">
          <div>
            <label
              htmlFor={`${provider}-api-key`}
              className="block text-xs font-bold text-ink mb-1.5"
            >
              {statusData.configured ? `Replace ${meta.name} API Key` : `${meta.name} API Key`}
            </label>
            <div className="relative">
              <input
                id={`${provider}-api-key`}
                type={showKey ? "text" : "password"}
                autoComplete="off"
                spellCheck={false}
                value={inputKey}
                onChange={(e) => setInputKey(e.target.value)}
                placeholder={meta.placeholder}
                className="w-full h-11 rounded-xl border border-line bg-surface pl-3.5 pr-11 text-sm font-mono focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
              <button
                type="button"
                aria-label={showKey ? "Hide API key" : "Show API key"}
                onClick={() => setShowKey((v) => !v)}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1.5 rounded-lg text-muted hover:text-ink"
              >
                {showKey ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="submit"
              disabled={saving || !inputKey.trim()}
              className="btn-brand h-10 px-4 inline-flex items-center gap-1.5 rounded-xl text-xs font-bold disabled:opacity-50"
            >
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              <span>Save API Key</span>
            </button>
            <button
              type="button"
              disabled={testing || (!inputKey.trim() && !statusData.configured)}
              onClick={handleTest}
              className="h-10 px-3.5 inline-flex items-center gap-1.5 rounded-xl border border-line bg-surface text-xs font-bold text-accent hover:bg-tint disabled:opacity-50"
            >
              {testing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              <span>Test Connection</span>
            </button>
            {statusData.configured && (
              <button
                type="button"
                onClick={() => {
                  setEditing(false);
                  setInputKey("");
                  setShowKey(false);
                }}
                className="h-10 px-3 rounded-xl text-xs font-semibold text-muted hover:text-ink"
              >
                Cancel
              </button>
            )}
          </div>
        </form>
      )}

      {/* Status / Test Feedback Banner */}
      {(feedback || statusData.status_message) && (
        <div
          className={`rounded-xl border px-3.5 py-2.5 text-xs leading-relaxed ${
            feedback?.type === "ok" || (!feedback && statusData.connection_status === "connected")
              ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200"
              : feedback?.type === "err" ||
                (!feedback &&
                  ["invalid_api_key", "authentication_failed", "provider_unavailable", "connection_error"].includes(
                    statusData.connection_status
                  ))
              ? "bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-200"
              : "bg-surface border-line text-muted"
          }`}
        >
          {feedback?.text || statusData.status_message}
        </div>
      )}

      {/* Expandable Setup Guide ("How to get your API key?") */}
      <div className="pt-2 border-t border-line/80">
        <button
          type="button"
          onClick={() => setGuideOpen((v) => !v)}
          className="w-full flex items-center justify-between text-xs font-bold text-accent hover:underline py-1"
        >
          <span className="inline-flex items-center gap-1.5">
            <HelpCircle className="h-4 w-4" />
            <span>How to get your API key?</span>
          </span>
          {guideOpen ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
        </button>

        {guideOpen && (
          <div className="mt-3 rounded-xl bg-surface border border-line p-4 space-y-3 text-xs">
            <p className="font-extrabold text-sm text-ink">{meta.guide.title}</p>
            <ol className="list-decimal pl-5 space-y-1.5 text-ink">
              {meta.guide.steps.map((step, i) => (
                <li key={i} className="leading-relaxed">
                  {step}
                </li>
              ))}
            </ol>

            <div className="pt-1 flex flex-wrap gap-2">
              {meta.guide.links.map((lnk) => (
                <a
                  key={lnk.href}
                  href={lnk.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded-lg bg-card border border-line px-3 py-1.5 font-semibold text-accent hover:border-accent"
                >
                  <span>{lnk.label}</span>
                  <ExternalLink className="h-3 w-3" />
                </a>
              ))}
            </div>

            <p className="rounded-lg bg-tint/70 border border-line p-2.5 text-[11px] text-muted leading-relaxed">
              <strong className="text-ink">Privacy &amp; Billing Note:</strong>{" "}
              {meta.guide.note}
            </p>
          </div>
        )}
      </div>
    </section>
  );
}

const CUSTOM_PROVIDER_OPTIONS: Record<
  CustomProviderRole,
  { id: string; label: string; defaultBaseUrl: string; defaultModel: string; placeholderKey: string }[]
> = {
  voice: [
    {
      id: "openai_whisper",
      label: "OpenAI Whisper",
      defaultBaseUrl: "https://api.openai.com/v1",
      defaultModel: "whisper-1",
      placeholderKey: "sk-...",
    },
    {
      id: "groq_whisper",
      label: "Groq Whisper (Fast)",
      defaultBaseUrl: "https://api.groq.com/openai/v1",
      defaultModel: "whisper-large-v3",
      placeholderKey: "gsk_...",
    },
    {
      id: "deepgram",
      label: "Deepgram Nova",
      defaultBaseUrl: "https://api.deepgram.com/v1",
      defaultModel: "nova-2",
      placeholderKey: "Deepgram API Key",
    },
    {
      id: "custom_stt",
      label: "Other OpenAI-Compatible STT",
      defaultBaseUrl: "",
      defaultModel: "whisper-1",
      placeholderKey: "Provider API Key",
    },
  ],
  llm: [
    {
      id: "openai",
      label: "OpenAI (GPT-4o / GPT-4o-mini)",
      defaultBaseUrl: "https://api.openai.com/v1",
      defaultModel: "gpt-4o-mini",
      placeholderKey: "sk-...",
    },
    {
      id: "anthropic",
      label: "Anthropic Claude",
      defaultBaseUrl: "https://api.anthropic.com/v1",
      defaultModel: "claude-3-5-sonnet-latest",
      placeholderKey: "sk-ant-...",
    },
    {
      id: "groq",
      label: "Groq (Llama 3.3)",
      defaultBaseUrl: "https://api.groq.com/openai/v1",
      defaultModel: "llama-3.3-70b-versatile",
      placeholderKey: "gsk_...",
    },
    {
      id: "openrouter",
      label: "OpenRouter",
      defaultBaseUrl: "https://openrouter.ai/api/v1",
      defaultModel: "openai/gpt-4o-mini",
      placeholderKey: "sk-or-...",
    },
    {
      id: "custom_llm",
      label: "Other OpenAI-Compatible LLM",
      defaultBaseUrl: "",
      defaultModel: "gpt-4o-mini",
      placeholderKey: "Provider API Key",
    },
  ],
};

function CustomProviderCard({
  role,
  statusData,
  onUpdated,
}: {
  role: CustomProviderRole;
  statusData: CustomProviderStatus;
  onUpdated: () => Promise<void>;
}) {
  const options = CUSTOM_PROVIDER_OPTIONS[role];
  const initialOpt =
    options.find((o) => o.id === statusData.provider_name) || options[0];

  const [providerName, setProviderName] = useState(statusData.provider_name || initialOpt.id);
  const [modelName, setModelName] = useState(statusData.model_name || initialOpt.defaultModel);
  const [baseUrl, setBaseUrl] = useState(statusData.base_url || initialOpt.defaultBaseUrl);
  const [apiKey, setApiKey] = useState("");
  const [showKey, setShowKey] = useState(false);
  const [editing, setEditing] = useState(!statusData.configured);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [toggling, setToggling] = useState(false);
  const [removing, setRemoving] = useState(false);
  const [feedback, setFeedback] = useState<{ type: "ok" | "err" | "info"; text: string } | null>(null);

  useEffect(() => {
    if (!statusData.configured) {
      setEditing(true);
    }
  }, [statusData.configured]);

  const handleSelectProvider = (nextId: string) => {
    setProviderName(nextId);
    const opt = options.find((o) => o.id === nextId);
    if (opt) {
      setBaseUrl(opt.defaultBaseUrl);
      setModelName(opt.defaultModel);
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!apiKey.trim()) {
      setFeedback({ type: "err", text: "Please enter the API key for your chosen provider." });
      return;
    }
    setSaving(true);
    setFeedback(null);
    try {
      const saved = await api.saveCustomProvider(role, {
        provider_name: providerName,
        api_key: apiKey.trim(),
        base_url: baseUrl.trim() || undefined,
        model_name: modelName.trim() || undefined,
        is_active: true,
      });
      setApiKey("");
      setShowKey(false);
      setEditing(false);
      setFeedback({
        type: "info",
        text: saved.status_message || "Custom provider saved and activated.",
      });
      await onUpdated();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Could not save custom provider.",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setFeedback(null);
    try {
      const res = await api.testCustomProvider(
        role,
        editing && apiKey.trim()
          ? {
              provider_name: providerName,
              api_key: apiKey.trim(),
              base_url: baseUrl.trim() || undefined,
              model_name: modelName.trim() || undefined,
            }
          : undefined
      );
      setFeedback({ type: res.ok ? "ok" : "err", text: res.message });
      await onUpdated();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Connection test failed.",
      });
    } finally {
      setTesting(false);
    }
  };

  const handleToggleActive = async (nextActive: boolean) => {
    setToggling(true);
    setFeedback(null);
    try {
      await api.toggleCustomProviderActive(role, nextActive);
      setFeedback({
        type: "info",
        text: nextActive
          ? `Switched to custom ${role === "voice" ? "Voice" : "LLM"} provider (${statusData.provider_name}).`
          : `Switched back to default (${role === "voice" ? "Sarvam AI" : "Google Gemini"}).`,
      });
      await onUpdated();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Could not toggle active provider.",
      });
    } finally {
      setToggling(false);
    }
  };

  const handleRemove = async () => {
    if (!window.confirm(`Remove your custom ${role === "voice" ? "Voice" : "LLM"} provider and revert to default?`)) {
      return;
    }
    setRemoving(true);
    setFeedback(null);
    try {
      await api.deleteCustomProvider(role);
      setApiKey("");
      setEditing(true);
      setFeedback({
        type: "info",
        text: `Custom provider removed. Reverted to default (${role === "voice" ? "Sarvam AI" : "Google Gemini"}).`,
      });
      await onUpdated();
    } catch (err) {
      setFeedback({
        type: "err",
        text: err instanceof Error ? err.message : "Could not remove custom provider.",
      });
    } finally {
      setRemoving(false);
    }
  };

  const activeOpt = options.find((o) => o.id === providerName) || options[0];
  const needsCustomUrl = providerName === "custom_stt" || providerName === "custom_llm";

  return (
    <div className="rounded-2xl bg-surface border border-line p-4 sm:p-5 space-y-3.5">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="space-y-0.5">
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-sm font-extrabold text-ink">
              {role === "voice" ? "Custom Voice (Speech-to-Text)" : "Custom LLM (Intelligence Engine)"}
            </h4>
            {statusData.configured && (
              <span
                className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                  statusData.is_active
                    ? "bg-tint text-accent"
                    : "bg-surface text-muted"
                }`}
              >
                {statusData.is_active ? "Active" : "Saved (Inactive)"}
              </span>
            )}
          </div>
          <p className="text-xs text-muted">
            {role === "voice"
              ? "Replaces default Sarvam AI for meeting transcription when active."
              : "Replaces default Google Gemini for meeting analysis when active."}
          </p>
        </div>
        <ConnectionStatusBadge status={statusData.connection_status} testing={testing} />
      </div>

      {statusData.configured && !editing ? (
        <div className="rounded-xl bg-card border border-line p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="space-y-0.5 text-xs min-w-0">
            <p className="font-bold text-ink">
              {options.find((o) => o.id === statusData.provider_name)?.label || statusData.provider_name}
              {statusData.model_name ? ` • ${statusData.model_name}` : ""}
            </p>
            <p className="font-mono text-accent font-semibold">
              {statusData.masked_key}
            </p>
            {statusData.base_url && (
              <p className="text-[11px] text-muted truncate">{statusData.base_url}</p>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={toggling}
              onClick={() => handleToggleActive(!statusData.is_active)}
              className={`h-8 px-3 rounded-lg text-xs font-bold border ${
                statusData.is_active
                  ? "border-line bg-surface text-muted"
                  : "btn-brand border-transparent"
              }`}
            >
              {statusData.is_active
                ? `Use Default (${role === "voice" ? "Sarvam" : "Gemini"})`
                : "Activate Custom"}
            </button>
            <button
              type="button"
              disabled={testing}
              onClick={handleTest}
              className="h-8 px-3 inline-flex items-center gap-1 rounded-lg bg-tint text-accent text-xs font-bold"
            >
              {testing ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
              <span>Test</span>
            </button>
            <button
              type="button"
              onClick={() => setEditing(true)}
              className="h-8 px-3 rounded-lg border border-line text-xs font-semibold text-ink"
            >
              Update
            </button>
            <button
              type="button"
              disabled={removing}
              onClick={handleRemove}
              className="h-8 px-2.5 rounded-lg border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/40 text-xs font-semibold text-rose-700 dark:text-rose-300"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={handleSave} className="space-y-3 text-xs">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            <div>
              <label className="block font-bold text-ink mb-1">Provider</label>
              <select
                value={providerName}
                onChange={(e) => handleSelectProvider(e.target.value)}
                className="w-full h-10 rounded-xl border border-line bg-card px-3 text-xs font-semibold focus:border-accent focus:outline-none"
              >
                {options.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block font-bold text-ink mb-1">Model Name</label>
              <input
                type="text"
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
                placeholder={activeOpt.defaultModel}
                className="w-full h-10 rounded-xl border border-line bg-card px-3 text-xs font-mono focus:border-accent focus:outline-none"
              />
            </div>
          </div>

          {needsCustomUrl && (
            <div>
              <label className="block font-bold text-ink mb-1">
                API Base URL *
              </label>
              <input
                type="url"
                required
                value={baseUrl}
                onChange={(e) => setBaseUrl(e.target.value)}
                placeholder="https://api.your-provider.com/v1"
                className="w-full h-10 rounded-xl border border-line bg-card px-3 text-xs font-mono focus:border-accent focus:outline-none"
              />
            </div>
          )}

          <div>
            <label className="block font-bold text-ink mb-1">API Key *</label>
            <div className="relative">
              <input
                type={showKey ? "text" : "password"}
                autoComplete="off"
                spellCheck={false}
                value={apiKey}
                onChange={(e) => setApiKey(e.target.value)}
                placeholder={activeOpt.placeholderKey}
                className="w-full h-10 rounded-xl border border-line bg-card pl-3 pr-10 text-xs font-mono focus:border-accent focus:outline-none"
              />
              <button
                type="button"
                aria-label={showKey ? "Hide API key" : "Show API key"}
                onClick={() => setShowKey((v) => !v)}
                className="absolute right-2 top-1/2 -translate-y-1/2 p-1.5 text-muted"
              >
                {showKey ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
              </button>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="submit"
              disabled={saving || !apiKey.trim()}
              className="btn-brand h-9 px-4 inline-flex items-center gap-1.5 rounded-xl text-xs font-bold disabled:opacity-50"
            >
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-3.5 w-3.5" />}
              <span>Save &amp; Use Custom {role === "voice" ? "Voice" : "LLM"}</span>
            </button>
            <button
              type="button"
              disabled={testing || (!apiKey.trim() && !statusData.configured)}
              onClick={handleTest}
              className="h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl border border-line bg-card text-xs font-bold text-accent disabled:opacity-50"
            >
              {testing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <RefreshCw className="h-3.5 w-3.5" />}
              <span>Test Connection</span>
            </button>
            {statusData.configured && (
              <button
                type="button"
                onClick={() => {
                  setEditing(false);
                  setApiKey("");
                }}
                className="h-9 px-3 text-xs font-semibold text-muted"
              >
                Cancel
              </button>
            )}
          </div>
        </form>
      )}

      {feedback && (
        <div
          className={`rounded-xl border px-3 py-2 text-xs ${
            feedback.type === "ok"
              ? "bg-emerald-50 dark:bg-emerald-950/40 border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200"
              : feedback.type === "err"
              ? "bg-rose-50 dark:bg-rose-950/40 border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-200"
              : "bg-card border-line text-muted"
          }`}
        >
          {feedback.text}
        </div>
      )}
    </div>
  );
}

export function ApiKeyConfigSection() {
  const [sarvam, setSarvam] = useState<ProviderApiKeyStatus | null>(null);
  const [gemini, setGemini] = useState<ProviderApiKeyStatus | null>(null);
  const [customVoice, setCustomVoice] = useState<CustomProviderStatus | null>(null);
  const [customLlm, setCustomLlm] = useState<CustomProviderStatus | null>(null);
  const [customOpen, setCustomOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadKeys = useCallback(async () => {
    setError(null);
    try {
      const data = await api.getApiKeys();
      setSarvam(data.sarvam);
      setGemini(data.gemini);
      setCustomVoice(data.custom_voice);
      setCustomLlm(data.custom_llm);
      if (data.custom_voice?.is_active || data.custom_llm?.is_active) {
        setCustomOpen(true);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load API configuration.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadKeys();
  }, [loadKeys]);

  const activeCustomCount =
    (customVoice?.is_active ? 1 : 0) + (customLlm?.is_active ? 1 : 0);

  return (
    <div className="space-y-4">
      <div className="rounded-2xl bg-tint/70 border border-line p-4 flex items-start gap-3 text-xs">
        <ShieldCheck className="h-5 w-5 text-accent shrink-0 mt-0.5" />
        <div className="space-y-1">
          <p className="font-bold text-ink">
            Encrypted Per-User Credential Storage
          </p>
          <p className="text-muted leading-relaxed">
            Default providers are <strong>Sarvam AI</strong> (voice transcription) and <strong>Google Gemini</strong> (conversation intelligence). All keys are encrypted on the backend and tied exclusively to your advisor account.
          </p>
        </div>
      </div>

      {error && (
        <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3.5 text-xs text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {loading || !sarvam || !gemini || !customVoice || !customLlm ? (
        <div className="space-y-4">
          <div className="h-44 rounded-2xl bg-tint/50 animate-pulse" />
          <div className="h-44 rounded-2xl bg-tint/50 animate-pulse" />
        </div>
      ) : (
        <div className="space-y-4">
          <ProviderKeyCard provider="sarvam" statusData={sarvam} onUpdated={loadKeys} />
          <ProviderKeyCard provider="gemini" statusData={gemini} onUpdated={loadKeys} />

          {/* Expandable Custom Keys Section (Alternative Voice & LLM Providers) */}
          <section className="rounded-2xl bg-card border border-line shadow-[0_8px_24px_-12px_rgba(16,27,46,0.08)] overflow-hidden">
            <button
              type="button"
              onClick={() => setCustomOpen((v) => !v)}
              className="w-full p-5 flex items-center justify-between gap-3 text-left hover:bg-surface/70 transition-colors"
            >
              <div className="flex items-start gap-3.5 min-w-0">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-tint border border-line text-accent">
                  <Sliders className="h-5 w-5" />
                </div>
                <div className="min-w-0 space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-extrabold text-ink">
                      Custom Keys
                    </h3>
                    {activeCustomCount > 0 && (
                      <span className="rounded-full bg-tint px-2.5 py-0.5 text-[10px] font-bold text-accent">
                        {activeCustomCount} Custom Active
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-muted">
                    Prefer another Voice (OpenAI Whisper, Groq, Deepgram) or LLM (OpenAI, Claude, Groq, OpenRouter) instead of Sarvam AI &amp; Gemini? Configure custom providers here.
                  </p>
                </div>
              </div>
              <div className="shrink-0 text-accent">
                {customOpen ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
              </div>
            </button>

            {customOpen && (
              <div className="px-5 pb-5 pt-1 space-y-4 border-t border-line">
                <CustomProviderCard role="voice" statusData={customVoice} onUpdated={loadKeys} />
                <CustomProviderCard role="llm" statusData={customLlm} onUpdated={loadKeys} />
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
