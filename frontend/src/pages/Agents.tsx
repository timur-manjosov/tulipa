import { useState } from "react";
import { Badge, Card, ChainBadge, Empty, LoadState, PageHeader, Stat } from "../components/ui";
import { useI18n } from "../i18n";
import { formatTime, formatUsdCompact, shortAddress } from "../services/format";
import { useApi } from "../services/hooks";
import type { AgentsResponse } from "../services/types";

const STATUS_TONE = { idle: "success", working: "accent", waiting: "muted", error: "danger", stopped: "amber" } as const;
const TOKEN_TONE: Record<string, "accent" | "amber" | "success" | "danger" | "muted"> = {
  new: "muted",
  watch: "accent",
  rejected: "danger",
  retry: "amber",
  expired: "muted",
  traded: "success",
};

export function AgentsPage() {
  const { t, lang, pick } = useI18n();
  const { data, error, loading, reload } = useApi<AgentsResponse>("/api/agents", { refreshMs: 15_000, events: ["agent", "token"] });
  const [filter, setFilter] = useState<string>("all");
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;
  const counts = data.counts_24h;
  const total = Object.values(counts).reduce((a, b) => a + b, 0);
  const tokens = data.tokens.filter((tok) => filter === "all" || tok.status === filter);
  return (
    <div className="space-y-5">
      <PageHeader title={t("agents.title")} intro={t("agents.intro")} />
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {data.agents.map((a) => (
          <Card key={a.name}>
            <div className="flex items-center justify-between">
              <span className="font-bold tracking-wide">{a.name}</span>
              <Badge tone={STATUS_TONE[a.status] ?? "muted"}>{t(`agents.status.${a.status}`)}</Badge>
            </div>
            <p className="mt-1 text-xs text-muted">{t(`agents.desc.${a.name}`)}</p>
            <p className="mt-3 text-sm">{pick(a.task)}</p>
            <p className="mt-2 text-xs text-muted">
              {t("agents.processed")}: <span className="tabular">{a.processed}</span> · {t("agents.updated")} {formatTime(a.updated_at, lang)}
            </p>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Stat label={`${t("agents.found")} (24 h)`} value={total || "–"} />
        <Stat label={t("agents.watching")} value={(counts.watch ?? 0) + (counts.traded ?? 0) || "–"} />
        <Stat label={t("agents.rejectedCount")} value={counts.rejected || "–"} />
      </div>

      <Card
        title={t("agents.tokens")}
        action={
          <select
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="rounded-sm border border-line bg-surface2 px-2 py-1 text-xs"
            aria-label="Filter"
          >
            <option value="all">{t("logs.all")}</option>
            {Object.keys(TOKEN_TONE).map((s) => (
              <option key={s} value={s}>
                {t(`agents.tokenStatus.${s}`)}
              </option>
            ))}
          </select>
        }
      >
        {tokens.length === 0 ? (
          <Empty />
        ) : (
          <ul className="divide-y divide-line/60">
            {tokens.map((tok) => (
              <li key={`${tok.chain}:${tok.address}`} className="flex flex-col gap-1 py-2.5 sm:flex-row sm:items-center sm:gap-4">
                <div className="flex min-w-0 items-center gap-3 sm:w-64">
                  <ChainBadge chain={tok.chain} />
                  <span className="truncate font-medium">{tok.symbol || shortAddress(tok.address)}</span>
                </div>
                <div className="flex items-center gap-2 sm:w-40">
                  <Badge tone={TOKEN_TONE[tok.status] ?? "muted"}>{t(`agents.tokenStatus.${tok.status}`)}</Badge>
                  {tok.score !== null && <span className="tabular text-xs text-muted">Score {tok.score}</span>}
                </div>
                <div className="min-w-0 flex-1 text-xs text-muted">
                  {tok.reason ? pick(tok.reason) : formatUsdCompact(tok.liquidity_usd, lang)}
                </div>
                {tok.url && (
                  <a className="text-xs text-accent hover:underline" href={tok.url} target="_blank" rel="noopener noreferrer">
                    DexScreener ↗
                  </a>
                )}
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title={t("agents.decisions")}>
        {data.decisions.length === 0 ? (
          <Empty />
        ) : (
          <ul className="space-y-2 text-sm">
            {data.decisions.map((d, i) => (
              <li key={i} className="flex flex-col gap-0.5 sm:flex-row sm:gap-3">
                <span className="tabular shrink-0 text-xs text-muted sm:w-20">{formatTime(d.ts, lang)}</span>
                <span className="shrink-0 text-xs font-semibold sm:w-16">{d.agent}</span>
                <ChainBadge chain={d.chain} />
                <span className="text-muted">{pick(d.reason)}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </div>
  );
}
