import { useMemo, useState, type ReactNode } from "react";
import { Icon } from "../components/icons";
import { Button, Card, ChainBadge, Chip, ConfirmDialog, Delta, EmptyState, Info, LoadState, PageHeader, Sheet } from "../components/ui";
import { useI18n } from "../i18n";
import { api } from "../services/api";
import { formatDateTime, formatEur, formatSignedEur, formatUsdPrice, pnlClass, toNumber } from "../services/format";
import { useApi } from "../services/hooks";
import type { Position } from "../services/types";

type Filter = "all" | "wins" | "losses";
const FILTERS: Filter[] = ["all", "wins", "losses"];

function matches(p: Position, f: Filter): boolean {
  const v = toNumber(p.pnl_eur) ?? 0;
  return f === "all" || (f === "wins" ? v > 0 : v < 0);
}

function tokenName(p: Position): string {
  return p.symbol || p.address.slice(0, 6);
}

/** All fields of one position (open card and detail sheet). */
function PositionFields({ p, open }: { p: Position; open: boolean }) {
  const { t, lang } = useI18n();
  const items: [ReactNode, ReactNode][] = [
    [t("trading.entry"), formatUsdPrice(p.entry_price_usd, lang)],
    [open ? t("trading.current") : t("trading.exit"), formatUsdPrice(open ? p.last_price_usd : p.exit_price_usd, lang)],
    [
      <>
        {t("trading.stopLoss")} <Info term="stop_loss" />
      </>,
      formatUsdPrice(p.stop_price_usd, lang),
    ],
    [
      <>
        {t("trading.takeProfit")} <Info term="take_profit" />
      </>,
      formatUsdPrice(p.tp_price_usd, lang),
    ],
    [t("trading.size"), formatEur(p.cost_eur, lang, 4)],
    [t("trading.opened"), formatDateTime(p.opened_at, lang)],
  ];
  if (!open) {
    items.push([t("trading.closedAt"), formatDateTime(p.closed_at, lang)]);
    items.push([t("trading.reason"), p.exit_reason ? t(`trading.exitReason.${p.exit_reason}`) : "–"]);
  }
  return (
    <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm sm:grid-cols-4">
      {items.map(([label, value], i) => (
        <div key={i} className="min-w-0">
          <dt className="flex items-center gap-1 text-xs text-muted">{label}</dt>
          <dd className="tabular mt-0.5 font-medium">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function ExternalChart({ url }: { url: string | null }) {
  const { t } = useI18n();
  if (!url) return null;
  return (
    <a href={url} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-11 items-center gap-1.5 text-sm font-medium text-accent underline-offset-2 hover:underline">
      {t("trading.dexscreener")}
      <Icon name="external" className="h-4 w-4" />
    </a>
  );
}

function OpenPositionCard({ p, onClose }: { p: Position; onClose: () => void }) {
  const { t, lang, pick } = useI18n();
  return (
    <article className="rounded-lg bg-surface2 p-4">
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex min-w-0 items-center gap-2.5">
          <h3 className="truncate text-base font-semibold">{tokenName(p)}</h3>
          <ChainBadge chain={p.chain} />
          <span className="text-xs text-muted">
            {p.strategy} v{p.strategy_version}
          </span>
        </div>
        <Delta value={toNumber(p.pnl_eur)} size="md">
          {formatSignedEur(p.pnl_eur, lang, 4)}
        </Delta>
      </header>
      <div className="mt-4">
        <PositionFields p={p} open />
      </div>
      {pick(p.reason) && <p className="mt-3 text-xs text-muted">{pick(p.reason)}</p>}
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <ExternalChart url={p.url} />
        <Button variant="outlined" onClick={onClose} className="ml-auto">
          {t("trading.closeNow")}
        </Button>
      </div>
    </article>
  );
}

function ClosedList({ positions, onOpen }: { positions: Position[]; onOpen: (p: Position) => void }) {
  const { t, lang } = useI18n();
  return (
    <>
      {/* Desktop/tablet: table with sticky header and right-aligned numbers. */}
      <div className="hidden max-h-[70vh] overflow-auto md:block">
        <table className="w-full text-sm">
          <caption className="sr-only">{t("trading.closed")}</caption>
          <thead className="sticky top-0 z-10 bg-surface text-xs text-muted">
            <tr className="border-b border-line text-left">
              <th scope="col" className="py-2.5 pr-3 font-medium">
                {t("trading.token")}
              </th>
              <th scope="col" className="py-2.5 pr-3 font-medium">
                {t("trading.strategy")}
              </th>
              <th scope="col" className="py-2.5 pr-3 font-medium">
                {t("trading.closedAt")}
              </th>
              <th scope="col" className="py-2.5 pr-3 font-medium">
                {t("trading.reason")}
              </th>
              <th scope="col" className="py-2.5 pr-3 text-right font-medium">
                {t("trading.size")}
              </th>
              <th scope="col" className="py-2.5 text-right font-medium">
                {t("trading.pnl")}
              </th>
            </tr>
          </thead>
          <tbody>
            {positions.map((p) => (
              <tr key={p.id} className="border-b border-line last:border-b-0 hover:bg-surface2">
                <td className="py-1 pr-3">
                  <button
                    type="button"
                    onClick={() => onOpen(p)}
                    className="flex min-h-11 items-center gap-2 rounded-sm text-left font-semibold text-text hover:text-accent"
                    aria-haspopup="dialog"
                  >
                    <ChainBadge chain={p.chain} />
                    <span className="truncate">{tokenName(p)}</span>
                  </button>
                </td>
                <td className="py-1 pr-3 text-muted">
                  {p.strategy} v{p.strategy_version}
                </td>
                <td className="tabular py-1 pr-3 whitespace-nowrap text-muted">{formatDateTime(p.closed_at, lang)}</td>
                <td className="py-1 pr-3">{p.exit_reason ? t(`trading.exitReason.${p.exit_reason}`) : "–"}</td>
                <td className="tabular py-1 pr-3 text-right">{formatEur(p.cost_eur, lang, 2)}</td>
                <td className={`tabular py-1 text-right font-semibold ${pnlClass(p.pnl_eur)}`}>{formatSignedEur(p.pnl_eur, lang, 4)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {/* Phone: one tappable row per trade. */}
      <ul className="divide-y divide-line md:hidden">
        {positions.map((p) => (
          <li key={p.id}>
            <button type="button" onClick={() => onOpen(p)} aria-haspopup="dialog" className="flex min-h-14 w-full items-center gap-3 py-2.5 text-left">
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <span className="truncate font-semibold">{tokenName(p)}</span>
                  <ChainBadge chain={p.chain} />
                </div>
                <div className="tabular mt-0.5 truncate text-xs text-muted">
                  {formatDateTime(p.closed_at, lang)} · {p.exit_reason ? t(`trading.exitReason.${p.exit_reason}`) : "–"}
                </div>
              </div>
              <Delta value={toNumber(p.pnl_eur)}>{formatSignedEur(p.pnl_eur, lang, 4)}</Delta>
              <Icon name="chevronRight" className="h-4 w-4 shrink-0 text-muted" />
            </button>
          </li>
        ))}
      </ul>
    </>
  );
}

export function TradingPage() {
  const { t, lang, pick } = useI18n();
  const openState = useApi<{ positions: Position[] }>("/api/positions?status=open", { refreshMs: 15_000, events: ["trade"] });
  const closedState = useApi<{ positions: Position[] }>("/api/positions?status=closed&limit=200", { refreshMs: 60_000, events: ["trade"] });
  const [closing, setClosing] = useState<number | null>(null);
  const [filter, setFilter] = useState<Filter>("all");
  const [detail, setDetail] = useState<Position | null>(null);
  const closed = useMemo(() => closedState.data?.positions ?? [], [closedState.data]);
  const counts = useMemo(() => Object.fromEntries(FILTERS.map((f) => [f, closed.filter((p) => matches(p, f)).length])) as Record<Filter, number>, [closed]);
  const shown = useMemo(() => closed.filter((p) => matches(p, filter)), [closed, filter]);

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
    <div className="space-y-6">
      <PageHeader title={t("trading.title")} />
      <section aria-labelledby="open-positions">
        <h2 id="open-positions" className="text-title mb-3 font-semibold">
          {t("trading.open")}
          {openState.data && openState.data.positions.length > 0 && <span className="tabular ml-2 text-base font-normal text-muted">{openState.data.positions.length}</span>}
        </h2>
        {!openState.data ? (
          <LoadState loading={openState.loading} error={openState.error} onRetry={openState.reload} />
        ) : openState.data.positions.length === 0 ? (
          <Card variant="flat">
            <EmptyState compact>{t("trading.noOpen")}</EmptyState>
          </Card>
        ) : (
          <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
            {openState.data.positions.map((p) => (
              <OpenPositionCard key={p.id} p={p} onClose={() => setClosing(p.id)} />
            ))}
          </div>
        )}
      </section>
      <Card
        title={t("trading.closed")}
        action={
          closed.length > 0 && (
            <div className="flex flex-wrap gap-2" role="group" aria-label={t("trading.filter")}>
              {FILTERS.map((f) => (
                <Chip key={f} selected={filter === f} onClick={() => setFilter(f)} count={counts[f]}>
                  {t(`trading.filters.${f}`)}
                </Chip>
              ))}
            </div>
          )
        }
      >
        {!closedState.data ? (
          <LoadState loading={closedState.loading} error={closedState.error} onRetry={closedState.reload} />
        ) : shown.length === 0 ? (
          <EmptyState compact>{t("app.empty")}</EmptyState>
        ) : (
          <ClosedList positions={shown} onOpen={setDetail} />
        )}
      </Card>
      <Sheet
        open={detail !== null}
        onClose={() => setDetail(null)}
        wide
        title={
          detail && (
            <span className="flex flex-wrap items-center gap-2">
              {tokenName(detail)} <ChainBadge chain={detail.chain} />
            </span>
          )
        }
      >
        {detail && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-md bg-surface2 p-3">
              <span className="text-sm text-muted">
                {detail.strategy} v{detail.strategy_version}
              </span>
              <Delta value={toNumber(detail.pnl_eur)} size="md">
                {t("trading.pnl")} {formatSignedEur(detail.pnl_eur, lang, 4)}
              </Delta>
            </div>
            <PositionFields p={detail} open={false} />
            {pick(detail.reason) && <p className="text-sm text-muted">{pick(detail.reason)}</p>}
            <ExternalChart url={detail.url} />
          </div>
        )}
      </Sheet>
      <ConfirmDialog open={closing !== null} text={t("trading.closeConfirm")} onConfirm={() => void confirmClose()} onCancel={() => setClosing(null)} />
    </div>
  );
}
