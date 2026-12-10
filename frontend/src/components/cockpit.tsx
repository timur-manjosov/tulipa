/** Cockpit building blocks (v1.1): funnel, position cards, activity feed, warm-up
 * checklist, source chips. Pure maths lives in services/cockpit.ts. */
import { useEffect, useState } from "react";
import { useI18n } from "../i18n";
import { funnelStages, positionBar, reasonWidths } from "../services/cockpit";
import { formatDuration, formatEur, formatSignedEur, formatTime, formatUsdPrice, pnlClass, secondsSince } from "../services/format";
import type { LoopInfo, PipelineWindow, Position, SourceStatus, SystemLight, Warmup } from "../services/types";
import { Badge, ChainBadge, Empty, Info } from "./ui";

/** Re-render every `ms` milliseconds (countdowns, "x s ago"). */
export function useNow(ms = 1000): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(Date.now()), ms);
    return () => window.clearInterval(timer);
  }, [ms]);
  return now;
}

// ------------------------------------------------------------------------- funnel
export function FunnelView({ data }: { data: PipelineWindow }) {
  const { t, pick, lang } = useI18n();
  const stages = funnelStages(data.funnel);
  const widths = reasonWidths(data.top_rejections.map((r) => r.count));
  const wait = data.wait_to_check_s.median;
  return (
    <div className="space-y-5">
      <ol className="space-y-2" aria-label={t("cockpit.funnel")}>
        {stages.map((s) => (
          <li key={s.key} className="grid grid-cols-[7.5rem_1fr_3.5rem] items-center gap-3 text-sm">
            <span className="text-muted">{t(`cockpit.stage.${s.key}`)}</span>
            <span className="h-3 overflow-hidden rounded-full bg-surface2" aria-hidden="true">
              <span className="block h-full rounded-full bg-accent" style={{ width: `${s.widthPct}%` }} />
            </span>
            <span className="tabular text-right font-semibold">{s.value}</span>
          </li>
        ))}
      </ol>
      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-xs text-muted">{t("cockpit.throughput")}</dt>
          <dd className="tabular font-semibold">{t("cockpit.perHour", { n: data.checks_per_hour.toLocaleString(lang) })}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t("cockpit.waitToCheck")}</dt>
          <dd className="tabular font-semibold">{wait === null ? "–" : formatDuration(wait, lang)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t("cockpit.blocked")}</dt>
          <dd className="tabular font-semibold">{data.funnel.blocked}</dd>
        </div>
      </dl>
      <div>
        <h3 className="mb-2 text-xs font-semibold text-muted">{t("cockpit.topReasons")}</h3>
        {data.top_rejections.length === 0 ? (
          <p className="text-sm text-muted">{t("cockpit.noRejections")}</p>
        ) : (
          <ul className="space-y-2">
            {data.top_rejections.map((r, i) => (
              <li key={r.code} className="text-sm">
                <div className="flex justify-between gap-3">
                  <span>{pick(r.label)}</span>
                  <span className="tabular text-muted">{r.count}</span>
                </div>
                <span className="mt-1 block h-1.5 overflow-hidden rounded-full bg-surface2" aria-hidden="true">
                  <span className="block h-full rounded-full bg-amber/70" style={{ width: `${widths[i]}%` }} />
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- position card
export function PositionCard({ p, now }: { p: Position; now: number }) {
  const { t, lang } = useI18n();
  const bar = positionBar(p.entry_price_usd, p.last_price_usd, p.stop_price_usd, p.tp_price_usd);
  const left = (new Date(p.time_stop_at).getTime() - now) / 1000;
  const markerTone = bar.state === "below_stop" ? "bg-danger" : bar.state === "above_target" ? "bg-success" : "bg-text";
  return (
    <article className="rounded-2xl border border-line bg-surface p-4">
      <header className="flex items-start justify-between gap-3">
        <div>
          <div className="font-semibold">{p.symbol}</div>
          <ChainBadge chain={p.chain} />
        </div>
        <div className={`tabular text-right text-lg font-semibold ${pnlClass(p.pnl_eur)}`}>
          {formatSignedEur(p.pnl_eur, lang, 4)}
          <div className="text-xs font-normal text-muted">{t("cockpit.invested", { v: formatEur(p.cost_eur, lang) })}</div>
        </div>
      </header>
      <div className="mt-4" aria-label={t("cockpit.priceRange")}>
        <div className="relative h-2.5 rounded-full bg-gradient-to-r from-danger/60 via-surface2 to-success/60">
          <span
            className="absolute top-1/2 h-4 w-0.5 -translate-y-1/2 bg-muted"
            style={{ left: `${bar.entryPct}%` }}
            title={t("cockpit.entry")}
            aria-hidden="true"
          />
          <span
            className={`absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-bg ${markerTone}`}
            style={{ left: `${bar.markerPct}%` }}
            aria-hidden="true"
          />
        </div>
        <div className="tabular mt-1.5 flex justify-between text-[11px] text-muted">
          <span>
            {t("cockpit.stop")} {formatUsdPrice(p.stop_price_usd, lang)}
          </span>
          <span>
            {t("cockpit.entry")} {formatUsdPrice(p.entry_price_usd, lang)}
          </span>
          <span>
            {t("cockpit.target")} {formatUsdPrice(p.tp_price_usd, lang)}
          </span>
        </div>
        <p className="mt-2 text-sm">
          {t("cockpit.now")} <span className="tabular font-semibold">{formatUsdPrice(p.last_price_usd, lang)}</span>
          {bar.state === "below_stop" && <span className="ml-2 text-danger">{t("cockpit.belowStop")}</span>}
          {bar.state === "above_target" && <span className="ml-2 text-success">{t("cockpit.aboveTarget")}</span>}
        </p>
      </div>
      <footer className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span>
          {t("cockpit.timeStop")}:{" "}
          <span className="tabular text-text">{left <= 0 ? t("cockpit.timeStopDue") : formatDuration(left, lang)}</span>
        </span>
        {p.url && (
          <a className="text-accent hover:underline" href={p.url} target="_blank" rel="noopener noreferrer">
            {t("cockpit.chart")}
          </a>
        )}
      </footer>
    </article>
  );
}

// ------------------------------------------------------------------- activity
export interface FeedItem {
  id: string;
  ts: string;
  level: string;
  text: { de: string; en: string };
}

export function ActivityFeed({ items }: { items: FeedItem[] }) {
  const { pick, lang } = useI18n();
  if (items.length === 0) return <Empty />;
  const tone: Record<string, string> = {
    trade: "bg-success",
    warning: "bg-amber",
    error: "bg-danger",
    decision: "bg-accent",
    watch: "bg-info",
  };
  return (
    <ol className="max-h-96 space-y-2 overflow-y-auto pr-1" aria-live="polite">
      {items.map((item) => (
        <li key={item.id} className="flex gap-3 text-sm">
          <span className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${tone[item.level] ?? "bg-muted"}`} aria-hidden="true" />
          <span className="tabular shrink-0 text-xs text-muted">{formatTime(item.ts, lang)}</span>
          <span className="min-w-0 break-words">{pick(item.text)}</span>
        </li>
      ))}
    </ol>
  );
}

// ----------------------------------------------------------------- header bits
const STATE_TONE = { ok: "success", degraded: "amber", down: "danger", unknown: "muted" } as const;

export function SourceChips({ sources }: { sources: SourceStatus[] }) {
  const { pick, t } = useI18n();
  return (
    <ul className="flex flex-wrap gap-2" aria-label={t("cockpit.sources")}>
      {sources.map((s) => (
        <li key={s.name} title={`${pick(s.state_text)}${s.last_error ? ` – ${pick(s.last_error)}` : ""}`}>
          <Badge tone={STATE_TONE[s.state]}>
            {pick(s.label)}
            {s.latency_ms !== null && <span className="tabular ml-1.5 opacity-80">{s.latency_ms} ms</span>}
          </Badge>
        </li>
      ))}
    </ul>
  );
}

export function LoopList({ loops, now }: { loops: LoopInfo[]; now: number }) {
  const { t, lang } = useI18n();
  const shown = loops.filter((l) => l.name !== "maintenance");
  return (
    <ul className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs sm:grid-cols-3">
      {shown.map((l) => {
        const ago = secondsSince(l.last_ok_at, now);
        const late = ago !== null && ago > Math.max(60, l.interval_s * 3);
        return (
          <li key={l.name} className="flex justify-between gap-2">
            <span className="text-muted">{t(`cockpit.loop.${l.name}`)}</span>
            <span className={`tabular ${late ? "text-amber" : ""}`}>
              {ago === null ? "–" : t("cockpit.ago", { d: formatDuration(ago, lang) })}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function ChainChips({ system }: { system: SystemLight }) {
  const { t } = useI18n();
  const chains = Object.entries(system.chains ?? {});
  if (chains.length === 0) return null;
  return (
    <ul className="flex flex-wrap gap-2">
      {chains.map(([chain]) => (
        <li key={chain}>
          <Badge tone="amber">
            <span className="capitalize">{chain}</span>: {t("cockpit.chainIssue")}
          </Badge>
        </li>
      ))}
    </ul>
  );
}

// ----------------------------------------------------------- warm-up checklist
/** Simulated, not measured: median minutes to the first watched token in
 * `python -m bench.pipeline` (scenario "normal": 0.3 min via token profiles, 5.0 min via
 * new pools; docs/PERFORMANCE.md). Shown as a range because real markets differ. */
export const SIMULATED_FIRST_WATCH_MIN = "1–5";

export interface ChecklistInput {
  warmup: Warmup | undefined;
  foundTokens: boolean;
  watchedTokens: boolean;
  demoKeySet: boolean | null;
  https: boolean | null;
}

export function checklistItems(input: ChecklistInput): { key: string; done: boolean }[] {
  const steps = Object.fromEntries((input.warmup?.steps ?? []).map((s) => [s.key, s.done]));
  return [
    { key: "password", done: true }, // logged in = a password is set
    { key: "sources", done: Boolean(steps.sources) },
    { key: "fx", done: Boolean(steps.fx) },
    { key: "found", done: input.foundTokens },
    { key: "watched", done: input.watchedTokens },
  ];
}

export function WarmupPanel({ input, onDismiss }: { input: ChecklistInput; onDismiss: () => void }) {
  const { t } = useI18n();
  const items = checklistItems(input);
  const selftest = Object.entries(input.warmup?.selftest ?? {});
  return (
    <section className="rounded-2xl border border-info/40 bg-info/10 p-4 sm:p-5" aria-labelledby="warmup-title">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="warmup-title" className="flex items-center gap-1 font-semibold">
            {t("cockpit.warmup.title")} <Info term="warmup" />
          </h2>
          <p className="mt-1 max-w-2xl text-sm text-muted">{t("cockpit.warmup.intro")}</p>
        </div>
        <button type="button" className="text-sm text-muted hover:text-text" onClick={onDismiss}>
          {t("cockpit.warmup.dismiss")}
        </button>
      </header>
      <ol className="mt-4 grid gap-2 sm:grid-cols-2">
        {items.map((item) => (
          <li key={item.key} className="flex items-center gap-2 text-sm">
            <span
              className={`inline-flex h-5 w-5 items-center justify-center rounded-full text-xs ${item.done ? "bg-success text-bg" : "border border-line text-muted"}`}
              aria-hidden="true"
            >
              {item.done ? "✓" : ""}
            </span>
            <span className={item.done ? "" : "text-muted"}>{t(`cockpit.check.${item.key}`)}</span>
            <span className="sr-only">{item.done ? t("cockpit.done") : t("cockpit.open")}</span>
          </li>
        ))}
      </ol>
      {selftest.length > 0 && (
        <p className="mt-3 text-xs text-muted">
          {t("cockpit.warmup.selftest")}{" "}
          {selftest.map(([name, r]) => `${name} ${r.ok ? "✓" : "✗"}`).join(" · ")}
        </p>
      )}
      <p className="mt-3 text-sm">{t("cockpit.warmup.expectation", { first: SIMULATED_FIRST_WATCH_MIN })}</p>
      <ul className="mt-3 space-y-1 text-xs text-muted">
        {input.demoKeySet === false && <li>• {t("cockpit.warmup.demoKey")}</li>}
        {input.https === false && <li>• {t("cockpit.warmup.https")}</li>}
      </ul>
    </section>
  );
}
