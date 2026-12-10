import type { ReactNode } from "react";
import { Badge, Card, Info, LoadState, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";
import {
  formatEur,
  formatNumber,
  formatSignedEur,
  formatUsdCompact,
  formatUsdPrice,
  pnlClass,
  toNumber,
} from "../services/format";
import { useApi } from "../services/hooks";
import type { ChainStats } from "../services/types";

const CHAIN_DOT: Record<string, string> = {
  solana: "bg-chain-solana",
  ethereum: "bg-chain-ethereum",
  base: "bg-chain-base",
};

function leader(
  chains: Record<string, ChainStats>,
  score: (c: ChainStats) => number | null,
  lowest = false,
): string | null {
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
  const { data, error, loading, reload } = useApi<{
    chains: Record<string, ChainStats>;
    names: Record<string, string>;
  }>("/api/chains", {
    refreshMs: 60_000,
    events: ["trade"],
  });
  if (!data)
    return <LoadState loading={loading} error={error} onRetry={reload} />;
  const chains = data.chains;
  const most = leader(chains, (c) => c.interesting_24h);
  const cheapest = leader(chains, (c) => toNumber(c.network_fee_usd), true);
  const deepest = leader(chains, (c) => toNumber(c.median_liquidity_usd));
  const row = (label: ReactNode, value: ReactNode, cls = "") => (
    <div className="flex items-baseline justify-between gap-3 border-b border-line py-2 last:border-b-0">
      <dt className="flex min-w-0 items-center gap-1 text-muted">{label}</dt>
      <dd className={`tabular text-right font-medium ${cls}`}>{value}</dd>
    </div>
  );
  return (
    <div className="space-y-6">
      <PageHeader title={t("chains.title")} intro={t("chains.intro")} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {Object.entries(chains).map(([name, c]) => (
          <Card key={name} as="article">
            <header className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-title flex items-center gap-2 font-semibold">
                <span
                  className={`h-3 w-3 rounded-full ${CHAIN_DOT[name] ?? "bg-muted"}`}
                  aria-hidden="true"
                />
                {data.names[name] ?? name}
              </h2>
            </header>
            {(most === name || cheapest === name || deepest === name) && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {most === name && (
                  <Badge tone="accent" icon="activity">
                    {t("chains.most")}
                  </Badge>
                )}
                {cheapest === name && (
                  <Badge tone="success">{t("chains.cheapest")}</Badge>
                )}
                {deepest === name && (
                  <Badge tone="info" icon="droplet">
                    {t("chains.deepest")}
                  </Badge>
                )}
              </div>
            )}
            <div className="mt-4 grid grid-cols-3 gap-2 rounded-md bg-surface2 p-3 text-center">
              {(
                [
                  [t("chains.found"), c.found_24h],
                  [t("chains.accepted"), c.accepted_24h],
                  [t("chains.rejected"), c.rejected_24h],
                ] as const
              ).map(([label, v]) => (
                <div key={label} className="min-w-0">
                  <div className="tabular text-title font-semibold">
                    {v || "–"}
                  </div>
                  <div className="mt-0.5 text-2xs leading-tight text-muted">
                    {label.replace(" h)", "\u00a0h)")}
                  </div>
                </div>
              ))}
            </div>
            <h3 className="mt-5 text-xs font-semibold text-muted">
              {t("chains.market")}
            </h3>
            <dl className="mt-1 text-sm">
              {row(t("chains.interesting"), c.interesting_24h || "–")}
              {row(
                <>
                  {t("chains.liquidity")} <Info term="liquidity" />
                </>,
                formatUsdCompact(c.median_liquidity_usd, lang),
              )}
              {row(
                <>
                  {t("chains.fee")} <Info term="network_fee" />
                </>,
                formatUsdPrice(c.network_fee_usd, lang),
              )}
              {row(t("chains.costRejected"), c.rejected_for_costs_24h || "–")}
            </dl>
            <h3 className="mt-5 text-xs font-semibold text-muted">
              {t("chains.results")}
            </h3>
            <dl className="mt-1 text-sm">
              {row(t("chains.trades"), c.metrics.trades || "–")}
              {row(
                t("chains.pnl"),
                c.metrics.trades
                  ? formatSignedEur(c.metrics.net_pnl_eur, lang, 4)
                  : "–",
                pnlClass(c.metrics.net_pnl_eur),
              )}
              {row(
                t("overview.winRate"),
                c.metrics.win_rate_pct
                  ? `${formatNumber(c.metrics.win_rate_pct, lang, 1)} %`
                  : "–",
              )}
              {row(
                t("chains.avgCost"),
                formatEur(c.avg_cost_per_trade_eur, lang, 4),
              )}
              {row(t("chains.best"), c.best_strategy ?? "–")}
            </dl>
          </Card>
        ))}
      </div>
    </div>
  );
}
