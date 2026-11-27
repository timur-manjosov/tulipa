"""30-day test phase and automatic final report."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from chains.sources.fx import FxRate
from core import clock, testphase
from core.config import Settings
from database.db import Database
from goals import report
from risk.orders import ApprovedOrder
from tests.fakes import make_snap
from tests.system import make_system, request


async def test_progress_counts_days(db: Database, settings: Settings, fake_clock: object) -> None:
    await testphase.ensure_started(db)
    p = await testphase.progress(db, 30)
    assert p.day == 1 and not p.finished and p.percent == 0
    fake_clock.set(clock.now() + timedelta(days=10))  # type: ignore[attr-defined]
    p = await testphase.progress(db, 30)
    assert p.day == 11 and 0 < p.percent < 100


async def test_report_created_once_after_day_30_and_bot_keeps_running(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    await testphase.ensure_started(db)
    orch = await make_system(db, settings)
    orch.providers["solana"].snaps["TokenA"] = make_snap()  # type: ignore[attr-defined]
    d = await orch.risk.evaluate_entry(request())
    assert isinstance(d, ApprovedOrder)
    await orch.executor.execute_entry(d)
    orch.providers["solana"].snaps["TokenA"] = make_snap(price="2")  # type: ignore[attr-defined]
    await orch.monitor_cycle()

    assert not await report.generate_final_if_due(orch)  # day 1: too early
    fake_clock.set(clock.now() + timedelta(days=30, minutes=1))  # type: ignore[attr-defined]
    assert await report.generate_final_if_due(orch)
    assert not await report.generate_final_if_due(orch)  # only once

    rows = await db.fetchall("SELECT lang, content FROM reports WHERE kind = 'final'")
    assert {r["lang"] for r in rows} == {"de", "en"}
    de = next(r["content"] for r in rows if r["lang"] == "de")
    for section in (
        "Kennzahlen gesamt",
        "Nach Chain",
        "Nach Strategie",
        "Kill-Switch-Ereignisse",
        "Datenausfälle",
        "Ehrliches Fazit",
        "Keine Finanzberatung",
        "solana",
        "listing_momentum",
    ):
        assert section in de, section
    assert "Zwischenstand" not in de
    assert (settings.report_dir / "tulipa-30-day-report-en.md").exists()
    # Nothing switches: the bot keeps paper trading normally after day 30.
    orch.fx.rate = FxRate(Decimal("0.9"), "2026-12-27", clock.now())  # fresh ECB rate
    orch.providers["solana"].snaps["B"] = make_snap(address="B")  # type: ignore[attr-defined]
    d = await orch.risk.evaluate_entry(request(address="B", snap=make_snap(address="B")))
    assert isinstance(d, ApprovedOrder)


async def test_interim_report_without_trades_is_honest(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    await testphase.ensure_started(db)
    orch = await make_system(db, settings)
    text = await report.build_report(orch, "en", final=False)
    assert "Interim" in text and "No trades were closed" in text
    assert "1,000" in text or "1000" in text
