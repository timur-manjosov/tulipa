import { useState } from "react";
import { ErrorCard, StatusLight } from "../components/status";
import { Badge, Button, Card, ConfirmDialog, Info, LoadState, PageHeader, ProgressBar, Stat } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDateTime, formatEur, formatPct, toNumber } from "../services/format";
import { useApi } from "../services/hooks";
import type { Safety } from "../services/types";

type Pending = "activate" | "release" | "halt" | null;

export function SafetyPage() {
  const { t, lang, pick } = useI18n();
  const { data, error, loading, reload } = useApi<Safety>("/api/safety", { refreshMs: 10_000, events: ["risk", "warning", "trade"] });
  const [pending, setPending] = useState<Pending>(null);
  const [busy, setBusy] = useState(false);
  if (!data) return <LoadState loading={loading} error={error} onRetry={reload} />;

  const run = async () => {
    setBusy(true);
    try {
      if (pending === "activate") await api.post("/api/safety/killswitch", { action: "activate", confirm: true });
      if (pending === "release") await api.post("/api/safety/killswitch", { action: "release", confirm: true });
      if (pending === "halt") await api.post("/api/safety/release-halt", { confirm: true });
    } finally {
      setBusy(false);
      setPending(null);
      reload();
    }
  };

  const lossPct = toNumber(data.daily_loss_pct) ?? 0;
  const limitPct = toNumber(data.daily_limit_pct) ?? 1;

  return (
    <div className="space-y-5">
      <PageHeader title={t("safety.title")} />
      <Card>
        <StatusLight system={data.system} large />
      </Card>

      <Card title={t("safety.killSwitch")}>
        <div className="flex flex-col items-start gap-4 sm:flex-row sm:items-center sm:justify-between">
          <p className={`text-sm font-medium ${data.manual_kill ? "text-danger" : "text-muted"}`}>
            {data.manual_kill ? t("safety.killOn") : t("safety.killOff")}
            {data.manual_kill_at && <span className="block text-xs text-muted">{formatDateTime(data.manual_kill_at, lang)}</span>}
          </p>
          {data.manual_kill ? (
            <Button variant="ghost" onClick={() => setPending("release")} disabled={busy}>
              {t("safety.release")}
            </Button>
          ) : (
            <button
              type="button"
              onClick={() => setPending("activate")}
              disabled={busy}
              className="min-h-16 w-full rounded-2xl bg-danger-fill px-8 text-lg font-bold tracking-widest text-white shadow-lg shadow-danger/30 transition hover:bg-danger-fill/85 sm:w-auto"
            >
              ⏻ {t("safety.activate")}
            </button>
          )}
        </div>
        {data.daily_limit_active && <p className="mt-4 rounded-xl border border-amber/40 bg-amber/10 p-3 text-sm text-amber">{t("safety.dailyActive")}</p>}
        {data.data_pause && <p className="mt-3 rounded-xl border border-amber/40 bg-amber/10 p-3 text-sm text-amber">{t("safety.dataPause")}</p>}
        {data.system_halt && (
          <div className="mt-3 flex flex-col gap-3 rounded-xl border border-danger/40 bg-danger/10 p-3 text-sm sm:flex-row sm:items-center sm:justify-between">
            <span>
              <strong>{t("safety.halt")}:</strong> {data.system_halt_reason}
            </span>
            <Button variant="ghost" onClick={() => setPending("halt")}>
              {t("safety.releaseHalt")}
            </Button>
          </div>
        )}
      </Card>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <Stat label={t("safety.dailyLoss")} value={formatPct(data.daily_loss_pct, lang, 2)} sub={formatEur(data.daily_loss_eur, lang, 4)} info="daily_limit" />
        <Stat label={t("safety.dailyLimit")} value={formatPct(data.daily_limit_pct, lang, 1)} sub={formatEur(data.daily_limit_eur, lang, 4)} />
        <Stat label={t("safety.remaining")} value={formatEur(data.remaining_budget_eur, lang, 4)} />
      </div>
      <Card>
        <ProgressBar percent={(lossPct / limitPct) * 100} tone={lossPct >= limitPct ? "danger" : lossPct > limitPct / 2 ? "amber" : "accent"} />
        <p className="mt-3 text-xs text-muted">{t("safety.limitNote")}</p>
      </Card>

      <Card title={t("safety.warnings")}>
        {data.warnings.length === 0 ? (
          <p className="text-sm text-muted">{t("safety.noWarnings")}</p>
        ) : (
          <div className="grid gap-3">
            {data.warnings.map((w) => (
              <ErrorCard key={`${w.code}:${w.scope}`} warning={w} />
            ))}
          </div>
        )}
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title={t("safety.rules")}>
          <ul className="space-y-2 text-sm">
            <li>• {t("safety.ruleRisk", { pct: formatPct(data.max_risk_per_trade_pct, lang, 2).replace(" %", "") })}</li>
            <li>• {t("safety.rulePosition", { pct: formatPct(data.max_position_pct, lang, 0).replace(" %", "") })}</li>
            <li className="flex items-center gap-1">
              • {t("safety.ruleRR")} <Info term="reward_risk" />
            </li>
            <li className="flex items-center gap-1">
              • {t("safety.ruleStop")} <Info term="stop_loss" />
            </li>
          </ul>
        </Card>
        <Card title={t("safety.sources")}>
          <ul className="space-y-2 text-sm">
            {data.sources.map((s) => (
              <li key={s.name} className="flex items-center justify-between gap-3">
                <span>{s.label ? pick(s.label) : s.name}</span>
                <Badge tone={s.healthy ? "success" : "danger"}>{s.healthy ? t("safety.sourceOk") : t("safety.sourceDown")}</Badge>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title={t("safety.events")}>
        {data.events.length === 0 ? (
          <p className="text-sm text-muted">–</p>
        ) : (
          <ul className="space-y-1.5 text-sm">
            {data.events.map((e) => (
              <li key={e.id} className="flex flex-wrap gap-x-3">
                <span className="tabular text-xs text-muted">{formatDateTime(e.ts, lang)}</span>
                <span className="font-medium">{e.kind}</span>
                <span>{e.action}</span>
                <span className="text-muted">{e.reason}</span>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <ConfirmDialog
        open={pending !== null}
        danger={pending === "activate"}
        text={pending === "activate" ? t("safety.activateConfirm") : pending === "release" ? t("safety.releaseConfirm") : t("safety.releaseHaltConfirm")}
        confirmLabel={pending === "activate" ? t("safety.activate") : t("app.confirm")}
        onConfirm={() => void run()}
        onCancel={() => setPending(null)}
      />
    </div>
  );
}
