"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertCircle,
  BookOpen,
  Building2,
  Calculator,
  CheckCircle2,
  ChevronRight,
  Clock,
  ExternalLink,
  FileText,
  HelpCircle,
  Layers,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Users,
  X,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api } from "@/lib/api";
import { formatDateTime } from "@/lib/auth";
import type {
  FamilyEligibilityStatus,
  Insurer,
  ProductDashboardStats,
  ProductDocument,
  ProductMatchResponse,
  ProductSummary,
  QuotationCheckResponse,
} from "@/lib/types";

function ApprovalPill({ status }: { status?: string | null }) {
  const s = (status || "pending_review").toLowerCase();
  if (s === "approved") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 dark:bg-emerald-950/60 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700 dark:text-emerald-300 ring-1 ring-emerald-200 dark:ring-emerald-800">
        <ShieldCheck className="h-3 w-3" />
        Verified
      </span>
    );
  }
  if (s === "rejected") {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 dark:bg-rose-950/60 px-2.5 py-0.5 text-[11px] font-bold text-rose-700 dark:text-rose-300 ring-1 ring-rose-200 dark:ring-rose-800">
        <XCircle className="h-3 w-3" />
        Rejected
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 dark:bg-amber-950/60 px-2.5 py-0.5 text-[11px] font-bold text-amber-700 dark:text-amber-300 ring-1 ring-amber-200 dark:ring-amber-800">
      <Clock className="h-3 w-3" />
      Pending Review
    </span>
  );
}

