"""Optimizer: produces **proposals only**. It never changes an active strategy.

A proposal contains new parameters, a plain-language reason and backtest + paper metrics.
Only after the operator clicks "Approve" in the dashboard is a new strategy version
created and activated. Every version is kept and can be re-activated (rollback).
"""

from __future__ import annotations

import asyncio
import itertools
import json
import random
from collections.abc import Sequence
from datetime import timedelta
from decimal import Decimal
from typing import Any

from chains.models import Candle
from chains.provider import ChainDataProvider
from core import clock
from core.http import SourceError
from core.money import D
from database.db import Database
from optimization.backtest import PoolSeries, run_backtest
from trading import metrics
from trading.strategies import STRATEGIES, Params, StrategyStore, dump_params, load_params

MAX_POOLS = 12
SAMPLE_SIZE = 60
MIN_VALIDATION_TRADES = 5


def candidate_params(
    base: Params, space: dict[str, tuple[Decimal, Decimal, Decimal]], seed: int = 7
) -> list[Params]:
    axes: list[list[Decimal]] = []
    names = list(space)
    for name in names:
        low, high, step = space[name]
        values = []
        v = low
        while v <= high:
            values.append(v)
            v += step
        axes.append(values)
    combos = list(itertools.product(*axes))
    rng = random.Random(seed)  # deterministic – the same data gives the same proposal
    rng.shuffle(combos)
    return [{**base, **dict(zip(names, combo, strict=True))} for combo in combos[:SAMPLE_SIZE]]


def choose(
    strategy_name: str, current: Params, series: Sequence[PoolSeries]
) -> dict[str, Any] | None:
    """Pick the best parameters on *training*, confirm on *validation*, report *test*."""
    strategy = STRATEGIES[strategy_name]
    baseline = run_backtest(strategy, current, series)
    scored = []
    for params in candidate_params(current, strategy.search_space):
        if params == current:
            continue
        r = run_backtest(strategy, params, series)
        scored.append((r.splits["train"].net_usd, params, r))
    scored.sort(key=lambda x: x[0], reverse=True)
    best = None
    for _, params, r in scored[:5]:
        val = r.splits["validation"]
        if val.trades < MIN_VALIDATION_TRADES:
            continue
        if best is None or val.net_usd > best[1].splits["validation"].net_usd:
            best = (params, r)
    if best is None:
        return None
    params, r = best
    base_val = baseline.splits["validation"].net_usd
    if r.splits["validation"].net_usd <= base_val or r.splits["validation"].net_usd <= 0:
        return None
    if r.splits["test"].net_usd < baseline.splits["test"].net_usd:
        return None  # better in validation but worse out-of-sample: not convincing
    return {"params": params, "result": r.as_dict(), "baseline": baseline.as_dict()}


