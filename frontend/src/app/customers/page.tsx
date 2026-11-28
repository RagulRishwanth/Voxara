"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { ChevronRight, MapPin, Mic, Phone, Plus, Search, Users } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { CustomerModal } from "@/components/CustomerModal";
import { IntentBadge } from "@/components/ui/Badges";
import { api } from "@/lib/api";
import type { Customer } from "@/lib/types";

export default function CustomersPage() {
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalOpen, setModalOpen] = useState(false);

  const loadCustomers = useCallback(async (q?: string) => {
    setLoading(true);
    setError(null);
    try {
      const list = await api.listCustomers(q);
      setCustomers(list);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load customers.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      loadCustomers(search);
    }, 200);
    return () => clearTimeout(timer);
  }, [search, loadCustomers]);

  return (
    <AppShell
      title="Customers"
      subtitle={`${customers.length} client profile${customers.length === 1 ? "" : "s"}`}
      headerAction={
        <button
          type="button"
          onClick={() => setModalOpen(true)}
          className="h-9 px-3.5 inline-flex items-center gap-1.5 rounded-xl btn-brand text-white text-xs font-bold shadow-xs"
        >
          <Plus className="h-4 w-4" />
          <span>Add</span>
        </button>
      }
    >
      <div className="space-y-4">
        {/* Search Bar */}
        <div className="relative">
          <Search className="h-4.5 w-4.5 text-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search customers by name, phone, email, or city..."
            className="w-full h-12 rounded-2xl border border-line bg-card pl-11 pr-4 text-sm shadow-xs focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
          />
        </div>

        {error && (
          <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 p-3.5 text-xs text-rose-700 dark:text-rose-300">
            {error}
          </div>
        )}

        {loading ? (
          <div className="space-y-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="h-24 rounded-2xl bg-tint/60 animate-pulse" />
            ))}
          </div>
        ) : customers.length === 0 ? (
          <div className="rounded-2xl bg-card border border-dashed border-line p-8 text-center space-y-3">
            <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-tint text-indigo-600 dark:text-indigo-400">
              <Users className="h-6 w-6" />
            </div>
            <div>
              <p className="text-sm font-bold text-ink">
                {search ? "No matching customers" : "No customers yet"}
              </p>
              <p className="text-xs text-muted mt-1">
                {search
                  ? "Try a different name, phone number, or location."
                  : "Create a customer profile to start capturing meetings and insights."}
              </p>
            </div>
            <button
              type="button"
              onClick={() => setModalOpen(true)}
              className="inline-flex items-center gap-2 rounded-xl btn-brand text-white px-4 py-2.5 text-xs font-bold"
            >
              <Plus className="h-4 w-4" />
              <span>Add Customer</span>
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {customers.map((c) => (
              <div
                key={c.id}
                className="rounded-2xl bg-card border border-line p-4 shadow-xs hover:border-accent transition-colors flex flex-col justify-between gap-3"
              >
                <Link href={`/customers/${c.id}`} className="block space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <h3 className="text-sm font-bold text-ink truncate">{c.name}</h3>
                      <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                        {c.phone && (
                          <span className="inline-flex items-center gap-1">
                            <Phone className="h-3 w-3" />
                            {c.phone}
                          </span>
                        )}
                        {c.location && (
                          <span className="inline-flex items-center gap-1">
                            <MapPin className="h-3 w-3" />
                            {c.location}
                          </span>
                        )}
                      </div>
                    </div>
                    <ChevronRight className="h-4 w-4 text-muted shrink-0" />
                  </div>

                  <div className="flex flex-wrap items-center gap-2 pt-1">
                    <span className="rounded-full bg-tint/70 px-2.5 py-0.5 text-[11px] font-medium text-muted">
                      {c.meetings_count} meeting{c.meetings_count === 1 ? "" : "s"}
                    </span>
                    <span className="rounded-full bg-tint/70 px-2.5 py-0.5 text-[11px] font-medium text-muted">
                      {c.reports_count} PDF{c.reports_count === 1 ? "" : "s"}
                    </span>
                    {c.latest_intent && <IntentBadge level={c.latest_intent} />}
                  </div>
                </Link>

                <div className="pt-2 border-t border-line/80 flex items-center justify-between gap-2">
                  <Link
                    href={`/customers/${c.id}`}
                    className="text-xs font-semibold text-accent hover:underline"
                  >
                    View Profile
                  </Link>
                  <Link
                    href={`/record?customerId=${c.id}`}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-tint px-3 py-1.5 text-xs font-bold text-accent hover:brightness-95"
                  >
                    <Mic className="h-3.5 w-3.5" />
                    <span>New Meeting</span>
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <CustomerModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        onSaved={() => loadCustomers(search)}
      />
    </AppShell>
  );
}
