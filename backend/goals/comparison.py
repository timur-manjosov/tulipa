"""Chain comparison – based only on what the bot actually observed and paper-traded."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from core import clock
from core.money import ZERO, D
from database.db import Database
from trading import metrics


async def compare_chains(
    db: Database, chains: list[str], fees_usd: dict[str, Decimal]
) -> dict[str, Any]:
    since = clock.iso(clock.now() - timedelta(hours=24))
    trades = await metrics.closed_trades(db)
    out: dict[str, Any] = {}
    for chain in chains:
        found = await db.fetchone(
            "SELECT COUNT(*) FROM tokens WHERE chain = ? AND first_seen >= ?", (chain, since)
        )
        rejected = await db.fetchone(
            "SELECT COUNT(*) FROM tokens WHERE chain = ? AND status = 'rejected' "
            "AND updated_at >= ?",
            (chain, since),
        )
        accepted = await db.fetchone(
            "SELECT COUNT(DISTINCT address) FROM token_analyses WHERE chain = ? "
            "AND agent = 'FILTER' AND verdict = 'accepted' AND ts >= ?",
            (chain, since),
        )
        interesting = await db.fetchone(
            "SELECT COUNT(DISTINCT address) FROM token_analyses WHERE chain = ? "
            "AND agent = 'ANALYST' AND score >= 60 AND ts >= ?",
            (chain, since),
        )
        liq_rows = await db.fetchall(
            "SELECT liquidity_usd FROM tokens WHERE chain = ? AND status IN ('watch', 'traded') "
            "AND liquidity_usd IS NOT NULL",
            (chain,),
        )
        liquidities = sorted(D(r["liquidity_usd"]) for r in liq_rows)
        median_liq = liquidities[len(liquidities) // 2] if liquidities else None
        chain_trades = [t for t in trades if t.chain == chain]
        m = metrics.compute(chain_trades)
        by_strategy: dict[str, Decimal] = {}
        for t in chain_trades:
            by_strategy[t.strategy] = by_strategy.get(t.strategy, ZERO) + t.pnl_eur
        best = max(by_strategy, key=lambda k: by_strategy[k]) if by_strategy else None
        blocked = await db.fetchone(
            "SELECT COUNT(*) FROM token_analyses WHERE chain = ? AND agent = 'RISK' "
            "AND details LIKE '%COSTS_TOO_HIGH%' AND ts >= ?",
            (chain, since),
        )
        out[chain] = {
            "found_24h": int(found[0]) if found else 0,
            "rejected_24h": int(rejected[0]) if rejected else 0,
            "accepted_24h": int(accepted[0]) if accepted else 0,
            "interesting_24h": int(interesting[0]) if interesting else 0,
            "median_liquidity_usd": str(median_liq) if median_liq is not None else None,
            "network_fee_usd": str(fees_usd[chain]) if chain in fees_usd else None,
            "rejected_for_costs_24h": int(blocked[0]) if blocked else 0,
            "metrics": m.as_dict(),
            "avg_cost_per_trade_eur": str((m.fees_eur + m.slippage_eur) / m.trades)
            if m.trades
            else None,
            "best_strategy": best,
        }
    return out
