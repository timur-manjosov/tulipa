"""Report v1.2: standard profile = v1.1.0 text, other profiles dynamic (mandatory test 1/R).

``fixtures/report_v1_1_0.json`` was recorded by running the v1.1.0 ``goals/report.py``
(``git show v1.1.0:backend/goals/report.py``) on exactly the scenarios below. The new report
may only *add* sections (start profile, rule changes, earlier runs); every v1.1.0 line must
still be there, word for word and in the same order.
"""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from core import clock, testphase
from core.config import Settings
from database.db import Database
from goals import report
from risk.orders import ApprovedOrder
from tests.fakes import make_snap
from tests.system import make_system, request

FIXTURE = Path(__file__).parent / "fixtures" / "report_v1_1_0.json"


async def scenario(db: Database, settings: Settings, fake_clock: object, trade: bool) -> object:
    await testphase.ensure_started(db)
    orch = await make_system(db, settings)
    if trade:
        orch.providers["solana"].snaps["TokenA"] = make_snap()  # type: ignore[attr-defined]
        d = await orch.risk.evaluate_entry(request())
        assert isinstance(d, ApprovedOrder)
        await orch.executor.execute_entry(d)
        orch.providers["solana"].snaps["TokenA"] = make_snap(price="2")  # type: ignore[attr-defined]
        await orch.monitor_cycle()
        fake_clock.set(clock.now() + timedelta(days=30, minutes=1))  # type: ignore[attr-defined]
    return orch


def _is_subsequence(old: list[str], new: list[str]) -> bool:
    it = iter(new)
    return all(any(line == candidate for candidate in it) for line in old)


async def _check(db: Database, settings: Settings, fake_clock: object, trade: bool) -> None:
    recorded = json.loads(FIXTURE.read_text(encoding="utf-8"))
    orch = await scenario(db, settings, fake_clock, trade)
    for lang in ("de", "en"):
        old = recorded[f"{'trade' if trade else 'empty'}_{lang}"].splitlines()
        new = (await report.build_report(orch, lang, final=trade)).splitlines()  # type: ignore[arg-type]
        assert _is_subsequence(old, new), (lang, [line for line in old if line not in new])


async def test_standard_profile_report_keeps_every_v110_line_with_trade(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    await _check(db, settings, fake_clock, trade=True)


async def test_standard_profile_report_keeps_every_v110_line_without_trades(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    await _check(db, settings, fake_clock, trade=False)


async def test_report_follows_goal_period_and_test_length(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    settings.goal_net_eur = Decimal("5")
    settings.goal_days = 14
    settings.test_phase_days = 21
    orch = await scenario(db, settings, fake_clock, trade=False)
    de = await report.build_report(orch, "de", final=False)  # type: ignore[arg-type]
    assert "# Y NOT AI TRADING – 21-Tage-Bericht" in de
    assert "die 21-Tage-Testphase läuft noch" in de
    assert "## Ziel „5 € netto in 14 Tagen“" in de
    assert "Nötige Rendite in 14 Tagen beim aktuellen Kapital" in de
    assert "Für 5 € netto in 14 Tagen wäre" in de
    assert "1.000" not in de and "realistisch nicht erreichbar" not in de  # 5 € is no ■
    en = await report.build_report(orch, "en", final=False)  # type: ignore[arg-type]
    assert '## Goal "€5 net in 14 days"' in en and "21-day report" in en


async def test_report_without_goal(db: Database, settings: Settings, fake_clock: object) -> None:
    settings.goal_net_eur = Decimal("0")
    orch = await scenario(db, settings, fake_clock, trade=False)
    de = await report.build_report(orch, "de", final=False)  # type: ignore[arg-type]
    assert "Kein Gewinnziel gesetzt" in de
    assert "Monatsrendite" not in de and "Für " not in de


async def test_report_lists_start_profile_rule_changes_and_earlier_runs(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    from core.profile import ProfileService

    service = ProfileService(db, settings)
    await service.prepare()
    await service.request_newrun({"start_capital_eur": "250"}, "cli")
    await service.apply_pending_newrun()  # archives the first run (100 €)
    orch = await scenario(db, settings, fake_clock, trade=False)
    orch.profile = service  # type: ignore[attr-defined]
    fake_clock.set(clock.now() + timedelta(hours=1))  # type: ignore[attr-defined]
    await service.update({"max_open_positions": "3"}, "dashboard", accept_warnings=True)
    de = await report.build_report(orch, "de", final=False)  # type: ignore[arg-type]
    assert "## Startprofil dieses Testlaufs" in de
    assert "| Startkapital | 250,00 € |" in de
    assert "| Offene Positionen gleichzeitig | 5 Stück |" in de  # start value, not the change
    assert "## Regeländerungen während des Testlaufs" in de
    assert "Offene Positionen gleichzeitig: 5 Stück → 3 Stück (Dashboard)" in de
    assert "## Frühere Testläufe" in de
    assert "| 100.00 € |" in de
    en = await report.build_report(orch, "en", final=False)  # type: ignore[arg-type]
    assert "## Start profile of this test run" in en and "## Earlier test runs" in en
