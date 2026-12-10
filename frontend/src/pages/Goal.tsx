import { FindingCard } from "../components/profile";
import { Badge, Card, LoadState, PageHeader, ProgressRing, Stat } from "../components/ui";
import { useI18n } from "../i18n";
import { eurText, formatEur, formatNumber, formatPct, formatSignedEur, pnlClass } from "../services/format";
import { useApi } from "../services/hooks";
import type { Goal, ProfileData } from "../services/types";

const VERDICT_TONE: Record<Goal["verdict"], "danger" | "amber" | "success" | "muted" | "info"> = {
  insufficient_data: "info",
  negative: "danger",
  far: "amber",
  below: "amber",
  reached_on_paper: "success",
  no_goal: "muted",
};

export function GoalPage() {
  const { t, lang } = useI18n();
  const { data, error, loading, reload } = useApi<Goal>("/api/goal", { refreshMs: 60_000, events: ["trade"] });
  const profile = useApi<ProfileData>("/api/profile", { refreshMs: 300_000 });
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;
  const hasGoal = data.has_goal ?? true;
  const days = data.goal_days ?? 30;
  const monthly = days === 30;
  const target = eurText(data.target_eur, lang);
  const required = data.required_period_return_pct ?? data.required_monthly_return_pct;
  const actual = data.actual_period_return_pct ?? data.actual_monthly_return_pct;
  // The "not realistic" sentence comes from the mathematical check (PLA-GOAL ■), not a fixed text.
  const goalFinding = profile.data?.assessment.findings.find((f) => f.code === "PLA-GOAL");
  const unrealistic = goalFinding?.severity === "severe";
  const title = !hasGoal ? t("goal.titleNone") : monthly ? t("goal.title", { target }) : t("goal.titleDays", { target, days });
  const label = (key: string) => (monthly ? t(`goal.${key}`) : t(`goal.${key}Days`, { days }));
  const requiredText = t(monthly ? "goal.requiredText" : "goal.requiredTextDays", {
    capital: formatEur(data.equity_eur, lang),
    pct: formatPct(required, lang, 0, true),
    target,
    days,
  });
  // Ring: share of the required return that the (extrapolated) paper result reaches. Calculated, not a forecast.
  const req = Number(required);
  const act = Number(actual);
  const reached = data.enough_data && req > 0 && Number.isFinite(act) ? Math.max(0, Math.min(100, (act / req) * 100)) : 0;
  return (
    <div className="space-y-6">
      <PageHeader title={title} intro={t("goal.intro")} />

      {!hasGoal ? (
        <Card title={t("goal.titleNone")}>
          <p className="text-sm text-muted">{t("goal.noGoalText")}</p>
        </Card>
      ) : (
        <Card variant="hero" as="section">
          <div className="grid grid-cols-1 items-center gap-6 md:grid-cols-[auto_minmax(0,1fr)]">
            <div className="flex justify-center">
              <ProgressRing percent={reached} label={t("goal.ringLabel")}>
                <div className="px-4">
                  <div className="tabular text-headline font-semibold">{data.enough_data ? `${formatNumber(reached, lang, 0)} %` : "–"}</div>
                  <div className="text-xs leading-snug text-muted">{data.enough_data ? t("goal.ringLabel") : t("goal.insufficient")}</div>
                </div>
              </ProgressRing>
            </div>
            <div className="min-w-0">
              <h2 className="text-sm font-medium text-muted">{label("required")}</h2>
              <p className="tabular text-display mt-1 font-bold text-text">{formatPct(required, lang, 0, true)}</p>
              <p className="mt-3 max-w-prose text-sm leading-relaxed text-text">{unrealistic ? `${requiredText} ${t("goal.unrealistic")}` : requiredText}</p>
              <div className="mt-4">
                <Badge tone={VERDICT_TONE[data.verdict]}>{t(`goal.verdict.${data.verdict}`)}</Badge>
              </div>
              {!data.enough_data && (
                <p className="mt-3 max-w-prose text-sm text-muted">
                  {t("goal.insufficientText", {
                    trades: data.min_trades,
                    days: data.min_days,
                    haveTrades: data.trades,
                    haveDays: formatNumber(data.days_running, lang, 1),
                  })}
                </p>
              )}
            </div>
          </div>
          {goalFinding && goalFinding.severity !== "ok" && (
            <div className="mt-6">
              <h3 className="mb-2 text-sm font-semibold">{t("goal.check")}</h3>
              <FindingCard finding={goalFinding} />
            </div>
          )}
        </Card>
      )}

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {hasGoal && <Stat label={label("target")} value={formatEur(data.target_eur, lang, 0)} />}
        <Stat label={t("goal.simulated")} value={formatSignedEur(data.net_profit_total_eur, lang, 4)} valueClass={pnlClass(data.net_profit_total_eur)} />
        {hasGoal && <Stat label={label("gap")} value={data.enough_data ? formatEur(data.gap_eur, lang) : t("goal.insufficient")} />}
        <Stat label={label("actual")} value={data.enough_data ? formatPct(actual, lang, 2, true) : t("goal.insufficient")} />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {hasGoal && (
          <Card title={t("goal.tableTitle")}>
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-muted">
                  <th scope="col" className="pb-2 font-medium">
                    {monthly ? t("goal.monthlyReturn") : t("goal.periodReturn", { days })}
                  </th>
                  <th scope="col" className="pb-2 text-right font-medium">
                    {t("goal.capitalNeeded")}
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.capital_table.map((row) => (
                  <tr key={row.monthly_return_pct} className="border-t border-line">
                    <td className="tabular py-2.5">{formatPct(row.monthly_return_pct, lang, 0, true)}</td>
                    <td className="tabular py-2.5 text-right font-medium">{formatEur(row.capital_needed_eur, lang, 0)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}
        <Card title={t("goal.costs")}>
          {data.trades === 0 ? (
            <p className="text-sm text-muted">{t("app.empty")}</p>
          ) : (
            <dl className="text-sm">
              {(
                [
                  [t("goal.gross"), formatSignedEur(data.gross_before_costs_eur, lang, 4), ""],
                  [t("goal.costsTotal"), `−${formatEur(data.costs_eur, lang, 4)}`, "text-loss"],
                  [t("goal.lossesTotal"), `−${formatEur(data.losses_eur, lang, 4)}`, "text-loss"],
                ] as const
              ).map(([k, v, cls]) => (
                <div key={k} className="flex items-baseline justify-between gap-4 border-b border-line py-2.5">
                  <dt className="text-muted">{k}</dt>
                  <dd className={`tabular text-right ${cls}`}>{v}</dd>
                </div>
              ))}
              <div className="flex items-baseline justify-between gap-4 pt-3">
                <dt className="font-semibold">{t("overview.netProfit")}</dt>
                <dd className={`tabular text-title text-right font-semibold ${pnlClass(data.net_profit_eur)}`}>{formatSignedEur(data.net_profit_eur, lang, 4)}</dd>
              </div>
            </dl>
          )}
        </Card>
      </div>
    </div>
  );
}
