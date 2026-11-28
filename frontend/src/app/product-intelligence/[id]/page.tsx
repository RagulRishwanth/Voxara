"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  BadgePercent,
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  FileText,
  HelpCircle,
  History,
  Hospital,
  Layers,
  Link2,
  Loader2,
  PackagePlus,
  Pencil,
  Save,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Upload,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/auth";
import type {
  CompleteProductRecord,
  DocumentType,
  FamilyEligibilityStatus,
  ProductBenefit,
  ProductWaitingPeriod,
  VerificationStatus,
} from "@/lib/types";

type SectionTab =
  | "overview"
  | "suitability"
  | "eligibility"
  | "variants"
  | "benefits"
  | "cashless"
  | "waiting"
  | "exclusions"
  | "addons"
  | "premium"
  | "discounts"
  | "documents";

function SourcePageBadge({
  docId,
  docName,
  page,
}: {
  docId?: string | null;
  docName?: string | null;
  page?: number | null;
}) {
  if (!docId && !page) return null;
  if (docId) {
    return (
      <a
        href={api.getProductDocumentUrl(docId, true, page)}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-1 rounded-lg bg-tint px-2 py-0.5 text-[11px] font-semibold text-accent hover:underline"
      >
        <FileText className="h-3 w-3" />
        <span>
          {docName || "Source PDF"}
          {page ? ` • p.${page}` : ""}
        </span>
      </a>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-lg bg-tint px-2 py-0.5 text-[11px] font-semibold text-accent">
      <FileText className="h-3 w-3" />
      <span>p.{page}</span>
    </span>
  );
}

function RecordVerifyBar({
  table,
  recordId,
  status,
  busyId,
  onVerify,
}: {
  table: string;
  recordId?: string;
  status: string;
  busyId: string | null;
  onVerify: (table: string, id: string, status: VerificationStatus) => void;
}) {
  const [editingDecision, setEditingDecision] = useState(false);

  if (!recordId) return null;
  const isBusy = busyId === recordId;
  const isApproved = status === "verified";

  if (isApproved && !editingDecision) {
    return (
      <div className="inline-flex items-center gap-1.5">
        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700 dark:text-emerald-300 ring-1 ring-emerald-200 dark:ring-emerald-800">
          <CheckCircle2 className="h-3 w-3" />
          Approved
        </span>
        <button
          type="button"
          title="Edit approval status"
          aria-label="Edit approval status"
          onClick={() => setEditingDecision(true)}
          className="h-6 w-6 inline-flex items-center justify-center rounded-md border border-line bg-surface text-muted hover:text-accent hover:border-accent"
        >
          <Pencil className="h-3 w-3" />
        </button>
      </div>
    );
  }

  return (
    <div className="inline-flex items-center gap-1">
      <span
        className={`rounded-full px-2 py-0.5 text-[10px] font-bold capitalize ${
          status === "verified"
            ? "bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300"
            : status === "rejected"
            ? "bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300"
            : status === "edited"
            ? "bg-sky-50 dark:bg-sky-950/60 text-sky-700 dark:text-sky-300"
            : "bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300"
        }`}
      >
        {status === "verified" ? "Approved" : status.replace(/_/g, " ")}
      </span>
      <button
        type="button"
        title="Approve record"
        disabled={isBusy}
        onClick={async () => {
          await onVerify(table, recordId, "verified");
          setEditingDecision(false);
        }}
        className="h-6 w-6 inline-flex items-center justify-center rounded-md border border-emerald-200 dark:border-emerald-800 bg-emerald-50/70 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 hover:bg-emerald-100 disabled:opacity-40"
      >
        <Check className="h-3 w-3" />
      </button>
      <button
        type="button"
        title="Reject record"
        disabled={isBusy}
        onClick={async () => {
          await onVerify(table, recordId, "rejected");
          setEditingDecision(false);
        }}
        className="h-6 w-6 inline-flex items-center justify-center rounded-md border border-rose-200 dark:border-rose-800 bg-rose-50/70 dark:bg-rose-950/40 text-rose-700 dark:text-rose-300 hover:bg-rose-100 disabled:opacity-40"
      >
        <X className="h-3 w-3" />
      </button>
      {isApproved && (
        <button
          type="button"
          title="Done"
          onClick={() => setEditingDecision(false)}
          className="px-1.5 text-[10px] font-semibold text-muted hover:text-ink"
        >
          Cancel
        </button>
      )}
    </div>
  );
}

function FamilyStatusPill({ status }: { status: FamilyEligibilityStatus }) {
  if (status === "eligible") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700 dark:text-emerald-300">
        <CheckCircle2 className="h-3 w-3" />
        Eligible
      </span>
    );
  }
  if (status === "not_eligible") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 dark:bg-rose-950/60 px-2.5 py-0.5 text-[11px] font-bold text-rose-700 dark:text-rose-300">
        <XCircle className="h-3 w-3" />
        Not Eligible
      </span>
    );
  }
  if (status === "requires_insurer_confirmation") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 dark:bg-amber-950/60 px-2.5 py-0.5 text-[11px] font-bold text-amber-700 dark:text-amber-300">
        <AlertTriangle className="h-3 w-3" />
        Requires Confirmation
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-tint/70 px-2.5 py-0.5 text-[11px] font-bold text-muted">
      <HelpCircle className="h-3 w-3" />
      Not Specified
    </span>
  );
}

