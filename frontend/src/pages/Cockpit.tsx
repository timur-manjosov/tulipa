/** Cockpit (v1.3): the start page after login – status, capital, key figures, open positions,
 * funnel and live activity. Reference page of the design (docs/DESIGN.md). */
import { useCallback, useEffect, useState } from "react";
import { ActivityFeed, PositionCard, StatusPanel, useNow, WarmupPanel, type ChecklistInput, type FeedItem, FunnelView } from "../components/cockpit";
import { CockpitViews } from "../components/Layout";
import { LazyEquityChart as EquityChart } from "../components/LazyEquityChart";
import { ProfileReminder } from "../components/profile";
import { Card, Delta, EmptyState, Info, LoadState, PageHeader, Stat, Tabs } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatEur, formatPct, formatSignedEur, pnlClass, toNumber } from "../services/format";
import { useApi, type ApiState } from "../services/hooks";
import { useLiveEvent } from "../services/live";
import type { EquityRange, EquityResponse, Overview, Pipeline, Position, PublicInfo, SourcesResponse } from "../services/types";

const CHECKLIST_KEY = "tulipa.checklist.dismissed";
const FEED_MAX = 60;
const RANGES: readonly EquityRange[] = ["1d", "7d", "30d", "all"];
const WINDOWS = ["1h", "24h"] as const;

function readDismissed(): boolean {
  try {
    return localStorage.getItem(CHECKLIST_KEY) === "1";
  } catch {
    return false;
  }
}

interface LogRow {
  id: number;
  ts: string;
  level: string;
  message: { de: string; en: string };
}

export function RangeTabs({ value, onChange }: { value: EquityRange; onChange: (r: EquityRange) => void }) {
  const { t } = useI18n();
  return <Tabs value={value} options={RANGES} onChange={onChange} label={t("cockpit.range")} render={(r) => t(`cockpit.ranges.${r}`)} />;
}

const pctOf = (part: number | null, whole: number | null) => (part === null || !whole ? null : (part / whole) * 100);

/** The one main number: capital, its change since start and today, and the curve. */
function CapitalHero({ overview, equity, range, setRange }: { overview: Overview | null; equity: ApiState<EquityResponse>; range: EquityRange; setRange: (r: EquityRange) => void }) {
  const { t, lang } = useI18n();
  const total = toNumber(overview?.total_pnl_eur);
  const today = toNumber(overview?.day_pnl_eur);
  const capital = toNumber(overview?.equity_eur);
  const startCapital = toNumber(overview?.start_capital_eur);
  const dayStart = capital !== null && today !== null ? capital - today : null;
  return (
    <Card variant="hero" className="lg:p-7">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(16rem,22rem)_minmax(0,1fr)] lg:gap-10">
        <div className="flex flex-col justify-between gap-5">
          <div>
            <p className="flex items-center gap-1.5 text-sm text-muted">
              {t("cockpit.hero.capital")} · {t("cockpit.hero.virtual")} <Info term="equity" />
            </p>
            <p className="tabular mt-2 text-display font-semibold">{overview ? formatEur(overview.equity_eur, lang) : "–"}</p>
            {overview && <p className="tabular mt-1 text-sm text-muted">{t("cockpit.hero.start", { v: formatEur(overview.start_capital_eur, lang) })}</p>}
          </div>
          {overview && (
            <dl className="flex flex-wrap gap-x-6 gap-y-3">
              <div>
                <dt className="mb-1 text-xs text-muted">{t("cockpit.hero.sinceStart")}</dt>
                <dd>
                  <Delta value={total} size="md">
                    {formatSignedEur(overview.total_pnl_eur, lang, 2)} <span className="font-normal opacity-80">({formatPct(pctOf(total, startCapital), lang, 2, true)})</span>
                  </Delta>
                </dd>
              </div>
              <div>
                <dt className="mb-1 text-xs text-muted">{t("cockpit.hero.today")}</dt>
                <dd>
                  <Delta value={today} size="md">
                    {formatSignedEur(overview.day_pnl_eur, lang, 2)} <span className="font-normal opacity-80">({formatPct(pctOf(today, dayStart), lang, 2, true)})</span>
                  </Delta>
                </dd>
              </div>
            </dl>
          )}
        </div>
        <div className="min-w-0">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-base font-semibold">{t("overview.equityCurve")}</h2>
            <RangeTabs value={range} onChange={setRange} />
          </div>
          {equity.data ? (
            <>
              <EquityChart points={equity.data.points} start={equity.data.start_capital_eur} height="h-52 sm:h-64" />
              <p className="mt-2 text-xs text-muted">{t("cockpit.drawdownAll", { v: formatPct(equity.data.max_drawdown_pct, lang, 2) })}</p>
            </>
          ) : (
            <LoadState loading={equity.loading} error={equity.error} onRetry={equity.reload} />
          )}
        </div>
      </div>
    </Card>
  );
}

