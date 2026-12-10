import { useMemo, useState } from "react";
import { Icon, type IconName } from "../components/icons";
import {
  Badge,
  Button,
  Card,
  ChainBadge,
  Chip,
  Empty,
  LoadState,
  PageHeader,
  Stat,
} from "../components/ui";
import { useI18n } from "../i18n";
import { formatTime, formatUsdCompact, shortAddress } from "../services/format";
import { useApi } from "../services/hooks";
import type { AgentInfo, AgentsResponse } from "../services/types";

const STATUS: Record<
  AgentInfo["status"],
  {
    tone: "success" | "accent" | "muted" | "danger" | "amber";
    icon: IconName;
    dot: string;
  }
> = {
  idle: { tone: "success", icon: "check", dot: "bg-gain" },
  working: { tone: "accent", icon: "activity", dot: "bg-accent" },
  waiting: { tone: "muted", icon: "clock", dot: "bg-muted" },
  error: { tone: "danger", icon: "alert", dot: "bg-loss" },
  stopped: { tone: "amber", icon: "power", dot: "bg-warn" },
};
const TOKEN_TONE: Record<
  string,
  "accent" | "amber" | "success" | "danger" | "muted"
> = {
  new: "muted",
  watch: "accent",
  rejected: "danger",
  retry: "amber",
  expired: "muted",
  traded: "success",
};
/** Long lists are shown in pages: the token list alone reached 8,400 px before v1.3. */
const PAGE = 20;

