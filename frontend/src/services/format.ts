/**
 * Display formatting. The API sends money as strings (exact decimals); we only convert
 * to numbers for display. Missing values are always shown as "–", never as 0.
 */
import type { Lang } from "../i18n";

export const DASH = "–";

const locale = (lang: Lang) => (lang === "de" ? "de-DE" : "en-GB");

export function toNumber(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = typeof value === "number" ? value : Number(value);
  return Number.isFinite(n) ? n : null;
}

export function formatEur(value: string | number | null | undefined, lang: Lang, digits = 2): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  return new Intl.NumberFormat(locale(lang), {
    style: "currency",
    currency: "EUR",
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(n);
}

export function formatSignedEur(value: string | number | null | undefined, lang: Lang, digits = 2): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  const text = formatEur(Math.abs(n), lang, digits);
  if (n > 0) return `+${text}`;
  if (n < 0) return `−${text}`;
  return text;
}

export function formatPct(value: string | number | null | undefined, lang: Lang, digits = 1, signed = false): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  const text = new Intl.NumberFormat(locale(lang), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(Math.abs(n));
  const sign = n < 0 ? "−" : signed && n > 0 ? "+" : "";
  return `${sign}${text} %`;
}

export function formatNumber(value: string | number | null | undefined, lang: Lang, digits = 0): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  return new Intl.NumberFormat(locale(lang), { maximumFractionDigits: digits, minimumFractionDigits: digits }).format(n);
}

/** Token prices can be tiny (0.00000083) – show significant digits instead of decimals. */
export function formatUsdPrice(value: string | number | null | undefined, lang: Lang): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  const opts: Intl.NumberFormatOptions =
    n !== 0 && Math.abs(n) < 1
      ? { maximumSignificantDigits: 4 }
      : { minimumFractionDigits: 2, maximumFractionDigits: 2 };
  return `$${new Intl.NumberFormat(locale(lang), opts).format(n)}`;
}

export function formatUsdCompact(value: string | number | null | undefined, lang: Lang): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  return `$${new Intl.NumberFormat(locale(lang), { notation: "compact", maximumFractionDigits: 1 }).format(n)}`;
}

export function formatDateTime(iso: string | null | undefined, lang: Lang): string {
  if (!iso) return DASH;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return DASH;
  return new Intl.DateTimeFormat(locale(lang), {
    dateStyle: "short",
    timeStyle: "short",
    timeZone: "Europe/Berlin",
  }).format(d);
}

export function formatTime(iso: string | null | undefined, lang: Lang): string {
  if (!iso) return DASH;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return DASH;
  return new Intl.DateTimeFormat(locale(lang), { timeStyle: "medium", timeZone: "Europe/Berlin" }).format(d);
}

/** Chart axis label: clock time for short spans (≤ 36 h), otherwise the day. Berlin time. */
export function axisTick(ms: number, spanMs: number, lang: Lang): string {
  const options: Intl.DateTimeFormatOptions =
    spanMs <= 36 * 3600_000 ? { hour: "2-digit", minute: "2-digit" } : { day: "2-digit", month: "2-digit" };
  return new Intl.DateTimeFormat(locale(lang), { ...options, timeZone: "Europe/Berlin" }).format(new Date(ms));
}

export function shortAddress(address: string): string {
  return address.length > 12 ? `${address.slice(0, 5)}…${address.slice(-4)}` : address;
}

/** CSS class for profit (green) / loss (red) / neutral. */
export function pnlClass(value: string | number | null | undefined): string {
  const n = toNumber(value);
  if (n === null || n === 0) return "text-muted";
  return n > 0 ? "text-success" : "text-danger";
}

/** "1 h 05 min", "4 min", "35 s" – for countdowns and uptime. */
export function formatDuration(seconds: number | null | undefined, lang: Lang): string {
  if (seconds === null || seconds === undefined || !Number.isFinite(seconds)) return DASH;
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s} s`;
  const days = Math.floor(s / 86_400);
  const hours = Math.floor((s % 86_400) / 3600);
  const minutes = Math.floor((s % 3600) / 60);
  if (days > 0) return lang === "de" ? `${days} T ${hours} h` : `${days} d ${hours} h`;
  if (hours > 0) return `${hours} h ${String(minutes).padStart(2, "0")} min`;
  return `${minutes} min`;
}

/** Seconds since an ISO timestamp (null if unknown). */
export function secondsSince(iso: string | null | undefined, now: number = Date.now()): number | null {
  if (!iso) return null;
  const t = new Date(iso).getTime();
  return Number.isFinite(t) ? Math.max(0, (now - t) / 1000) : null;
}

/**
 * Euro amount for running text ("1.000 €" / "€1,000"): no forced decimals, normal spaces.
 * Used where v1.1 had fixed amounts in sentences, so the standard profile reads word for word
 * as before.
 */
export function eurText(value: string | number | null | undefined, lang: Lang): string {
  const n = toNumber(value);
  if (n === null) return DASH;
  const digits = Number.isInteger(n) ? 0 : 2;
  const number = new Intl.NumberFormat(locale(lang), {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(n);
  return lang === "de" ? `${number} €` : `€${number}`;
}
