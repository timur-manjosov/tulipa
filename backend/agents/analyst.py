"""ANALYST agent: scores tokens 0–100, comparable across chains, with a plain reason.

All inputs are relative or log-scaled (percent changes, buy ratio, log of USD volume and
liquidity), so a score of 70 means the same on Solana, Ethereum and Base.
A high score alone **never** triggers a trade – a strategy signal and the RISK MANAGER's
approval are always required as well.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from decimal import Decimal

from agents.base import Agent
from chains.models import PairSnapshot
from core.events import EventBus
from core.money import de_int
from database import repo
from database.db import Database


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def _scale(value: float, zero_at: float, full_at: float) -> float:
    return _clamp((value - zero_at) / (full_at - zero_at))


@dataclass
class Analysis:
    score: int
    components: dict[str, int] = field(default_factory=dict)
    reason_de: str = ""
    reason_en: str = ""


def score_snapshot(snap: PairSnapshot) -> Analysis:
    # Scores use floats internally – they are not money and only rank opportunities.
    m5, h1 = float(snap.change_m5), float(snap.change_h1)
    momentum = 20 * _scale(h1, 0, 50) + 10 * _scale(m5, 0, 8)
    trades_h1 = snap.buys_h1 + snap.sells_h1
    buy_ratio = snap.buys_h1 / trades_h1 if trades_h1 else 0.5
    pressure = 15 * _scale(buy_ratio, 0.5, 0.75)
    volume = 20 * _scale(math.log10(max(float(snap.volume_h1), 1)), 3.3, 5.5)
    liquidity = 20 * _scale(math.log10(max(float(snap.liquidity_usd), 1)), 3.9, 6.0)
    # Moderate volatility is good; extreme moves are dangerous.
    volatility = 15 * (1 - _scale(abs(h1), 60, 250))
    parts = {
        "momentum": round(momentum),
        "buy_pressure": round(pressure),
        "volume": round(volume),
        "liquidity": round(liquidity),
        "volatility": round(volatility),
    }
    total = round(momentum + pressure + volume + liquidity + volatility)
    total = max(0, min(100, total))
    best = max(parts, key=lambda k: parts[k])
    worst = min(parts, key=lambda k: parts[k])
    names_de = {
        "momentum": "Momentum",
        "buy_pressure": "Kaufdruck",
        "volume": "Volumen",
        "liquidity": "Liquidität",
        "volatility": "ruhige Volatilität",
    }
    names_en = {
        "momentum": "momentum",
        "buy_pressure": "buy pressure",
        "volume": "volume",
        "liquidity": "liquidity",
        "volatility": "calm volatility",
    }
    reason_de = (
        f"Score {total}/100. Stärke: {names_de[best]}, Schwäche: {names_de[worst]}. "
        f"Kurs 1 h {snap.change_h1:+.1f} %, 5 min {snap.change_m5:+.1f} %, "
        f"Käufe {buy_ratio:.0%}, Volumen 1 h {de_int(snap.volume_h1)} $, "
        f"Liquidität {de_int(snap.liquidity_usd)} $."
    )
    reason_en = (
        f"Score {total}/100. Strength: {names_en[best]}, weakness: {names_en[worst]}. "
        f"Price 1h {snap.change_h1:+.1f} %, 5m {snap.change_m5:+.1f} %, "
        f"buys {buy_ratio:.0%}, volume 1h ${snap.volume_h1:,.0f}, "
        f"liquidity ${snap.liquidity_usd:,.0f}."
    )
    return Analysis(total, parts, reason_de, reason_en)


class AnalystAgent(Agent):
    name = "ANALYST"

    def __init__(self, db: Database, bus: EventBus) -> None:
        super().__init__(db, bus)
        self._last_logged: dict[tuple[str, str], int] = {}

    async def analyse(self, snap: PairSnapshot) -> Analysis:
        result = score_snapshot(snap)
        self.state.processed += 1
        key = (snap.chain, snap.token_address)
        previous = self._last_logged.get(key)
        # Store when new or meaningfully changed, to keep the database small.
        if previous is None or abs(previous - result.score) >= 5:
            self._last_logged[key] = result.score
            await repo.add_analysis(
                self.db,
                snap.chain,
                snap.token_address,
                self.name,
                "scored",
                result.reason_de,
                result.reason_en,
                score=result.score,
                details={"components": result.components, "price_usd": snap.price_usd},
            )
            await self.db.execute(
                "UPDATE tokens SET score = ? WHERE chain = ? AND address = ?",
                (result.score, snap.chain, snap.token_address),
            )
        return result

    async def analyse_all(self, snaps: list[PairSnapshot]) -> list[tuple[PairSnapshot, Analysis]]:
        if not snaps:
            return []
        await self.report("working", f"Bewertet {len(snaps)} Token", f"Scoring {len(snaps)} tokens")
        out = [(s, await self.analyse(s)) for s in snaps]
        await self.report("idle", "Wartet auf neue Marktdaten", "Waiting for new market data")
        return out


def expected_entry_exit(
    snap: PairSnapshot, stop_pct: Decimal, tp_pct: Decimal
) -> tuple[Decimal, Decimal, Decimal]:
    """Suggested entry, stop-loss and take-profit prices for display/logging."""
    entry = snap.price_usd
    return entry, entry * (1 - stop_pct / 100), entry * (1 + tp_pct / 100)
