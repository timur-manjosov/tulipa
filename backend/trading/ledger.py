"""Paper-trading ledger: books confirmed fills atomically (position + trade + fees + cash).

Only ``ConfirmedFill`` objects sealed by the RISK MANAGER are accepted. Inside the
transaction the kill switches are read again from the database – a last line of defence.
Order ids are UNIQUE, so the same order can never be booked twice (idempotency).
"""

from __future__ import annotations

import sqlite3
from decimal import Decimal

from core import clock
from core.money import D
from database.db import Database, Row
from risk.manager import R_DAILY, R_HALT, R_MANUAL, R_SEAL, RiskManager, RiskViolation
from risk.orders import ConfirmedFill
from trading.strategies import time_stop


async def _cash(db: Database) -> Decimal:
    row = await db.fetchone("SELECT cash_eur FROM risk_state WHERE id = 1")
    if row is None:
        raise RiskViolation(R_HALT)
    return D(row["cash_eur"])


async def _insert_fees(db: Database, trade_id: int, fill: ConfirmedFill) -> Decimal:
    total = Decimal(0)
    for kind, usd in fill.quote.costs.as_dict().items():
        eur = usd * fill.fx_usd_eur
        total += eur
        await db.execute(
            "INSERT INTO fees(trade_id, kind, amount_eur) VALUES(?, ?, ?)",
            (trade_id, kind, str(eur)),
        )
    return total


async def _bump_daily(
    db: Database,
    day: str,
    *,
    opened: int = 0,
    closed: int = 0,
    pnl: Decimal = Decimal(0),
    fees: Decimal = Decimal(0),
) -> None:
    """Update daily statistics with Decimal maths (no float for money)."""
    row = await db.fetchone("SELECT * FROM daily_stats WHERE day = ?", (day,))
    if row is None:
        return
    await db.execute(
        "UPDATE daily_stats SET trades_opened = ?, trades_closed = ?, realized_pnl_eur = ?, "
        "fees_eur = ? WHERE day = ?",
        (
            int(row["trades_opened"]) + opened,
            int(row["trades_closed"]) + closed,
            str(D(row["realized_pnl_eur"]) + pnl),
            str(D(row["fees_eur"]) + fees),
            day,
        ),
    )


async def book_entry(db: Database, risk: RiskManager, fill: ConfirmedFill) -> int | None:
    """Open a position. Returns the position id, or None for a duplicate order."""
    if not risk.verify(fill) or fill.entry is None or fill.side != "buy":
        raise RiskViolation(R_SEAL)
    approved = fill.entry
    req = approved.request
    q = fill.quote
    fx = fill.fx_usd_eur
    now = clock.iso(clock.now())
    cost_eur = q.net_usd * fx
    fees_eur = q.costs.fees * fx
    slip_eur = q.costs.slippage_like * fx
    try:
        async with db.transaction():
            state = await db.fetchone("SELECT * FROM risk_state WHERE id = 1")
            if state is None or state["system_halt"]:
                raise RiskViolation(R_HALT)
            if state["manual_kill"]:
                raise RiskViolation(R_MANUAL)
            if state["daily_limit_active"]:
                raise RiskViolation(R_DAILY)
            cash = await _cash(db)
            if cost_eur > cash:
                raise RiskViolation(R_HALT)
            stop = q.fill_price * (1 - req.stop_pct / 100)
            tp = q.fill_price * (1 + req.tp_pct / 100)
            pos_id = await db.execute(
                "INSERT INTO positions(order_id, chain, address, symbol, pair_address, strategy, "
                "strategy_version, status, opened_at, qty, entry_price_usd, entry_mid_usd, "
                "stop_price_usd, tp_price_usd, time_stop_at, cost_eur, entry_fees_eur, fx_entry, "
                "last_price_usd, last_price_at, liquidity_usd, planned_loss_eur, entry_reason_de, "
                "entry_reason_en) VALUES(?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?, ?, ?, ?, ?, ?, ?, "
                "?, ?, ?, ?, ?, ?, ?)",
                (
                    fill.order_id,
                    req.chain,
                    req.address,
                    req.symbol,
                    req.pair_address,
                    req.strategy,
                    req.strategy_version,
                    now,
                    str(q.qty),
                    str(q.fill_price),
                    str(q.mid_price),
                    str(stop),
                    str(tp),
                    clock.iso(time_stop(req.time_stop_min)),
                    str(cost_eur),
                    str(fees_eur + slip_eur),
                    str(fx),
                    str(q.mid_price),
                    now,
                    str(fill.snapshot.liquidity_usd),
                    str(approved.planned_loss_eur),
                    req.reason_de,
                    req.reason_en,
                ),
            )
            trade_id = await db.execute(
                "INSERT INTO trades(order_id, position_id, side, chain, address, ts, qty, "
                "mid_price_usd, fill_price_usd, notional_eur, fees_eur, slippage_eur, fx_rate, "
                "reason, strategy, strategy_version) VALUES(?, ?, 'buy', ?, ?, ?, ?, ?, ?, ?, ?, "
                "?, ?, ?, ?, ?)",
                (
                    fill.order_id,
                    pos_id,
                    req.chain,
                    req.address,
                    now,
                    str(q.qty),
                    str(q.mid_price),
                    str(q.fill_price),
                    str(cost_eur),
                    str(fees_eur),
                    str(slip_eur),
                    str(fx),
                    "entry",
                    req.strategy,
                    req.strategy_version,
                ),
            )
            await _insert_fees(db, trade_id, fill)
            await db.execute(
                "UPDATE risk_state SET cash_eur = ?, updated_at = ? WHERE id = 1",
                (str(cash - cost_eur), now),
            )
            await _bump_daily(db, risk.rstate.trading_day, opened=1, fees=fees_eur)
            await db.execute(
                "UPDATE tokens SET status = 'traded', updated_at = ? WHERE chain = ? "
                "AND address = ?",
                (now, req.chain, req.address),
            )
    except sqlite3.IntegrityError:
        return None  # duplicate order id – already booked
    await risk.reload_cash()
    return pos_id


