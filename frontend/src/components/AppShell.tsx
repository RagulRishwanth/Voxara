"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BookOpen,
  FileText,
  Home,
  KeyRound,
  Loader2,
  LogOut,
  Mic,
  RefreshCw,
  User,
  Users,
} from "lucide-react";
import { api } from "@/lib/api";
import { clearSession, getStoredUser, getToken } from "@/lib/auth";
import type { AgentUser } from "@/lib/types";
import { useTheme } from "./ThemeProvider";
import { Logo, LogoMark } from "./ui/Logo";
import { ThemeToggle } from "./ui/ThemeToggle";

interface AppShellProps {
  children: React.ReactNode;
  title?: string;
  subtitle?: string;
  headerAction?: React.ReactNode;
  /** Called by the top-bar sync button; defaults to a router refresh. */
  onRefresh?: () => void;
  refreshing?: boolean;
}

// "Start new meeting" is a regular nav item — the primary button lives in the page hero.
const DESKTOP_NAV_ITEMS = [
  { href: "/", label: "Home", icon: Home },
  { href: "/customers", label: "Customers", icon: Users },
  { href: "/record", label: "Start new meeting", icon: Mic },
  { href: "/product-intelligence", label: "Products", icon: BookOpen },
  { href: "/reports", label: "Reports", icon: FileText },
  { href: "/profile", label: "Settings & API keys", icon: KeyRound },
];

const MOBILE_NAV_ITEMS = [
  { href: "/", label: "Home", icon: Home },
  { href: "/customers", label: "Customers", icon: Users },
  { href: "/record", label: "Record", icon: Mic, isPrimary: true },
  { href: "/product-intelligence", label: "Products", icon: BookOpen },
  { href: "/reports", label: "Reports", icon: FileText },
];

function initials(name?: string | null): string {
  const parts = (name || "").trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "V";
  return (parts[0][0] + (parts.length > 1 ? parts[parts.length - 1][0] : "")).toUpperCase();
}