export default function ProductDetailPage() {
  const params = useParams<{ id: string }>();
  const productId = params?.id;

  const [record, setRecord] = useState<CompleteProductRecord | null>(null);
  const [selectedVersionId, setSelectedVersionId] = useState<string>("");
  const [activeTab, setActiveTab] = useState<SectionTab>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  // Document ingest state
  const [docType, setDocType] = useState<DocumentType>("brochure");
  const [docUrl, setDocUrl] = useState("");
  const [docFile, setDocFile] = useState<File | null>(null);
  const [ingesting, setIngesting] = useState(false);
  const [extractingId, setExtractingId] = useState<string | null>(null);

  // Admin Edit & Approval state
  const [editUin, setEditUin] = useState("");
  const [editVariant, setEditVariant] = useState("");
  const [editVersion, setEditVersion] = useState("");
  const [editShortDesc, setEditShortDesc] = useState("");
  const [editBenefits, setEditBenefits] = useState<ProductBenefit[]>([]);
  const [editWaiting, setEditWaiting] = useState<ProductWaitingPeriod[]>([]);
  const [reviewNotes, setReviewNotes] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);
  const [approving, setApproving] = useState(false);
  const [editingApproval, setEditingApproval] = useState(false);
  const [verifyingRecordId, setVerifyingRecordId] = useState<string | null>(null);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  const loadRecord = useCallback(
    async (verId?: string) => {
      if (!productId) return;
      setLoading(true);
      setError(null);
      try {
        const data = await api.getProductDetail(productId, verId || undefined);
        setRecord(data);
        const activeVid = data.active_version?.id || "";
        setSelectedVersionId(activeVid);
        setEditUin(data.active_version?.uin || "");
        setEditVariant(data.active_version?.variant || "");
        setEditVersion(data.active_version?.version || "1.0");
        setEditShortDesc(data.product.short_description || "");
        setEditBenefits(data.benefits || []);
        setEditWaiting(data.waiting_periods || []);
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load product record.");
      } finally {
        setLoading(false);
      }
    },
    [productId]
  );

  useEffect(() => {
    loadRecord();
  }, [loadRecord]);

  const handleIngestDocument = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedVersionId) return;
    if (!docFile && !docUrl.trim()) {
      setError("Provide either an official insurer PDF URL or upload a PDF file.");
      return;
    }
    setIngesting(true);
    setError(null);
    try {
      const res = await api.ingestProductDocument({
        product_version_id: selectedVersionId,
        document_type: docType,
        source_url: docUrl.trim() || undefined,
        file: docFile,
      });
      setDocUrl("");
      setDocFile(null);
      showToast(
        res.is_duplicate
          ? `Duplicate PDF detected (SHA-256 matched '${res.document_name}').`
          : `Official PDF '${res.document_name}' ingested (${res.page_count} pages).`
      );
      await loadRecord(selectedVersionId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Document ingestion failed.");
    } finally {
      setIngesting(false);
    }
  };

  const handleExtract = async (documentId: string) => {
    setExtractingId(documentId);
    setError(null);
    try {
      await api.extractProductDocument(documentId);
      showToast("All 12 structured sections extracted with source page references. Marked Pending Review.");
      await loadRecord(selectedVersionId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gemini extraction failed.");
    } finally {
      setExtractingId(null);
    }
  };

  const handleSaveEdits = async () => {
    if (!selectedVersionId) return;
    setSavingEdit(true);
    setError(null);
    try {
      const updated = await api.editProductVersion(selectedVersionId, {
        uin: editUin.trim() || null,
        variant: editVariant.trim() || null,
        version: editVersion.trim() || "1.0",
        short_description: editShortDesc.trim() || null,
        benefits: editBenefits,
        waiting_periods: editWaiting,
        notes: reviewNotes.trim() || "Administrator verified/edited extracted values.",
      });
      setRecord(updated);
      showToast("Administrator edits saved to relational database.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save edits.");
    } finally {
      setSavingEdit(false);
    }
  };

  const handleVerifyRecord = async (table: string, recordId: string, status: VerificationStatus) => {
    setVerifyingRecordId(recordId);
    setError(null);
    try {
      await api.verifyProductRecord({ table, record_id: recordId, verification_status: status });
      showToast(`Record marked as ${status}.`);
      await loadRecord(selectedVersionId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update record status.");
    } finally {
      setVerifyingRecordId(null);
    }
  };

  const handleDecision = async (decision: "approved" | "rejected") => {
    if (!productId || !selectedVersionId) return;
    setApproving(true);
    setError(null);
    try {
      const updated = await api.approveProduct(productId, {
        product_version_id: selectedVersionId,
        decision,
        notes: reviewNotes.trim() || undefined,
      });
      setRecord(updated);
      setEditBenefits(updated.benefits || []);
      setEditWaiting(updated.waiting_periods || []);
      setEditingApproval(false);
      showToast(
        decision === "approved"
          ? "Product version & all records APPROVED — now active as verified facts for live meeting analysis!"
          : "Product version REJECTED — excluded from meeting analysis."
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Approval action failed.");
    } finally {
      setApproving(false);
    }
  };

  const ver = record?.active_version;
  const ci = ver?.cashless_info;

  const tabs: { id: SectionTab; label: string }[] = record
    ? [
        { id: "overview", label: "1. Overview" },
        { id: "suitability", label: `2. Who Should Consider (${record.suitability_profiles.length})` },
        { id: "eligibility", label: `3. Eligibility & Family (${record.family_combinations.length})` },
        { id: "variants", label: `4. Variants (${record.variants.length})` },
        { id: "benefits", label: `5. Coverage & Benefits (${editBenefits.length})` },
        { id: "cashless", label: "6. Cashless & Claims" },
        { id: "waiting", label: `7. Waiting Periods (${editWaiting.length})` },
        { id: "exclusions", label: `8. Exclusions & Limits (${record.exclusions.length + record.financial_limits.length})` },
        { id: "addons", label: `9. Optional Add-ons (${record.addons.length})` },
        { id: "premium", label: `10. Premium & Pricing (${record.premium_rates.length})` },
        { id: "discounts", label: `11. Discounts (${record.discounts.length})` },
        { id: "documents", label: `12. PDFs & Audit (${record.documents.length})` },
      ]
    : [];

  return (
    <AppShell
      title={record?.product.product_name || "Product Intelligence"}
      subtitle={record?.insurer.name || "Official Product Record"}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Link
            href="/product-intelligence"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-ink dark:hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to Product Catalogue</span>
          </Link>

          {record && record.versions.length > 0 && (
            <select
              aria-label="Select product version"
              value={selectedVersionId}
              onChange={(e) => loadRecord(e.target.value)}
              className="h-9 rounded-xl border border-line bg-card px-3 text-xs font-semibold"
            >
              {record.versions.map((v) => (
                <option key={v.id} value={v.id}>
                  Version {v.version} {v.uin ? `(${v.uin})` : ""} — {v.approval_status}
                </option>
              ))}
            </select>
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

        {loading || !record ? (
          <div className="h-56 rounded-2xl bg-tint/60 animate-pulse" />
        ) : (
          <>
            {/* Top Administration & Approval Banner */}
            <section className="rounded-3xl bg-card border border-line p-5 sm:p-6 space-y-4 shadow-[0_8px_24px_-12px_rgba(35,136,217,0.16)]">
              <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-extrabold text-accent">{record.insurer.name}</span>
                    <span
                      className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                        ver?.approval_status === "approved"
                          ? "bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300"
                          : ver?.approval_status === "rejected"
                          ? "bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300"
                          : "bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300"
                      }`}
                    >
                      {ver?.approval_status === "approved" ? (
                        <ShieldCheck className="h-3.5 w-3.5" />
                      ) : ver?.approval_status === "rejected" ? (
                        <XCircle className="h-3.5 w-3.5" />
                      ) : (
                        <Clock className="h-3.5 w-3.5" />
                      )}
                      {ver?.approval_status === "approved"
                        ? "Approved for Meeting Analysis"
                        : ver?.approval_status === "rejected"
                        ? "Rejected"
                        : "Pending Administrator Review"}
                    </span>
                    <span className="rounded-full bg-tint px-2.5 py-0.5 text-[11px] font-semibold text-accent">
                      {record.product.category}
                    </span>
                  </div>
                  <h2 className="text-xl font-extrabold text-ink">{record.product.product_name}</h2>
                  <p className="text-xs text-muted">
                    {record.product.product_type} • Sum Insured:{" "}
                    <strong className="text-ink">{record.product.sum_insured_range || "See brochure"}</strong> • Aliases:{" "}
                    {record.aliases.map((a) => a.alias).join(", ") || "None"}
                  </p>
                </div>
                {record.documents[0] && (
                  <a
                    href={api.getProductDocumentUrl(record.documents[0].id, true)}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl bg-tint hover:opacity-90 border border-accent-2/40 text-xs font-bold text-accent shrink-0"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    <span>Open Source Brochure PDF</span>
                  </a>
                )}
              </div>

              {/* Editable Core Identity Row */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 pt-2 border-t border-line">
                <div>
                  <label className="block text-[10px] font-bold uppercase text-muted mb-1">IRDAI UIN</label>
                  <input
                    type="text"
                    value={editUin}
                    onChange={(e) => setEditUin(e.target.value)}
                    placeholder="Not extracted yet"
                    className="w-full h-9 rounded-lg bg-surface border border-line px-2.5 text-xs font-mono text-ink"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-bold uppercase text-muted mb-1">Variants Summary</label>
                  <input
                    type="text"
                    value={editVariant}
                    onChange={(e) => setEditVariant(e.target.value)}
                    placeholder="e.g. Gold+, Diamond+, Platinum+, Titanium+"
                    className="w-full h-9 rounded-lg bg-surface border border-line px-2.5 text-xs text-ink"
                  />
                </div>
                <div>
                  <label className="block text-[10px] font-bold uppercase text-muted mb-1">Version</label>
                  <input
                    type="text"
                    value={editVersion}
                    onChange={(e) => setEditVersion(e.target.value)}
                    className="w-full h-9 rounded-lg bg-surface border border-line px-2.5 text-xs text-ink"
                  />
                </div>
              </div>

              {/* Review Notes & Approval Controls */}
              <div className="flex flex-col sm:flex-row sm:items-center gap-2.5 pt-1">
                <input
                  type="text"
                  value={reviewNotes}
                  onChange={(e) => setReviewNotes(e.target.value)}
                  placeholder="Administrator verification notes (e.g. Verified variants, family combos & waiting periods against brochure p.1-3)..."
                  className="flex-1 h-10 rounded-xl bg-surface border border-line px-3 text-xs text-ink"
                />
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={savingEdit}
                    onClick={handleSaveEdits}
                    className="h-10 px-3.5 inline-flex items-center gap-1.5 rounded-xl bg-surface hover:bg-tint border border-line text-xs font-bold text-ink"
                  >
                    {savingEdit ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5 text-accent" />}
                    <span>Save Edits</span>
                  </button>

                  {ver?.approval_status === "approved" && !editingApproval ? (
                    <div className="inline-flex items-center gap-1.5">
                      <span className="h-10 px-4 inline-flex items-center gap-1.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800 text-emerald-700 dark:text-emerald-300 text-xs font-extrabold">
                        <CheckCircle2 className="h-4 w-4" />
                        <span>Approved</span>
                      </span>
                      <button
                        type="button"
                        title="Edit approval status (Reject or Re-approve)"
                        aria-label="Edit approval status"
                        onClick={() => setEditingApproval(true)}
                        className="h-10 w-10 inline-flex items-center justify-center rounded-xl border border-line bg-surface text-muted hover:text-accent hover:border-accent"
                      >
                        <Pencil className="h-4 w-4" />
                      </button>
                    </div>
                  ) : (
                    <>
                      <button
                        type="button"
                        disabled={approving}
                        onClick={() => handleDecision("approved")}
                        className="btn-brand h-10 px-4 inline-flex items-center gap-1.5 rounded-xl text-xs font-extrabold"
                      >
                        {approving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
                        <span>{ver?.approval_status === "approved" ? "Confirm Approval" : "Approve Entire Product"}</span>
                      </button>
                      <button
                        type="button"
                        disabled={approving}
                        onClick={() => handleDecision("rejected")}
                        className="h-10 px-3.5 inline-flex items-center gap-1.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 hover:bg-rose-100 border border-rose-200 dark:border-rose-800 text-rose-700 dark:text-rose-300 text-xs font-bold"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        <span>Reject</span>
                      </button>
                      {ver?.approval_status === "approved" && (
                        <button
                          type="button"
                          onClick={() => setEditingApproval(false)}
                          className="h-10 px-3 rounded-xl text-xs font-semibold text-muted hover:text-ink"
                        >
                          Cancel
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>
            </section>

            {/* 12 Clearly Separated Section Tabs */}
            <div className="flex flex-wrap gap-1.5 border-b border-line pb-3">
              {tabs.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setActiveTab(t.id)}
                  className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-colors ${
                    activeTab === t.id
                      ? "btn-brand text-white"
                      : "bg-card border border-line text-muted hover:border-accent"
                  }`}
                >
                  {t.label}
                </button>
              ))}
            </div>

            {/* 1. OVERVIEW */}
            {activeTab === "overview" && (
              <div className="space-y-4">
                <section className="rounded-2xl bg-card border border-line p-5 space-y-4 text-xs">
                  <div>
                    <label className="block text-[11px] font-bold uppercase tracking-wider text-accent mb-1.5">
                      Plain-Language Short Description (Editable)
                    </label>
                    <textarea
                      rows={2}
                      value={editShortDesc}
                      onChange={(e) => setEditShortDesc(e.target.value)}
                      className="w-full rounded-xl border border-line bg-surface p-3 text-sm text-ink"
                    />
                  </div>
                  {record.product.detailed_description && (
                    <div>
                      <p className="text-[11px] font-bold uppercase tracking-wider text-muted mb-1">
                        Detailed Product Explanation
                      </p>
                      <p className="text-sm text-ink leading-relaxed">
                        {record.product.detailed_description}
                      </p>
                    </div>
                  )}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-line/80">
                    <div className="rounded-xl bg-surface p-3.5 space-y-1">
                      <p className="font-bold text-ink">Product Purpose</p>
                      <p className="text-muted">{record.product.product_purpose || "—"}</p>
                    </div>
                    <div className="rounded-xl bg-surface p-3.5 space-y-1">
                      <p className="font-bold text-ink">Intended Customer Segment</p>
                      <p className="text-muted">{record.product.intended_customer_segment || "—"}</p>
                    </div>
                    <div className="rounded-xl bg-surface p-3.5 space-y-1">
                      <p className="font-bold text-ink">Core Problem Addressed</p>
                      <p className="text-muted">{record.product.problem_addressed || "—"}</p>
                    </div>
                    <div className="rounded-xl bg-surface p-3.5 space-y-1">
                      <p className="font-bold text-ink">Key Differentiators</p>
                      <p className="text-muted">{record.product.key_differentiators || "—"}</p>
                    </div>
                  </div>
                </section>

                {ver?.missing_information_notes && ver.missing_information_notes.length > 0 && (
                  <section className="rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 p-4 space-y-2 text-xs text-amber-900 dark:text-amber-200">
                    <p className="font-bold flex items-center gap-1.5">
                      <ShieldAlert className="h-4 w-4 shrink-0" />
                      Information Not Present in Supplied Brochure (Requires Policy Wording / Quotation Engine)
                    </p>
                    <ul className="list-disc pl-5 space-y-1">
                      {ver.missing_information_notes.map((n, i) => (
                        <li key={i}>{n}</li>
                      ))}
                    </ul>
                  </section>
                )}
              </div>
            )}

            {/* 2. WHO SHOULD CONSIDER THIS PLAN */}
            {activeTab === "suitability" && (
              <div className="space-y-3">
                {record.suitability_profiles.length === 0 ? (
                  <p className="text-xs text-muted rounded-2xl bg-card border border-line p-5">
                    No suitability profiles extracted yet.
                  </p>
                ) : (
                  record.suitability_profiles.map((s, idx) => (
                    <div
                      key={s.id || idx}
                      className="rounded-2xl bg-card border border-line p-4 space-y-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-extrabold text-sm text-ink">
                            {s.customer_profile}
                          </span>
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                              s.basis_type === "brochure_supported"
                                ? "bg-tint text-accent"
                                : "bg-tint text-accent"
                            }`}
                          >
                            {s.basis_type === "brochure_supported" ? "Brochure-Supported" : "AI Recommendation"}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <SourcePageBadge docId={s.source_document_id} docName={s.source_document_name} page={s.source_page} />
                          <RecordVerifyBar
                            table="suitability_profiles"
                            recordId={s.id}
                            status={s.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>
                      <p className="text-ink leading-relaxed">{s.relevance_reason}</p>
                      {s.relevant_features && (
                        <p className="text-muted">
                          <strong>Relevant Features:</strong> {s.relevant_features}
                        </p>
                      )}
                      {s.restrictions && (
                        <p className="text-amber-700 dark:text-amber-400">
                          <strong>Restrictions:</strong> {s.restrictions}
                        </p>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {/* 3. ELIGIBILITY & FAMILY COMBINATIONS */}
            {activeTab === "eligibility" && (
              <div className="space-y-4">
                <section className="rounded-2xl bg-card border border-line p-4 space-y-3">
                  <h3 className="text-sm font-bold text-ink flex items-center gap-2">
                    <Users className="h-4 w-4 text-accent" />
                    <span>Structured Family Composition Matrix</span>
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    {record.family_combinations.map((fc, idx) => (
                      <div
                        key={fc.id || idx}
                        className="rounded-xl border border-line bg-surface p-3.5 space-y-1.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <span className="font-mono font-extrabold text-ink mr-2">
                              {fc.combination_code}
                            </span>
                            <span className="text-muted font-semibold">
                              {fc.combination_label}
                            </span>
                          </div>
                          <FamilyStatusPill status={fc.eligibility_status} />
                        </div>
                        {fc.conditions && <p className="text-muted">{fc.conditions}</p>}
                        {fc.supporting_text && (
                          <p className="text-[11px] italic text-muted border-l-2 border-accent pl-2">
                            “{fc.supporting_text}”
                          </p>
                        )}
                        <div className="flex items-center justify-between gap-2 pt-1">
                          <SourcePageBadge docId={fc.source_document_id} docName={fc.source_document_name} page={fc.source_page} />
                          <RecordVerifyBar
                            table="family_combinations"
                            recordId={fc.id}
                            status={fc.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                </section>

                <section className="space-y-2.5">
                  <h3 className="text-sm font-bold text-ink">General Eligibility Rules</h3>
                  {record.eligibility.map((e, idx) => (
                    <div
                      key={e.id || idx}
                      className="rounded-2xl bg-card border border-line p-4 space-y-1.5 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-ink text-sm">{e.eligibility_type}</span>
                        <div className="flex items-center gap-2">
                          <SourcePageBadge docId={e.source_document_id} docName={e.source_document_name} page={e.source_page} />
                          <RecordVerifyBar
                            table="eligibility"
                            recordId={e.id}
                            status={e.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>
                      <p className="font-semibold text-accent">{e.value || "Not specified"}</p>
                      {e.conditions && <p className="text-muted">{e.conditions}</p>}
                    </div>
                  ))}
                </section>
              </div>
            )}

            {/* 4. AVAILABLE VARIANTS */}
            {activeTab === "variants" && (
              <div className="space-y-3">
                {record.variants.length === 0 ? (
                  <p className="text-xs text-muted rounded-2xl bg-card border border-line p-5">
                    This product does not define separate named plan tiers/variants in the supplied brochure.
                  </p>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                    {record.variants.map((v, idx) => (
                      <div
                        key={v.id || idx}
                        className="rounded-2xl bg-card border border-line p-4 space-y-2.5 text-xs"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-base font-extrabold text-accent flex items-center gap-1.5">
                            <Layers className="h-4 w-4" />
                            {v.variant_name}
                          </span>
                          <div className="flex items-center gap-2">
                            <SourcePageBadge docId={v.source_document_id} docName={v.source_document_name} page={v.source_page} />
                            <RecordVerifyBar
                              table="variants"
                              recordId={v.id}
                              status={v.verification_status}
                              busyId={verifyingRecordId}
                              onVerify={handleVerifyRecord}
                            />
                          </div>
                        </div>
                        <div className="space-y-1.5 text-ink">
                          {v.sum_insured_options && (
                            <p><strong>Sum Insured:</strong> {v.sum_insured_options}</p>
                          )}
                          {v.room_category && (
                            <p><strong>Room Category:</strong> {v.room_category}</p>
                          )}
                          {v.co_payment && (
                            <p><strong>Co-payment:</strong> {v.co_payment}</p>
                          )}
                          {v.deductible && (
                            <p><strong>Deductible:</strong> {v.deductible}</p>
                          )}
                          {v.included_benefits && (
                            <p><strong>Included Benefits:</strong> {v.included_benefits}</p>
                          )}
                          {v.differences_from_others && (
                            <p className="text-accent">
                              <strong>Key Difference:</strong> {v.differences_from_others}
                            </p>
                          )}
                          {v.waiting_periods_summary && (
                            <p><strong>Waiting Periods:</strong> {v.waiting_periods_summary}</p>
                          )}
                          {v.optional_benefits && (
                            <p><strong>Optional Covers:</strong> {v.optional_benefits}</p>
                          )}
                          {v.restrictions && (
                            <p className="text-amber-700 dark:text-amber-400">
                              <strong>Restrictions:</strong> {v.restrictions}
                            </p>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* 5. COVERAGE & BENEFITS (Editable + Per-Record Verify) */}
            {activeTab === "benefits" && (
              <div className="space-y-3">
                {editBenefits.length === 0 ? (
                  <p className="text-xs text-muted rounded-2xl bg-card border border-line p-5">
                    No benefits extracted yet.
                  </p>
                ) : (
                  editBenefits.map((b, idx) => (
                    <div
                      key={b.id || idx}
                      className="rounded-2xl bg-card border border-line p-4 space-y-2.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2 flex-1 min-w-[200px]">
                          <input
                            type="text"
                            value={b.benefit_name}
                            onChange={(e) => {
                              const next = [...editBenefits];
                              next[idx] = { ...next[idx], benefit_name: e.target.value, verification_status: "edited" };
                              setEditBenefits(next);
                            }}
                            className="font-bold text-sm text-ink bg-transparent border-b border-transparent focus:border-accent focus:outline-none flex-1"
                          />
                          {b.applicable_variant && (
                            <span className="rounded-md bg-tint px-2 py-0.5 text-[10px] font-bold text-accent">
                              {b.applicable_variant}
                            </span>
                          )}
                          {b.covered_up_to_si && (
                            <span className="rounded-md bg-emerald-50 dark:bg-emerald-950/60 px-2 py-0.5 text-[10px] font-bold text-emerald-700 dark:text-emerald-300">
                              Up to Sum Insured
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <SourcePageBadge docId={b.source_document_id} docName={b.source_document_name} page={b.source_page} />
                          <RecordVerifyBar
                            table="benefits"
                            recordId={b.id}
                            status={b.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>

                      {b.plain_language_explanation && (
                        <p className="text-xs text-accent bg-tint/70 rounded-lg px-3 py-2">
                          <strong>Plain Language:</strong> {b.plain_language_explanation}
                        </p>
                      )}

                      <textarea
                        rows={2}
                        value={b.description || ""}
                        onChange={(e) => {
                          const next = [...editBenefits];
                          next[idx] = { ...next[idx], description: e.target.value, verification_status: "edited" };
                          setEditBenefits(next);
                        }}
                        className="w-full rounded-xl border border-line bg-surface p-2.5 text-xs"
                      />

                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                        <input
                          type="text"
                          value={b.coverage_amount || b.limits || ""}
                          onChange={(e) => {
                            const next = [...editBenefits];
                            next[idx] = { ...next[idx], limits: e.target.value, coverage_amount: e.target.value, verification_status: "edited" };
                            setEditBenefits(next);
                          }}
                          placeholder="Coverage / Limits"
                          className="h-9 rounded-lg border border-line bg-surface px-2.5 text-xs"
                        />
                        <input
                          type="text"
                          value={b.sub_limit || ""}
                          onChange={(e) => {
                            const next = [...editBenefits];
                            next[idx] = { ...next[idx], sub_limit: e.target.value, verification_status: "edited" };
                            setEditBenefits(next);
                          }}
                          placeholder="Sub-limit (if any)"
                          className="h-9 rounded-lg border border-line bg-surface px-2.5 text-xs"
                        />
                        <input
                          type="text"
                          value={b.conditions || ""}
                          onChange={(e) => {
                            const next = [...editBenefits];
                            next[idx] = { ...next[idx], conditions: e.target.value, verification_status: "edited" };
                            setEditBenefits(next);
                          }}
                          placeholder="Conditions"
                          className="h-9 rounded-lg border border-line bg-surface px-2.5 text-xs"
                        />
                      </div>

                      {b.supporting_text && (
                        <p className="text-[11px] italic text-muted border-l-2 border-accent pl-2.5">
                          Source excerpt: “{b.supporting_text}”
                        </p>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {/* 6. CASHLESS & REIMBURSEMENT */}
            {activeTab === "cashless" && (
              <section className="rounded-2xl bg-card border border-line p-5 space-y-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-bold text-ink flex items-center gap-2">
                    <Hospital className="h-4 w-4 text-accent" />
                    <span>Cashless Hospitalisation &amp; Claim Settlement Rules</span>
                  </h3>
                  <SourcePageBadge
                    docId={record.documents[0]?.id}
                    docName={record.documents[0]?.document_name}
                    page={ci?.source_page}
                  />
                </div>
                {!ci ? (
                  <p className="text-muted">No cashless/reimbursement metadata extracted yet.</p>
                ) : (
                  <>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div className="rounded-xl bg-surface p-3.5">
                        <p className="font-bold text-ink">Cashless Hospitalisation</p>
                        <p className="text-accent font-semibold mt-0.5">
                          {ci.cashless_hospitalisation_available === true
                            ? "Available"
                            : ci.cashless_hospitalisation_available === false
                            ? "Not Available"
                            : "Not Specified"}
                        </p>
                        {ci.network_hospital_requirement && (
                          <p className="text-muted mt-1">{ci.network_hospital_requirement}</p>
                        )}
                      </div>
                      <div className="rounded-xl bg-surface p-3.5">
                        <p className="font-bold text-ink">Reimbursement Claims</p>
                        <p className="text-accent font-semibold mt-0.5">
                          {ci.reimbursement_available === true
                            ? "Available"
                            : ci.reimbursement_available === false
                            ? "Not Available"
                            : "Not Specified"}
                        </p>
                        {ci.claim_notification_requirements && (
                          <p className="text-muted mt-1">{ci.claim_notification_requirements}</p>
                        )}
                      </div>
                    </div>
                    {ci.stated_claim_processing_commitment && (
                      <div className="rounded-xl bg-tint/80 border border-line p-3.5 space-y-1">
                        <p className="font-bold text-indigo-900 dark:text-indigo-200">
                          Stated Pre-Authorisation / Processing Commitment (Distinct from Full Claim Settlement)
                        </p>
                        <p className="text-indigo-800 dark:text-indigo-300">{ci.stated_claim_processing_commitment}</p>
                      </div>
                    )}
                    {ci.pre_authorisation_requirements && (
                      <p className="text-muted">
                        <strong>Pre-authorisation:</strong> {ci.pre_authorisation_requirements}
                      </p>
                    )}
                    {ci.exceptions_and_conditions && (
                      <p className="text-amber-700 dark:text-amber-400">
                        <strong>Exceptions &amp; Conditions:</strong> {ci.exceptions_and_conditions}
                      </p>
                    )}
                    {ci.supporting_text && (
                      <p className="text-[11px] italic text-muted border-l-2 border-accent pl-2.5">
                        “{ci.supporting_text}”
                      </p>
                    )}
                  </>
                )}
              </section>
            )}

            {/* 7. WAITING PERIODS */}
            {activeTab === "waiting" && (
              <div className="space-y-2.5">
                {editWaiting.length === 0 ? (
                  <p className="text-xs text-muted rounded-2xl bg-card border border-line p-5">
                    No waiting periods extracted yet.
                  </p>
                ) : (
                  editWaiting.map((w, idx) => (
                    <div
                      key={w.id || idx}
                      className="rounded-2xl bg-card border border-line p-4 space-y-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-sm text-ink">{w.waiting_period_type}</span>
                          {w.applicable_variant && (
                            <span className="rounded-md bg-tint px-2 py-0.5 text-[10px] font-bold text-accent">
                              {w.applicable_variant}
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <SourcePageBadge docId={w.source_document_id} docName={w.source_document_name} page={w.source_page} />
                          <RecordVerifyBar
                            table="waiting_periods"
                            recordId={w.id}
                            status={w.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <input
                          type="text"
                          value={w.duration || ""}
                          onChange={(e) => {
                            const next = [...editWaiting];
                            next[idx] = { ...next[idx], duration: e.target.value, verification_status: "edited" };
                            setEditWaiting(next);
                          }}
                          placeholder="Duration"
                          className="h-9 rounded-lg border border-line bg-surface px-2.5 text-xs font-semibold"
                        />
                        <input
                          type="text"
                          value={w.applicable_conditions || ""}
                          onChange={(e) => {
                            const next = [...editWaiting];
                            next[idx] = { ...next[idx], applicable_conditions: e.target.value, verification_status: "edited" };
                            setEditWaiting(next);
                          }}
                          placeholder="Applicable conditions"
                          className="h-9 rounded-lg border border-line bg-surface px-2.5 text-xs"
                        />
                      </div>
                      {w.exceptions && (
                        <p className="text-emerald-700 dark:text-emerald-400">
                          <strong>Exceptions:</strong> {w.exceptions}
                        </p>
                      )}
                      {w.supporting_text && (
                        <p className="text-[11px] italic text-muted border-l-2 border-accent pl-2">
                          “{w.supporting_text}”
                        </p>
                      )}
                    </div>
                  ))
                )}
              </div>
            )}

            {/* 8. EXCLUSIONS & FINANCIAL LIMITS */}
            {activeTab === "exclusions" && (
              <div className="space-y-4">
                {!ver?.exclusions_complete_in_doc && (
                  <div className="rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 p-3.5 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2">
                    <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>
                      <strong>Incomplete Exclusions Notice:</strong> This brochure does not list every permanent/standard exclusion. Refer to the official Policy Wording for the complete list of exclusions and terms.
                    </span>
                  </div>
                )}

                <div className="space-y-2.5">
                  <h3 className="text-sm font-bold text-ink">Exclusions &amp; Restrictions</h3>
                  {record.exclusions.map((ex, idx) => (
                    <div
                      key={ex.id || idx}
                      className="rounded-2xl bg-card border border-line p-4 space-y-1.5 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-sm text-ink">{ex.exclusion_name}</span>
                          <span className="rounded-full bg-tint/70 px-2 py-0.5 text-[10px] font-bold uppercase text-muted">
                            {ex.exclusion_type}
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <SourcePageBadge docId={ex.source_document_id} docName={ex.source_document_name} page={ex.source_page} />
                          <RecordVerifyBar
                            table="exclusions"
                            recordId={ex.id}
                            status={ex.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>
                      {ex.plain_language_explanation && (
                        <p className="text-ink font-medium">{ex.plain_language_explanation}</p>
                      )}
                      {ex.description && <p className="text-muted">{ex.description}</p>}
                    </div>
                  ))}
                </div>

                {record.financial_limits.length > 0 && (
                  <div className="space-y-2.5 pt-2">
                    <h3 className="text-sm font-bold text-ink">Structured Financial Limits</h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                      {record.financial_limits.map((fl, idx) => (
                        <div
                          key={fl.id || idx}
                          className="rounded-xl bg-card border border-line p-3.5 text-xs space-y-1"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-bold text-ink">{fl.limit_name}</span>
                            <span className="font-mono font-extrabold text-accent">
                              {fl.numeric_amount != null
                                ? `${fl.currency} ${fl.numeric_amount.toLocaleString("en-IN")}`
                                : fl.percentage != null
                                ? `${fl.percentage}%`
                                : "See rule"}
                            </span>
                          </div>
                          <p className="text-muted">
                            {fl.limit_type} {fl.unit ? `• ${fl.unit}` : ""}{" "}
                            {fl.applicable_variant ? `• ${fl.applicable_variant}` : ""}
                          </p>
                          {fl.conditions && <p className="text-muted">{fl.conditions}</p>}
                          <div className="flex items-center justify-between pt-1">
                            <SourcePageBadge docId={fl.source_document_id} docName={fl.source_document_name} page={fl.source_page} />
                            <RecordVerifyBar
                              table="financial_limits"
                              recordId={fl.id}
                              status={fl.verification_status}
                              busyId={verifyingRecordId}
                              onVerify={handleVerifyRecord}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            )}

            {/* 9. OPTIONAL BENEFITS & ADD-ONS */}
            {activeTab === "addons" && (
              <div className="space-y-3">
                <div className="rounded-xl bg-tint/80 border border-line p-3.5 text-xs text-indigo-900 dark:text-indigo-200">
                  <strong>Base vs Optional Separation:</strong> Optional benefits and riders listed below are kept separate from automatically included base coverage and typically require explicit selection and additional premium.
                </div>
                {record.addons.length === 0 ? (
                  <p className="text-xs text-muted rounded-2xl bg-card border border-line p-5">
                    No separate optional add-ons or riders were listed in this brochure.
                  </p>
                ) : (
                  record.addons.map((ad, idx) => (
                    <div
                      key={ad.id || idx}
                      className="rounded-2xl bg-card border border-line p-4 space-y-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-extrabold text-sm text-ink flex items-center gap-1.5">
                            <PackagePlus className="h-4 w-4 text-indigo-600" />
                            {ad.addon_name}
                          </span>
                          <span className="rounded-full bg-tint px-2 py-0.5 text-[10px] font-bold text-accent">
                            {ad.included_automatically ? "Included Automatically" : "Optional Add-on"}
                          </span>
                          {ad.additional_premium_required && (
                            <span className="rounded-full bg-amber-50 dark:bg-amber-950/60 px-2 py-0.5 text-[10px] font-bold text-amber-700 dark:text-amber-300">
                              Additional Premium
                            </span>
                          )}
                          {ad.addon_uin && (
                            <span className="font-mono text-[10px] bg-tint/70 px-2 py-0.5 rounded">
                              UIN: {ad.addon_uin}
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <SourcePageBadge docId={ad.source_document_id} docName={ad.source_document_name} page={ad.source_page} />
                          <RecordVerifyBar
                            table="addons"
                            recordId={ad.id}
                            status={ad.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>
                      {ad.benefit_provided && <p className="text-ink">{ad.benefit_provided}</p>}
                      {ad.description && ad.description !== ad.benefit_provided && (
                        <p className="text-muted">{ad.description}</p>
                      )}
                      <div className="flex flex-wrap gap-3 text-[11px] text-muted">
                        {ad.applicable_variants && <span><strong>Variants:</strong> {ad.applicable_variants}</span>}
                        {ad.conditions && <span><strong>Conditions:</strong> {ad.conditions}</span>}
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* 10. PREMIUM & PRICING */}
            {activeTab === "premium" && (
              <div className="space-y-3">
                <div className="rounded-xl bg-amber-50 dark:bg-amber-950/40 border border-amber-200 dark:border-amber-800 p-3.5 text-xs text-amber-900 dark:text-amber-200 flex items-start gap-2">
                  <ShieldAlert className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>
                    <strong>Quotation Guardrail ({record.product.premium_status.replace(/_/g, " ")}):</strong> Illustrative brochure examples are NEVER treated as guaranteed quotes. When full official rate charts are absent, Voxara returns <strong>&ldquo;Official personalised quotation required.&rdquo;</strong>
                  </span>
                </div>
                {record.premium_rates.map((pr, idx) => (
                  <div
                    key={pr.id || idx}
                    className="rounded-2xl bg-card border border-line p-4 text-xs space-y-2"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold uppercase ${
                            pr.rate_type === "actual_rate"
                              ? "bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300"
                              : pr.rate_type === "illustrative_premium"
                              ? "bg-sky-50 dark:bg-sky-950/60 text-sky-700 dark:text-sky-300"
                              : "bg-orange-50 dark:bg-orange-950/60 text-orange-700 dark:text-orange-300"
                          }`}
                        >
                          {pr.rate_type.replace(/_/g, " ")}
                        </span>
                        <span className="font-bold text-ink">
                          {pr.sum_insured || "General Pricing Rule"} {pr.variant ? `(${pr.variant})` : ""}
                        </span>
                      </div>
                      <span className="font-extrabold text-sm text-accent">
                        {pr.premium_amount != null
                          ? `${pr.currency} ${pr.premium_amount.toLocaleString("en-IN")}${pr.rate_type === "illustrative_premium" ? " (Illustrative)" : ""}`
                          : "Official personalised quotation required."}
                      </span>
                    </div>
                    <p className="text-muted">
                      Age: {pr.age_band || "Any"} • Family: {pr.insured_composition || "Any"} • Tenure:{" "}
                      {pr.policy_tenure || "1 Year"} • Zone: {pr.geographical_zone || "As applicable"}
                    </p>
                    {pr.applicable_conditions && <p className="text-muted">{pr.applicable_conditions}</p>}
                    <div className="flex items-center justify-between pt-1">
                      <SourcePageBadge docId={pr.source_document_id} docName={pr.source_document_name} page={pr.source_page} />
                      <RecordVerifyBar
                        table="premium_rates"
                        recordId={pr.id}
                        status={pr.verification_status}
                        busyId={verifyingRecordId}
                        onVerify={handleVerifyRecord}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* 11. DISCOUNTS & RENEWAL BENEFITS */}
            {activeTab === "discounts" && (
              <div className="space-y-2.5">
                {record.discounts.length === 0 ? (
                  <p className="text-xs text-muted rounded-2xl bg-card border border-line p-5">
                    No explicit discounts or renewal benefits extracted from this brochure.
                  </p>
                ) : (
                  record.discounts.map((d, idx) => (
                    <div
                      key={d.id || idx}
                      className="rounded-2xl bg-card border border-line p-4 text-xs space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <BadgePercent className="h-4 w-4 text-accent" />
                          <span className="font-bold text-sm text-ink">{d.discount_name}</span>
                          {d.discount_percentage != null && (
                            <span className="rounded-full bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-0.5 text-[11px] font-extrabold text-emerald-700 dark:text-emerald-300">
                              Up to {d.discount_percentage}%
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <SourcePageBadge docId={d.source_document_id} docName={d.source_document_name} page={d.source_page} />
                          <RecordVerifyBar
                            table="discounts"
                            recordId={d.id}
                            status={d.verification_status}
                            busyId={verifyingRecordId}
                            onVerify={handleVerifyRecord}
                          />
                        </div>
                      </div>
                      {d.conditions && <p className="text-muted">{d.conditions}</p>}
                      <p className="text-[11px] text-muted">
                        {d.discount_type ? `Type: ${d.discount_type}` : ""} {d.policy_year ? `• Policy Year: ${d.policy_year}` : ""}
                      </p>
                    </div>
                  ))
                )}
              </div>
            )}

            {/* 12. DOCUMENTS, EVIDENCE & AUDIT HISTORY */}
            {activeTab === "documents" && (
              <div className="space-y-4">
                <form
                  onSubmit={handleIngestDocument}
                  className="rounded-2xl bg-card border border-line p-5 space-y-3.5"
                >
                  <h3 className="text-sm font-bold text-ink flex items-center gap-2">
                    <Upload className="h-4 w-4 text-accent" />
                    <span>Upload Additional Official Document (Policy Wording, CIS, Premium Table)</span>
                  </h3>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <select
                      value={docType}
                      onChange={(e) => setDocType(e.target.value as DocumentType)}
                      className="h-10 rounded-xl border border-line bg-surface px-3 text-xs font-semibold"
                    >
                      <option value="brochure">Product Brochure</option>
                      <option value="prospectus">Prospectus</option>
                      <option value="policy_wording">Policy Wording</option>
                      <option value="cis">Customer Information Sheet (CIS)</option>
                      <option value="premium_table">Official Premium Table</option>
                      <option value="benefit_illustration">Benefit Illustration</option>
                    </select>
                    <div className="relative sm:col-span-2">
                      <Link2 className="h-4 w-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                      <input
                        type="url"
                        value={docUrl}
                        onChange={(e) => setDocUrl(e.target.value)}
                        placeholder="Optional official insurer PDF URL..."
                        className="w-full h-10 rounded-xl border border-line bg-surface pl-9 pr-3 text-xs"
                      />
                    </div>
                  </div>
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <input
                      type="file"
                      accept="application/pdf,.pdf"
                      onChange={(e) => setDocFile(e.target.files?.[0] || null)}
                      className="text-xs text-muted"
                    />
                    <button
                      type="submit"
                      disabled={ingesting}
                      className="h-10 px-4 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-xs font-bold disabled:opacity-50"
                    >
                      {ingesting && <Loader2 className="h-4 w-4 animate-spin" />}
                      <span>Ingest Official PDF</span>
                    </button>
                  </div>
                </form>

                {record.documents.map((doc) => (
                  <div
                    key={doc.id}
                    className="rounded-2xl bg-card border border-line p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                  >
                    <div className="space-y-1 min-w-0">
                      <p className="text-sm font-bold text-ink truncate">{doc.document_name}</p>
                      <p className="text-[11px] text-muted">
                        <span className="uppercase font-bold text-accent">{doc.document_type}</span> •{" "}
                        {doc.page_count} pages • SHA-256: <span className="font-mono">{doc.checksum.slice(0, 12)}…</span> • Status:{" "}
                        <strong className="capitalize">{doc.extraction_status}</strong>
                      </p>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <a
                        href={api.getProductDocumentUrl(doc.id, true)}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="h-9 px-3 inline-flex items-center gap-1.5 rounded-xl border border-line text-xs font-semibold"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                        <span>View PDF</span>
                      </a>
                      <button
                        type="button"
                        disabled={extractingId === doc.id}
                        onClick={() => handleExtract(doc.id)}
                        className="h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl btn-brand text-white text-xs font-bold disabled:opacity-50"
                      >
                        {extractingId === doc.id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        ) : (
                          <Sparkles className="h-3.5 w-3.5" />
                        )}
                        <span>Re-Extract with Gemini</span>
                      </button>
                    </div>
                  </div>
                ))}

                {/* Review Audit Trail */}
                <div className="space-y-2 pt-2">
                  <h3 className="text-sm font-bold text-ink">Administrator Review History</h3>
                  {record.reviews.map((rev) => (
                    <div
                      key={rev.id}
                      className="rounded-xl bg-card border border-line p-3.5 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-bold capitalize text-ink flex items-center gap-1.5">
                          <History className="h-3.5 w-3.5 text-accent" />
                          {rev.review_status.replace(/_/g, " ")} — {rev.reviewer}
                        </span>
                        <span className="text-muted">{formatDateTime(rev.reviewed_at)}</span>
                      </div>
                      {rev.notes && <p className="text-muted">{rev.notes}</p>}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
