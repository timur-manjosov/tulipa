"""Builds a full bot (orchestrator + agents) on top of fake providers."""

from __future__ import annotations

from decimal import Decimal

from agents.orchestrator import Orchestrator
from chains.provider import ChainDataProvider
from chains.registry import build_sources
from chains.sources.fx import FxRate
from core import clock
from core.config import Settings
from core.events import EventBus
from database.db import Database
from risk.orders import OrderRequest
from tests.fakes import FakeProvider, make_snap


async def make_system(
    db: Database, settings: Settings, providers: dict[str, ChainDataProvider] | None = None
) -> Orchestrator:
    provs: dict[str, ChainDataProvider] = providers or {
        "solana": FakeProvider("solana"),
        "ethereum": FakeProvider("ethereum", fee_usd="3"),
        "base": FakeProvider("base", fee_usd="0.01"),
    }
    orch = Orchestrator(settings, db, EventBus(), build_sources(), provs)
    orch.fx.rate = FxRate(Decimal("0.9"), "2026-11-26", clock.now())
    await orch.startup()
    return orch


def request(chain: str = "solana", address: str = "TokenA", **kw: object) -> OrderRequest:
    snap = kw.pop("snap", None) or make_snap(chain=chain, address=address)
    fields: dict[str, object] = dict(
        chain=chain,
        address=address,
        symbol="TKA",
        pair_address=f"pair-{address}",
        strategy="listing_momentum",
        strategy_version=1,
        stop_pct=Decimal(10),
        tp_pct=Decimal(35),
        time_stop_min=120,
        score=70,
        snapshot=snap,
    )
    fields.update(kw)
    return OrderRequest(**fields)  # type: ignore[arg-type]
