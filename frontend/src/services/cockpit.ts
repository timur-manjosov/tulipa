/** Pure helpers for the cockpit (no React) – unit-tested in __tests__/cockpit.test.tsx. */
import { toNumber } from "./format";
import type { Funnel } from "./types";

export interface PositionBar {
  /** 0 = stop-loss, 100 = take-profit */
  entryPct: number;
  markerPct: number;
  state: "below_stop" | "between" | "above_target" | "unknown";
}

const clamp = (v: number) => Math.max(0, Math.min(100, v));

/** Where entry and the current price sit between stop-loss (0 %) and target (100 %).
 * Prices outside the range are pinned to the edge and flagged, never drawn off-scale. */
export function positionBar(
  entry: string | number | null,
  last: string | number | null,
  stop: string | number | null,
  target: string | number | null,
): PositionBar {
  const e = toNumber(entry);
  const l = toNumber(last);
  const s = toNumber(stop);
  const t = toNumber(target);
  if (e === null || l === null || s === null || t === null || t <= s) {
    return { entryPct: 50, markerPct: 50, state: "unknown" };
  }
  const pct = (v: number) => ((v - s) / (t - s)) * 100;
  const raw = pct(l);
  const state = l <= s ? "below_stop" : l >= t ? "above_target" : "between";
  return { entryPct: clamp(pct(e)), markerPct: clamp(raw), state };
}

export interface FunnelStage {
  key: keyof Funnel;
  value: number;
  /** bar width relative to the first stage (0..100) */
  widthPct: number;
}

export const FUNNEL_STAGES: (keyof Funnel)[] = ["found", "checked", "watched", "bought"];

/** Bars for the funnel; a small minimum width keeps non-zero stages visible. */
export function funnelStages(funnel: Funnel): FunnelStage[] {
  const top = Math.max(1, ...FUNNEL_STAGES.map((k) => funnel[k]));
  return FUNNEL_STAGES.map((key) => {
    const value = funnel[key];
    const widthPct = value === 0 ? 0 : Math.max(4, (value / top) * 100);
    return { key, value, widthPct };
  });
}

/** Relative bar widths for the rejection reasons (largest = 100). */
export function reasonWidths(counts: number[]): number[] {
  const top = Math.max(1, ...counts);
  return counts.map((c) => Math.max(4, (c / top) * 100));
}
