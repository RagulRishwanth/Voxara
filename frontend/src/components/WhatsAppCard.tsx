"use client";

import React, { useState } from "react";
import { Check, Copy, ExternalLink, MessageCircle, ShieldAlert } from "lucide-react";

interface WhatsAppCardProps {
  message: string;
  customerName?: string | null;
  customerPhone?: string | null;
  onChange: (nextMessage: string) => void;
  onMarkedSent?: () => void;
}

function buildWhatsAppUrl(phone: string | null | undefined, text: string): string {
  const digits = (phone || "").replace(/\D+/g, "");
  const normalized = digits.length === 10 ? `91${digits}` : digits;
  const encoded = encodeURIComponent(text);
  if (normalized.length >= 10) {
    return `https://wa.me/${normalized}?text=${encoded}`;
  }
  return `https://wa.me/?text=${encoded}`;
}

export function WhatsAppCard({
  message,
  customerName,
  customerPhone,
  onChange,
  onMarkedSent,
}: WhatsAppCardProps) {
  const [copied, setCopied] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const handleCopy = async () => {
    if (!message.trim()) return;
    try {
      await navigator.clipboard.writeText(message);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  const handleConfirmOpen = () => {
    const url = buildWhatsAppUrl(customerPhone, message);
    window.open(url, "_blank", "noopener,noreferrer");
    setConfirmOpen(false);
    onMarkedSent?.();
  };

  return (
    <div className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-3.5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 dark:text-emerald-400">
            <MessageCircle className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-ink">WhatsApp Follow-up</h3>
            <p className="text-xs text-muted">
              Review & edit before sharing — never sent automatically
            </p>
          </div>
        </div>
      </div>

      <textarea
        rows={5}
        value={message}
        onChange={(e) => onChange(e.target.value)}
        placeholder="No follow-up message drafted yet..."
        className="w-full rounded-xl border border-line bg-surface p-3.5 text-sm leading-relaxed text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
      />

      <div className="flex flex-wrap gap-2.5">
        <button
          type="button"
          onClick={handleCopy}
          disabled={!message.trim()}
          className="flex-1 min-w-[130px] h-11 inline-flex items-center justify-center gap-2 rounded-xl border border-line text-xs sm:text-sm font-semibold text-ink hover:bg-tint disabled:opacity-50"
        >
          {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Copy className="h-4 w-4" />}
          <span>{copied ? "Copied!" : "Copy Message"}</span>
        </button>

        <button
          type="button"
          onClick={() => setConfirmOpen(true)}
          disabled={!message.trim()}
          className="flex-1 min-w-[160px] h-11 inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs sm:text-sm font-semibold shadow-sm disabled:opacity-50"
        >
          <ExternalLink className="h-4 w-4" />
          <span>Open WhatsApp</span>
        </button>
      </div>

      {/* Explicit Approval Modal before opening WhatsApp */}
      {confirmOpen && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-slate-950/60 backdrop-blur-xs p-0 sm:p-4">
          <div className="w-full sm:max-w-md rounded-t-3xl sm:rounded-2xl bg-card border border-line p-5 space-y-4 shadow-2xl">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-50 dark:bg-amber-950/50 text-amber-600 dark:text-amber-400">
                <ShieldAlert className="h-5 w-5" />
              </div>
              <div>
                <h4 className="text-base font-bold text-ink">
                  Confirm WhatsApp Follow-up
                </h4>
                <p className="text-xs text-muted mt-0.5">
                  This will open WhatsApp with your draft pre-filled for{" "}
                  <strong>{customerName || "this customer"}</strong>
                  {customerPhone ? ` (${customerPhone})` : ""}. You still press Send manually inside WhatsApp.
                </p>
              </div>
            </div>

            <div className="rounded-xl bg-surface border border-line p-3 text-xs text-ink max-h-40 overflow-y-auto whitespace-pre-wrap">
              {message}
            </div>

            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => setConfirmOpen(false)}
                className="flex-1 h-11 rounded-xl border border-line text-sm font-semibold text-ink"
              >
                Review Again
              </button>
              <button
                type="button"
                onClick={handleConfirmOpen}
                className="flex-1 h-11 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-semibold"
              >
                Approve & Open
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
