"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "@/lib/api";
import { getToken } from "@/lib/auth";
import type { ThemeMode } from "@/lib/types";

const THEME_KEY = "voxara_theme";
const LEGACY_THEME_KEY = "insurevoice_theme";

interface ThemeContextValue {
  theme: ThemeMode;
  setTheme: (next: ThemeMode) => void;
  toggleTheme: () => void;
  syncFromServer: () => Promise<void>;
}

const ThemeContext = createContext<ThemeContextValue>({
  theme: "light",
  setTheme: () => {},
  toggleTheme: () => {},
  syncFromServer: async () => {},
});

function applyThemeToDom(mode: ThemeMode) {
  if (typeof document === "undefined") return;
  document.documentElement.classList.toggle("dark", mode === "dark");
  document.documentElement.setAttribute("data-theme", mode);
}

function readStoredTheme(): ThemeMode | null {
  if (typeof window === "undefined") return null;
  try {
    const stored = window.localStorage.getItem(THEME_KEY) || window.localStorage.getItem(LEGACY_THEME_KEY);
    return stored === "dark" || stored === "light" ? stored : null;
  } catch {
    return null;
  }
}

function systemTheme(): ThemeMode {
  if (typeof window === "undefined" || !window.matchMedia) return "light";
  return window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
}

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<ThemeMode>("light");

  const persistTheme = useCallback((next: ThemeMode, syncRemote = true) => {
    setThemeState(next);
    if (typeof window !== "undefined") {
      try {
        window.localStorage.setItem(THEME_KEY, next);
      } catch {
        // ignore storage quota errors
      }
    }
    applyThemeToDom(next);

    if (syncRemote && getToken()) {
      api.updateUserPreferences(next).catch(() => {
        // non-blocking background persistence
      });
    }
  }, []);

  const syncFromServer = useCallback(async () => {
    if (!getToken()) return;
    try {
      const pref = await api.getUserPreferences();
      // Only an explicitly saved server preference overrides the local/system choice
      if (pref?.updated_at && (pref.theme === "dark" || pref.theme === "light")) {
        persistTheme(pref.theme, false);
      }
    } catch {
      // keep local preference if offline
    }
  }, [persistTheme]);

  useEffect(() => {
    // Saved choice wins; otherwise respect the system preference on first load (not persisted until toggled)
    const initial = readStoredTheme() ?? systemTheme();
    setThemeState(initial);
    applyThemeToDom(initial);

    if (getToken()) {
      syncFromServer();
    }
  }, [syncFromServer]);

  const setTheme = useCallback((next: ThemeMode) => persistTheme(next, true), [persistTheme]);

  const toggleTheme = useCallback(() => {
    persistTheme(theme === "light" ? "dark" : "light", true);
  }, [theme, persistTheme]);

  return (
    <ThemeContext.Provider value={{ theme, setTheme, toggleTheme, syncFromServer }}>
      {children}
    </ThemeContext.Provider>
  );
}

export function useTheme() {
  return useContext(ThemeContext);
}