/** Four key figures with small curves where there is data – never sample values. */
function KpiTiles({ overview, positions, equity }: { overview: Overview; positions: Position[]; equity: EquityResponse | null }) {
  const { t, lang } = useI18n();
  const m = overview.metrics;
  const invested = positions.reduce((sum, p) => sum + (toNumber(p.cost_eur) ?? 0), 0);
  const curve = (equity?.points ?? []).map((p) => toNumber(p.equity_eur)).filter((v): v is number => v !== null);
  const dayCut = Date.now() - 86_400_000;
  const dayCurve = overview.equity_curve
    .filter((p) => new Date(p.ts).getTime() >= dayCut)
    .map((p) => toNumber(p.equity_eur))
    .filter((v): v is number => v !== null);
  const today = toNumber(overview.day_pnl_eur);
  const total = toNumber(overview.total_pnl_eur);
  const tone = (v: number | null) => (v === null || v === 0 ? "accent" : v > 0 ? "gain" : "loss");
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <Stat
        label={t("cockpit.kpi.open")}
        value={overview.open_positions}
        sub={invested > 0 ? t("cockpit.kpi.openSub", { v: formatEur(invested, lang) }) : t("cockpit.kpi.openNone")}
      />
      <Stat
        label={t("cockpit.kpi.today")}
        value={<span className={pnlClass(overview.day_pnl_eur)}>{formatSignedEur(overview.day_pnl_eur, lang, 2)}</span>}
        delta={today !== null && today !== 0 ? <Delta value={today}>{formatPct(pctOf(today, (toNumber(overview.equity_eur) ?? 0) - today), lang, 2, true)}</Delta> : undefined}
        spark={dayCurve.length > 1 ? dayCurve : undefined}
        sparkTone={tone(today)}
      />
      <Stat
        label={t("cockpit.kpi.total")}
        value={<span className={pnlClass(overview.total_pnl_eur)}>{formatSignedEur(overview.total_pnl_eur, lang, 2)}</span>}
        delta={total !== null && total !== 0 ? <Delta value={total}>{formatPct(pctOf(total, toNumber(overview.start_capital_eur)), lang, 2, true)}</Delta> : undefined}
        sub={t("cockpit.kpi.totalSub", { v: formatSignedEur(overview.net_profit_eur, lang, 2) })}
        spark={curve.length > 1 ? curve : undefined}
        sparkTone={tone(total)}
      />
      <Stat
        label={t("cockpit.kpi.hitRate")}
        info="hit_rate"
        value={m.trades > 0 ? formatPct(m.win_rate_pct, lang, 0) : "–"}
        sub={m.trades > 0 ? t("cockpit.kpi.hitRateSub", { wins: m.wins, trades: m.trades }) : t("cockpit.kpi.hitRateEmpty")}
      />
    </div>
  );
}

