"""Cost model per chain, slippage, paper trading engine, strategies."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import pytest

from chains.evm import BaseProvider, EthereumProvider
from chains.solana import SolanaProvider
from core import clock
from core.config import Settings
from core.money import D
from database.db import Database
from risk.orders import ApprovedOrder
from tests.fakes import FakeProvider, make_snap
from tests.system import make_system, request
from trading.costs import CostModel
from trading.strategies import STRATEGIES, StrategyStore, load_params


# ------------------------------------------------------------------------ cost model
@pytest.mark.parametrize("provider", [SolanaProvider, EthereumProvider, BaseProvider])
def test_cost_model_per_chain_round_trip_loses_money(provider: type) -> None:
    model = CostModel(provider.cost, Decimal("0.05"))
    buy = model.buy(Decimal(2), Decimal(1), Decimal(100000))
    sell = model.sell(buy.qty, Decimal(1), Decimal(100000))
    assert sell.net_usd < buy.net_usd  # unchanged price -> costs make it a loss
    assert buy.costs.network_fee == Decimal("0.05")
    assert buy.fill_price > Decimal(1) > sell.fill_price
    assert buy.costs.total > 0 and all(isinstance(v, Decimal) for v in buy.costs.as_dict().values())


def test_ethereum_gas_makes_small_trades_expensive() -> None:
    eth = CostModel(EthereumProvider.cost, Decimal(3))  # 3 USD per swap
    sol = CostModel(SolanaProvider.cost, Decimal("0.02"))
    eth_buy = eth.buy(Decimal(2), Decimal(1), Decimal(100000))
    sol_buy = sol.buy(Decimal(2), Decimal(1), Decimal(100000))
    assert eth_buy.net_usd > Decimal(4)  # gas costs more than the position
    assert sol_buy.net_usd < Decimal("2.1")


def test_slippage_grows_with_size_and_volatility() -> None:
    model = CostModel(SolanaProvider.cost, Decimal(0))
    small = model.buy(Decimal(2), Decimal(1), Decimal(50000))
    big = model.buy(Decimal(2000), Decimal(1), Decimal(50000))
    assert big.fill_price > small.fill_price  # more price impact
    calm = model.buy(Decimal(2), Decimal(1), Decimal(50000), Decimal(0))
    wild = model.buy(Decimal(2), Decimal(1), Decimal(50000), Decimal(20))
    assert wild.costs.slippage > calm.costs.slippage


def test_cost_model_rejects_invalid() -> None:
    model = CostModel(SolanaProvider.cost, Decimal(0))
    with pytest.raises(ValueError):
        model.buy(Decimal(0), Decimal(1), Decimal(1000))
    with pytest.raises(ValueError):
        model.buy(Decimal(1), Decimal(1), Decimal(0))
    with pytest.raises(ValueError):
        CostModel(SolanaProvider.cost, Decimal(-1))


# --------------------------------------------------------------------- paper trading
async def test_paper_buy_and_sell_books_everything(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    sol = orch.providers["solana"]
    assert isinstance(sol, FakeProvider)
    sol.snaps["TokenA"] = make_snap()
    decision = await orch.risk.evaluate_entry(request())
    assert isinstance(decision, ApprovedOrder), decision
    pos_id = await orch.executor.execute_entry(decision)
    assert pos_id is not None
    pos = await db.fetchone("SELECT * FROM positions WHERE id = ?", (pos_id,))
    assert pos is not None and pos["status"] == "open"
    cost = D(pos["cost_eur"])
    assert Decimal(0) < cost <= Decimal(2)  # max 2 % of 100 €
    assert D(pos["stop_price_usd"]) < D(pos["entry_price_usd"]) < D(pos["tp_price_usd"])
    assert orch.risk.rstate.cash_eur == Decimal(100) - cost
    fees = await db.fetchall("SELECT kind FROM fees")
    assert {f["kind"] for f in fees} == {
        "network_fee",
        "dex_fee",
        "spread",
        "slippage",
        "price_impact",
    }

    # price hits take-profit -> monitor closes it
    sol.snaps["TokenA"] = make_snap(price="2")
    await orch.monitor_cycle()
    pos = await db.fetchone("SELECT * FROM positions WHERE id = ?", (pos_id,))
    assert pos is not None and pos["status"] == "closed" and pos["exit_reason"] == "take_profit"
    assert D(pos["pnl_eur"]) > 0
    assert await orch.risk.verify_consistency()
    trades = await db.fetchall("SELECT side FROM trades ORDER BY id")
    assert [t["side"] for t in trades] == ["buy", "sell"]


async def test_orders_are_idempotent(db: Database, settings: Settings, fake_clock: object) -> None:
    orch = await make_system(db, settings)
    sol = orch.providers["solana"]
    assert isinstance(sol, FakeProvider)
    sol.snaps["TokenA"] = make_snap()
    decision = await orch.risk.evaluate_entry(request())
    assert isinstance(decision, ApprovedOrder)
    first = await orch.executor.execute_entry(decision)
    second = await orch.executor.execute_entry(decision)  # same order again
    assert first is not None and second is None
    rows = await db.fetchall("SELECT * FROM positions")
    assert len(rows) == 1


async def test_stop_loss_and_time_stop(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    sol = orch.providers["solana"]
    assert isinstance(sol, FakeProvider)
    sol.snaps["A"] = make_snap(address="A")
    sol.snaps["B"] = make_snap(address="B")
    for a in ("A", "B"):
        d = await orch.risk.evaluate_entry(request(address=a, snap=sol.snaps[a]))
        assert isinstance(d, ApprovedOrder)
        await orch.executor.execute_entry(d)
    sol.snaps["A"] = make_snap(address="A", price="0.5")  # crash below stop (gap)
    fake_clock.set(clock.now() + timedelta(minutes=121))  # type: ignore[attr-defined]
    sol.snaps["B"] = make_snap(address="B", price="1.01")
    await orch.monitor_cycle()
    rows = {r["address"]: r for r in await db.fetchall("SELECT * FROM positions")}
    assert rows["A"]["exit_reason"] == "stop_loss"
    assert rows["B"]["exit_reason"] == "time_stop"
    # gap below stop: realised loss is larger than planned – the README explains this
    assert D(rows["A"]["pnl_eur"]) < -D(rows["A"]["planned_loss_eur"])


async def test_multi_chain_positions_are_kept_apart(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    sol, base = orch.providers["solana"], orch.providers["base"]
    assert isinstance(sol, FakeProvider) and isinstance(base, FakeProvider)
    sol.snaps["0xSAME"] = make_snap(chain="solana", address="0xSAME")
    base.snaps["0xSAME"] = make_snap(chain="base", address="0xSAME")
    for chain in ("solana", "base"):
        snap = sol.snaps["0xSAME"] if chain == "solana" else base.snaps["0xSAME"]
        d = await orch.risk.evaluate_entry(request(chain=chain, address="0xSAME", snap=snap))
        assert isinstance(d, ApprovedOrder), d
        await orch.executor.execute_entry(d)
    rows = await db.fetchall("SELECT chain FROM positions ORDER BY chain")
    assert [r["chain"] for r in rows] == ["base", "solana"]


# ------------------------------------------------------------------------- strategies
def test_listing_momentum_signal(fake_clock: object) -> None:
    s = STRATEGIES["listing_momentum"]
    snap = make_snap(change_h1=Decimal(20), change_m5=Decimal(3))
    assert s.evaluate(snap, 70, [], s.defaults, 1) is not None
    assert s.evaluate(snap, 40, [], s.defaults, 1) is None  # score too low
    flat = make_snap(change_h1=Decimal(1), change_m5=Decimal(0))
    assert s.evaluate(flat, 90, [], s.defaults, 1) is None  # high score alone is not enough


def test_liquidity_breakout_signal(fake_clock: object) -> None:
    s = STRATEGIES["liquidity_breakout"]
    now = clock.now()
    history = [(now - timedelta(minutes=30), Decimal(50000))]
    snap = make_snap(liquidity="70000", volume_m5=Decimal(4000), volume_h1=Decimal(30000))
    assert s.evaluate(snap, 60, history, s.defaults, 1) is not None
    assert s.evaluate(snap, 60, [], s.defaults, 1) is None


async def test_strategy_versions_and_rollback(db: Database) -> None:
    store = StrategyStore(db)
    await store.ensure_defaults()
    active = {a.strategy.name: a for a in await store.active()}
    assert active["listing_momentum"].version == 1
    params = dict(STRATEGIES["listing_momentum"].defaults, stop_pct=Decimal(12))
    v2 = await store.create_version("listing_momentum", params, "proposal", "test")
    assert v2 == 2
    # Creating a version does NOT activate it
    active = {a.strategy.name: a for a in await store.active()}
    assert active["listing_momentum"].version == 1
    await store.activate("listing_momentum", 2)
    active = {a.strategy.name: a for a in await store.active()}
    assert active["listing_momentum"].params["stop_pct"] == Decimal(12)
    await store.activate("listing_momentum", 1)  # rollback
    active = {a.strategy.name: a for a in await store.active()}
    assert active["listing_momentum"].version == 1
    versions = await store.versions("listing_momentum")
    assert len(versions) == 2
    assert load_params('{"a": "1.5"}') == {"a": Decimal("1.5")}