export function AppShell({ children, title, subtitle, headerAction, onRefresh, refreshing }: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { syncFromServer } = useTheme();
  const [user, setUser] = useState<AgentUser | null>(null);
  const [authChecked, setAuthChecked] = useState(false);

  useEffect(() => {
    let active = true;
    const token = getToken();
    const stored = getStoredUser();

    if (!token || !stored) {
      clearSession();
      const next = encodeURIComponent(pathname || "/");
      router.replace(`/login?next=${next}`);
      return;
    }

    setUser(stored);
    api
      .getMe()
      .then((verifiedUser) => {
        if (!active) return;
        setUser(verifiedUser);
        setAuthChecked(true);
        syncFromServer();
      })
      .catch(() => {
        if (!active) return;
        clearSession();
        const next = encodeURIComponent(pathname || "/");
        router.replace(`/login?next=${next}`);
      });

    return () => {
      active = false;
    };
  }, [pathname, router, syncFromServer]);

  if (!authChecked || !user) {
    return (
      <div className="min-h-screen bg-page flex flex-col items-center justify-center gap-4 px-4">
        <LogoMark size={52} />
        <div className="flex items-center gap-2 text-xs font-semibold text-muted">
          <Loader2 className="h-4 w-4 animate-spin text-accent" />
          <span>Verifying advisor session...</span>
        </div>
      </div>
    );
  }

  const isActive = (href: string) => {
    if (href === "/") return pathname === "/";
    return pathname.startsWith(href);
  };

  const handleSignOut = () => {
    clearSession();
    router.push("/login");
  };

  const handleRefresh = () => (onRefresh ? onRefresh() : router.refresh());

  return (
    <div className="min-h-screen bg-page text-ink nav:grid nav:grid-cols-[248px_1fr] transition-colors">
      {/* Desktop sidebar */}
      <aside className="hidden nav:flex nav:flex-col sticky top-0 h-screen bg-side border-r border-line px-4 py-5 z-30">
        <Link
          href="/"
          aria-label="Voxara home"
          className="block px-2 pb-5 mb-3.5 border-b border-line rounded-lg"
        >
          <Logo size={40} />
        </Link>

        <nav aria-label="Primary" className="flex flex-col gap-1">
          {DESKTOP_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`flex items-center gap-3 rounded-xl px-3 py-[11px] text-sm transition-colors ${
                  active
                    ? "bg-tint text-accent font-semibold"
                    : "text-muted font-medium hover:bg-surface hover:text-ink"
                }`}
              >
                <Icon className="h-[18px] w-[18px]" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="mt-auto flex items-center gap-2.5 rounded-2xl border border-line bg-card p-3">
          <Link href="/profile" className="flex min-w-0 flex-1 items-center gap-2.5">
            <span className="grid h-[38px] w-[38px] shrink-0 place-items-center rounded-xl bg-tint text-[13px] font-bold text-accent">
              {initials(user.full_name)}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-[13px] font-semibold">{user.full_name}</span>
              <span className="block truncate text-[11px] text-muted">{user.email}</span>
            </span>
          </Link>
          <button
            type="button"
            onClick={handleSignOut}
            aria-label="Sign out"
            title="Sign out"
            className="rounded-lg p-1.5 text-muted hover:text-rose-600 hover:bg-surface transition-colors"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-col min-h-screen">
        {/* Mobile header: logo, name, tagline, theme + profile */}
        <header className="nav:hidden sticky top-0 z-20 flex items-center justify-between px-5 py-4 bg-[var(--vx-nav)] backdrop-blur-md">
          <Link href="/" aria-label="Voxara home">
            <Logo size={42} />
          </Link>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link
              href="/profile"
              aria-label="Profile and settings"
              className="flex h-[38px] w-[38px] items-center justify-center rounded-xl border border-line bg-surface text-accent hover:bg-tint transition-colors"
            >
              <User className="h-[17px] w-[17px]" />
            </Link>
          </div>
        </header>

        {/* Desktop top bar */}
        <header className="hidden nav:flex sticky top-0 z-20 items-center justify-between gap-4 bg-card border-b border-line px-9 py-[18px]">
          <div className="min-w-0">
            <h1 className="font-display text-lg font-bold truncate">{title || "Voxara"}</h1>
            {subtitle && <p className="text-xs text-muted mt-0.5 truncate">{subtitle}</p>}
          </div>
          <div className="flex items-center gap-2 shrink-0">
            {headerAction}
            <button
              type="button"
              onClick={handleRefresh}
              aria-label="Sync"
              title="Sync"
              className="flex h-[38px] w-[38px] items-center justify-center rounded-xl border border-line bg-surface text-accent hover:bg-tint transition-colors"
            >
              <RefreshCw className={`h-[17px] w-[17px] ${refreshing ? "animate-spin" : ""}`} />
            </button>
            <ThemeToggle />
            <Link
              href="/profile"
              aria-label="Profile and settings"
              title="Profile"
              className="flex h-[38px] w-[38px] items-center justify-center rounded-xl border border-line bg-surface text-accent hover:bg-tint transition-colors"
            >
              <User className="h-[17px] w-[17px]" />
            </Link>
          </div>
        </header>

        <main className="flex-1 w-full max-w-[1280px] mx-auto px-5 sm:px-6 nav:px-9 pt-2 nav:pt-7 pb-32 nav:pb-12">
          {/* Mobile page title (desktop shows it in the top bar) */}
          {title && (
            <div className="nav:hidden mb-4 flex items-start justify-between gap-3">
              <div className="min-w-0">
                <h1 className="font-display text-[22px] font-bold leading-tight truncate">{title}</h1>
                {subtitle && <p className="text-xs text-muted mt-0.5 truncate">{subtitle}</p>}
              </div>
              {headerAction && <div className="shrink-0">{headerAction}</div>}
            </div>
          )}
          {children}
        </main>
      </div>

      {/* Mobile bottom nav with raised Record button */}
      <nav
        aria-label="Mobile navigation"
        className="nav:hidden fixed bottom-0 inset-x-0 z-30 bg-[var(--vx-nav)] backdrop-blur-xl border-t border-line"
      >
        <div className="grid grid-cols-5 items-end max-w-[520px] mx-auto px-2 pt-2.5 pb-[max(0.625rem,env(safe-area-inset-bottom))]">
          {MOBILE_NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);

            if (item.isPrimary) {
              return (
                <div key={item.href} className="flex flex-col items-center gap-1">
                  <Link
                    href={item.href}
                    aria-label="Record new meeting"
                    className="-mt-[30px] grid h-[62px] w-[62px] place-items-center rounded-full text-white ring-[6px] ring-page shadow-[0_12px_26px_var(--vx-glow)] transition-transform active:scale-95"
                    style={{ background: "linear-gradient(140deg, var(--vx-logo-a), var(--vx-accent))" }}
                  >
                    <Icon className="h-[26px] w-[26px]" strokeWidth={2.2} />
                  </Link>
                  <span className="text-[11px] font-semibold text-accent">{item.label}</span>
                </div>
              );
            }

            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`flex flex-col items-center gap-1 py-1.5 text-[11px] rounded-xl transition-colors ${
                  active ? "text-accent font-semibold" : "text-muted font-medium hover:text-ink"
                }`}
              >
                <Icon className="h-[22px] w-[22px]" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
