/** Cockpit (v1.1): the start page after login – status, funnel, open positions, live
 * activity and the equity curve on one screen. */
import { useCallback, useEffect, useState } from "react";
import { ActivityFeed, ChainChips, LoopList, PositionCard, SourceChips, useNow, WarmupPanel, type ChecklistInput, type FeedItem, FunnelView } from "../components/cockpit";
import { EquityChart } from "../components/EquityChart";
import { MessageStack, StatusLight } from "../components/status";
import { Badge, Card, Empty, Info, LoadState, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDuration, formatPct } from "../services/format";
import { useApi } from "../services/hooks";
import { useLiveEvent } from "../services/live";
import type { EquityRange, EquityResponse, Pipeline, Position, PublicInfo, SourcesResponse } from "../services/types";

const CHECKLIST_KEY = "tulipa.checklist.dismissed";
const FEED_MAX = 40;
const RANGES: EquityRange[] = ["1d", "7d", "30d", "all"];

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
  return (
    <div className="inline-flex rounded-xl border border-line bg-surface2 p-0.5 text-xs" role="tablist" aria-label={t("cockpit.range")}>
      {RANGES.map((r) => (
        <button
          key={r}
          type="button"
          role="tab"
          aria-selected={value === r}
          onClick={() => onChange(r)}
          className={`rounded-lg px-2.5 py-1 font-semibold ${value === r ? "bg-accent text-white" : "text-muted hover:text-text"}`}
        >
          {t(`cockpit.ranges.${r}`)}
        </button>
      ))}
    </div>
  );
}

export function CockpitPage() {
  const { t, lang } = useI18n();
  const now = useNow(1000);
  const [win, setWin] = useState<"1h" | "24h">("1h");
  const [range, setRange] = useState<EquityRange>("7d");
  const [dismissed, setDismissed] = useState(readDismissed);
  const [feed, setFeed] = useState<FeedItem[]>([]);

  const sources = useApi<SourcesResponse>("/api/sources", { refreshMs: 10_000, events: ["warning", "risk"] });
  const pipeline = useApi<Pipeline>("/api/pipeline", { refreshMs: 30_000, events: ["token", "trade"] });
  const positions = useApi<{ positions: Position[] }>("/api/positions?status=open", { refreshMs: 10_000, events: ["trade"] });
  const equity = useApi<EquityResponse>(`/api/equity?range=${range}`, { refreshMs: 60_000, events: ["trade", "equity"] });
  const info = useApi<PublicInfo>("/api/public/info", { refreshMs: 600_000 });
  const settings = useApi<{ coingecko_demo_key_set: boolean }>("/api/settings", { refreshMs: 600_000 });

  // Activity: the last log lines once, then live events.
  useEffect(() => {
    api
      .get<{ logs: LogRow[] }>("/api/logs?limit=20")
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
    <div className="space-y-5">
      <PageHeader title={t("cockpit.title")} intro={t("cockpit.intro")}>
        <Badge tone="success">{t("cockpit.paper")}</Badge>
      </PageHeader>

      <Card>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
          <div className="min-w-0">
            <StatusLight system={system} large />
            <MessageStack system={system} />
          </div>
          <dl className="grid shrink-0 grid-cols-2 gap-x-6 gap-y-1 text-sm">
            <dt className="text-muted">{t("cockpit.uptime")}</dt>
            <dd className="tabular text-right">{formatDuration(sources.data.uptime_s, lang)}</dd>
          </dl>
        </div>
        <div className="mt-4 space-y-3 border-t border-line pt-4">
          <ChainChips system={system} />
          <div>
            <h3 className="mb-2 flex items-center gap-1 text-xs font-semibold text-muted">
              {t("cockpit.sources")} <Info term="latency" />
            </h3>
            <SourceChips sources={sources.data.sources} />
          </div>
          <div>
            <h3 className="mb-2 text-xs font-semibold text-muted">{t("cockpit.loops")}</h3>
            <LoopList loops={sources.data.loops} now={now} />
          </div>
        </div>
      </Card>

      {showChecklist && <WarmupPanel input={checklist} onDismiss={dismiss} />}

      <div className="grid gap-4 xl:grid-cols-2">
        <Card
          title={
            <span className="inline-flex items-center gap-1">
              {t("cockpit.funnel")} <Info term="funnel" />
            </span>
          }
          action={
            <div className="inline-flex rounded-xl border border-line bg-surface2 p-0.5 text-xs" role="tablist">
              {(["1h", "24h"] as const).map((w) => (
                <button
                  key={w}
                  type="button"
                  role="tab"
                  aria-selected={win === w}
                  onClick={() => setWin(w)}
                  className={`rounded-lg px-2.5 py-1 font-semibold ${win === w ? "bg-accent text-white" : "text-muted hover:text-text"}`}
                >
                  {t(`cockpit.windows.${w}`)}
                </button>
              ))}
            </div>
          }
        >
          {pipeline.data ? <FunnelView data={pipeline.data.windows[win]} /> : <LoadState loading={pipeline.loading} error={pipeline.error} onRetry={pipeline.reload} />}
        </Card>

        <Card title={t("cockpit.activity")}>
          <ActivityFeed items={feed} />
        </Card>
      </div>

      <section aria-labelledby="positions-title">
        <h2 id="positions-title" className="mb-3 text-sm font-semibold tracking-wide text-muted uppercase">
          {t("cockpit.positions")} ({open.length})
        </h2>
        {open.length === 0 ? (
          <Card>
            <Empty>{t("cockpit.noPositions")}</Empty>
          </Card>
        ) : (
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {open.map((p) => (
              <PositionCard key={p.id} p={p} now={now} />
            ))}
          </div>
        )}
      </section>

      <Card title={t("overview.equityCurve")} action={<RangeTabs value={range} onChange={setRange} />}>
        {equity.data ? (
          <>
            <EquityChart points={equity.data.points} start={equity.data.start_capital_eur} />
            <p className="mt-2 text-xs text-muted">
              {t("cockpit.drawdownAll", { v: formatPct(equity.data.max_drawdown_pct, lang, 2) })}
            </p>
          </>
        ) : (
          <LoadState loading={equity.loading} error={equity.error} onRetry={equity.reload} />
        )}
      </Card>
    </div>
  );
}

function checklistItemsDone(input: ChecklistInput): boolean {
  const steps = input.warmup?.steps ?? [];
  return steps.every((s) => s.done) && input.foundTokens && input.watchedTokens;
}