async def book_exit(db: Database, risk: RiskManager, fill: ConfirmedFill) -> Decimal | None:
    """Close a position. Returns realized P&L in EUR, or None if already closed."""
    if not risk.verify(fill) or fill.exit is None or fill.side != "sell":
        raise RiskViolation(R_SEAL)
    req = fill.exit.request
    q = fill.quote
    fx = fill.fx_usd_eur
    now = clock.iso(clock.now())
    proceeds = q.net_usd * fx  # may be negative if fees exceed the value (dust)
    fees_eur = q.costs.fees * fx
    slip_eur = q.costs.slippage_like * fx
    try:
        async with db.transaction():
            pos: Row | None = await db.fetchone(
                "SELECT * FROM positions WHERE id = ? AND status = 'open'", (req.position_id,)
            )
            if pos is None:
                return None
            pnl = proceeds - D(pos["cost_eur"])
            await db.execute(
                "UPDATE positions SET status = 'closed', closed_at = ?, exit_price_usd = ?, "
                "proceeds_eur = ?, exit_fees_eur = ?, pnl_eur = ?, exit_reason = ?, "
                "last_price_usd = ?, last_price_at = ? WHERE id = ?",
                (
                    now,
                    str(q.fill_price),
                    str(proceeds),
                    str(fees_eur + slip_eur),
                    str(pnl),
                    req.reason,
                    str(q.mid_price),
                    now,
                    req.position_id,
                ),
            )
            trade_id = await db.execute(
                "INSERT INTO trades(order_id, position_id, side, chain, address, ts, qty, "
                "mid_price_usd, fill_price_usd, notional_eur, fees_eur, slippage_eur, fx_rate, "
                "pnl_eur, reason, strategy, strategy_version) VALUES(?, ?, 'sell', ?, ?, ?, ?, ?, "
                "?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    fill.order_id,
                    req.position_id,
                    pos["chain"],
                    pos["address"],
                    now,
                    str(q.qty),
                    str(q.mid_price),
                    str(q.fill_price),
                    str(proceeds),
                    str(fees_eur),
                    str(slip_eur),
                    str(fx),
                    str(pnl),
                    req.reason,
                    pos["strategy"],
                    pos["strategy_version"],
                ),
            )
            await _insert_fees(db, trade_id, fill)
            cash = await _cash(db)
            await db.execute(
                "UPDATE risk_state SET cash_eur = ?, updated_at = ? WHERE id = 1",
                (str(cash + proceeds), now),
            )
            await _bump_daily(db, risk.rstate.trading_day, closed=1, pnl=pnl, fees=fees_eur)
    except sqlite3.IntegrityError:
        return None
    await risk.reload_cash()
    return pnl
