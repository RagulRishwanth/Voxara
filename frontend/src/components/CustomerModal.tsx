"use client";

import React, { useEffect, useState } from "react";
import { Loader2, X } from "lucide-react";
import { api } from "@/lib/api";
import type { Customer, CustomerCreatePayload } from "@/lib/types";

interface CustomerModalProps {
  open: boolean;
  onClose: () => void;
  onSaved: (customer: Customer) => void;
  existingCustomer?: Customer | null;
}

export function CustomerModal({ open, onClose, onSaved, existingCustomer }: CustomerModalProps) {
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [age, setAge] = useState("");
  const [location, setLocation] = useState("");
  const [familySize, setFamilySize] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      setName(existingCustomer?.name || "");
      setPhone(existingCustomer?.phone || "");
      setEmail(existingCustomer?.email || "");
      setAge(existingCustomer?.age != null ? String(existingCustomer.age) : "");
      setLocation(existingCustomer?.location || "");
      setFamilySize(existingCustomer?.family_size != null ? String(existingCustomer.family_size) : "");
      setNotes(existingCustomer?.notes || "");
      setError(null);
    }
  }, [open, existingCustomer]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!name.trim()) {
      setError("Customer full name is required.");
      return;
    }

    const payload: CustomerCreatePayload = {
      name: name.trim(),
      phone: phone.trim() || null,
      email: email.trim() || null,
      age: age.trim() ? Number(age) : null,
      location: location.trim() || null,
      family_size: familySize.trim() ? Number(familySize) : null,
      notes: notes.trim() || null,
    };

    setSaving(true);
    setError(null);
    try {
      const saved = existingCustomer
        ? await api.updateCustomer(existingCustomer.id, payload)
        : await api.createCustomer(payload);
      onSaved(saved);
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save customer.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-end sm:items-center justify-center bg-slate-950/60 backdrop-blur-xs p-0 sm:p-4">
      <div className="w-full sm:max-w-lg rounded-t-3xl sm:rounded-2xl bg-card border border-line shadow-2xl max-h-[90vh] overflow-y-auto">
        <div className="sticky top-0 flex items-center justify-between px-5 py-4 bg-card border-b border-line/80">
          <div>
            <h2 className="text-base font-bold text-ink">
              {existingCustomer ? "Edit Customer" : "Add New Customer"}
            </h2>
            <p className="text-xs text-muted">
              Only Full Name is required — add other details anytime.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="flex h-9 w-9 items-center justify-center rounded-xl text-muted hover:bg-tint"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-5 space-y-4">
          {error && (
            <div className="rounded-xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 px-3.5 py-2.5 text-xs font-medium text-rose-700 dark:text-rose-300">
              {error}
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">
              Full Name <span className="text-rose-500">*</span>
            </label>
            <input
              type="text"
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Meenakshi Sundaram"
              className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">
                Phone Number
              </label>
              <input
                type="tel"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="+91 98400 00000"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">
                Email
              </label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="customer@example.com"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3.5 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">
                Age
              </label>
              <input
                type="number"
                min={0}
                max={120}
                value={age}
                onChange={(e) => setAge(e.target.value)}
                placeholder="35"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">
                Family Size
              </label>
              <input
                type="number"
                min={1}
                max={50}
                value={familySize}
                onChange={(e) => setFamilySize(e.target.value)}
                placeholder="4"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-ink mb-1.5">
                City / Location
              </label>
              <input
                type="text"
                value={location}
                onChange={(e) => setLocation(e.target.value)}
                placeholder="Chennai"
                className="w-full h-11 rounded-xl border border-line bg-surface px-3 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-ink mb-1.5">
              Notes
            </label>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Referral source, preferred call time, or prior context..."
              className="w-full rounded-xl border border-line bg-surface p-3 text-sm focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/20"
            />
          </div>

          <div className="flex gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="flex-1 h-11 rounded-xl border border-line text-sm font-semibold text-ink hover:bg-tint"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="flex-1 h-11 inline-flex items-center justify-center gap-2 rounded-xl btn-brand text-white text-sm font-semibold hover:opacity-95 disabled:opacity-60"
            >
              {saving && <Loader2 className="h-4 w-4 animate-spin" />}
              <span>{existingCustomer ? "Update Customer" : "Save Customer"}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
