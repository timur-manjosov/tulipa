/** Cockpit building blocks (v1.1): funnel, position cards, activity feed, warm-up
 * checklist, source chips. Pure maths lives in services/cockpit.ts. */
import { useEffect, useState } from "react";
import { useI18n } from "../i18n";
import { FEED_FILTERS, feedCategory, groupFeed, groupSpanMinutes, groupText, type FeedFilter, type FeedItem } from "../services/activity";
import { funnelStages, positionBar, reasonWidths } from "../services/cockpit";
import { formatDuration, formatEur, formatPct, formatSignedEur, formatTime, formatUsdPrice, secondsSince, toNumber } from "../services/format";
import type { LoopInfo, PipelineWindow, Position, SourceStatus, SourcesResponse, SystemLight, Warmup } from "../services/types";
import { Icon, type IconName } from "./icons";
import { MessageStack } from "./status";
import { Badge, ChainBadge, Chip, Collapse, Delta, Empty, Info } from "./ui";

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
const TOP_REASONS = 3;

/** Funnel as a horizontal pipeline: four stages with proportional bars and step rates. */
export function FunnelView({ data }: { data: PipelineWindow }) {
  const { t, pick, lang } = useI18n();
  const [all, setAll] = useState(false);
  const stages = funnelStages(data.funnel);
  const widths = reasonWidths(data.top_rejections.map((r) => r.count));
  const wait = data.wait_to_check_s.median;
  const reasons = all ? data.top_rejections : data.top_rejections.slice(0, TOP_REASONS);
  return (
    <div className="space-y-6">
      <ol className="grid grid-cols-2 gap-x-4 gap-y-5 sm:grid-cols-4" aria-label={t("cockpit.pipeline")}>
        {stages.map((s, i) => {
          const prev = i > 0 ? stages[i - 1] : undefined;
          const rate = prev && prev.value > 0 ? Math.round((s.value / prev.value) * 100) : null;
          return (
            <li key={s.key} className="relative min-w-0">
              <div className="flex items-baseline justify-between gap-2">
                <span className="truncate text-xs text-muted">{t(`cockpit.stage.${s.key}`)}</span>
                {rate !== null && <span className="tabular text-2xs text-muted">{rate} %</span>}
              </div>
              <div className="tabular mt-0.5 text-headline font-semibold">{s.value}</div>
              <span className="mt-2 block h-2 overflow-hidden rounded-full bg-surface3" aria-hidden="true">
                <span className="block h-full origin-left rounded-full bg-accent transition-transform duration-500" style={{ transform: `scaleX(${s.widthPct / 100})` }} />
              </span>
            </li>
          );
        })}
      </ol>
      <dl className="grid grid-cols-1 gap-3 rounded-md bg-surface2 p-3 text-sm sm:grid-cols-3">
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
        <h3 className="mb-3 text-sm font-semibold">{t("cockpit.topReasons")}</h3>
        {data.top_rejections.length === 0 ? (
          <p className="text-sm text-muted">{t("cockpit.noRejections")}</p>
        ) : (
          <>
            <ul className="space-y-3">
              {reasons.map((r, i) => (
                <li key={r.code} className="text-sm">
                  <div className="flex justify-between gap-3">
                    <span className="min-w-0">{pick(r.label)}</span>
                    <span className="tabular shrink-0 text-muted">{r.count}</span>
                  </div>
                  <span className="mt-1.5 block h-1.5 overflow-hidden rounded-full bg-surface3" aria-hidden="true">
                    <span className="block h-full origin-left rounded-full bg-warn" style={{ transform: `scaleX(${(widths[i] ?? 0) / 100})` }} />
                  </span>
                </li>
              ))}
            </ul>
            {data.top_rejections.length > TOP_REASONS && (
              <button type="button" onClick={() => setAll((v) => !v)} aria-expanded={all} className="mt-3 inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-accent">
                {all ? t("cockpit.showLess") : t("cockpit.showAll", { n: data.top_rejections.length })}
                <Icon name="chevronDown" className={`h-4 w-4 transition-transform duration-200 ${all ? "rotate-180" : ""}`} />
              </button>
            )}
          </>
        )}
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- position card
/** Stop · entry · target as one bar with a marker for the current price. */
export function RangeBar({ p }: { p: Position }) {
  const { t, lang } = useI18n();
  const bar = positionBar(p.entry_price_usd, p.last_price_usd, p.stop_price_usd, p.tp_price_usd);
  const marker = bar.state === "below_stop" ? "bg-loss" : bar.state === "above_target" ? "bg-gain" : "bg-text";
  return (
    <div role="img" aria-label={`${t("cockpit.priceRange")}: ${t("cockpit.stop")} ${formatUsdPrice(p.stop_price_usd, lang)}, ${t("cockpit.entry")} ${formatUsdPrice(p.entry_price_usd, lang)}, ${t("cockpit.target")} ${formatUsdPrice(p.tp_price_usd, lang)}, ${t("cockpit.now")} ${formatUsdPrice(p.last_price_usd, lang)}`}>
      <div className="relative h-2 rounded-full bg-surface3">
        <span className="absolute inset-y-0 left-0 rounded-l-full bg-loss-container" style={{ width: `${bar.entryPct}%` }} aria-hidden="true" />
        <span className="absolute inset-y-0 right-0 rounded-r-full bg-gain-container" style={{ width: `${100 - bar.entryPct}%` }} aria-hidden="true" />
        <span className="absolute top-1/2 h-4 w-0.5 -translate-y-1/2 rounded-full bg-muted" style={{ left: `${bar.entryPct}%` }} aria-hidden="true" />
        <span
          className={`absolute top-1/2 h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full ring-[3px] ring-[var(--surface-1)] ${marker}`}
          style={{ left: `${bar.markerPct}%` }}
          aria-hidden="true"
        />
      </div>
      <div className="tabular mt-2 grid grid-cols-3 text-2xs text-muted" aria-hidden="true">
        <span>
          {t("cockpit.stop")}
          <span className="block text-text">{formatUsdPrice(p.stop_price_usd, lang)}</span>
        </span>
        <span className="text-center">
          {t("cockpit.entry")}
          <span className="block text-text">{formatUsdPrice(p.entry_price_usd, lang)}</span>
        </span>
        <span className="text-right">
          {t("cockpit.target")}
          <span className="block text-text">{formatUsdPrice(p.tp_price_usd, lang)}</span>
        </span>
      </div>
    </div>
  );
}

export function PositionCard({ p, now }: { p: Position; now: number }) {
  const { t, lang } = useI18n();
  const bar = positionBar(p.entry_price_usd, p.last_price_usd, p.stop_price_usd, p.tp_price_usd);
  const left = (new Date(p.time_stop_at).getTime() - now) / 1000;
  const pnl = toNumber(p.pnl_eur);
  const cost = toNumber(p.cost_eur);
  const pct = pnl !== null && cost ? (pnl / cost) * 100 : null;
  return (
    <article className="flex flex-col gap-4 rounded-lg bg-surface p-4 shadow-2">
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0 space-y-1.5">
          <div className="truncate text-base font-semibold">{p.symbol}</div>
          <ChainBadge chain={p.chain} />
        </div>
        <div className="flex flex-col items-end gap-1 text-right">
          <Delta value={pnl} size="md">
            {formatSignedEur(p.pnl_eur, lang, 4)}
            {pct !== null && <span className="font-normal opacity-80">({formatPct(pct, lang, 1)})</span>}
          </Delta>
          <span className="tabular text-xs text-muted">{t("cockpit.invested", { v: formatEur(p.cost_eur, lang) })}</span>
        </div>
      </header>
      <RangeBar p={p} />
      <p className="text-sm">
        {t("cockpit.now")} <span className="tabular font-semibold">{formatUsdPrice(p.last_price_usd, lang)}</span>
        {bar.state === "below_stop" && <span className="mt-1 block font-medium text-loss">{t("cockpit.belowStop")}</span>}
        {bar.state === "above_target" && <span className="mt-1 block font-medium text-gain">{t("cockpit.aboveTarget")}</span>}
      </p>
      <footer className="mt-auto flex flex-wrap items-center justify-between gap-2 text-xs text-muted">
        <span className="inline-flex items-center gap-1">
          <Icon name="clock" className="h-4 w-4" />
          {t("cockpit.timeStop")}: <span className="tabular font-medium text-text">{left <= 0 ? t("cockpit.timeStopDue") : formatDuration(left, lang)}</span>
        </span>
        {p.url && (
          <a className="inline-flex min-h-11 items-center gap-1 font-semibold text-accent hover:underline" href={p.url} target="_blank" rel="noopener noreferrer">
            {t("cockpit.chart")}
            <Icon name="external" className="h-3.5 w-3.5" />
          </a>
        )}
      </footer>
    </article>
  );
}

// ------------------------------------------------------------------- activity
export type { FeedItem } from "../services/activity";

const FEED_ICON: Record<string, { icon: IconName; tone: string }> = {
  trade: { icon: "buy", tone: "bg-gain-container text-on-gain-container" },
  decision: { icon: "reject", tone: "bg-accent-container text-on-accent-container" },
  warning: { icon: "warning", tone: "bg-warn-container text-on-warn-container" },
  error: { icon: "alert", tone: "bg-loss-container text-on-loss-container" },
  watch: { icon: "eye", tone: "bg-info-container text-on-info-container" },
};
const FEED_DEFAULT = { icon: "dot" as IconName, tone: "bg-surface2 text-muted" };
const SUBJECTS_SHOWN = 3;

/** Timeline with one symbol per kind; repeated consecutive messages are merged. */
export function ActivityFeed({ items }: { items: FeedItem[] }) {
  const { t, pick, lang } = useI18n();
  const [filter, setFilter] = useState<FeedFilter>("all");
  if (items.length === 0) return <Empty />;
  const counts = { all: items.length, trades: 0, rejections: 0, system: 0 };
  for (const item of items) counts[feedCategory(item.level)] += 1;
  const shown = filter === "all" ? items : items.filter((i) => feedCategory(i.level) === filter);
  const groups = groupFeed(shown, pick);
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("cockpit.feed.filterLabel")}>
        {FEED_FILTERS.map((f) => (
          <Chip key={f} selected={filter === f} onClick={() => setFilter(f)} count={counts[f]}>
            {t(`cockpit.feed.filters.${f}`)}
          </Chip>
        ))}
      </div>
      {groups.length === 0 ? (
        <p className="py-4 text-sm text-muted">{t("cockpit.feed.emptyFilter")}</p>
      ) : (
        <ol className="relative max-h-[28rem] space-y-1 overflow-y-auto pr-1">
          {groups.map((g) => {
            const kind = FEED_ICON[g.level] ?? FEED_DEFAULT;
            const extra = g.subjects.length - SUBJECTS_SHOWN;
            return (
              <li key={g.id} className="flex gap-3 rounded-md py-2">
                <span className={`mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full ${kind.tone}`} aria-hidden="true">
                  <Icon name={kind.icon} className="h-4 w-4" />
                </span>
                <div className="min-w-0 flex-1 text-sm">
                  <p className="break-words">{groupText(g)}</p>
                  {g.subjects.length > 1 && (
                    <p className="mt-0.5 truncate text-xs text-muted">
                      {g.subjects.slice(0, SUBJECTS_SHOWN).join(", ")}
                      {extra > 0 && ` ${t("cockpit.feed.more", { n: extra })}`}
                    </p>
                  )}
                  <p className="tabular mt-0.5 text-xs text-muted">
                    <time dateTime={g.newest}>{formatTime(g.newest, lang)}</time>
                    {g.count > 1 && <span> · {t("cockpit.feed.repeat", { n: g.count, m: groupSpanMinutes(g) })}</span>}
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}

// ----------------------------------------------------------------- header bits
const STATE_DOT = { ok: "bg-gain", degraded: "bg-warn", down: "bg-loss", unknown: "bg-muted" } as const;
const STATE_ICON: Record<SourceStatus["state"], IconName> = { ok: "check", degraded: "warning", down: "alert", unknown: "dot" };

/** Data sources with a latency dot; the state is also given as symbol and text (tooltip + screen reader). */
export function SourceChips({ sources }: { sources: SourceStatus[] }) {
  const { pick, t } = useI18n();
  return (
    <ul className="grid grid-cols-1 gap-x-6 gap-y-1 sm:grid-cols-2 xl:grid-cols-3" aria-label={t("cockpit.sources")}>
      {sources.map((s) => {
        const state = `${pick(s.state_text)}${s.last_error ? ` – ${pick(s.last_error)}` : ""}`;
        return (
          <li key={s.name} title={state} className="flex min-h-9 items-center justify-between gap-3 border-b border-line text-sm">
            <span className="flex min-w-0 items-center gap-2">
              <span className={`h-2 w-2 shrink-0 rounded-full ${STATE_DOT[s.state]}`} aria-hidden="true" />
              <span className="truncate">{pick(s.label)}</span>
            </span>
            <span className="tabular inline-flex shrink-0 items-center gap-1 text-xs text-muted">
              {s.state !== "ok" && <Icon name={STATE_ICON[s.state]} className="h-3.5 w-3.5" />}
              {s.latency_ms !== null ? `${s.latency_ms} ms` : pick(s.state_text)}
              <span className="sr-only">– {state}</span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}

export function LoopList({ loops, now }: { loops: LoopInfo[]; now: number }) {
  const { t, lang } = useI18n();
  const shown = loops.filter((l) => l.name !== "maintenance");
  return (
    <ul className="grid grid-cols-2 gap-x-6 gap-y-1 text-xs sm:grid-cols-3">
      {shown.map((l) => {
        const ago = secondsSince(l.last_ok_at, now);
        const late = ago !== null && ago > Math.max(60, l.interval_s * 3);
        return (
          <li key={l.name} className="flex justify-between gap-2">
            <span className="text-muted">{t(`cockpit.loop.${l.name}`)}</span>
            <span className={`tabular inline-flex items-center gap-1 ${late ? "font-semibold text-warn" : ""}`}>
              {late && <Icon name="warning" className="h-3.5 w-3.5" />}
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

const LIGHT_TONE = {
  green: "bg-gain-container text-on-gain-container",
  yellow: "bg-warn-container text-on-warn-container",
  red: "bg-loss-container text-on-loss-container",
  blue: "bg-info-container text-on-info-container",
} as const;
const LIGHT_ICON: Record<SystemLight["color"], IconName> = { green: "check", yellow: "warning", red: "alert", blue: "clock" };

/** Status in one line; sources, loops and further messages expand below. */
export function StatusPanel({ data, now }: { data: SourcesResponse; now: number }) {
  const { t, pick, lang } = useI18n();
  const system = data.system;
  const [open, setOpen] = useState(system.color === "yellow" || system.color === "red");
  return (
    <section className="rounded-lg bg-surface shadow-2" aria-labelledby="status-title">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-3 p-4 sm:px-5">
        <span className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full ${LIGHT_TONE[system.color]}`} aria-hidden="true">
          <Icon name={LIGHT_ICON[system.color]} className="h-5 w-5" strokeWidth={2.2} />
        </span>
        <div className="min-w-[12rem] flex-1" role="status">
          <h2 id="status-title" className="text-sm font-semibold">
            {t("status.title")}: {t(`status.${system.color}`)}
          </h2>
          <p className="text-sm text-muted">{pick(system.reason)}</p>
        </div>
        <dl className="tabular flex items-center gap-2 text-xs text-muted">
          <dt>{t("cockpit.uptime")}</dt>
          <dd className="font-semibold text-text">{formatDuration(data.uptime_s, lang)}</dd>
        </dl>
        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-controls="status-details"
          className="inline-flex min-h-11 items-center gap-1 rounded-full px-3 text-sm font-semibold text-accent hover:bg-accent-container"
        >
          {open ? t("cockpit.statusDetailsHide") : t("cockpit.statusDetails")}
          <Icon name="chevronDown" className={`h-4 w-4 transition-transform duration-200 ${open ? "rotate-180" : ""}`} />
        </button>
      </div>
      <Collapse open={open} id="status-details">
        <div className="space-y-5 border-t border-line px-4 pt-4 pb-5 sm:px-5">
          <ChainChips system={system} />
          <MessageStack system={system} />
          <div>
            <h3 className="mb-2 flex items-center gap-1 text-xs font-semibold text-muted">
              {t("cockpit.sources")} <Info term="latency" />
            </h3>
            <SourceChips sources={data.sources} />
          </div>
          <div>
            <h3 className="mb-2 text-xs font-semibold text-muted">{t("cockpit.loops")}</h3>
            <LoopList loops={data.loops} now={now} />
          </div>
        </div>
      </Collapse>
    </section>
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
    <section className="rounded-lg bg-info-container p-4 text-on-info-container sm:p-5" aria-labelledby="warmup-title">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 id="warmup-title" className="flex items-center gap-1 font-semibold">
            {t("cockpit.warmup.title")} <Info term="warmup" />
          </h2>
          <p className="mt-1 max-w-[70ch] text-sm">{t("cockpit.warmup.intro")}</p>
        </div>
        <button type="button" className="min-h-11 rounded-full px-3 text-sm font-semibold hover:bg-[color-mix(in_oklab,currentColor_10%,transparent)]" onClick={onDismiss}>
          {t("cockpit.warmup.dismiss")}
        </button>
      </header>
      <ol className="mt-4 grid gap-2 sm:grid-cols-2">
        {items.map((item) => (
          <li key={item.key} className="flex items-center gap-2 text-sm">
            <span
              className={`inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-full ${item.done ? "bg-gain text-bg" : "border-2 border-current opacity-60"}`}
              aria-hidden="true"
            >
              {item.done && <Icon name="check" className="h-4 w-4" strokeWidth={2.6} />}
            </span>
            <span className={item.done ? "" : "opacity-80"}>{t(`cockpit.check.${item.key}`)}</span>
            <span className="sr-only">{item.done ? t("cockpit.done") : t("cockpit.open")}</span>
          </li>
        ))}
      </ol>
      {selftest.length > 0 && (
        <p className="mt-3 text-xs opacity-80">
          {t("cockpit.warmup.selftest")}{" "}
          {selftest.map(([name, r]) => `${name} ${r.ok ? "✓" : "✗"}`).join(" · ")}
        </p>
      )}
      <p className="mt-3 text-sm">{t("cockpit.warmup.expectation", { first: SIMULATED_FIRST_WATCH_MIN })}</p>
      <ul className="mt-3 space-y-1 text-xs opacity-90">
        {input.demoKeySet === false && <li>• {t("cockpit.warmup.demoKey")}</li>}
        {input.https === false && <li>• {t("cockpit.warmup.https")}</li>}
      </ul>
    </section>
  );
}
