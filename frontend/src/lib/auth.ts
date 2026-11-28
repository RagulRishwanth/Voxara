import type { AgentUser, AuthResponse } from "./types";

const TOKEN_KEY = "voxara_token";
const USER_KEY = "voxara_user";
// Pre-rebrand keys: read once and migrate so existing sessions stay signed in
const LEGACY_TOKEN_KEY = "insurevoice_token";
const LEGACY_USER_KEY = "insurevoice_user";

function readWithMigration(key: string, legacyKey: string): string | null {
  const current = window.localStorage.getItem(key);
  if (current !== null) return current;
  const legacy = window.localStorage.getItem(legacyKey);
  if (legacy !== null) {
    window.localStorage.setItem(key, legacy);
    window.localStorage.removeItem(legacyKey);
  }
  return legacy;
}

export function saveSession(auth: AuthResponse): void {
  if (typeof window === "undefined") return;
  if (auth.access_token) {
    window.localStorage.setItem(TOKEN_KEY, auth.access_token);
  }
  window.localStorage.setItem(USER_KEY, JSON.stringify(auth.user));
}

export function clearSession(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_KEY);
  window.localStorage.removeItem(USER_KEY);
  window.localStorage.removeItem(LEGACY_TOKEN_KEY);
  window.localStorage.removeItem(LEGACY_USER_KEY);
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return readWithMigration(TOKEN_KEY, LEGACY_TOKEN_KEY);
}

export function getStoredUser(): AgentUser | null {
  if (typeof window === "undefined") return null;
  const raw = readWithMigration(USER_KEY, LEGACY_USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AgentUser;
  } catch {
    return null;
  }
}

export function formatINR(amount: number | null | undefined): string {
  if (amount === null || amount === undefined || Number.isNaN(amount)) {
    return "Not provided";
  }
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amount);
}

export function formatDuration(seconds: number | null | undefined): string {
  if (!seconds || seconds <= 0) return "0:00";
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function formatDateShort(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleDateString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
    });
  } catch {
    return iso;
  }
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("en-IN", {
      day: "numeric",
      month: "short",
      year: "numeric",
      hour: "numeric",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}
