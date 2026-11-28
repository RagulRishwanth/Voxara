"use client";

import React from "react";
import Link from "next/link";
import { BookOpen, CheckCircle2, FileText, ShieldAlert, ShieldCheck, Sparkles } from "lucide-react";
import { api } from "@/lib/api";
import type { MeetingProductAnalysisResponse } from "@/lib/types";

export function MeetingProductAnalysisCard({ data }: { data: MeetingProductAnalysisResponse | null }) {
  if (!data) return null;

  return (
    <section className="rounded-2xl bg-card border border-line p-5 shadow-xs space-y-4">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-tint text-accent">
            <BookOpen className="h-4 w-4" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-ink">
              Product Discussion &amp; Customer Reaction Analysis
            </h3>
            <p className="text-[11px] text-muted">
              Grounded in verified relational product records (zero-RAG) + transcript evidence
            </p>
          </div>
        </div>
        <Link
          href="/product-intelligence"
          className="text-xs font-bold text-accent hover:underline shrink-0"
        >
          Catalogue →
        </Link>
      </div>

      {!data.has_products_identified || data.mentions.length === 0 ? (
        <div className="rounded-xl bg-surface border border-line p-4 text-xs text-muted">
          {data.message || "No specific insurance product was identified in this meeting."}
        </div>
      ) : (
        <div className="space-y-4">
          {data.mentions.map((mention) => {
            const official = data.official_product_records.find((r) => r.product.id === mention.product_id);
            return (
              <div
                key={mention.product_id}
                className="rounded-2xl border border-line bg-surface p-4 space-y-3.5"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <Link
                      href={`/product-intelligence/${mention.product_id}`}
                      className="text-sm font-extrabold text-ink hover:text-accent"
                    >
                      {mention.product_name}
                      {mention.variant_discussed ? ` — ${mention.variant_discussed}` : ""}
                    </Link>
                    {official?.product.short_description && (
                      <p className="text-xs text-muted mt-0.5 line-clamp-2">
                        {official.product.short_description}
                      </p>
                    )}
                    <p className="text-[11px] text-muted mt-0.5">
                      {official?.insurer.name} • UIN:{" "}
                      <span className="font-mono">{mention.uin || official?.active_version?.uin || "—"}</span> • Version{" "}
                      {mention.version || official?.active_version?.version || "1.0"} •{" "}
                      <span className="capitalize">{mention.identification_status}</span> ({mention.mention_count}x)
                    </p>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full bg-tint px-3 py-1 text-xs font-bold text-accent">
                    <Sparkles className="h-3.5 w-3.5" />
                    {mention.customer_interest}
                  </span>
                </div>

                {/* A. Official Approved Product Facts */}
                {official && official.benefits.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="text-[11px] font-bold uppercase tracking-wider text-accent flex items-center gap-1">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      A. Official Verified Product Facts
                    </p>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {official.benefits.slice(0, 6).map((b, idx) => (
                        <div
                          key={b.id || idx}
                          className="rounded-xl bg-card border border-line p-2.5 text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between gap-1">
                            <span className="font-bold text-ink">{b.benefit_name}</span>
                            {b.source_document_id && (
                              <a
                                href={api.getProductDocumentUrl(b.source_document_id, true)}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="text-[10px] font-semibold text-accent inline-flex items-center gap-0.5 shrink-0"
                              >
                                <FileText className="h-2.5 w-2.5" />
                                p.{b.source_page || "?"}
                              </a>
                            )}
                          </div>
                          <p className="text-muted line-clamp-2">
                            {b.description || b.limits || "Verified in policy wording"}
                          </p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* B. Customer Statements & Feature-Level Reactions */}
                <div className="space-y-1.5">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-muted flex items-center gap-1">
                    <CheckCircle2 className="h-3.5 w-3.5 text-accent" />
                    B. Customer Statements &amp; Feature Reactions (Transcript Evidence)
                  </p>
                  {mention.supporting_evidence && (
                    <p className="font-tamil text-xs text-ink bg-card rounded-xl border-l-2 border-accent p-2.5">
                      “{mention.supporting_evidence}”
                    </p>
                  )}
                  {mention.feature_reactions.length > 0 && (
                    <div className="space-y-1.5">
                      {mention.feature_reactions.map((fr, idx) => (
                        <div
                          key={fr.id || idx}
                          className="rounded-xl bg-card border border-line p-2.5 text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-2"
                        >
                          <div className="space-y-0.5">
                            <span className="font-bold text-ink">{fr.feature_name}</span>
                            {fr.evidence && (
                              <p className="font-tamil text-[11px] text-muted">“{fr.evidence}”</p>
                            )}
                          </div>
                          <div className="flex items-center gap-1.5 shrink-0">
                            <span className="rounded-full bg-tint/70 px-2 py-0.5 text-[10px] font-bold">
                              {fr.reaction}
                            </span>
                            <span className="rounded-full bg-tint px-2 py-0.5 text-[10px] font-semibold text-accent capitalize">
                              Speaker: {fr.speaker_attribution}
                            </span>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* C. AI Interpretation & Premium Guidance */}
                <div className="rounded-xl bg-card border border-line p-3 text-xs space-y-1">
                  <p className="text-[11px] font-bold uppercase tracking-wider text-accent">
                    C. AI Interpretation &amp; Premium Guidance
                  </p>
                  <p className="text-ink">
                    <strong>Recommended Follow-up:</strong>{" "}
                    {mention.recommended_advisor_follow_up || "Clarify features and share official personalised quotation."}
                  </p>
                  <p className="text-amber-700 dark:text-amber-400 font-semibold flex items-center gap-1">
                    <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
                    <span>Premium: {mention.premium_guidance || "Official personalised quotation required."}</span>
                  </p>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}
