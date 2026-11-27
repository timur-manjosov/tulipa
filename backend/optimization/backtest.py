"""Simple, honestly limited backtest on historical OHLCV candles (free GeckoTerminal data).

* Time-ordered split into training / validation / test periods (60 / 20 / 20 % of the
  covered time range). A trade belongs to the period in which it was *entered*; a test
  trade never influences parameter choice -> no data leakage.
* Conservative fills: if stop-loss and take-profit fall into the same candle, the stop
  is assumed; a gap below the stop fills at the candle's open.
* Costs use the same chain cost model as paper trading, with the pool's *current*
  liquidity (historical liquidity is not available for free).
* Safety features (holders, honeypot, mint authority) cannot be reconstructed for the
  past. Backtests are therefore only a rough hint – never a promise.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Literal

from chains.models import Candle
from chains.provider import ChainCostParams
from core.money import ZERO
from trading.costs import CostModel
from trading.strategies import Params, Strategy

Split = Literal["train", "validation", "test"]
SPLITS: tuple[Split, ...] = ("train", "validation", "test")
CANDLE_MINUTES = 5
NOTIONAL_USD = Decimal("2.2")  # ~2 € position, same as paper trading


@dataclass(frozen=True)
class PoolSeries:
    chain: str
    pool: str
    candles: Sequence[Candle]  # ascending
    liquidity_usd: Decimal
    network_fee_usd: Decimal
    cost: ChainCostParams


@dataclass
class SplitResult:
    trades: int = 0
    wins: int = 0
    net_usd: Decimal = ZERO
    costs_usd: Decimal = ZERO

    def as_dict(self) -> dict[str, Any]:
        return {
            "trades": self.trades,
            "wins": self.wins,
            "win_rate_pct": str(Decimal(self.wins) / self.trades * 100) if self.trades else None,
            "net_usd": str(self.net_usd),
            "costs_usd": str(self.costs_usd),
        }


@dataclass
class BacktestResult:
    splits: dict[Split, SplitResult] = field(
        default_factory=lambda: {s: SplitResult() for s in SPLITS}
    )
    boundaries: tuple[int, int] = (0, 0)

    def as_dict(self) -> dict[str, Any]:
        return {
            "splits": {k: v.as_dict() for k, v in self.splits.items()},
            "boundaries": list(self.boundaries),
        }


def split_boundaries(series: Sequence[PoolSeries]) -> tuple[int, int]:
    stamps = [c.ts for s in series for c in s.candles]
    if not stamps:
        return (0, 0)
    start, end = min(stamps), max(stamps)
    span = end - start
    return (start + span * 6 // 10, start + span * 8 // 10)


def _split_of(ts: int, bounds: tuple[int, int]) -> Split:
    if ts < bounds[0]:
        return "train"
    if ts < bounds[1]:
        return "validation"
    return "test"


def run_backtest(
    strategy: Strategy, params: Params, series: Sequence[PoolSeries]
) -> BacktestResult:
    result = BacktestResult(boundaries=split_boundaries(series))
    stop_f = params["stop_pct"] / 100
    tp_f = params["tp_pct"] / 100
    max_candles = int(params["time_stop_min"]) // CANDLE_MINUTES
    for s in series:
        model = CostModel(s.cost, s.network_fee_usd)
        candles = s.candles
        i = 0
        while i < len(candles) - 1:
            if not strategy.backtest_entry(candles, i, params):
                i += 1
                continue
            entry_candle = candles[i + 1]  # enter at next candle's open (latency)
            if entry_candle.open <= 0:
                i += 1
                continue
            buy = model.buy(NOTIONAL_USD, entry_candle.open, s.liquidity_usd)
            stop = buy.fill_price * (1 - stop_f)
            tp = buy.fill_price * (1 + tp_f)
            exit_price = None
            j = i + 1
            while j < len(candles):
                c = candles[j]
                if c.low <= stop:
                    exit_price = min(c.open, stop) if j > i + 1 else stop
                    break
                if c.high >= tp:
                    exit_price = tp
                    break
                if j - (i + 1) >= max_candles:
                    exit_price = c.close
                    break
                j += 1
            if exit_price is None:
                break  # still open at the end of the data – not counted
            sell = model.sell(buy.qty, max(exit_price, Decimal("1e-18")), s.liquidity_usd)
            net = sell.net_usd - buy.net_usd
            split = result.splits[_split_of(entry_candle.ts, result.boundaries)]
            split.trades += 1
            split.wins += 1 if net > 0 else 0
            split.net_usd += net
            split.costs_usd += buy.costs.total + sell.costs.total
            i = j + 1  # one position per pool at a time
    return result
