import { CockpitViews } from "../components/Layout";
import { LazyEquityChart as EquityChart } from "../components/LazyEquityChart";
import { StatusLight } from "../components/status";
import { Card, LoadState, PageHeader, ProgressRing, Stat } from "../components/ui";
import { useI18n } from "../i18n";
import { formatEur, formatNumber, formatPct, formatSignedEur, pnlClass } from "../services/format";
import { useApi } from "../services/hooks";
import type { Overview } from "../services/types";

export function OverviewPage() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useApi<Overview>("/api/overview", {
    refreshMs: 20_000,
    events: ["trade", "risk", "equity", "warning"],
  });
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;
  const m = data.metrics;
  const tp = data.test_phase;
  const day = Math.min(tp.day, tp.total_days);
  const details: [string, string][] = [
    [t("overview.trades"), String(m.trades)],
    [t("overview.openPositions"), String(data.open_positions)],
    [t("overview.avgWin"), formatEur(m.avg_win_eur, lang, 4)],
    [t("overview.avgLoss"), formatEur(m.avg_loss_eur, lang, 4)],
    [t("overview.avgHold"), m.avg_hold_minutes ? t("overview.minutes", { n: formatNumber(m.avg_hold_minutes, lang) }) : "–"],
    [t("overview.fees"), m.trades ? formatEur(m.fees_eur, lang, 4) : "–"],
    [t("overview.slippage"), m.trades ? formatEur(m.slippage_eur, lang, 4) : "–"],
  ];
  return (
    <div className="space-y-6">
      <PageHeader title={t("nav.metrics")}>
        <CockpitViews />
      </PageHeader>
      <Card variant="flat">
        <StatusLight system={data.system} large />
      </Card>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={t("overview.startCapital")} value={formatEur(data.start_capital_eur, lang)} />
        <Stat label={t("overview.equity")} value={formatEur(data.equity_eur, lang)} info="equity" />
        <Stat label={t("overview.totalPnl")} value={formatSignedEur(data.total_pnl_eur, lang, 4)} valueClass={pnlClass(data.total_pnl_eur)} />
        <Stat label={t("overview.dayPnl")} value={formatSignedEur(data.day_pnl_eur, lang, 4)} valueClass={pnlClass(data.day_pnl_eur)} />
      </div>

      <Card title={t("overview.equityCurve")}>
        <EquityChart points={data.equity_curve} start={data.start_capital_eur} />
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,20rem)_minmax(0,1fr)]">
        <Card title={t("overview.testPhase", { days: tp.total_days })}>
          <div className="flex flex-col items-center gap-4 py-2">
            <ProgressRing percent={tp.percent} label={t("overview.day", { day, total: tp.total_days })}>
              <div>
                <div className="tabular text-headline font-semibold">{tp.percent} %</div>
                <div className="text-xs text-muted">{t("overview.day", { day, total: tp.total_days })}</div>
              </div>
            </ProgressRing>
            {tp.finished && <p className="text-center text-sm text-gain">{t("overview.finished")}</p>}
          </div>
        </Card>
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat
              variant="flat"
              label={t("overview.netProfit")}
              value={formatSignedEur(data.net_profit_eur, lang, 4)}
              valueClass={pnlClass(data.net_profit_eur)}
              sub={t("overview.netProfitHint")}
            />
            <Stat variant="flat" label={t("overview.winRate")} value={formatPct(m.win_rate_pct, lang)} info="win_rate" />
            <Stat variant="flat" label={t("overview.profitFactor")} value={formatNumber(m.profit_factor, lang, 2)} info="profit_factor" />
            <Stat
              variant="flat"
              label={t("overview.maxDrawdown")}
              value={formatPct(m.trades || data.equity_curve.length > 1 ? m.max_drawdown_pct : null, lang, 2)}
              info="drawdown"
            />
          </div>
          <Card>
            <dl className="grid grid-cols-1 gap-x-8 gap-y-0 text-sm sm:grid-cols-2">
              {details.map(([label, value]) => (
                <div key={label} className="flex items-baseline justify-between gap-4 border-b border-line py-2.5 last:border-b-0">
                  <dt className="text-muted">{label}</dt>
                  <dd className="tabular text-right font-medium">{value}</dd>
                </div>
              ))}
            </dl>
          </Card>
        </div>
      </div>
      {m.trades === 0 && <p className="text-sm text-muted">{t("overview.firstHours")}</p>}
    </div>
  );
}
