"""Performance metrics – computed only from real paper results, never estimated."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from core import clock
from core.money import ZERO, D
from database.db import Database

SLIPPAGE_KINDS = ("spread", "slippage", "price_impact")
FEE_KINDS = ("network_fee", "dex_fee")


@dataclass(frozen=True)
class ClosedTrade:
    position_id: int
    chain: str
    strategy: str
    pnl_eur: Decimal
    opened_at: datetime
    closed_at: datetime
    fees_eur: Decimal
    slippage_eur: Decimal


@dataclass
class Metrics:
    trades: int = 0
    wins: int = 0
    losses: int = 0
    net_pnl_eur: Decimal = ZERO
    gross_profit_eur: Decimal = ZERO
    gross_loss_eur: Decimal = ZERO
    fees_eur: Decimal = ZERO
    slippage_eur: Decimal = ZERO
    max_drawdown_pct: Decimal = ZERO
    avg_hold_minutes: Decimal | None = None

    @property
    def win_rate_pct(self) -> Decimal | None:
        return Decimal(self.wins) / self.trades * 100 if self.trades else None

    @property
    def avg_win_eur(self) -> Decimal | None:
        return self.gross_profit_eur / self.wins if self.wins else None

    @property
    def avg_loss_eur(self) -> Decimal | None:
        return -self.gross_loss_eur / self.losses if self.losses else None

    @property
    def profit_factor(self) -> Decimal | None:
        if self.gross_loss_eur == 0:
            return None  # undefined without losses – shown as "–"
        return self.gross_profit_eur / self.gross_loss_eur

    def as_dict(self) -> dict[str, Any]:
        def s(v: Decimal | None) -> str | None:
            return None if v is None else str(v)

        return {
            "trades": self.trades,
            "wins": self.wins,
            "losses": self.losses,
            "net_pnl_eur": str(self.net_pnl_eur),
            "win_rate_pct": s(self.win_rate_pct),
            "avg_win_eur": s(self.avg_win_eur),
            "avg_loss_eur": s(self.avg_loss_eur),
            "profit_factor": s(self.profit_factor),
            "max_drawdown_pct": str(self.max_drawdown_pct),
            "avg_hold_minutes": s(self.avg_hold_minutes),
            "fees_eur": str(self.fees_eur),
            "slippage_eur": str(self.slippage_eur),
        }


def max_drawdown_pct(equity: Iterable[Decimal]) -> Decimal:
    peak = None
    worst = ZERO
    for value in equity:
        if peak is None or value > peak:
            peak = value
        if peak and peak > 0:
            worst = max(worst, (peak - value) / peak * 100)
    return worst


def compute(trades: Sequence[ClosedTrade], start_equity: Decimal | None = None) -> Metrics:
    m = Metrics()
    hold = timedelta()
    curve = []
    running = start_equity or ZERO
    for t in sorted(trades, key=lambda x: x.closed_at):
        m.trades += 1
        m.net_pnl_eur += t.pnl_eur
        m.fees_eur += t.fees_eur
        m.slippage_eur += t.slippage_eur
        if t.pnl_eur > 0:
            m.wins += 1
            m.gross_profit_eur += t.pnl_eur
        else:
            m.losses += 1
            m.gross_loss_eur += -t.pnl_eur
        hold += t.closed_at - t.opened_at
        if start_equity is not None:
            running += t.pnl_eur
            curve.append(running)
    if m.trades:
        m.avg_hold_minutes = Decimal(hold.total_seconds()) / 60 / m.trades
    if start_equity is not None:
        m.max_drawdown_pct = max_drawdown_pct([start_equity, *curve])
    return m


async def closed_trades(db: Database, since: datetime | None = None) -> list[ClosedTrade]:
    rows = await db.fetchall(
        "SELECT * FROM positions WHERE status = 'closed' AND closed_at >= ? ORDER BY closed_at",
        (clock.iso(since) if since else "",),
    )
    cost_rows = await db.fetchall(
        "SELECT t.position_id, f.kind, f.amount_eur FROM fees f JOIN trades t ON t.id = f.trade_id"
    )
    fees: dict[int, Decimal] = {}
    slip: dict[int, Decimal] = {}
    for r in cost_rows:
        target = slip if r["kind"] in SLIPPAGE_KINDS else fees
        target[r["position_id"]] = target.get(r["position_id"], ZERO) + D(r["amount_eur"])
    return [
        ClosedTrade(
            position_id=r["id"],
            chain=r["chain"],
            strategy=r["strategy"],
            pnl_eur=D(r["pnl_eur"]),
            opened_at=clock.parse_iso(r["opened_at"]),
            closed_at=clock.parse_iso(r["closed_at"]),
            fees_eur=fees.get(r["id"], ZERO),
            slippage_eur=slip.get(r["id"], ZERO),
        )
        for r in rows
    ]


async def equity_curve(db: Database, limit: int = 2000) -> list[tuple[str, Decimal]]:
    rows = await db.fetchall(
        "SELECT ts, equity_eur FROM (SELECT * FROM performance ORDER BY id DESC LIMIT ?) "
        "ORDER BY id",
        (limit,),
    )
    return [(r["ts"], D(r["equity_eur"])) for r in rows]


async def full_report(db: Database, start_capital: Decimal) -> dict[str, Any]:
    """Overall metrics plus breakdowns by chain and strategy."""
    trades = await closed_trades(db)
    overall = compute(trades, start_capital)
    curve = [v for _, v in await equity_curve(db, limit=100000)]
    if curve:
        overall.max_drawdown_pct = max(
            overall.max_drawdown_pct, max_drawdown_pct([start_capital, *curve])
        )
    by_chain = {
        chain: compute([t for t in trades if t.chain == chain]).as_dict()
        for chain in sorted({t.chain for t in trades})
    }
    by_strategy = {
        name: compute([t for t in trades if t.strategy == name]).as_dict()
        for name in sorted({t.strategy for t in trades})
    }
    return {"overall": overall.as_dict(), "by_chain": by_chain, "by_strategy": by_strategy}
