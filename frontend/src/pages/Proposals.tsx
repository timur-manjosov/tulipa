import { useState } from "react";
import { Badge, Button, Card, ConfirmDialog, Empty, Info, LoadState, PageHeader } from "../components/ui";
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
            <th className="py-1" />
            {(["train", "validation", "test"] as const).map((s) => (
              <th key={s} className="py-1 text-right">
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
            <tr key={label} className="border-t border-line/60">
              <td className="py-1.5 text-muted">{t(`proposals.${label}`)}</td>
              {(["train", "validation", "test"] as const).map((s) => (
                <td key={s} className={`tabular py-1.5 text-right ${pnlClass(splits[s]?.net_usd)}`}>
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
    <div className="space-y-5">
      <PageHeader title={t("proposals.title")} intro={t("proposals.intro")}>
        <Button variant="ghost" onClick={() => void startRun()} disabled={proposals.data?.running}>
          {proposals.data?.running ? t("proposals.running") : t("proposals.run")}
        </Button>
      </PageHeader>
      {proposals.data?.last_run && (
        <p className="text-xs text-muted">
          {t("proposals.lastRun")}: {formatDateTime(proposals.data.last_run, lang)}
        </p>
      )}

      {!proposals.data ? (
        <LoadState loading={proposals.loading} error={proposals.error} onRetry={proposals.reload} />
      ) : proposals.data.proposals.length === 0 ? (
        <Card>
          <Empty>{t("proposals.none")}</Empty>
        </Card>
      ) : (
        <div className="grid gap-4">
          {proposals.data.proposals.map((p) => (
            <Card key={p.id}>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <span className="font-semibold">#{p.id}</span>
                  <span>{p.strategy}</span>
                  <span className="text-xs text-muted">v{p.base_version} →</span>
                </div>
                <Badge tone={p.status === "pending" ? "amber" : p.status === "approved" ? "success" : "muted"}>{t(`proposals.statusLabel.${p.status}`)}</Badge>
              </div>
              <p className="mt-3 text-sm">{pick(p.reason)}</p>
              <h3 className="mt-4 mb-2 flex items-center gap-1 text-xs font-semibold text-muted uppercase">
                {t("proposals.backtest")} <Info term="backtest" />
              </h3>
              <SplitTable current={p.metrics.baseline?.splits} proposed={p.metrics.backtest?.splits} />
              {p.status === "pending" && (
                <div className="mt-4 flex flex-col gap-2 sm:flex-row">
                  <Button variant="success" onClick={() => setAction({ kind: "approve", id: p.id })}>
                    {t("proposals.approve")}
                  </Button>
                  <Button variant="ghost" onClick={() => setAction({ kind: "reject", id: p.id })}>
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
                <h3 className="font-semibold">{pick(s.title)}</h3>
                <p className="mt-1 text-sm text-muted">{pick(s.description)}</p>
                <ul className="mt-3 space-y-2">
                  {s.versions.map((v) => (
                    <li key={v.version} className="rounded-xl border border-line bg-surface2/60 p-3 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold">
                          v{v.version} · {v.note || v.source} · {formatDateTime(v.created_at, lang)}
                        </span>
                        {v.active ? (
                          <Badge tone="success">{t("proposals.active")}</Badge>
                        ) : (
                          <button className="text-accent hover:underline" onClick={() => setAction({ kind: "activate", name: s.name, version: v.version })}>
                            {t("proposals.activate")}
                          </button>
                        )}
                      </div>
                      <code className="mt-2 block break-all text-muted">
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
