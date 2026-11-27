import { Badge, Card, ChainBadge, Info, LoadState, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";
import { formatEur, formatNumber, formatSignedEur, formatUsdCompact, formatUsdPrice, pnlClass, toNumber } from "../services/format";
import { useApi } from "../services/hooks";
import type { ChainStats } from "../services/types";

function leader(chains: Record<string, ChainStats>, score: (c: ChainStats) => number | null, lowest = false): string | null {
  let best: string | null = null;
  let bestValue: number | null = null;
  for (const [name, stats] of Object.entries(chains)) {
    const v = score(stats);
    if (v === null || v === 0) continue;
    if (bestValue === null || (lowest ? v < bestValue : v > bestValue)) {
      best = name;
      bestValue = v;
    }
  }
  return best;
}

export function ChainsPage() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useApi<{ chains: Record<string, ChainStats>; names: Record<string, string> }>("/api/chains", {
    refreshMs: 60_000,
    events: ["trade"],
  });
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;
  const chains = data.chains;
  const most = leader(chains, (c) => c.interesting_24h);
  const cheapest = leader(chains, (c) => toNumber(c.network_fee_usd), true);
  const deepest = leader(chains, (c) => toNumber(c.median_liquidity_usd));
  return (
    <div className="space-y-5">
      <PageHeader title={t("chains.title")} intro={t("chains.intro")} />
      <div className="grid gap-4 lg:grid-cols-3">
        {Object.entries(chains).map(([name, c]) => (
          <Card key={name}>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <span className="text-lg font-semibold">
                <ChainBadge chain={name} />
              </span>
              <div className="flex flex-wrap gap-1">
                {most === name && <Badge tone="accent">{t("chains.most")}</Badge>}
                {cheapest === name && <Badge tone="success">{t("chains.cheapest")}</Badge>}
                {deepest === name && <Badge tone="amber">{t("chains.deepest")}</Badge>}
              </div>
            </div>
            <dl className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-2 text-sm">
              <dt className="text-muted">{t("chains.found")}</dt>
              <dd className="tabular text-right">{c.found_24h || "–"}</dd>
              <dt className="text-muted">{t("chains.accepted")}</dt>
              <dd className="tabular text-right">{c.accepted_24h || "–"}</dd>
              <dt className="text-muted">{t("chains.rejected")}</dt>
              <dd className="tabular text-right">{c.rejected_24h || "–"}</dd>
              <dt className="text-muted">{t("chains.interesting")}</dt>
              <dd className="tabular text-right">{c.interesting_24h || "–"}</dd>
              <dt className="flex items-center gap-1 text-muted">
                {t("chains.liquidity")} <Info term="liquidity" />
              </dt>
              <dd className="tabular text-right">{formatUsdCompact(c.median_liquidity_usd, lang)}</dd>
              <dt className="flex items-center gap-1 text-muted">
                {t("chains.fee")} <Info term="network_fee" />
              </dt>
              <dd className="tabular text-right">{formatUsdPrice(c.network_fee_usd, lang)}</dd>
              <dt className="text-muted">{t("chains.costRejected")}</dt>
              <dd className="tabular text-right">{c.rejected_for_costs_24h || "–"}</dd>
              <dt className="text-muted">{t("chains.trades")}</dt>
              <dd className="tabular text-right">{c.metrics.trades || "–"}</dd>
              <dt className="text-muted">{t("chains.pnl")}</dt>
              <dd className={`tabular text-right ${pnlClass(c.metrics.net_pnl_eur)}`}>{c.metrics.trades ? formatSignedEur(c.metrics.net_pnl_eur, lang, 4) : "–"}</dd>
              <dt className="text-muted">{t("overview.winRate")}</dt>
              <dd className="tabular text-right">{c.metrics.win_rate_pct ? `${formatNumber(c.metrics.win_rate_pct, lang, 1)} %` : "–"}</dd>
              <dt className="text-muted">{t("chains.avgCost")}</dt>
              <dd className="tabular text-right">{formatEur(c.avg_cost_per_trade_eur, lang, 4)}</dd>
              <dt className="text-muted">{t("chains.best")}</dt>
              <dd className="text-right">{c.best_strategy ?? "–"}</dd>
            </dl>
          </Card>
        ))}
      </div>
    </div>
  );
}