class Optimizer:
    def __init__(self, db: Database, providers: dict[str, ChainDataProvider]) -> None:
        self.db = db
        self.providers = providers
        self.store = StrategyStore(db)
        self.running = False
        self.last_run: str | None = None

    async def _pools(self) -> list[tuple[str, str, Decimal]]:
        since = clock.iso(clock.now() - timedelta(days=7))
        rows = await self.db.fetchall(
            "SELECT chain, pair_address, liquidity_usd FROM tokens WHERE pair_address != '' "
            "AND liquidity_usd IS NOT NULL AND status IN ('traded', 'watch', 'expired') "
            "AND updated_at >= ? ORDER BY CASE status WHEN 'traded' THEN 0 ELSE 1 END, "
            "updated_at DESC LIMIT ?",
            (since, MAX_POOLS),
        )
        return [(r["chain"], r["pair_address"], D(r["liquidity_usd"])) for r in rows]

    async def _candles(self, chain: str, pool: str) -> list[Candle]:
        provider = self.providers[chain]
        try:
            candles = await provider.ohlcv(pool, "minute", 5, 1000)
        except SourceError:
            candles = []
        if candles:
            await self.db.executemany(
                "INSERT OR REPLACE INTO candles(chain, pool, timeframe, ts, o, h, l, c, v) "
                "VALUES(?, ?, '5m', ?, ?, ?, ?, ?, ?)",
                [
                    (
                        chain,
                        pool,
                        c.ts,
                        str(c.open),
                        str(c.high),
                        str(c.low),
                        str(c.close),
                        str(c.volume),
                    )
                    for c in candles
                ],
            )
            return candles
        rows = await self.db.fetchall(
            "SELECT * FROM candles WHERE chain = ? AND pool = ? AND timeframe = '5m' ORDER BY ts",
            (chain, pool),
        )
        return [
            Candle(r["ts"], D(r["o"]), D(r["h"]), D(r["l"]), D(r["c"]), D(r["v"])) for r in rows
        ]

    async def collect(self) -> list[PoolSeries]:
        series = []
        for chain, pool, liquidity in await self._pools():
            provider = self.providers.get(chain)
            if provider is None:
                continue
            candles = await self._candles(chain, pool)
            if len(candles) < 50:
                continue
            try:
                fee = await provider.network_fee_usd()
            except SourceError:
                continue
            series.append(PoolSeries(chain, pool, candles, liquidity, fee, provider.cost))
        return series

    async def run(self, series: Sequence[PoolSeries] | None = None) -> int:
        """Create proposals. Returns how many were created."""
        if self.running:
            return 0
        self.running = True
        try:
            data = list(series) if series is not None else await self.collect()
            created = 0
            paper = await metrics.closed_trades(self.db)
            for active in await self.store.active():
                if not data:
                    break
                # CPU-heavy: run in a thread so the bot loop and dashboard stay responsive.
                found = await asyncio.to_thread(choose, active.strategy.name, active.params, data)
                if found is None:
                    continue
                await self._save(
                    active.strategy.name,
                    active.version,
                    active.params,
                    found,
                    metrics.compute([t for t in paper if t.strategy == active.strategy.name]),
                )
                created += 1
            self.last_run = clock.iso(clock.now())
            return created
        finally:
            self.running = False

    async def _save(
        self,
        name: str,
        version: int,
        current: Params,
        found: dict[str, Any],
        paper: metrics.Metrics,
    ) -> None:
        params: Params = found["params"]
        changes = {k: (current[k], v) for k, v in params.items() if current.get(k) != v}
        change_de = ", ".join(f"{k}: {a} → {b}" for k, (a, b) in changes.items())
        val = found["result"]["splits"]["validation"]
        base_val = found["baseline"]["splits"]["validation"]
        reason_de = (
            f"Im Backtest (Validierungszeitraum) {val['trades']} Trades mit "
            f"{D(val['net_usd']):.2f} $ netto statt {D(base_val['net_usd']):.2f} $ mit den "
            f"aktuellen Werten. Änderungen: {change_de}. Hinweis: Backtests sind nur ein grober "
            "Hinweis, keine Garantie."
        )
        reason_en = (
            f"In the backtest (validation period) {val['trades']} trades with "
            f"${D(val['net_usd']):.2f} net instead of ${D(base_val['net_usd']):.2f} with the "
            f"current values. Changes: {change_de}. Note: backtests are only a rough hint, "
            "not a guarantee."
        )
        await self.db.execute(
            "UPDATE strategy_proposals SET status = 'superseded' WHERE strategy = ? "
            "AND status = 'pending'",
            (name,),
        )
        await self.db.execute(
            "INSERT INTO strategy_proposals(strategy, base_version, params, reason_de, "
            "reason_en, metrics, status, created_at) VALUES(?, ?, ?, ?, ?, ?, 'pending', ?)",
            (
                name,
                version,
                dump_params(params),
                reason_de,
                reason_en,
                json.dumps(
                    {
                        "backtest": found["result"],
                        "baseline": found["baseline"],
                        "paper_current_version": paper.as_dict(),
                    }
                ),
                clock.iso(clock.now()),
            ),
        )

    async def approve(self, proposal_id: int) -> int:
        row = await self.db.fetchone(
            "SELECT * FROM strategy_proposals WHERE id = ? AND status = 'pending'", (proposal_id,)
        )
        if row is None:
            raise ValueError("proposal not pending")
        version = await self.store.create_version(
            row["strategy"], load_params(row["params"]), "proposal", f"Vorschlag #{proposal_id}"
        )
        await self.store.activate(row["strategy"], version)
        await self.db.execute(
            "UPDATE strategy_proposals SET status = 'approved', decided_at = ?, "
            "resulting_version = ? WHERE id = ?",
            (clock.iso(clock.now()), version, proposal_id),
        )
        return version

    async def reject(self, proposal_id: int) -> None:
        row = await self.db.fetchone(
            "SELECT 1 FROM strategy_proposals WHERE id = ? AND status = 'pending'", (proposal_id,)
        )
        if row is None:
            raise ValueError("proposal not pending")
        await self.db.execute(
            "UPDATE strategy_proposals SET status = 'rejected', decided_at = ? WHERE id = ?",
            (clock.iso(clock.now()), proposal_id),
        )
