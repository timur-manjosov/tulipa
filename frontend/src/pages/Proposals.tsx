import { useState } from "react";
import { Icon } from "../components/icons";
import { Badge, Button, Card, ConfirmDialog, EmptyState, Info, LoadState, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDateTime, formatNumber, pnlClass } from "../services/format";
import { useApi } from "../services/hooks";
import type { Proposal, SplitResult, StrategyInfo } from "../services/types";

type Action = { kind: "approve" | "reject"; id: number } | { kind: "activate"; name: string; version: number } | null;

function SplitTable({ current, proposed }: { current?: Record<string, SplitResult>; proposed?: Record<string, SplitResult> }) {
  const { t, lang } = useI18n();
  if (!current || !proposed) return null;
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[420px] text-xs">
        <thead>
          <tr className="text-left text-muted">
            <th className="py-1.5" scope="col">
              <span className="sr-only">{t("proposals.backtest")}</span>
            </th>
            {(["train", "validation", "test"] as const).map((s) => (
              <th key={s} scope="col" className="py-1.5 text-right font-medium">
                {t(`proposals.${s}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(
            [
              ["current", current],
              ["proposed", proposed],
            ] as const
          ).map(([label, splits]) => (
            <tr key={label} className="border-t border-line">
              <th scope="row" className="py-2 text-left font-normal text-muted">{t(`proposals.${label}`)}</th>
              {(["train", "validation", "test"] as const).map((s) => (
                <td key={s} className={`tabular py-2 text-right ${pnlClass(splits[s]?.net_usd)}`}>
                  {splits[s] ? `${splits[s].trades} · $${formatNumber(splits[s].net_usd, lang, 2)}` : "–"}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function ProposalsPage() {
  const { t, lang, pick } = useI18n();
  const proposals = useApi<{ running: boolean; last_run: string | null; proposals: Proposal[] }>("/api/proposals", { refreshMs: 15_000 });
  const strategies = useApi<{ strategies: StrategyInfo[] }>("/api/strategies", { refreshMs: 60_000 });
  const [action, setAction] = useState<Action>(null);

  const run = async () => {
    if (!action) return;
    try {
      if (action.kind === "activate") await api.post(`/api/strategies/${action.name}/activate`, { version: action.version });
      else await api.post(`/api/proposals/${action.id}/${action.kind}`, { confirm: true });
    } finally {
      setAction(null);
      proposals.reload();
      strategies.reload();
    }
  };

  const startRun = async () => {
    await api.post("/api/proposals/run");
    proposals.reload();
  };

  const confirmText =
    action?.kind === "approve"
      ? t("proposals.approveConfirm")
      : action?.kind === "reject"
        ? t("proposals.rejectConfirm")
        : action?.kind === "activate"
          ? t("proposals.activateConfirm", { version: action.version })
          : "";

  return (
    <div className="space-y-6">
      <PageHeader title={t("proposals.title")} intro={t("proposals.intro")}>
        <Button variant="tonal" onClick={() => void startRun()} disabled={proposals.data?.running}>
          {proposals.data?.running ? t("proposals.running") : t("proposals.run")}
        </Button>
      </PageHeader>
      {proposals.data?.last_run && (
        <p className="-mt-3 flex items-center gap-1.5 text-xs text-muted">
          <Icon name="clock" className="h-3.5 w-3.5" />
          {t("proposals.lastRun")}: {formatDateTime(proposals.data.last_run, lang)}
        </p>
      )}

      {!proposals.data ? (
        <LoadState loading={proposals.loading} error={proposals.error} onRetry={proposals.reload} />
      ) : proposals.data.proposals.length === 0 ? (
        <Card variant="flat">
          <EmptyState>{t("proposals.none")}</EmptyState>
        </Card>
      ) : (
        <div className="grid gap-4">
          {proposals.data.proposals.map((p) => (
            <Card key={p.id} as="article">
              <header className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="flex flex-wrap items-baseline gap-2 text-base font-semibold">
                  <span className="tabular text-muted">#{p.id}</span>
                  <span>{p.strategy}</span>
                  <span className="text-xs font-normal text-muted">v{p.base_version} →</span>
                </h2>
                <Badge tone={p.status === "pending" ? "amber" : p.status === "approved" ? "success" : "muted"}>{t(`proposals.statusLabel.${p.status}`)}</Badge>
              </header>
              <p className="mt-3 max-w-prose text-sm leading-relaxed">{pick(p.reason)}</p>
              <h3 className="mt-5 mb-2 flex items-center gap-1 text-sm font-semibold">
                {t("proposals.backtest")} <Info term="backtest" />
              </h3>
              <SplitTable current={p.metrics.baseline?.splits} proposed={p.metrics.backtest?.splits} />
              {p.status === "pending" && (
                <div className="mt-5 flex flex-col gap-2 sm:flex-row">
                  <Button variant="success" onClick={() => setAction({ kind: "approve", id: p.id })}>
                    {t("proposals.approve")}
                  </Button>
                  <Button variant="outlined" onClick={() => setAction({ kind: "reject", id: p.id })}>
                    {t("proposals.reject")}
                  </Button>
                </div>
              )}
              <p className="mt-3 text-xs text-muted">{formatDateTime(p.created_at, lang)}</p>
            </Card>
          ))}
        </div>
      )}

      <Card title={t("proposals.strategies")}>
        {!strategies.data ? (
          <LoadState loading={strategies.loading} error={strategies.error} onRetry={strategies.reload} />
        ) : (
          <div className="grid gap-5">
            {strategies.data.strategies.map((s) => (
              <div key={s.name}>
                <h3 className="text-base font-semibold">{pick(s.title)}</h3>
                <p className="mt-1 max-w-prose text-sm text-muted">{pick(s.description)}</p>
                <ul className="mt-3 space-y-2">
                  {s.versions.map((v) => (
                    <li key={v.version} className={`rounded-md p-3 text-xs ${v.active ? "bg-accent-container/60 ring-1 ring-accent/40" : "bg-surface2"}`}>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold">
                          v{v.version} · {v.note || v.source} · {formatDateTime(v.created_at, lang)}
                        </span>
                        {v.active ? (
                          <Badge tone="success">{t("proposals.active")}</Badge>
                        ) : (
                          <Button variant="text" onClick={() => setAction({ kind: "activate", name: s.name, version: v.version })}>
                            {t("proposals.activate")}
                          </Button>
                        )}
                      </div>
                      <code className="mt-2 block font-mono text-2xs leading-relaxed break-all text-muted">
                        {Object.entries(v.params)
                          .map(([k, val]) => `${k}=${val}`)
                          .join(" · ")}
                      </code>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>
        )}
      </Card>
      <ConfirmDialog open={action !== null} text={confirmText} onConfirm={() => void run()} onCancel={() => setAction(null)} />
    </div>
  );
}
