import { useState, type ReactNode } from "react";
import { Icon, type IconName } from "../components/icons";
import { ErrorCard, StatusLight } from "../components/status";
import { Badge, Button, Card, ConfirmDialog, Info, LoadState, PageHeader, ProgressBar, Stat } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDateTime, formatEur, formatPct, toNumber } from "../services/format";
import { useApi } from "../services/hooks";
import type { Safety } from "../services/types";

type Pending = "activate" | "release" | "halt" | null;

function Notice({ tone, icon, children }: { tone: "warn" | "loss"; icon: IconName; children: ReactNode }) {
  const cls = tone === "warn" ? "bg-warn-container text-on-warn-container" : "bg-loss-container text-on-loss-container";
  return (
    <div className={`flex items-start gap-2.5 rounded-md p-3 text-sm ${cls}`} role="status">
      <Icon name={icon} className="mt-0.5 h-4 w-4 shrink-0" strokeWidth={2.2} />
      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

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
  const killed = data.manual_kill;

  return (
    <div className="space-y-6">
      <PageHeader title={t("safety.title")} />
      <Card variant="flat">
        <StatusLight system={data.system} large />
      </Card>

      {/* Zone 1 – Not-Aus. Activation: one click + ONE confirmation (focus on "confirm"); release stays confirmed. */}
      <section aria-labelledby="zone-kill" className={`rounded-lg p-5 sm:p-6 ${killed ? "bg-loss-container text-on-loss-container" : "bg-surface shadow-2"}`}>
        <div className="flex flex-col gap-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex min-w-0 items-start gap-3">
            <span className={`inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${killed ? "bg-loss-fill text-on-loss-fill" : "bg-surface2 text-muted"}`} aria-hidden="true">
              <Icon name="power" className="h-5 w-5" strokeWidth={2.2} />
            </span>
            <div className="min-w-0">
              <h2 id="zone-kill" className="text-title font-semibold">
                {t("safety.killSwitch")}
              </h2>
              <p className={`mt-1 text-sm ${killed ? "font-semibold" : "text-muted"}`}>{killed ? t("safety.killOn") : t("safety.killOff")}</p>
              {data.manual_kill_at && (
                <p className="mt-0.5 text-xs opacity-80">
                  <time dateTime={data.manual_kill_at}>{formatDateTime(data.manual_kill_at, lang)}</time>
                </p>
              )}
            </div>
          </div>
          {killed ? (
            <Button variant="outlined" onClick={() => setPending("release")} disabled={busy} className="shrink-0 border-current text-current">
              {t("safety.release")}
            </Button>
          ) : (
            <button
              type="button"
              onClick={() => setPending("activate")}
              disabled={busy}
              className="inline-flex min-h-16 w-full shrink-0 items-center justify-center gap-3 rounded-xl bg-loss-fill px-10 text-lg font-bold tracking-wider text-on-loss-fill shadow-2 transition-[filter,transform] duration-150 hover:brightness-110 active:scale-[0.98] disabled:opacity-50 sm:w-auto"
            >
              <Icon name="power" className="h-6 w-6" strokeWidth={2.4} />
              {t("safety.activate")}
            </button>
          )}
        </div>
        {(data.daily_limit_active || data.data_pause || data.system_halt) && (
          <div className="mt-5 space-y-2">
            {data.daily_limit_active && (
              <Notice tone="warn" icon="warning">
                {t("safety.dailyActive")}
              </Notice>
            )}
            {data.data_pause && (
              <Notice tone="warn" icon="clock">
                {t("safety.dataPause")}
              </Notice>
            )}
            {data.system_halt && (
              <Notice tone="loss" icon="alert">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <span>
                    <strong>{t("safety.halt")}:</strong> {data.system_halt_reason}
                  </span>
                  <Button variant="outlined" onClick={() => setPending("halt")} className="shrink-0 border-current text-current">
                    {t("safety.releaseHalt")}
                  </Button>
                </div>
              </Notice>
            )}
          </div>
        )}
      </section>

      {/* Zone 2 – Tageslimit and fixed rules. */}
      <Card title={t("safety.dailyLimit")}>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Stat variant="flat" label={t("safety.dailyLoss")} value={formatPct(data.daily_loss_pct, lang, 2)} sub={formatEur(data.daily_loss_eur, lang, 4)} info="daily_limit" />
          <Stat variant="flat" label={t("safety.dailyLimit")} value={formatPct(data.daily_limit_pct, lang, 1)} sub={formatEur(data.daily_limit_eur, lang, 4)} />
          <Stat variant="flat" label={t("safety.remaining")} value={formatEur(data.remaining_budget_eur, lang, 4)} />
        </div>
        <div className="mt-5">
          <ProgressBar
            percent={(lossPct / limitPct) * 100}
            tone={lossPct >= limitPct ? "danger" : lossPct > limitPct / 2 ? "amber" : "accent"}
            label={`${t("safety.dailyLoss")}: ${formatPct(data.daily_loss_pct, lang, 2)} / ${formatPct(data.daily_limit_pct, lang, 1)}`}
          />
          <p className="mt-3 max-w-prose text-xs leading-relaxed text-muted">{t("safety.limitNote")}</p>
        </div>
        <h3 className="mt-6 text-sm font-semibold">{t("safety.rules")}</h3>
        <ul className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
          {(
            [
              [t("safety.ruleRisk", { pct: formatPct(data.max_risk_per_trade_pct, lang, 2).replace(" %", "") }), null],
              [t("safety.rulePosition", { pct: formatPct(data.max_position_pct, lang, 0).replace(" %", "") }), null],
              [t("safety.ruleRR"), "reward_risk"],
              [t("safety.ruleStop"), "stop_loss"],
            ] as const
          ).map(([text, term]) => (
            <li key={text} className="flex items-start gap-2 rounded-md bg-surface2 p-3">
              <Icon name="check" className="mt-0.5 h-4 w-4 shrink-0 text-gain" strokeWidth={2.2} />
              <span className="min-w-0 flex-1">{text}</span>
              {term && <Info term={term} />}
            </li>
          ))}
        </ul>
      </Card>

      {/* Zone 3 – Quellenstatus and current warnings. */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <Card title={t("safety.sources")}>
          <ul className="divide-y divide-line text-sm">
            {data.sources.map((s) => (
              <li key={s.name} className="flex min-h-11 items-center justify-between gap-3 py-2">
                <span className="min-w-0">{s.label ? pick(s.label) : s.name}</span>
                <Badge tone={s.healthy ? "success" : "danger"}>{s.healthy ? t("safety.sourceOk") : t("safety.sourceDown")}</Badge>
              </li>
            ))}
          </ul>
        </Card>
        <Card title={t("safety.warnings")}>
          {data.warnings.length === 0 ? (
            <p className="flex items-center gap-2 text-sm text-muted">
              <Icon name="check" className="h-4 w-4 text-gain" strokeWidth={2.2} />
              {t("safety.noWarnings")}
            </p>
          ) : (
            <div className="grid gap-3">
              {data.warnings.map((w) => (
                <ErrorCard key={`${w.code}:${w.scope}`} warning={w} />
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Zone 4 – Ereignisse. */}
      <Card title={t("safety.events")}>
        {data.events.length === 0 ? (
          <p className="text-sm text-muted">–</p>
        ) : (
          <ol className="divide-y divide-line text-sm">
            {data.events.map((e) => (
              <li key={e.id} className="flex flex-col gap-0.5 py-2.5 sm:flex-row sm:items-baseline sm:gap-4">
                <time dateTime={e.ts} className="tabular shrink-0 text-xs text-muted sm:w-36">
                  {formatDateTime(e.ts, lang)}
                </time>
                <span className="shrink-0 font-medium">
                  {e.kind} · {e.action}
                </span>
                <span className="text-muted">{e.reason}</span>
              </li>
            ))}
          </ol>
        )}
      </Card>

      <ConfirmDialog
        open={pending !== null}
        danger={pending === "activate"}
        initialFocus={pending === "activate" ? "confirm" : "cancel"}
        text={pending === "activate" ? t("safety.activateConfirm") : pending === "release" ? t("safety.releaseConfirm") : t("safety.releaseHaltConfirm")}
        confirmLabel={pending === "activate" ? t("safety.activate") : t("app.confirm")}
        onConfirm={() => void run()}
        onCancel={() => setPending(null)}
      />
    </div>
  );
}
