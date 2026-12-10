import { useSyncExternalStore } from "react";

/**
 * Light / dark / system theme. "system" (the default) follows prefers-color-scheme through
 * CSS alone; a manual choice pins <html data-theme="…">. public/theme-init.js applies the
 * stored choice before the first paint (no flash of the wrong theme) – keep both in sync.
 */
export type ThemeChoice = "light" | "dark" | "system";
export const THEME_KEY = "tulipa.theme";
export const THEME_CHOICES: readonly ThemeChoice[] = ["system", "light", "dark"];
/** Browser UI colour per theme (meta theme-color) – the --bg token as hex. */
export const THEME_COLOR = { light: "#f4f5fa", dark: "#0c0e17" } as const;

export function readTheme(): ThemeChoice {
  try {
    const stored = localStorage.getItem(THEME_KEY);
    if (stored === "light" || stored === "dark") return stored;
  } catch {
    // storage unavailable (private mode, blocked) – follow the system
  }
  return "system";
}

export function applyTheme(choice: ThemeChoice, root: HTMLElement = document.documentElement): void {
  if (choice === "system") delete root.dataset.theme;
  else root.dataset.theme = choice;
  document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]').forEach((meta) => {
    const media = meta.getAttribute("media") ?? "";
    const own = media.includes("dark") ? THEME_COLOR.dark : THEME_COLOR.light;
    meta.content = choice === "system" ? own : THEME_COLOR[choice];
  });
}

const listeners = new Set<() => void>();
let current: ThemeChoice | null = null;

export function setTheme(choice: ThemeChoice): void {
  current = choice;
  applyTheme(choice);
  try {
    if (choice === "system") localStorage.removeItem(THEME_KEY);
    else localStorage.setItem(THEME_KEY, choice);
  } catch {
    // not persisted – still applied for this visit
  }
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function snapshot(): ThemeChoice {
  if (current === null) current = readTheme();
  return current;
}

/** Test helper: forget the cached choice so the next read comes from storage again. */
export function resetThemeCache(): void {
  current = null;
}

export function useTheme(): [ThemeChoice, (choice: ThemeChoice) => void] {
  const choice = useSyncExternalStore(subscribe, snapshot, () => "system" as const);
  return [choice, setTheme];
}
