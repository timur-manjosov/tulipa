import { useState } from "react";
import { Button, Card, ChainBadge, ConfirmDialog, Empty, Info, LoadState, PageHeader } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDateTime, formatEur, formatSignedEur, formatUsdPrice, pnlClass } from "../services/format";
import { useApi } from "../services/hooks";
import type { Position } from "../services/types";

function PositionCard({ p, open, onClose }: { p: Position; open: boolean; onClose?: () => void }) {
  const { t, lang, pick } = useI18n();
  return (
    <article className="rounded-2xl border border-line bg-surface2/60 p-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-3">
          <ChainBadge chain={p.chain} />
          <span className="font-semibold">{p.symbol || p.address.slice(0, 6)}</span>
          <span className="text-xs text-muted">
            {p.strategy} v{p.strategy_version}
          </span>
        </div>
        <span className={`tabular text-lg font-semibold ${pnlClass(p.pnl_eur)}`}>{formatSignedEur(p.pnl_eur, lang, 4)}</span>
      </header>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-xs text-muted">{t("trading.entry")}</dt>
          <dd className="tabular">{formatUsdPrice(p.entry_price_usd, lang)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{open ? t("trading.current") : t("trading.exit")}</dt>
          <dd className="tabular">{formatUsdPrice(open ? p.last_price_usd : p.exit_price_usd, lang)}</dd>
        </div>
        <div>
          <dt className="flex items-center gap-1 text-xs text-muted">
            {t("trading.stopLoss")} <Info term="stop_loss" />
          </dt>
          <dd className="tabular">{formatUsdPrice(p.stop_price_usd, lang)}</dd>
        </div>
        <div>
          <dt className="flex items-center gap-1 text-xs text-muted">
            {t("trading.takeProfit")} <Info term="take_profit" />
          </dt>
          <dd className="tabular">{formatUsdPrice(p.tp_price_usd, lang)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t("trading.size")}</dt>
          <dd className="tabular">{formatEur(p.cost_eur, lang, 4)}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">{t("trading.opened")}</dt>
          <dd>{formatDateTime(p.opened_at, lang)}</dd>
        </div>
        {!open && (
          <>
            <div>
              <dt className="text-xs text-muted">{t("trading.closedAt")}</dt>
              <dd>{formatDateTime(p.closed_at, lang)}</dd>
            </div>
            <div>
              <dt className="text-xs text-muted">{t("trading.reason")}</dt>
              <dd>{p.exit_reason ? t(`trading.exitReason.${p.exit_reason}`) : "–"}</dd>
            </div>
          </>
        )}
      </dl>
      {pick(p.reason) && <p className="mt-2 text-xs text-muted">{pick(p.reason)}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-3">
        {p.url && (
          <a href={p.url} target="_blank" rel="noopener noreferrer" className="text-sm text-accent underline-offset-2 hover:underline">
            {t("trading.dexscreener")} ↗
          </a>
        )}
        {open && onClose && (
          <Button variant="ghost" onClick={onClose} className="ml-auto">
            {t("trading.closeNow")}
          </Button>
        )}
      </div>
    </article>
  );
}

export function TradingPage() {
  const { t } = useI18n();
  const openState = useApi<{ positions: Position[] }>("/api/positions?status=open", { refreshMs: 15_000, events: ["trade"] });
  const closedState = useApi<{ positions: Position[] }>("/api/positions?status=closed&limit=200", { refreshMs: 60_000, events: ["trade"] });
  const [closing, setClosing] = useState<number | null>(null);

  const confirmClose = async () => {
    if (closing === null) return;
    try {
      await api.post(`/api/positions/${closing}/close`, { confirm: true });
    } finally {
      setClosing(null);
      openState.reload();
      closedState.reload();
    }
  };

  return (
    <div className="space-y-5">
      <PageHeader title={t("trading.title")} />
      <Card title={t("trading.open")}>
        {!openState.data ? (
          <LoadState loading={openState.loading} error={openState.error} onRetry={openState.reload} />
        ) : openState.data.positions.length === 0 ? (
          <Empty>{t("trading.noOpen")}</Empty>
        ) : (
          <div className="grid gap-3">
            {openState.data.positions.map((p) => (
              <PositionCard key={p.id} p={p} open onClose={() => setClosing(p.id)} />
            ))}
          </div>
        )}
      </Card>
      <Card title={t("trading.closed")}>
        {!closedState.data ? (
          <LoadState loading={closedState.loading} error={closedState.error} onRetry={closedState.reload} />
        ) : closedState.data.positions.length === 0 ? (
          <Empty />
        ) : (
          <div className="grid gap-3">
            {closedState.data.positions.map((p) => (
              <PositionCard key={p.id} p={p} open={false} />
            ))}
          </div>
        )}
      </Card>
      <ConfirmDialog open={closing !== null} text={t("trading.closeConfirm")} onConfirm={() => void confirmClose()} onCancel={() => setClosing(null)} />
    </div>
  );
}