function ComboStatusBadge({ status }: { status: FamilyEligibilityStatus }) {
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
        <ShieldAlert className="h-3 w-3" />
        Confirm with Insurer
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

const PRESET_SCENARIOS = [
  { label: "1A (Age 30)", adults: 1, children: 0, ages: "30", need: "" },
  { label: "2A Couple (32, 30)", adults: 2, children: 0, ages: "32, 30", need: "" },
  { label: "2A+2C Family", adults: 2, children: 2, ages: "35, 33, 7, 4", need: "" },
  { label: "2A+3C Large Family", adults: 2, children: 3, ages: "38, 35, 10, 7, 3", need: "" },
  { label: "Senior Individual (66)", adults: 1, children: 0, ages: "66", need: "senior" },
  { label: "Senior Couple (68, 64)", adults: 2, children: 0, ages: "68, 64", need: "senior" },
  { label: "Critical Illness (40)", adults: 1, children: 0, ages: "40", need: "critical_illness" },
  { label: "Personal Accident (35)", adults: 1, children: 0, ages: "35", need: "personal_accident" },
];

export default function ProductIntelligencePage() {
  const [stats, setStats] = useState<ProductDashboardStats | null>(null);
  const [insurers, setInsurers] = useState<Insurer[]>([]);
  const [selectedInsurerId, setSelectedInsurerId] = useState<string>("");
  const [products, setProducts] = useState<ProductSummary[]>([]);
  const [documents, setDocuments] = useState<ProductDocument[]>([]);
  const [tab, setTab] = useState<"catalogue" | "scenarios" | "documents" | "matcher">("catalogue");
  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [approvalFilter, setApprovalFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Add Product modal state
  const [createOpen, setCreateOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newCategory, setNewCategory] = useState("Health Insurance");
  const [newUin, setNewUin] = useState("");
  const [newVariant, setNewVariant] = useState("");
  const [newVersion, setNewVersion] = useState("1.0");
  const [newAliases, setNewAliases] = useState("");
  const [creating, setCreating] = useState(false);

  // Scenario / Quotation Checker state
  const [scAdults, setScAdults] = useState(2);
  const [scChildren, setScChildren] = useState(2);
  const [scAgesText, setScAgesText] = useState("35, 33, 7, 4");
  const [scCategoryNeed, setScCategoryNeed] = useState("");
  const [scSumInsured, setScSumInsured] = useState("10 Lakh");
  const [scPinCode, setScPinCode] = useState("");
  const [scIncludePending, setScIncludePending] = useState(true);
  const [scResult, setScResult] = useState<QuotationCheckResponse | null>(null);
  const [scLoading, setScLoading] = useState(false);

  // Deterministic Matcher Tester state
  const [testTranscript, setTestTranscript] = useState("");
  const [matchResult, setMatchResult] = useState<ProductMatchResponse | null>(null);
  const [matching, setMatching] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [insList, dashStats] = await Promise.all([
        api.listInsurers(),
        api.getProductDashboardStats(),
      ]);
      setInsurers(insList);
      setStats(dashStats);
      const effectiveInsurer = selectedInsurerId || insList[0]?.id || "";
      if (!selectedInsurerId && insList[0]?.id) {
        setSelectedInsurerId(insList[0].id);
      }
      const [prodList, docList] = await Promise.all([
        api.listProducts({
          insurer_id: effectiveInsurer || undefined,
          category: categoryFilter || undefined,
          approval_status: approvalFilter || undefined,
          search: search || undefined,
        }),
        api.listProductDocuments(),
      ]);
      setProducts(prodList);
      setDocuments(docList);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load Product Intelligence catalogue.");
    } finally {
      setLoading(false);
    }
  }, [selectedInsurerId, categoryFilter, approvalFilter, search]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedInsurerId || !newName.trim()) return;
    setCreating(true);
    setError(null);
    try {
      await api.createProduct({
        insurer_id: selectedInsurerId,
        product_name: newName.trim(),
        category: newCategory.trim() || "Health Insurance",
        uin: newUin.trim() || undefined,
        variant: newVariant.trim() || undefined,
        version: newVersion.trim() || "1.0",
        aliases: newAliases
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      });
      setCreateOpen(false);
      setNewName("");
      setNewUin("");
      setNewVariant("");
      setNewAliases("");
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create product.");
    } finally {
      setCreating(false);
    }
  };

  const runScenarioCheck = async (override?: {
    adults: number;
    children: number;
    ages: string;
    need: string;
  }) => {
    const adults = override ? override.adults : scAdults;
    const children = override ? override.children : scChildren;
    const agesStr = override ? override.ages : scAgesText;
    const need = override ? override.need : scCategoryNeed;
    if (override) {
      setScAdults(adults);
      setScChildren(children);
      setScAgesText(agesStr);
      setScCategoryNeed(need);
    }
    const parsedAges = agesStr
      .split(/[,\s]+/)
      .map((n) => parseInt(n.trim(), 10))
      .filter((n) => !Number.isNaN(n) && n >= 0 && n <= 120);

    setScLoading(true);
    setError(null);
    try {
      const res = await api.checkQuotationAndEligibility({
        adults_count: adults,
        children_count: children,
        member_ages: parsedAges,
        category_need: need || undefined,
        sum_insured: scSumInsured.trim() || undefined,
        pin_code: scPinCode.trim() || undefined,
        include_unapproved: scIncludePending,
      });
      setScResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Scenario eligibility check failed.");
    } finally {
      setScLoading(false);
    }
  };

  const handleRunMatch = async () => {
    if (!testTranscript.trim()) return;
    setMatching(true);
    setError(null);
    try {
      const res = await api.matchProducts(testTranscript, true);
      setMatchResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Matching failed.");
    } finally {
      setMatching(false);
    }
  };

  const kpiCards = [
    { label: "Total Products", value: stats?.total_products ?? products.length },
    { label: "Total Variants", value: stats?.total_variants ?? 0 },
    { label: "Extracted Benefits", value: stats?.total_benefits ?? 0 },
    { label: "Pending Verification", value: stats?.pending_verification ?? 0 },
    { label: "Verified Products", value: stats?.verified_products ?? 0 },
    { label: "Source PDFs", value: stats?.total_documents ?? documents.length },
    { label: "Pricing Records", value: stats?.pricing_records_available ?? 0 },
    { label: "Quotation Required", value: stats?.products_requiring_quotation ?? 0 },
  ];

  return (
    <AppShell
      title="Product Intelligence"
      subtitle="Structured Relational Insurance Knowledge Base (Zero-RAG)"
      headerAction={
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={loadData}
            aria-label="Refresh catalogue"
            className="flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-surface text-muted"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
          <button
            type="button"
            onClick={() => setCreateOpen(true)}
            className="btn-brand h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl text-xs font-bold"
          >
            <Plus className="h-4 w-4" />
            <span>Add Product</span>
          </button>
        </div>
      }
    >
      <div className="space-y-5">
        {/* 8-KPI Product Intelligence Dashboard (Light-First White + Soft Blue / Dark Navy) */}
        <section className="rounded-3xl bg-card border border-line p-5 sm:p-6 space-y-4 shadow-[0_8px_24px_-12px_rgba(35,136,217,0.16)]">
          <div className="space-y-1">
            <p className="text-[11px] font-extrabold uppercase tracking-widest text-accent">
              Verified Relational Product Knowledge Database
            </p>
            <h2 className="text-base sm:text-lg font-extrabold text-ink">
              Official Local Brochures → 12 Structured Sections → Admin Approval
            </h2>
            <p className="text-xs text-muted max-w-3xl">
              Every benefit, variant, family combination, waiting period, exclusion, add-on, and pricing rule is stored in relational tables with source document and page-level traceability. Only administrator-approved versions enter live meeting analysis.
            </p>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
            {kpiCards.map((kpi) => (
              <div
                key={kpi.label}
                className="rounded-xl bg-surface border border-line px-3 py-2.5 text-center"
              >
                <p className="text-lg font-extrabold leading-tight text-accent">
                  {kpi.value}
                </p>
                <p className="text-[10px] font-semibold text-muted leading-tight mt-0.5">
                  {kpi.label}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* Insurer Selector & Navigation Tabs */}
        <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-accent shrink-0" />
            <select
              aria-label="Select Insurer"
              value={selectedInsurerId}
              onChange={(e) => setSelectedInsurerId(e.target.value)}
              className="h-10 rounded-xl border border-line bg-card px-3 text-xs sm:text-sm font-semibold"
            >
              <option value="">All Insurers</option>
              {insurers.map((ins) => (
                <option key={ins.id} value={ins.id}>
                  {ins.name} ({ins.products_count})
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-tint/70 p-1">
            {(
              [
                { id: "catalogue", label: "Product Catalogue" },
                { id: "scenarios", label: "Eligibility & Quotation Check" },
                { id: "documents", label: `Official PDFs (${documents.length})` },
                { id: "matcher", label: "Test Matcher" },
              ] as const
            ).map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                  tab === t.id
                    ? "bg-card text-ink shadow-xs"
                    : "text-muted hover:text-ink"
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        {error && (
          <div className="flex items-start gap-2 rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3.5 text-xs text-rose-700 dark:text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {/* TAB 1: Rich Product Catalogue */}
        {tab === "catalogue" && (
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-2.5">
              <div className="relative sm:col-span-2">
                <Search className="h-4 w-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="search"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search plan name, description, or customer segment..."
                  className="w-full h-10 rounded-xl border border-line bg-card pl-9 pr-3 text-xs focus:border-accent focus:outline-none"
                />
              </div>
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="h-10 rounded-xl border border-line bg-card px-3 text-xs font-medium"
              >
                <option value="">All Categories</option>
                <option value="Health">Health Insurance</option>
                <option value="Senior">Senior Citizen</option>
                <option value="Critical">Critical Illness</option>
                <option value="Accident">Personal Accident</option>
              </select>
              <select
                value={approvalFilter}
                onChange={(e) => setApprovalFilter(e.target.value)}
                className="h-10 rounded-xl border border-line bg-card px-3 text-xs font-medium"
              >
                <option value="">All Verification States</option>
                <option value="approved">Verified / Approved</option>
                <option value="pending_review">Pending Review</option>
                <option value="rejected">Rejected</option>
              </select>
            </div>

            {loading ? (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                {[1, 2, 3, 4].map((n) => (
                  <div key={n} className="h-44 rounded-2xl bg-tint/60 animate-pulse" />
                ))}
              </div>
            ) : products.length === 0 ? (
              <div className="rounded-2xl bg-card border border-dashed border-line p-8 text-center space-y-3">
                <BookOpen className="h-8 w-8 text-accent mx-auto" />
                <p className="text-sm font-bold text-ink">No products match this filter</p>
                <p className="text-xs text-muted max-w-sm mx-auto">
                  Adjust filters or add an official insurance product brochure to populate the structured knowledge base.
                </p>
              </div>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {products.map((p) => (
                  <Link
                    key={p.id}
                    href={`/product-intelligence/${p.id}`}
                    className="rounded-2xl bg-card border border-line p-5 shadow-xs hover:border-accent transition-colors flex flex-col justify-between gap-3.5"
                  >
                    <div className="space-y-2.5">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="text-[11px] font-semibold text-accent truncate">
                            {p.insurer_name} • {p.category}
                          </p>
                          <h3 className="text-base font-extrabold text-ink truncate mt-0.5">
                            {p.product_name}
                          </h3>
                        </div>
                        <ChevronRight className="h-4.5 w-4.5 text-muted shrink-0 mt-1" />
                      </div>

                      {p.short_description && (
                        <p className="text-xs text-muted leading-relaxed line-clamp-2">
                          {p.short_description}
                        </p>
                      )}

                      <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
                        <ApprovalPill status={p.approval_status} />
                        {p.uin && (
                          <span className="font-mono rounded-lg bg-tint/70 px-2 py-0.5 text-[10px] text-ink">
                            UIN: {p.uin}
                          </span>
                        )}
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                            p.premium_status === "actual_rates_available"
                              ? "bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300"
                              : p.premium_status === "illustrative_only"
                              ? "bg-sky-50 dark:bg-sky-950/60 text-sky-700 dark:text-sky-300"
                              : "bg-orange-50 dark:bg-orange-950/60 text-orange-700 dark:text-orange-300"
                          }`}
                        >
                          {p.premium_status === "actual_rates_available"
                            ? "Rate Table Available"
                            : p.premium_status === "illustrative_only"
                            ? "Illustrative Only • Quote Req."
                            : "Quotation Required"}
                        </span>
                      </div>

                      {/* Available Variants */}
                      {p.variant_names && p.variant_names.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Layers className="h-3.5 w-3.5 text-indigo-500 shrink-0" />
                          {p.variant_names.map((vn) => (
                            <span
                              key={vn}
                              className="rounded-md bg-tint border border-indigo-200/70 dark:border-indigo-800/70 px-2 py-0.5 text-[10px] font-bold text-accent"
                            >
                              {vn}
                            </span>
                          ))}
                        </div>
                      )}

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-[11px] text-muted pt-1">
                        {p.sum_insured_range && (
                          <p className="truncate">
                            <strong className="text-ink">Sum Insured:</strong>{" "}
                            {p.sum_insured_range}
                          </p>
                        )}
                        {p.intended_customer_segment && (
                          <p className="truncate">
                            <strong className="text-ink">For:</strong>{" "}
                            {p.intended_customer_segment}
                          </p>
                        )}
                      </div>
                    </div>

                    <div className="pt-2.5 border-t border-line/80 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
                      <span>{p.product_type}</span>
                      <div className="flex items-center gap-2.5 font-semibold text-ink">
                        <span>{p.variants_count} Variant{p.variants_count === 1 ? "" : "s"}</span>
                        <span>•</span>
                        <span>{p.benefits_count} Benefits</span>
                        <span>•</span>
                        <span>{p.documents_count} PDF{p.documents_count === 1 ? "" : "s"}</span>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 2: Customer Scenario Eligibility & Quotation Checker */}
        {tab === "scenarios" && (
          <section className="rounded-2xl bg-card border border-line p-5 space-y-4">
            <div className="space-y-1">
              <h3 className="text-sm font-bold text-ink flex items-center gap-2">
                <Calculator className="h-4 w-4 text-accent" />
                <span>Customer Family Composition, Eligibility &amp; Quotation Checker</span>
              </h3>
              <p className="text-xs text-muted">
                Evaluate real customer configurations (1A, 2A, 2A+2C, 2A+3C, seniors, critical illness, personal accident) directly against structured brochure records. Never fabricates eligibility or premiums.
              </p>
            </div>

            {/* 8 Quick Preset Scenario Buttons */}
            <div className="flex flex-wrap gap-1.5">
              {PRESET_SCENARIOS.map((sc) => (
                <button
                  key={sc.label}
                  type="button"
                  onClick={() => runScenarioCheck(sc)}
                  className="rounded-lg border border-line bg-surface hover:border-accent px-2.5 py-1.5 text-[11px] font-semibold text-ink transition-colors"
                >
                  {sc.label}
                </button>
              ))}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-6 gap-2.5 pt-1">
              <div>
                <label className="block text-[11px] font-semibold mb-1">Adults</label>
                <input
                  type="number"
                  min={1}
                  max={6}
                  value={scAdults}
                  onChange={(e) => setScAdults(Number(e.target.value) || 1)}
                  className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-xs font-bold"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold mb-1">Children</label>
                <input
                  type="number"
                  min={0}
                  max={6}
                  value={scChildren}
                  onChange={(e) => setScChildren(Math.max(0, Number(e.target.value) || 0))}
                  className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-xs font-bold"
                />
              </div>
              <div className="col-span-2">
                <label className="block text-[11px] font-semibold mb-1">Member Ages (comma-separated)</label>
                <input
                  type="text"
                  value={scAgesText}
                  onChange={(e) => setScAgesText(e.target.value)}
                  placeholder="e.g. 38, 35, 10, 7, 3"
                  className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-xs"
                />
              </div>
              <div>
                <label className="block text-[11px] font-semibold mb-1">Need Type</label>
                <select
                  value={scCategoryNeed}
                  onChange={(e) => setScCategoryNeed(e.target.value)}
                  className="w-full h-10 rounded-xl border border-line bg-surface px-2.5 text-xs"
                >
                  <option value="">General Health</option>
                  <option value="senior">Senior Citizen</option>
                  <option value="critical_illness">Critical Illness</option>
                  <option value="personal_accident">Personal Accident</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold mb-1">Sum Insured</label>
                <input
                  type="text"
                  value={scSumInsured}
                  onChange={(e) => setScSumInsured(e.target.value)}
                  placeholder="10 Lakh"
                  className="w-full h-10 rounded-xl border border-line bg-surface px-3 text-xs"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-3 text-xs">
                <input
                  type="text"
                  value={scPinCode}
                  onChange={(e) => setScPinCode(e.target.value)}
                  placeholder="PIN Code / City (optional)"
                  className="h-9 rounded-xl border border-line bg-surface px-3 text-xs w-44"
                />
                <label className="inline-flex items-center gap-2 text-xs text-muted cursor-pointer">
                  <input
                    type="checkbox"
                    checked={scIncludePending}
                    onChange={(e) => setScIncludePending(e.target.checked)}
                    className="rounded border-line"
                  />
                  Include Pending-Review Products (Admin Preview)
                </label>
              </div>
              <button
                type="button"
                disabled={scLoading}
                onClick={() => runScenarioCheck()}
                className="h-10 px-4 inline-flex items-center gap-2 rounded-xl btn-brand text-white text-xs font-bold disabled:opacity-50"
              >
                {scLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Users className="h-4 w-4" />}
                <span>Check Eligibility &amp; Quotation Readiness</span>
              </button>
            </div>

            {scResult && (
              <div className="space-y-3 pt-3 border-t border-line">
                <p className="text-xs font-bold text-ink">
                  Evaluated Configuration: <span className="font-mono text-accent">{scResult.combination_code}</span> ({scResult.assessments.length} plans evaluated)
                </p>
                <div className="grid grid-cols-1 gap-3">
                  {scResult.assessments.map((a) => (
                    <div
                      key={a.product_id}
                      className="rounded-xl border border-line bg-surface p-4 space-y-2 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <Link
                            href={`/product-intelligence/${a.product_id}`}
                            className="text-sm font-extrabold text-ink hover:text-accent"
                          >
                            {a.product_name}
                          </Link>
                          <span className="text-[11px] text-muted">{a.category}</span>
                          {a.uin && <span className="font-mono text-[10px] text-muted">{a.uin}</span>}
                        </div>
                        <div className="flex items-center gap-2">
                          <ComboStatusBadge status={a.combination_status} />
                          <ApprovalPill status={a.approval_status} />
                        </div>
                      </div>
                      {a.combination_evidence && (
                        <p className="text-muted">
                          <strong>Family Rule ({a.combination_code}):</strong> {a.combination_evidence}
                        </p>
                      )}
                      <p className="text-muted">
                        <strong>Age / Profile Check:</strong> {a.age_eligibility_assessment}
                      </p>
                      {a.matching_variants.length > 0 && (
                        <p className="text-muted">
                          <strong>Variants:</strong> {a.matching_variants.join(", ")}
                        </p>
                      )}
                      <div className="rounded-lg bg-amber-50/80 dark:bg-amber-950/40 border border-amber-200/80 dark:border-amber-800/70 p-2.5 space-y-1">
                        <p className="font-bold text-amber-900 dark:text-amber-200">{a.premium_message}</p>
                        {a.missing_for_quotation.length > 0 && (
                          <p className="text-[11px] text-amber-800/90 dark:text-amber-300/90">
                            <strong>Needed for Official Quote:</strong> {a.missing_for_quotation.join(" • ")}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>
        )}

        {/* TAB 3: Official Documents List */}
        {tab === "documents" && (
          <div className="space-y-3">
            {documents.length === 0 ? (
              <div className="rounded-2xl bg-card border border-dashed border-line p-8 text-center text-xs text-muted">
                No official product PDFs ingested yet.
              </div>
            ) : (
              documents.map((doc) => (
                <div
                  key={doc.id}
                  className="rounded-2xl bg-card border border-line p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                >
                  <div className="flex items-start gap-3 min-w-0">
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-tint text-accent">
                      <FileText className="h-5 w-5" />
                    </div>
                    <div className="min-w-0 space-y-1">
                      <Link
                        href={`/product-intelligence/${doc.product_id}`}
                        className="text-sm font-bold text-ink hover:text-accent truncate block"
                      >
                        {doc.product_name} — {doc.document_name}
                      </Link>
                      <div className="flex flex-wrap items-center gap-2 text-[11px] text-muted">
                        <span className="uppercase font-bold text-accent">{doc.document_type}</span>
                        <span>• {doc.page_count} pages</span>
                        <span>• Imported {formatDateTime(doc.retrieved_at)}</span>
                        <span className="font-mono">SHA256: {doc.checksum.slice(0, 10)}…</span>
                        <span
                          className={`rounded-full px-2 py-0.5 font-bold capitalize ${
                            doc.extraction_status === "extracted"
                              ? "bg-emerald-50 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300"
                              : doc.extraction_status === "failed"
                              ? "bg-rose-50 dark:bg-rose-950/60 text-rose-700 dark:text-rose-300"
                              : "bg-amber-50 dark:bg-amber-950/60 text-amber-700 dark:text-amber-300"
                          }`}
                        >
                          {doc.extraction_status}
                        </span>
                      </div>
                    </div>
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
                    <Link
                      href={`/product-intelligence/${doc.product_id}`}
                      className="h-9 px-3 inline-flex items-center rounded-xl btn-brand text-white text-xs font-bold"
                    >
                      Review
                    </Link>
                  </div>
                </div>
              ))
            )}
          </div>
        )}

        {/* TAB 4: Deterministic Matcher Tester */}
        {tab === "matcher" && (
          <section className="rounded-2xl bg-card border border-line p-5 space-y-4">
            <div>
              <h3 className="text-sm font-bold text-ink flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-accent" />
                <span>Deterministic Product Matcher (Zero-RAG / Zero-LLM)</span>
              </h3>
              <p className="text-xs text-muted mt-1">
                Paste a Tamil/English meeting transcript to verify exact product name, alias, UIN, and ambiguity detection without calling any LLM or vector DB.
              </p>
            </div>
            <textarea
              rows={4}
              value={testTranscript}
              onChange={(e) => setTestTranscript(e.target.value)}
              placeholder="Example: Customer: எனக்கு Niva Bupa Aspire Gold+ மற்றும் ReAssure 2.0 பத்தி detail வேணும்..."
              className="font-tamil w-full rounded-xl border border-line bg-surface p-3 text-sm"
            />
            <button
              type="button"
              disabled={matching || !testTranscript.trim()}
              onClick={handleRunMatch}
              className="h-10 px-4 inline-flex items-center gap-2 rounded-xl btn-brand text-white text-xs font-bold disabled:opacity-50"
            >
              {matching && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>Run Deterministic Match</span>
            </button>

            {matchResult && (
              <div className="space-y-3 pt-2 border-t border-line/80 text-xs">
                <p className="font-bold text-ink">
                  Matched Products: {matchResult.matched_products.length} • Ambiguous:{" "}
                  {matchResult.ambiguous_matches.length} • Unapproved Excluded:{" "}
                  {matchResult.unapproved_matches.length}
                </p>
                {matchResult.matched_products.length === 0 ? (
                  <p className="text-muted">
                    No specific insurance product matched (generic phrases are intentionally ignored).
                  </p>
                ) : (
                  <div className="space-y-2">
                    {matchResult.matched_products.map((m) => (
                      <div
                        key={m.product_id}
                        className="rounded-xl bg-surface border border-line p-3 space-y-1"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-bold text-ink">
                            {m.product_name} {m.uin ? `(${m.uin})` : ""}
                          </span>
                          <span className="rounded-full bg-tint px-2 py-0.5 font-bold text-accent uppercase text-[10px]">
                            {m.identification_status} • {m.mention_count}x
                          </span>
                        </div>
                        <p className="text-muted">Matched terms: {m.matched_terms.join(", ")}</p>
                        {m.uncertainty_note && (
                          <p className="text-amber-700 dark:text-amber-400 font-medium">{m.uncertainty_note}</p>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </section>
        )}
      </div>

      {/* Add Product Modal */}
      {createOpen && (
        <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-slate-950/60 backdrop-blur-xs p-0 sm:p-4">
          <div className="w-full sm:max-w-lg rounded-t-3xl sm:rounded-2xl bg-card border border-line p-5 shadow-2xl space-y-4">
            <div className="flex items-center justify-between">
              <h3 className="text-base font-bold text-ink">Add Official Insurance Product</h3>
              <button type="button" onClick={() => setCreateOpen(false)} className="p-1 text-muted">
                <X className="h-5 w-5" />
              </button>
            </div>
            <form onSubmit={handleCreateProduct} className="space-y-3.5">
              <div>
                <label className="block text-xs font-semibold mb-1">Product Name *</label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Aspire"
                  className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">IRDAI UIN</label>
                  <input
                    type="text"
                    value={newUin}
                    onChange={(e) => setNewUin(e.target.value)}
                    placeholder="NBHHLIP..."
                    className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm font-mono"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Version</label>
                  <input
                    type="text"
                    value={newVersion}
                    onChange={(e) => setNewVersion(e.target.value)}
                    placeholder="1.0"
                    className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Category</label>
                  <input
                    type="text"
                    value={newCategory}
                    onChange={(e) => setNewCategory(e.target.value)}
                    className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Variants</label>
                  <input
                    type="text"
                    value={newVariant}
                    onChange={(e) => setNewVariant(e.target.value)}
                    placeholder="Gold+, Diamond+, Platinum+, Titanium+"
                    className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Approved Aliases (comma-separated)</label>
                <input
                  type="text"
                  value={newAliases}
                  onChange={(e) => setNewAliases(e.target.value)}
                  placeholder="Niva Bupa Aspire, Aspire Health"
                  className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm"
                />
              </div>
              <div className="flex gap-3 pt-2">
                <button
                  type="button"
                  onClick={() => setCreateOpen(false)}
                  className="flex-1 h-11 rounded-xl border border-line text-xs font-bold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="flex-1 h-11 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-xs font-bold"
                >
                  {creating && <Loader2 className="h-4 w-4 animate-spin" />}
                  <span>Create Product</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </AppShell>
  );
}