export function CockpitPage() {
  const { t } = useI18n();
  const now = useNow(1000);
  const [win, setWin] = useState<"1h" | "24h">("1h");
  const [range, setRange] = useState<EquityRange>("7d");
  const [dismissed, setDismissed] = useState(readDismissed);
  const [feed, setFeed] = useState<FeedItem[]>([]);

  const sources = useApi<SourcesResponse>("/api/sources", { refreshMs: 10_000, events: ["warning", "risk"] });
  const overview = useApi<Overview>("/api/overview", { refreshMs: 20_000, events: ["trade", "risk", "equity"] });
  const pipeline = useApi<Pipeline>("/api/pipeline", { refreshMs: 30_000, events: ["token", "trade"] });
  const positions = useApi<{ positions: Position[] }>("/api/positions?status=open", { refreshMs: 10_000, events: ["trade"] });
  const equity = useApi<EquityResponse>(`/api/equity?range=${range}`, { refreshMs: 60_000, events: ["trade", "equity"] });
  const info = useApi<PublicInfo>("/api/public/info", { refreshMs: 600_000 });
  const settings = useApi<{ coingecko_demo_key_set: boolean }>("/api/settings", { refreshMs: 600_000 });

  // Activity: the last log lines once, then live events.
  useEffect(() => {
    api
      .get<{ logs: LogRow[] }>(`/api/logs?limit=${FEED_MAX}`)
      .then((r) => setFeed(r.logs.map((l) => ({ id: `log-${l.id}`, ts: l.ts, level: l.level, text: l.message }))))
      .catch(() => undefined);
  }, []);
  const push = useCallback((item: FeedItem) => setFeed((items) => [item, ...items.filter((i) => i.id !== item.id)].slice(0, FEED_MAX)), []);
  useLiveEvent(["log", "token"], (event) => {
    const d = event.data;
    if (event.type === "log") {
      push({ id: `log-${String(d.id)}`, ts: String(d.ts), level: String(d.level), text: d.message as FeedItem["text"] });
    } else if (d.verdict === "accepted") {
      const chain = String(d.chain);
      push({
        id: `watch-${chain}-${String(d.address)}`,
        ts: new Date().toISOString(),
        level: "watch",
        text: { de: `Neu auf der Beobachtungsliste (${chain})`, en: `New on the watchlist (${chain})` },
      });
    }
  });

  if (!sources.data) return <LoadState loading={sources.loading} error={sources.error} onRetry={sources.reload} />;
  const system = sources.data.system;
  const day = pipeline.data?.windows["24h"];
  const checklist: ChecklistInput = {
    warmup: system.warmup,
    foundTokens: Boolean(day && day.funnel.found > 0),
    watchedTokens: Boolean((day && day.funnel.watched > 0) || (pipeline.data?.queue.watching ?? 0) > 0),
    demoKeySet: settings.data ? settings.data.coingecko_demo_key_set : null,
    https: info.data ? info.data.https : null,
  };
  const allDone = checklistItemsDone(checklist);
  const showChecklist = Boolean(system.warmup?.active) || (!dismissed && !allDone);
  const dismiss = () => {
    setDismissed(true);
    try {
      localStorage.setItem(CHECKLIST_KEY, "1");
    } catch {
      // storage unavailable – hidden for this visit only
    }
  };
  const open = positions.data?.positions ?? [];

  return (
    <div className="space-y-6">
      <PageHeader title={t("cockpit.title")} intro={t("cockpit.intro")}>
        <CockpitViews />
      </PageHeader>

      <StatusPanel data={sources.data} now={now} />

      {showChecklist && <WarmupPanel input={checklist} onDismiss={dismiss} />}

      <CapitalHero overview={overview.data} equity={equity} range={range} setRange={setRange} />

      {overview.data ? <KpiTiles overview={overview.data} positions={open} equity={equity.data} /> : <LoadState loading={overview.loading} error={overview.error} onRetry={overview.reload} />}

      <ProfileReminder />

      <section aria-labelledby="positions-title">
        <h2 id="positions-title" className="mb-3 text-title font-semibold">
          {t("cockpit.positions")} <span className="tabular text-muted">({open.length})</span>
        </h2>
        {open.length === 0 ? (
          <Card variant="flat">
            <EmptyState>{t("cockpit.noPositions")}</EmptyState>
          </Card>
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {open.map((p) => (
              <PositionCard key={p.id} p={p} now={now} />
            ))}
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card
          title={
            <span className="inline-flex items-center gap-1">
              {t("cockpit.funnel")} <Info term="funnel" />
            </span>
          }
          action={<Tabs value={win} options={WINDOWS} onChange={setWin} label={t("cockpit.funnel")} render={(w) => t(`cockpit.windows.${w}`)} />}
        >
          {pipeline.data ? <FunnelView data={pipeline.data.windows[win]} /> : <LoadState loading={pipeline.loading} error={pipeline.error} onRetry={pipeline.reload} />}
        </Card>

        <Card title={t("cockpit.activity")}>
          <ActivityFeed items={feed} />
        </Card>
      </div>
    </div>
  );
}

function checklistItemsDone(input: ChecklistInput): boolean {
  const steps = input.warmup?.steps ?? [];
  return steps.every((s) => s.done) && input.foundTokens && input.watchedTokens;
}
