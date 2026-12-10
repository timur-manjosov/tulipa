import { CockpitViews } from "../components/Layout";
import { LazyEquityChart as EquityChart } from "../components/LazyEquityChart";
import { StatusLight } from "../components/status";
import { Card, LoadState, PageHeader, ProgressBar, Stat } from "../components/ui";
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
  return (
    <div className="space-y-5">
      <PageHeader title={t("overview.title")}>
        <CockpitViews />
      </PageHeader>
      <Card>
        <StatusLight system={data.system} large />
      </Card>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={t("overview.startCapital")} value={formatEur(data.start_capital_eur, lang)} />
        <Stat label={t("overview.equity")} value={formatEur(data.equity_eur, lang)} info="equity" />
        <Stat label={t("overview.totalPnl")} value={formatSignedEur(data.total_pnl_eur, lang, 4)} valueClass={pnlClass(data.total_pnl_eur)} />
        <Stat label={t("overview.dayPnl")} value={formatSignedEur(data.day_pnl_eur, lang, 4)} valueClass={pnlClass(data.day_pnl_eur)} />
        <Stat
          label={t("overview.netProfit")}
          value={formatSignedEur(data.net_profit_eur, lang, 4)}
          valueClass={pnlClass(data.net_profit_eur)}
          sub={t("overview.netProfitHint")}
        />
        <Stat label={t("overview.winRate")} value={formatPct(m.win_rate_pct, lang)} info="win_rate" />
        <Stat label={t("overview.profitFactor")} value={formatNumber(m.profit_factor, lang, 2)} info="profit_factor" />
        <Stat label={t("overview.maxDrawdown")} value={formatPct(m.trades || data.equity_curve.length > 1 ? m.max_drawdown_pct : null, lang, 2)} info="drawdown" />
      </div>

      <Card title={t("overview.equityCurve")}>
        <EquityChart points={data.equity_curve} start={data.start_capital_eur} />
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={t("overview.testPhase", { days: tp.total_days })}>
          <div className="mb-2 flex items-baseline justify-between text-sm">
            <span className="font-semibold">{t("overview.day", { day: Math.min(tp.day, tp.total_days), total: tp.total_days })}</span>
            <span className="tabular text-muted">{tp.percent} %</span>
          </div>
          <ProgressBar percent={tp.percent} />
          {tp.finished && <p className="mt-3 text-sm text-gain">{t("overview.finished")}</p>}
        </Card>
        <Card>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
            <dt className="text-muted">{t("overview.trades")}</dt>
            <dd className="tabular text-right">{m.trades}</dd>
            <dt className="text-muted">{t("overview.openPositions")}</dt>
            <dd className="tabular text-right">{data.open_positions}</dd>
            <dt className="text-muted">{t("overview.avgWin")}</dt>
            <dd className="tabular text-right">{formatEur(m.avg_win_eur, lang, 4)}</dd>
            <dt className="text-muted">{t("overview.avgLoss")}</dt>
            <dd className="tabular text-right">{formatEur(m.avg_loss_eur, lang, 4)}</dd>
            <dt className="text-muted">{t("overview.avgHold")}</dt>
            <dd className="tabular text-right">{m.avg_hold_minutes ? t("overview.minutes", { n: formatNumber(m.avg_hold_minutes, lang) }) : "–"}</dd>
            <dt className="text-muted">{t("overview.fees")}</dt>
            <dd className="tabular text-right">{m.trades ? formatEur(m.fees_eur, lang, 4) : "–"}</dd>
            <dt className="text-muted">{t("overview.slippage")}</dt>
            <dd className="tabular text-right">{m.trades ? formatEur(m.slippage_eur, lang, 4) : "–"}</dd>
          </dl>
        </Card>
      </div>
      {m.trades === 0 && <p className="text-sm text-muted">{t("overview.firstHours")}</p>}
    </div>
  );
}
