"""Collects the live inputs for ``core.plausibility`` (the math itself stays pure).

* active strategy versions from the database (fallback: the defaults),
* live network fees and the USD/EUR rate – from the running bot when available, otherwise from
  the runtime snapshot it writes every few seconds (``./tulipa config check`` runs in a
  separate process),
* measured results of the current test run (only used after MIN_DAYS / MIN_TRADES).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Mapping
from decimal import Decimal, InvalidOperation
from typing import Any

from chains.sources.fx import FxRate
from core.plausibility import (
    DEFAULT_TRADES_PER_DAY,
    Context,
    Finding,
    Measured,
    StrategyParams,
    check,
    default_strategies,
)
from core.profile import ProfileService
from database.db import Database
from goals.goal import days_since
from trading.metrics import closed_trades, compute
from trading.strategies import StrategyStore

RUNTIME_SETTING = "runtime_status"  # same key as agents.orchestrator (no import: no cycle)
FX_SETTING = "fx_last"

LiveSource = Callable[[], tuple[Mapping[str, Decimal], Decimal | None]]


def _dec(value: object) -> Decimal | None:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return d if d.is_finite() and d >= 0 else None


async def stored_fees(db: Database) -> dict[str, Decimal]:
    raw = await db.get_setting(RUNTIME_SETTING, "") or ""
    try:
        data: Any = json.loads(raw) if raw else {}
    except ValueError:
        return {}
    fees = data.get("fees_usd") if isinstance(data, dict) else None
    if not isinstance(fees, dict):
        return {}
    out = {}
    for chain, value in fees.items():
        d = _dec(value)
        if d is not None:
            out[str(chain)] = d
    return out


async def stored_rate(db: Database) -> Decimal | None:
    rate = FxRate.from_json(await db.get_setting(FX_SETTING, "") or "")
    return rate.usd_to_eur if rate is not None else None


async def active_strategies(db: Database) -> list[StrategyParams]:
    rows = await StrategyStore(db).active()
    out = [
        StrategyParams(
            a.strategy.name,
            Decimal(str(a.params["stop_pct"])),
            Decimal(str(a.params["tp_pct"])),
            int(a.params["time_stop_min"]),
        )
        for a in rows
    ]
    return out or default_strategies()


async def measured(db: Database) -> Measured | None:
    row = await db.fetchone("SELECT started_at FROM test_phase WHERE id = 1")
    if row is None:
        return None
    days = days_since(str(row["started_at"]))
    m = compute(await closed_trades(db))
    if not m.trades:
        return None
    return Measured(days=days, trades=m.trades, win_rate=Decimal(m.wins) / Decimal(m.trades))


async def build_context(db: Database, live: LiveSource | None = None) -> Context:
    if live is not None:
        fees, rate = live()
        fees = dict(fees)
    else:
        fees, rate = await stored_fees(db), None
    if rate is None:
        rate = await stored_rate(db)
    return Context(
        strategies=await active_strategies(db),
        fees_usd=dict(fees),
        usd_to_eur=rate,
        measured=await measured(db),
    )


async def run_check(
    db: Database,
    values: Mapping[str, str],
    live: LiveSource | None = None,
    trades_per_day: Decimal = DEFAULT_TRADES_PER_DAY,
) -> list[Finding]:
    return check(values, await build_context(db, live), trades_per_day)


def attach(service: ProfileService, live: LiveSource | None = None) -> None:
    """Install the plausibility check as the profile's confirmation hook."""

    async def checker(values: dict[str, str]) -> list[Any]:
        return list(await run_check(service.db, values, live))

    service.checker = checker
