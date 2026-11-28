"use client";

import React from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { ApiKeyConfigSection } from "@/components/ApiKeyConfigSection";
import { AppShell } from "@/components/AppShell";

export default function ApiKeysSettingsPage() {
  return (
    <AppShell
      title="API Configuration"
      subtitle="Settings → Sarvam AI & Google Gemini API Keys"
    >
      <div className="max-w-3xl mx-auto space-y-4">
        <Link
          href="/profile?tab=account"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-accent"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Advisor Settings</span>
        </Link>
        <ApiKeyConfigSection />
      </div>
    </AppShell>
  );
}
