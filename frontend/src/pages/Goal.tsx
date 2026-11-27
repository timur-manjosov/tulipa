import { Card, LoadState, PageHeader, Stat } from "../components/ui";
import { useI18n } from "../i18n";
import { formatEur, formatNumber, formatPct, formatSignedEur, pnlClass } from "../services/format";
import { useApi } from "../services/hooks";
import type { Goal } from "../services/types";

export function GoalPage() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useApi<Goal>("/api/goal", { refreshMs: 60_000, events: ["trade"] });
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;
  return (
    <div className="space-y-5">
      <PageHeader title={t("goal.title")} intro={t("goal.intro")} />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label={t("goal.target")} value={formatEur(data.target_eur, lang, 0)} />
        <Stat label={t("goal.simulated")} value={formatSignedEur(data.net_profit_total_eur, lang, 4)} valueClass={pnlClass(data.net_profit_total_eur)} />
        <Stat label={t("goal.gap")} value={data.enough_data ? formatEur(data.gap_eur, lang) : t("goal.insufficient")} />
        <Stat label={t("goal.actual")} value={data.enough_data ? formatPct(data.actual_monthly_return_pct, lang, 2, true) : t("goal.insufficient")} />
      </div>

      <Card title={t("goal.required")}>
        <p className="tabular text-3xl font-bold text-amber">{formatPct(data.required_monthly_return_pct, lang, 0, true)}</p>
        <p className="mt-2 text-sm text-muted">
          {t("goal.requiredText", {
            capital: formatEur(data.equity_eur, lang),
            pct: formatPct(data.required_monthly_return_pct, lang, 0, true),
          })}
        </p>
        <p className="mt-3 text-sm font-medium">{t(`goal.verdict.${data.verdict}`)}</p>
        {!data.enough_data && (
          <p className="mt-2 text-sm text-muted">
            {t("goal.insufficientText", {
              trades: data.min_trades,
              days: data.min_days,
              haveTrades: data.trades,
              haveDays: formatNumber(data.days_running, lang, 1),
            })}
          </p>
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={t("goal.tableTitle")}>
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-muted">
                <th className="pb-2">{t("goal.monthlyReturn")}</th>
                <th className="pb-2 text-right">{t("goal.capitalNeeded")}</th>
              </tr>
            </thead>
            <tbody>
              {data.capital_table.map((row) => (
                <tr key={row.monthly_return_pct} className="border-t border-line/60">
                  <td className="tabular py-2">{formatPct(row.monthly_return_pct, lang, 0, true)}</td>
                  <td className="tabular py-2 text-right">{formatEur(row.capital_needed_eur, lang, 0)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
        <Card title={t("goal.costs")}>
          {data.trades === 0 ? (
            <p className="text-sm text-muted">{t("app.empty")}</p>
          ) : (
            <dl className="grid grid-cols-2 gap-y-3 text-sm">
              <dt className="text-muted">{t("goal.gross")}</dt>
              <dd className="tabular text-right">{formatSignedEur(data.gross_before_costs_eur, lang, 4)}</dd>
              <dt className="text-muted">{t("goal.costsTotal")}</dt>
              <dd className="tabular text-right text-danger">−{formatEur(data.costs_eur, lang, 4)}</dd>
              <dt className="text-muted">{t("goal.lossesTotal")}</dt>
              <dd className="tabular text-right text-danger">−{formatEur(data.losses_eur, lang, 4)}</dd>
              <dt className="font-semibold">{t("overview.netProfit")}</dt>
              <dd className={`tabular text-right font-semibold ${pnlClass(data.net_profit_eur)}`}>{formatSignedEur(data.net_profit_eur, lang, 4)}</dd>
            </dl>
          )}
        </Card>
      </div>
    </div>
  );
}
