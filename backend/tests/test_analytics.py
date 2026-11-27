"""Metrics, chain comparison, goal module, backtest and optimizer/approval."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from chains.models import Candle
from chains.solana import SolanaProvider
from core.config import Settings
from database.db import Database
from goals.comparison import compare_chains
from goals.goal import capital_table, evaluate_goal
from optimization.backtest import PoolSeries, run_backtest, split_boundaries
from optimization.optimizer import Optimizer, candidate_params
from tests.system import make_system
from trading.metrics import ClosedTrade, Metrics, compute, max_drawdown_pct
from trading.strategies import STRATEGIES, StrategyStore

T0 = datetime(2026, 11, 1, tzinfo=UTC)


def _trade(
    pnl: str,
    chain: str = "solana",
    strategy: str = "listing_momentum",
    minutes: int = 30,
    i: int = 0,
) -> ClosedTrade:
    opened = T0 + timedelta(hours=i)
    return ClosedTrade(
        i,
        chain,
        strategy,
        Decimal(pnl),
        opened,
        opened + timedelta(minutes=minutes),
        Decimal("0.05"),
        Decimal("0.02"),
    )


def test_metrics() -> None:
    trades = [_trade("0.5", i=0), _trade("-0.2", i=1), _trade("0.3", i=2), _trade("-0.1", i=3)]
    m = compute(trades, Decimal(100))
    assert m.trades == 4 and m.wins == 2 and m.losses == 2
    assert m.net_pnl_eur == Decimal("0.5")
    assert m.win_rate_pct == Decimal(50)
    assert m.profit_factor == Decimal("0.8") / Decimal("0.3")
    assert m.avg_win_eur == Decimal("0.4") and m.avg_loss_eur == Decimal("-0.15")
    assert m.fees_eur == Decimal("0.20") and m.slippage_eur == Decimal("0.08")
    assert m.avg_hold_minutes == Decimal(30)
    assert m.max_drawdown_pct > 0


def test_empty_metrics_have_no_fake_values() -> None:
    m = compute([])
    d = m.as_dict()
    assert d["win_rate_pct"] is None and d["profit_factor"] is None
    assert d["avg_win_eur"] is None and d["trades"] == 0


def test_max_drawdown() -> None:
    assert max_drawdown_pct([Decimal(100), Decimal(110), Decimal(99), Decimal(120)]) == Decimal(10)


# --------------------------------------------------------------------------- goal module
def test_goal_requires_1000_percent_at_100_eur() -> None:
    g = evaluate_goal(Decimal(100), Decimal(100), Decimal(1), Metrics())
    assert Decimal(g["required_monthly_return_pct"]) == Decimal(1000)
    assert g["verdict"] == "insufficient_data" and not g["enough_data"]
    table = {row["monthly_return_pct"]: row["capital_needed_eur"] for row in capital_table()}
    assert table["10"] == "10000" and table["1"] == "100000"


def test_goal_with_enough_data_but_no_forecast() -> None:
    m = Metrics(trades=40, net_pnl_eur=Decimal(3), fees_eur=Decimal(1), slippage_eur=Decimal(1))
    g = evaluate_goal(Decimal(103), Decimal(100), Decimal(10), m)
    assert g["enough_data"] and g["verdict"] == "far"
    assert Decimal(g["monthly_net_eur"]) == Decimal(9)
    assert Decimal(g["gross_before_costs_eur"]) == Decimal(5)
    few_days = evaluate_goal(Decimal(103), Decimal(100), Decimal(3), m)
    assert few_days["verdict"] == "insufficient_data"


# ------------------------------------------------------------------------------ backtest
def _series(prices: list[float], chain: str = "solana") -> PoolSeries:
    candles = []
    for n, p in enumerate(prices):
        price = Decimal(str(p))
        candles.append(
            Candle(
                1_000_000 + n * 300,
                price,
                price * Decimal("1.01"),
                price * Decimal("0.99"),
                price,
                Decimal(1000),
            )
        )
    return PoolSeries(chain, "pool", candles, Decimal(200000), Decimal("0.02"), SolanaProvider.cost)


def test_split_boundaries_are_time_ordered() -> None:
    s = _series([1.0] * 100)
    a, b = split_boundaries([s])
    first, last = s.candles[0].ts, s.candles[-1].ts
    assert first < a < b < last


def test_backtest_takes_profit_and_counts_costs() -> None:
    prices = [1.0] * 13 + [1.2, 1.3] + [1.3 * 1.5] * 5 + [1.0] * 80
    strategy = STRATEGIES["listing_momentum"]
    r = run_backtest(strategy, strategy.defaults, [_series(prices)])
    total = sum(s.trades for s in r.splits.values())
    assert total >= 1
    train = r.splits["train"]
    assert train.trades >= 1 and train.net_usd > 0 and train.costs_usd > 0


def test_backtest_no_signal_no_trades() -> None:
    strategy = STRATEGIES["listing_momentum"]
    r = run_backtest(strategy, strategy.defaults, [_series([1.0] * 200)])
    assert all(s.trades == 0 for s in r.splits.values())


def test_candidate_params_within_bounds_and_deterministic() -> None:
    s = STRATEGIES["listing_momentum"]
    a = candidate_params(s.defaults, s.search_space)
    b = candidate_params(s.defaults, s.search_space)
    assert a == b and len(a) <= 60
    for params in a:
        for key, (low, high, _) in s.search_space.items():
            assert low <= params[key] <= high


# ------------------------------------------------------------- optimizer + approval flow
async def test_proposal_needs_approval_and_can_be_rolled_back(db: Database) -> None:
    store = StrategyStore(db)
    await store.ensure_defaults()
    opt = Optimizer(db, {})
    # Insert a proposal directly (as the optimizer would) …
    await db.execute(
        "INSERT INTO strategy_proposals(strategy, base_version, params, reason_de, reason_en, "
        "metrics, status, created_at) VALUES('listing_momentum', 1, '{\"stop_pct\": \"12\"}', "
        "'r', 'r', '{}', 'pending', '2026-11-27')"
    )
    active = {a.strategy.name: a for a in await store.active()}
    assert active["listing_momentum"].params["stop_pct"] == Decimal(10)  # unchanged!
    version = await opt.approve(1)
    active = {a.strategy.name: a for a in await store.active()}
    assert version == 2 and active["listing_momentum"].params["stop_pct"] == Decimal(12)
    await store.activate("listing_momentum", 1)  # rollback
    active = {a.strategy.name: a for a in await store.active()}
    assert active["listing_momentum"].version == 1


async def test_reject_proposal(db: Database) -> None:
    opt = Optimizer(db, {})
    await db.execute(
        "INSERT INTO strategy_proposals(strategy, base_version, params, reason_de, reason_en, "
        "metrics, status, created_at) VALUES('listing_momentum', 1, '{}', 'r', 'r', '{}', "
        "'pending', '2026-11-27')"
    )
    await opt.reject(1)
    row = await db.fetchone("SELECT status FROM strategy_proposals WHERE id = 1")
    assert row is not None and row["status"] == "rejected"


async def test_optimizer_run_only_creates_proposals(db: Database) -> None:
    store = StrategyStore(db)
    await store.ensure_defaults()
    opt = Optimizer(db, {})
    prices: list[float] = []
    for _ in range(12):  # repeated pump patterns across the whole time range
        prices += [1.0] * 13 + [1.1, 1.2] + [1.6] * 6 + [1.0] * 20
    created = await opt.run([_series(prices)])
    rows = await db.fetchall("SELECT * FROM strategy_proposals")
    assert created == len(rows)
    active = {a.strategy.name: a.version for a in await store.active()}
    assert active == {"listing_momentum": 1, "liquidity_breakout": 1}  # never auto-applied


# ------------------------------------------------------------------- chain comparison
async def test_chain_comparison_uses_real_data_only(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    await make_system(db, settings)
    result = await compare_chains(db, ["solana", "ethereum", "base"], {"solana": Decimal("0.02")})
    assert set(result) == {"solana", "ethereum", "base"}
    assert result["solana"]["best_strategy"] is None  # no trades yet -> no claim
    assert result["ethereum"]["network_fee_usd"] is None
    assert result["solana"]["metrics"]["trades"] == 0
