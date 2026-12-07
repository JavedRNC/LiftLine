"use client";
// Portal themes. The gym owner's default (Settings → Look & feel) applies to everyone;
// each person can pick their own, kept in this browser only.
import { useEffect, useSyncExternalStore } from "react";

import { useAuth } from "./auth";

export const THEMES = [
  { id: "blaze", label: "Blaze", dark: false, bg: "#f6f7fb", card: "#ffffff", brand: "#ea580c" },
  { id: "ocean", label: "Ocean", dark: false, bg: "#eff6fa", card: "#ffffff", brand: "#0284c7" },
  { id: "forest", label: "Forest", dark: false, bg: "#f2f6f3", card: "#ffffff", brand: "#15803d" },
  { id: "rose", label: "Rose", dark: false, bg: "#fbf5f7", card: "#ffffff", brand: "#e11d48" },
  { id: "midnight", label: "Midnight", dark: true, bg: "#0a0d12", card: "#141922", brand: "#a3e635" },
  { id: "iron", label: "Iron", dark: true, bg: "#0e0e10", card: "#18181b", brand: "#ef4444" },
  { id: "royal", label: "Royal", dark: true, bg: "#0f0b1a", card: "#1a1429", brand: "#a78bfa" },
] as const;

export type ThemeId = (typeof THEMES)[number]["id"];
export const isThemeId = (v: unknown): v is ThemeId => typeof v === "string" && THEMES.some((t) => t.id === v);

const KEY = "liftline.theme";
const GYM_KEY = "liftline.gymTheme";
const EVENT = "liftline:theme";

function read(key: string): ThemeId | null {
  try {
    const v = localStorage.getItem(key);
    return isThemeId(v) ? v : null;
  } catch {
    return null;
  }
}

function subscribe(cb: () => void) {
  window.addEventListener("storage", cb);
  window.addEventListener(EVENT, cb);
  return () => {
    window.removeEventListener("storage", cb);
    window.removeEventListener(EVENT, cb);
  };
}

/** The person's own pick in this browser (null = follow the gym). */
export function useThemeChoice(): [ThemeId | null, (id: ThemeId | null) => void] {
  const choice = useSyncExternalStore(subscribe, () => read(KEY), () => null);
  const set = (id: ThemeId | null) => {
    try {
      if (id) localStorage.setItem(KEY, id);
      else localStorage.removeItem(KEY);
    } catch {}
    window.dispatchEvent(new Event(EVENT));
  };
  return [choice, set];
}

/** Applies the active theme to <html>. Mount once, inside AuthProvider. */
export function ThemeSync() {
  const { gym } = useAuth();
  const [choice] = useThemeChoice();
  const raw = gym?.branding?.theme;
  const gymTheme = gym ? (isThemeId(raw) ? raw : null) : undefined;
  useEffect(() => {
    // remember the gym's default so the login page matches before anyone signs in
    if (gymTheme !== undefined) {
      try {
        if (gymTheme) localStorage.setItem(GYM_KEY, gymTheme);
        else localStorage.removeItem(GYM_KEY);
      } catch {}
    }
    const active = choice ?? (gymTheme === undefined ? read(GYM_KEY) : gymTheme) ?? "blaze";
    document.documentElement.dataset.theme = active;
  }, [choice, gymTheme]);
  return null;
}

/** Row of swatches; `value`/`onChange` let Settings reuse it for the gym default. */
export function ThemeSwatches({
  value,
  onChange,
  dense,
}: {
  value: ThemeId | null;
  onChange: (id: ThemeId) => void;
  dense?: boolean;
}) {
  return (
    <div className={dense ? "flex gap-1" : "grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7"}>
      {THEMES.map((t) => {
        const on = value === t.id;
        return (
          <button
            key={t.id}
            type="button"
            title={`${t.label}${t.dark ? " (dark)" : ""}`}
            aria-label={`${t.label} theme`}
            aria-pressed={on}
            onClick={() => onChange(t.id)}
            className={
              dense
                ? `h-5 w-5 shrink-0 rounded-full ring-2 ring-offset-1 ring-offset-sidebar transition ${on ? "ring-white" : "ring-transparent hover:ring-white/40"}`
                : `rounded-xl p-2 text-left ring-2 transition ${on ? "ring-brand" : "ring-line hover:ring-gray-300"}`
            }
            style={dense ? { background: `linear-gradient(135deg, ${t.bg} 50%, ${t.brand} 50%)` } : undefined}>
            {dense ? null : (
              <>
                <span className="flex h-14 items-end rounded-lg p-1.5" style={{ background: t.bg }}>
                  <span className="flex h-6 w-full items-center gap-1 rounded-md px-1.5" style={{ background: t.card }}>
                    <span className="h-2.5 w-6 rounded-full" style={{ background: t.brand }} />
                    <span className="h-1 flex-1 rounded-full bg-gray-300" />
                  </span>
                </span>
                <span className="mt-1.5 block text-sm font-semibold">
                  {t.label}
                  {t.dark ? " ☾" : ""}
                </span>
              </>
            )}
          </button>
        );
      })}
    </div>
  );
}
