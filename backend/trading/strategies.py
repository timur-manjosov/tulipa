"""Trading strategies (simple, explainable) and their versioned parameters.

A strategy only produces a *signal*. Whether a trade happens is decided by the RISK
MANAGER. Strategies are never changed automatically: new parameters are proposals that the
operator approves in the dashboard (see ``optimization/``). Every version is stored and
can be re-activated (rollback).
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from chains.models import Candle, PairSnapshot
from core import clock
from core.money import ZERO, D
from database.db import Database

Params = dict[str, Decimal]


@dataclass(frozen=True)
class Signal:
    strategy: str
    version: int
    stop_pct: Decimal
    tp_pct: Decimal
    time_stop_min: int
    reason_de: str
    reason_en: str


class Strategy:
    name: str
    title_de: str
    title_en: str
    description_de: str
    description_en: str
    defaults: Params
    # Bounds for the optimizer (min, max, step) – keeps proposals sane.
    search_space: dict[str, tuple[Decimal, Decimal, Decimal]]

    def evaluate(
        self,
        snap: PairSnapshot,
        score: int,
        liquidity_history: Sequence[tuple[datetime, Decimal]],
        params: Params,
        version: int,
    ) -> Signal | None:
        raise NotImplementedError

    def backtest_entry(self, candles: Sequence[Candle], i: int, params: Params) -> bool:
        """Candle-based approximation of the entry rule (5-minute candles)."""
        raise NotImplementedError

    def _signal(self, params: Params, version: int, de: str, en: str) -> Signal:
        return Signal(
            self.name,
            version,
            params["stop_pct"],
            params["tp_pct"],
            int(params["time_stop_min"]),
            de,
            en,
        )


def _ret(candles: Sequence[Candle], i: int, lookback: int) -> Decimal:
    if i - lookback < 0 or candles[i - lookback].close <= 0:
        return ZERO
    return (candles[i].close / candles[i - lookback].close - 1) * 100


class ListingMomentum(Strategy):
    name = "listing_momentum"
    title_de = "Momentum nach Listing"
    title_en = "Post-listing momentum"
    description_de = (
        "Kauft junge Token (unter 24 Stunden), deren Kurs in der letzten Stunde und den "
        "letzten 5 Minuten steigt, wenn mehr gekauft als verkauft wird und der Score hoch "
        "genug ist. Fester Stop-Loss, Take-Profit und Zeitstopp."
    )
    description_en = (
        "Buys young tokens (under 24 hours) whose price is rising over the last hour and the "
        "last 5 minutes, when buys outnumber sells and the score is high enough. Fixed "
        "stop-loss, take-profit and time stop."
    )
    defaults: Params = {
        "min_score": Decimal(55),
        "min_change_h1": Decimal(8),
        "min_change_m5": Decimal("1.5"),
        "max_age_hours": Decimal(24),
        "min_buy_ratio": Decimal("0.55"),
        "stop_pct": Decimal(10),
        "tp_pct": Decimal(35),
        "time_stop_min": Decimal(120),
    }
    search_space = {
        "min_change_h1": (Decimal(4), Decimal(20), Decimal(4)),
        "min_change_m5": (Decimal(1), Decimal(4), Decimal(1)),
        "stop_pct": (Decimal(8), Decimal(14), Decimal(2)),
        "tp_pct": (Decimal(25), Decimal(45), Decimal(5)),
        "time_stop_min": (Decimal(60), Decimal(180), Decimal(60)),
    }

    def evaluate(
        self,
        snap: PairSnapshot,
        score: int,
        liquidity_history: Sequence[tuple[datetime, Decimal]],
        params: Params,
        version: int,
    ) -> Signal | None:
        if score < params["min_score"] or snap.pair_created_at is None:
            return None
        age_h = Decimal((clock.now() - snap.pair_created_at).total_seconds()) / 3600
        trades = snap.buys_h1 + snap.sells_h1
        ratio = Decimal(snap.buys_h1) / trades if trades else ZERO
        if (
            age_h <= params["max_age_hours"]
            and snap.change_h1 >= params["min_change_h1"]
            and snap.change_m5 >= params["min_change_m5"]
            and ratio >= params["min_buy_ratio"]
        ):
            return self._signal(
                params,
                version,
                f"Momentum: +{snap.change_h1:.1f} % in 1 h, +{snap.change_m5:.1f} % in 5 min, "
                f"{ratio:.0%} Käufe, Score {score}.",
                f"Momentum: +{snap.change_h1:.1f} % in 1h, +{snap.change_m5:.1f} % in 5m, "
                f"{ratio:.0%} buys, score {score}.",
            )
        return None

    def backtest_entry(self, candles: Sequence[Candle], i: int, params: Params) -> bool:
        if i < 12 or Decimal(i * 5) / 60 > params["max_age_hours"]:
            return False
        return (
            _ret(candles, i, 12) >= params["min_change_h1"]
            and _ret(candles, i, 1) >= params["min_change_m5"]
        )


class LiquidityBreakout(Strategy):
    name = "liquidity_breakout"
    title_de = "Liquiditäts-Ausbruch"
    title_en = "Liquidity breakout"
    description_de = (
        "Kauft, wenn die Liquidität eines beobachteten Tokens deutlich wächst (neues Kapital "
        "fließt in den Pool), der Kurs steigt und das Volumen gerade anzieht."
    )
    description_en = (
        "Buys when a watched token's liquidity grows clearly (new capital flows into the "
        "pool), the price is rising and volume is accelerating."
    )
    defaults: Params = {
        "min_score": Decimal(50),
        "min_liquidity_growth_pct": Decimal(20),
        "min_history_minutes": Decimal(15),
        "min_change_h1": Decimal(3),
        "min_volume_accel": Decimal("1.2"),
        "stop_pct": Decimal(9),
        "tp_pct": Decimal(30),
        "time_stop_min": Decimal(180),
    }
    search_space = {
        "min_volume_accel": (Decimal("1.0"), Decimal("2.0"), Decimal("0.25")),
        "min_change_h1": (Decimal(0), Decimal(10), Decimal(2)),
        "stop_pct": (Decimal(7), Decimal(13), Decimal(2)),
        "tp_pct": (Decimal(25), Decimal(40), Decimal(5)),
        "time_stop_min": (Decimal(60), Decimal(240), Decimal(60)),
    }

    def evaluate(
        self,
        snap: PairSnapshot,
        score: int,
        liquidity_history: Sequence[tuple[datetime, Decimal]],
        params: Params,
        version: int,
    ) -> Signal | None:
        if score < params["min_score"] or not liquidity_history:
            return None
        first_ts, first_liq = liquidity_history[0]
        minutes = Decimal((clock.now() - first_ts).total_seconds()) / 60
        if minutes < params["min_history_minutes"] or first_liq <= 0:
            return None
        growth = (snap.liquidity_usd / first_liq - 1) * 100
        accel = (snap.volume_m5 * 12 / snap.volume_h1) if snap.volume_h1 > 0 else ZERO
        if (
            growth >= params["min_liquidity_growth_pct"]
            and snap.change_h1 >= params["min_change_h1"]
            and accel >= params["min_volume_accel"]
        ):
            return self._signal(
                params,
                version,
                f"Liquidität +{growth:.0f} % in {minutes:.0f} min, Volumen zieht an "
                f"(×{accel:.1f}), Kurs 1 h +{snap.change_h1:.1f} %.",
                f"Liquidity +{growth:.0f} % in {minutes:.0f} min, volume accelerating "
                f"(×{accel:.1f}), price 1h +{snap.change_h1:.1f} %.",
            )
        return None

    def backtest_entry(self, candles: Sequence[Candle], i: int, params: Params) -> bool:
        # Liquidity history is not available in OHLCV data; volume acceleration is the proxy.
        if i < 12:
            return False
        window = sum((c.volume for c in candles[i - 11 : i + 1]), ZERO)
        if window <= 0:
            return False
        accel = candles[i].volume * 12 / window
        return (
            accel >= params["min_volume_accel"] and _ret(candles, i, 12) >= params["min_change_h1"]
        )


STRATEGIES: dict[str, Strategy] = {s.name: s for s in (ListingMomentum(), LiquidityBreakout())}


# ------------------------------------------------------------------ versioned storage
def dump_params(params: Params) -> str:
    return json.dumps({k: str(v) for k, v in params.items()}, sort_keys=True)


def load_params(text: str) -> Params:
    return {k: D(v) for k, v in json.loads(text).items()}


@dataclass(frozen=True)
class ActiveStrategy:
    strategy: Strategy
    version: int
    params: Params


class StrategyStore:
    def __init__(self, db: Database) -> None:
        self.db = db

    async def ensure_defaults(self) -> None:
        now = clock.iso(clock.now())
        for s in STRATEGIES.values():
            row = await self.db.fetchone("SELECT 1 FROM strategies WHERE name = ?", (s.name,))
            if row is None:
                await self.db.execute(
                    "INSERT INTO strategies(name, version, params, active, source, note, "
                    "created_at) VALUES(?, 1, ?, 1, 'default', 'Startversion', ?)",
                    (s.name, dump_params(s.defaults), now),
                )

    async def active(self) -> list[ActiveStrategy]:
        rows = await self.db.fetchall("SELECT * FROM strategies WHERE active = 1 ORDER BY name")
        out = []
        for row in rows:
            strategy = STRATEGIES.get(row["name"])
            if strategy is not None:
                params = {**strategy.defaults, **load_params(row["params"])}
                out.append(ActiveStrategy(strategy, int(row["version"]), params))
        return out

    async def versions(self, name: str) -> list[dict[str, object]]:
        rows = await self.db.fetchall(
            "SELECT * FROM strategies WHERE name = ? ORDER BY version DESC", (name,)
        )
        return [
            {
                "version": r["version"],
                "params": json.loads(r["params"]),
                "active": bool(r["active"]),
                "source": r["source"],
                "note": r["note"],
                "created_at": r["created_at"],
            }
            for r in rows
        ]

    async def create_version(self, name: str, params: Params, source: str, note: str) -> int:
        if name not in STRATEGIES:
            raise ValueError("unknown strategy")
        row = await self.db.fetchone(
            "SELECT COALESCE(MAX(version), 0) FROM strategies WHERE name = ?", (name,)
        )
        version = int(row[0]) + 1 if row else 1
        await self.db.execute(
            "INSERT INTO strategies(name, version, params, active, source, note, created_at) "
            "VALUES(?, ?, ?, 0, ?, ?, ?)",
            (name, version, dump_params(params), source, note, clock.iso(clock.now())),
        )
        return version

    async def activate(self, name: str, version: int) -> None:
        row = await self.db.fetchone(
            "SELECT 1 FROM strategies WHERE name = ? AND version = ?", (name, version)
        )
        if row is None:
            raise ValueError("unknown version")
        async with self.db.transaction():
            await self.db.execute("UPDATE strategies SET active = 0 WHERE name = ?", (name,))
            await self.db.execute(
                "UPDATE strategies SET active = 1 WHERE name = ? AND version = ?", (name, version)
            )


def time_stop(minutes: int) -> datetime:
    return clock.now() + timedelta(minutes=minutes)
