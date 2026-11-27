"""RISK MANAGER: limits, kill switches, data checks, restart recovery (mandatory cases)."""

from __future__ import annotations

import ast
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from core import clock
from core.config import Settings
from core.money import D
from database.db import Database
from risk.manager import RiskViolation
from risk.orders import ApprovedOrder, OperatorConfirmation, Rejection
from tests.fakes import FakeProvider, make_snap
from tests.system import make_system, request
from trading import ledger

BACKEND = Path(__file__).resolve().parents[1]


async def _open(orch, address: str = "TokenA", chain: str = "solana", **snap_kw):  # type: ignore[no-untyped-def]
    provider = orch.providers[chain]
    provider.snaps[address] = make_snap(chain=chain, address=address, **snap_kw)
    decision = await orch.risk.evaluate_entry(
        request(chain=chain, address=address, snap=provider.snaps[address])
    )
    assert isinstance(decision, ApprovedOrder), decision
    return await orch.executor.execute_entry(decision)


# -------------------------------------------------------------------- sizing rules
async def test_position_size_and_planned_loss_limits(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    decision = await orch.risk.evaluate_entry(request())
    assert isinstance(decision, ApprovedOrder)
    assert decision.planned_loss_eur <= Decimal("0.25")  # 0.25 % of 100 €
    assert decision.quote.net_usd * decision.fx_usd_eur <= Decimal(2)  # 2 % of 100 €
    assert decision.expected_gain_eur >= 2 * decision.planned_loss_eur  # >= 2:1 after costs


async def test_ethereum_rejected_when_gas_too_expensive(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)  # fake ethereum fee: 3 USD per swap
    d = await orch.risk.evaluate_entry(
        request(chain="ethereum", address="0xE", snap=make_snap(chain="ethereum", address="0xE"))
    )
    assert isinstance(d, Rejection) and d.code == "COSTS_TOO_HIGH"


async def test_reward_risk_below_two_rejected(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    d = await orch.risk.evaluate_entry(request(stop_pct=Decimal(10), tp_pct=Decimal(15)))
    assert isinstance(d, Rejection) and d.code in ("RR_TOO_LOW", "NO_NET_GAIN")


async def test_mandatory_stop_loss(db: Database, settings: Settings, fake_clock: object) -> None:
    orch = await make_system(db, settings)
    d = await orch.risk.evaluate_entry(request(stop_pct=Decimal(0)))
    assert isinstance(d, Rejection) and d.code == "NO_STOP"


async def test_thin_liquidity_rejected(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    d = await orch.risk.evaluate_entry(request(snap=make_snap(liquidity="200")))
    assert isinstance(d, Rejection) and d.code == "THIN_LIQUIDITY"


async def test_no_adding_and_no_rescue_buys(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    await _open(orch)
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, Rejection) and d.code == "ALREADY_OPEN"  # no averaging down
    orch.providers["solana"].snaps["TokenA"] = make_snap(price="0.5")
    await orch.monitor_cycle()  # stop-loss -> loss
    fake_clock.set(clock.now() + timedelta(minutes=20))  # type: ignore[attr-defined]
    d = await orch.risk.evaluate_entry(request(snap=make_snap(price="0.5")))
    assert isinstance(d, Rejection) and d.code in ("COOLDOWN", "KILL_DAILY")


async def test_max_open_positions(db: Database, settings: Settings, fake_clock: object) -> None:
    settings.max_open_positions = 2
    orch = await make_system(db, settings)
    await _open(orch, "A")
    await _open(orch, "B")
    d = await orch.risk.evaluate_entry(request(address="C", snap=make_snap(address="C")))
    assert isinstance(d, Rejection) and d.code == "MAX_POSITIONS"


# ------------------------------------------------------- invalid / stale data (mandatory)
async def test_invalid_or_stale_data_prevents_trades(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    stale = make_snap()
    stale.fetched_at = clock.now() - timedelta(minutes=10)
    d = await orch.risk.evaluate_entry(request(snap=stale))
    assert isinstance(d, Rejection) and d.code == "DATA_STALE"

    broken = make_snap()
    broken.price_usd = Decimal(0)
    d = await orch.risk.evaluate_entry(request(snap=broken))
    assert isinstance(d, Rejection) and d.code == "DATA_INCOMPLETE"

    d = await orch.risk.evaluate_entry(
        request(reference_price_usd=Decimal(2), reference_at=clock.now())  # 50 % apart
    )
    assert isinstance(d, Rejection) and d.code == "DATA_CONFLICT"
    assert await db.fetchall("SELECT * FROM positions") == []


async def test_missing_exchange_rate_prevents_trades(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    orch.fx.rate = None
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, Rejection) and d.code == "FX_MISSING"
    fake_clock.set(clock.now())  # type: ignore[attr-defined]


async def test_unknown_fees_prevent_trades(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    sol = orch.providers["solana"]
    assert isinstance(sol, FakeProvider)
    sol.fee_usd = None
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, Rejection) and d.code == "FEES_UNKNOWN"


async def test_data_outage_pauses_and_resumes(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    orch.sources.dexscreener.health.consecutive_failures = 5
    await orch.update_data_health()
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, Rejection) and d.code == "DATA_PAUSE"
    orch.sources.dexscreener.health.consecutive_failures = 0
    await orch.update_data_health()
    assert isinstance(await orch.risk.evaluate_entry(request()), ApprovedOrder)
    outage = await db.fetchone("SELECT * FROM outages")
    assert outage is not None and outage["ended_at"] is not None


# ------------------------------------------------------------ daily limit (mandatory)
async def test_no_new_trade_after_one_percent_daily_loss(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    # Simulate realised losses of exactly 1 % of the day's starting capital.
    await db.execute("UPDATE risk_state SET cash_eur = '99' WHERE id = 1")
    assert await orch.risk.check_daily_limit()
    assert orch.risk.rstate.daily_limit_active
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, Rejection) and d.code == "KILL_DAILY"
    events = await db.fetchall("SELECT * FROM kill_switch_events WHERE kind = 'daily'")
    assert events and events[0]["action"] == "activated"


async def test_daily_limit_closes_profitable_positions(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    winner = await _open(orch, "W")
    loser = await _open(orch, "L")
    orch.providers["solana"].snaps["W"] = make_snap(address="W", price="1.2")
    orch.providers["solana"].snaps["L"] = make_snap(address="L", price="0.95")
    await db.execute("UPDATE risk_state SET cash_eur = CAST(cash_eur AS TEXT) WHERE id = 1")
    # Force a large realised loss so the limit triggers in this monitor cycle.
    state = await db.fetchone("SELECT cash_eur FROM risk_state")
    assert state is not None
    await db.execute(
        "UPDATE risk_state SET cash_eur = ? WHERE id = 1",
        (str(D(state["cash_eur"]) - Decimal("1.5")),),
    )
    await orch.monitor_cycle()
    rows = {r["id"]: r for r in await db.fetchall("SELECT * FROM positions")}
    assert rows[winner]["status"] == "closed" and rows[winner]["exit_reason"] == "daily_limit"
    assert rows[loser]["status"] == "open"  # keeps its stop-loss


async def test_daily_limit_resets_at_berlin_midnight_but_manual_stop_does_not(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    # 22:30 UTC on 27 Nov = 23:30 Berlin (CET, UTC+1)
    fake_clock.set(datetime(2026, 11, 27, 22, 30, tzinfo=UTC))  # type: ignore[attr-defined]
    orch = await make_system(db, settings)
    await db.execute("UPDATE risk_state SET cash_eur = '98' WHERE id = 1")
    await orch.risk.check_daily_limit()
    await orch.risk.activate_manual("test")
    assert orch.risk.rstate.daily_limit_active and orch.risk.rstate.manual_kill

    fake_clock.set(datetime(2026, 11, 27, 22, 59, tzinfo=UTC))  # type: ignore[attr-defined]
    assert not await orch.risk.roll_day_if_needed()  # still 23:59 in Berlin
    assert orch.risk.rstate.daily_limit_active

    fake_clock.set(datetime(2026, 11, 27, 23, 1, tzinfo=UTC))  # type: ignore[attr-defined]
    assert await orch.risk.roll_day_if_needed()  # 00:01 Berlin, 28 Nov
    assert not orch.risk.rstate.daily_limit_active
    assert orch.risk.rstate.trading_day == "2026-11-28"
    assert orch.risk.rstate.day_start_equity_eur == Decimal(98)
    assert orch.risk.rstate.manual_kill  # manual emergency stop stays on
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, Rejection) and d.code == "KILL_MANUAL"


async def test_daily_budget_limits_new_trades(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    sol = orch.providers["solana"]
    assert isinstance(sol, FakeProvider)
    sol.fee_usd = "0.0005"  # tiny fixed fee, so only the budget limits the size
    await db.execute("UPDATE risk_state SET cash_eur = '99.1' WHERE id = 1")  # 0.9 % lost
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, ApprovedOrder)
    assert d.planned_loss_eur <= Decimal("0.1") + Decimal("0.0001")  # only remaining budget


# --------------------------------------------------------------- kill switch (mandatory)
async def test_manual_kill_switch_blocks_even_preapproved_orders(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    orch.providers["solana"].snaps["TokenA"] = make_snap()
    approved = await orch.risk.evaluate_entry(request())
    assert isinstance(approved, ApprovedOrder)
    await orch.risk.activate_manual("test")
    assert await orch.executor.execute_entry(approved) is None
    assert await db.fetchall("SELECT * FROM positions") == []


async def test_ledger_rejects_forged_or_bypassing_fills(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    orch.providers["solana"].snaps["TokenA"] = make_snap()
    approved = await orch.risk.evaluate_entry(request())
    assert isinstance(approved, ApprovedOrder)
    fill = await orch.risk.confirm_entry(approved, approved.quote, make_snap())
    forged = type(fill)(**{**fill.__dict__, "seal": "0" * 64})
    with pytest.raises(RiskViolation):
        await ledger.book_entry(db, orch.risk, forged)
    # A valid fill still cannot be booked once the kill switch is on (DB-level check).
    await db.execute("UPDATE risk_state SET manual_kill = 1 WHERE id = 1")
    with pytest.raises(RiskViolation):
        await ledger.book_entry(db, orch.risk, fill)
    # Tampering with an approval breaks the seal.
    tampered = type(approved)(**{**approved.__dict__, "spend_usd": Decimal(50)})
    assert not orch.risk.verify(tampered)


async def test_release_requires_operator_confirmation(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    await orch.risk.activate_manual("test")
    with pytest.raises(PermissionError):
        await orch.risk.release_manual(OperatorConfirmation("dashboard", confirmed=False))
    with pytest.raises(PermissionError):
        await orch.risk.release_manual("yes")  # type: ignore[arg-type]
    assert orch.risk.rstate.manual_kill
    await orch.risk.release_manual(OperatorConfirmation("dashboard", confirmed=True))
    assert not orch.risk.rstate.manual_kill


def test_no_agent_can_release_kill_switches() -> None:
    """Static check: release_* / OperatorConfirmation are used only by API and CLI."""
    allowed = {"api", "core"}  # core/cli.py is the server-side command
    offenders = []
    for path in BACKEND.rglob("*.py"):
        rel = path.relative_to(BACKEND)
        if rel.parts[0] in allowed or rel.parts[0] == "tests" or rel.name == "manager.py":
            continue
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            name = getattr(node, "attr", None) or getattr(node, "id", None)
            if name in ("release_manual", "release_halt", "OperatorConfirmation"):
                if rel.as_posix() != "risk/orders.py":
                    offenders.append(f"{rel}:{node.lineno}")  # type: ignore[attr-defined]
    assert offenders == []


# ----------------------------------------------------------------- restart (mandatory)
async def test_restart_restores_state_exactly(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    await _open(orch, "A")
    await _open(orch, "B")
    orch.providers["solana"].snaps["B"] = make_snap(address="B", price="2")
    await orch.monitor_cycle()  # B closes at take-profit
    await orch.risk.activate_manual("before restart")
    await db.execute("UPDATE risk_state SET cash_eur = cash_eur WHERE id = 1")
    before_state = dict(await db.fetchone("SELECT * FROM risk_state"))  # type: ignore[arg-type]
    before_positions = [dict(r) for r in await db.fetchall("SELECT * FROM positions")]
    before = orch.risk.rstate

    await db.close()  # --- simulated crash / restart ---
    db2 = Database(settings.db_path)
    await db2.connect()
    orch2 = await make_system(db2, settings)
    after = orch2.risk.rstate
    assert after.cash_eur == before.cash_eur
    assert after.manual_kill and after.trading_day == before.trading_day
    assert after.day_start_equity_eur == before.day_start_equity_eur
    assert after.peak_equity_eur == before.peak_equity_eur
    assert not after.system_halt  # consistency check passed
    state = dict(await db2.fetchone("SELECT * FROM risk_state"))  # type: ignore[arg-type]
    state.pop("updated_at"), before_state.pop("updated_at")
    assert state == before_state
    assert [dict(r) for r in await db2.fetchall("SELECT * FROM positions")] == before_positions
    restart_logs = await db2.fetchall("SELECT * FROM logs WHERE code = 'TUL-402'")
    assert len(restart_logs) == 1
    await db2.close()


async def test_inconsistent_ledger_halts_trading(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    await db.execute("UPDATE risk_state SET cash_eur = '150' WHERE id = 1")  # tampered
    await orch.risk.reload_cash()
    assert not await orch.risk.verify_consistency()
    assert orch.risk.rstate.system_halt
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, Rejection) and d.code == "SYSTEM_HALT"