export function AgentsPage() {
  const { t, lang, pick } = useI18n();
  const { data, error, loading, reload } = useApi<AgentsResponse>(
    "/api/agents",
    { refreshMs: 15_000, events: ["agent", "token"] },
  );
  const [filter, setFilter] = useState<string>("all");
  const [limit, setLimit] = useState(PAGE);
  const [decisionLimit, setDecisionLimit] = useState(PAGE);
  const allTokens = useMemo(() => data?.tokens ?? [], [data]);
  const tokenCounts = useMemo(() => {
    const c: Record<string, number> = { all: allTokens.length };
    for (const tok of allTokens) c[tok.status] = (c[tok.status] ?? 0) + 1;
    return c;
  }, [allTokens]);
  if (!data)
    return <LoadState loading={loading} error={error} onRetry={reload} />;
  const counts = data.counts_24h;
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const tokens = allTokens.filter(
    (tok) => filter === "all" || tok.status === filter,
  );
  const filters = [
    "all",
    ...Object.keys(TOKEN_TONE).filter((s) => tokenCounts[s]),
  ];
  const decisions = data.decisions;
  return (
    <div className="space-y-6">
      <PageHeader title={t("agents.title")} intro={t("agents.intro")} />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {data.agents.map((a) => {
          const s = STATUS[a.status] ?? STATUS.waiting;
          return (
            <Card key={a.name} as="article">
              <header className="flex items-center justify-between gap-2">
                <h2 className="flex items-center gap-2 text-base font-semibold">
                  <span
                    className={`h-2.5 w-2.5 rounded-full ${s.dot} ${a.status === "working" ? "animate-pulse motion-reduce:animate-none" : ""}`}
                    aria-hidden="true"
                  />
                  {a.name}
                </h2>
                <Badge tone={s.tone} icon={s.icon}>
                  {t(`agents.status.${a.status}`)}
                </Badge>
              </header>
              <p className="mt-1.5 text-xs leading-relaxed text-muted">
                {t(`agents.desc.${a.name}`)}
              </p>
              <p className="mt-3 text-sm">{pick(a.task)}</p>
              <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                <span>
                  {t("agents.processed")}:{" "}
                  <span className="tabular font-medium text-text">
                    {a.processed}
                  </span>
                </span>
                <span className="inline-flex items-center gap-1">
                  <Icon name="clock" className="h-3.5 w-3.5" />
                  {t("agents.updated")}{" "}
                  <time dateTime={a.updated_at}>
                    {formatTime(a.updated_at, lang)}
                  </time>
                </span>
              </p>
            </Card>
          );
        })}
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Stat label={`${t("agents.found")} (24\u00a0h)`} value={total || "–"} />
        <Stat
          label={t("agents.watching")}
          value={(counts.watch ?? 0) + (counts.traded ?? 0) || "–"}
        />
        <Stat
          label={t("agents.rejectedCount")}
          value={counts.rejected || "–"}
        />
      </div>

      <Card title={t("agents.tokens")}>
        <div
          className="mb-3 flex flex-wrap gap-2"
          role="group"
          aria-label={t("agents.filter")}
        >
          {filters.map((s) => (
            <Chip
              key={s}
              selected={filter === s}
              count={tokenCounts[s] ?? 0}
              onClick={() => {
                setFilter(s);
                setLimit(PAGE);
              }}
            >
              {s === "all" ? t("logs.all") : t(`agents.tokenStatus.${s}`)}
            </Chip>
          ))}
        </div>
        {tokens.length === 0 ? (
          <Empty />
        ) : (
          <>
            <ul className="divide-y divide-line">
              {tokens.slice(0, limit).map((tok) => (
                <li
                  key={`${tok.chain}:${tok.address}`}
                  className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-3 gap-y-1 py-2.5 sm:flex sm:gap-4"
                >
                  <div className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1 sm:w-[26rem] sm:flex-nowrap">
                    <ChainBadge chain={tok.chain} />
                    <span className="min-w-0 truncate font-medium sm:w-28">
                      {tok.symbol || shortAddress(tok.address)}
                    </span>
                    <Badge tone={TOKEN_TONE[tok.status] ?? "muted"}>
                      {t(`agents.tokenStatus.${tok.status}`)}
                    </Badge>
                    {tok.score !== null && (
                      <span className="tabular text-xs text-muted">
                        Score {tok.score}
                      </span>
                    )}
                  </div>
                  {tok.url ? (
                    <a
                      className="row-span-2 inline-flex min-h-11 items-center gap-1 text-xs font-medium text-accent hover:underline sm:order-last sm:min-h-0"
                      href={tok.url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      DexScreener
                      <Icon name="external" className="h-3.5 w-3.5" />
                    </a>
                  ) : (
                    <span className="row-span-2" />
                  )}
                  <div className="col-start-1 min-w-0 text-xs text-muted sm:flex-1">
                    {tok.reason
                      ? pick(tok.reason)
                      : formatUsdCompact(tok.liquidity_usd, lang)}
                  </div>
                </li>
              ))}
            </ul>
            <MoreButton
              shown={Math.min(limit, tokens.length)}
              total={tokens.length}
              onMore={() => setLimit((l) => l + PAGE)}
            />
          </>
        )}
      </Card>

      <Card title={t("agents.decisions")}>
        {decisions.length === 0 ? (
          <Empty />
        ) : (
          <>
            <ol className="divide-y divide-line text-sm">
              {decisions.slice(0, decisionLimit).map((d, i) => (
                <li
                  key={i}
                  className="flex flex-col gap-1 py-2.5 sm:flex-row sm:items-center sm:gap-3"
                >
                  <time
                    dateTime={d.ts}
                    className="tabular shrink-0 text-xs text-muted sm:w-16"
                  >
                    {formatTime(d.ts, lang)}
                  </time>
                  <span className="shrink-0 text-xs font-semibold sm:w-20">
                    {d.agent}
                  </span>
                  <span className="shrink-0">
                    <ChainBadge chain={d.chain} />
                  </span>
                  <span className="text-muted">{pick(d.reason)}</span>
                </li>
              ))}
            </ol>
            <MoreButton
              shown={Math.min(decisionLimit, decisions.length)}
              total={decisions.length}
              onMore={() => setDecisionLimit((l) => l + PAGE)}
            />
          </>
        )}
      </Card>
    </div>
  );
}

function MoreButton({
  shown,
  total,
  onMore,
}: {
  shown: number;
  total: number;
  onMore: () => void;
}) {
  const { t } = useI18n();
  if (shown >= total) return null;
  return (
    <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-3">
      <span className="tabular text-xs text-muted">
        {t("app.shownOf", { shown, total })}
      </span>
      <Button variant="tonal" onClick={onMore}>
        {t("app.showMore")}
      </Button>
    </div>
  );
}
