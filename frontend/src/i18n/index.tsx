import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from "react";
import de from "./de.json";
import en from "./en.json";

export type Lang = "de" | "en";
type Dict = Record<string, unknown>;

export const dictionaries: Record<Lang, Dict> = { de, en };
const STORAGE_KEY = "tulipa.lang";

/** Look up a dotted key ("overview.title") in a dictionary. */
export function lookup(dict: Dict, key: string): unknown {
  return key.split(".").reduce<unknown>((node, part) => {
    if (node && typeof node === "object" && part in (node as Dict)) {
      return (node as Dict)[part];
    }
    return undefined;
  }, dict);
}

/** Translate with {placeholder} replacement. Falls back to German, then to the key. */
export function translate(lang: Lang, key: string, vars?: Record<string, string | number>): string {
  const value = lookup(dictionaries[lang], key) ?? lookup(dictionaries.de, key);
  let text = typeof value === "string" ? value : key;
  if (vars) {
    for (const [name, replacement] of Object.entries(vars)) {
      text = text.replaceAll(`{${name}}`, String(replacement));
    }
  }
  return text;
}

export interface I18n {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (key: string, vars?: Record<string, string | number>) => string;
  /** Pick the right language from a {de, en} object coming from the API. */
  pick: (text: { de?: string | null; en?: string | null } | null | undefined) => string;
}

const I18nContext = createContext<I18n | null>(null);

function initialLang(): Lang {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored === "de" || stored === "en") return stored;
  } catch {
    // storage unavailable (private mode) – fall back to German
  }
  return "de";
}

export function I18nProvider({ children, lang: forced }: { children: ReactNode; lang?: Lang }) {
  const [lang, setLangState] = useState<Lang>(forced ?? initialLang());
  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    document.documentElement.lang = next;
    try {
      localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // ignore
    }
  }, []);
  const value = useMemo<I18n>(
    () => ({
      lang,
      setLang,
      t: (key, vars) => translate(lang, key, vars),
      pick: (text) => (text ? (text[lang] ?? text.de ?? "") : ""),
    }),
    [lang, setLang],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18n {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n outside I18nProvider");
  return ctx;
}

export function glossaryTerm(lang: Lang, key: string): [string, string] | null {
  const value = lookup(dictionaries[lang], `glossary.${key}`);
  return Array.isArray(value) && value.length === 2 ? [String(value[0]), String(value[1])] : null;
}

export function glossaryKeys(): string[] {
  return Object.keys((dictionaries.de.glossary as Dict) ?? {});
}
