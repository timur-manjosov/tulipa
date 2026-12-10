"""Paket C: calm, honest status – warm-up, severity by impact/duration, network card,
exchange rate from the database and ECB fallback."""

from __future__ import annotations

import tempfile
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import httpx
import respx

from agents.status import WARMUP_MAX, system_status
from bench import pipeline as bench_pipeline
from bench import vtime
from chains.sources import fx
from chains.sources.fx import FxRate, FxService
from core import clock
from core.config import Settings
from core.errors import (
    CATALOG,
    DATA_OUTAGE_PAUSE,
    DATA_SOURCE_DOWN,
    NETWORK_DOWN,
    WARMING_UP,
)
from database.db import Database
from tests.system import make_system


def _warm_done(bot: Any) -> None:
    """Mark every warm-up step as done."""
    bot.selftest_done = True
    stamp = clock.iso(clock.now())
    bot.sources.geckoterminal.health.last_ok_at = stamp
    bot.sources.dexscreener.health.last_ok_at = stamp


# ------------------------------------------------------------------------ light states
async def test_green_when_all_is_well(db: Database, settings: Settings, fake_clock: Any) -> None:
    bot = await make_system(db, settings)
    status = system_status(bot)
    assert status["color"] == "green" and status["others"] == []
    assert status["warmup"]["active"] is False  # loops not started -> no warm-up


async def test_warm_up_is_blue_with_steps_and_ends_after_five_minutes(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    bot = await make_system(db, settings)
    bot.running_since = clock.now()
    bot.fx.rate = None
    status = system_status(bot)
    assert status["color"] == "blue" and status["code"] == WARMING_UP
    assert [s["done"] for s in status["warmup"]["steps"]] == [False, False, False, False]
    assert status["reason"]["en"] == "Warming up – 0 of 4 steps done."
    # FX missing in the first minutes is part of warm-up, not a yellow warning.
    bot.warnings.raise_("TUL-105", "fx")
    assert system_status(bot)["color"] == "blue"
    # All steps done -> warm-up ends early (FX is back).
    bot.fx.rate = FxRate(Decimal("0.9"), "2026-11-26", clock.now())
    bot.warnings.clear("TUL-105", "fx")
    _warm_done(bot)
    assert system_status(bot)["color"] == "green"
    # Steps never finish -> after at most 5 minutes the normal rules apply.
    bot.selftest_done = False
    fake_clock.set(clock.now() + WARMUP_MAX + timedelta(seconds=1))
    assert system_status(bot)["warmup"]["active"] is False


async def test_red_beats_everything(db: Database, settings: Settings, fake_clock: Any) -> None:
    bot = await make_system(db, settings)
    bot.running_since = clock.now()
    bot.warnings.raise_(NETWORK_DOWN, "network")
    bot.risk.rstate.manual_kill = True
    status = system_status(bot)
    assert status["color"] == "red" and status["code"] == "TUL-301"
    assert any(o["code"] == NETWORK_DOWN for o in status["others"])


async def test_short_source_outage_is_info_long_one_is_warning(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    bot = await make_system(db, settings)
    bot.warnings.raise_(DATA_SOURCE_DOWN, "goplus", "timeout")
    status = system_status(bot)
    assert status["color"] == "green"
    assert status["others"][0]["severity"] == "info"
    assert status["others"][0]["base_severity"] == "warning"
    fake_clock.set(clock.now() + timedelta(minutes=5, seconds=1))
    status = system_status(bot)
    assert status["color"] == "yellow" and status["code"] == DATA_SOURCE_DOWN
    assert status["others"] == []  # the main message is not repeated


async def test_data_pause_turns_yellow_only_after_grace(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    bot = await make_system(db, settings)
    await bot.risk.set_data_pause(True, "dexscreener")
    assert bot.risk.data_pause  # the safety behaviour itself is unchanged
    assert system_status(bot)["color"] == "green"
    fake_clock.set(clock.now() + timedelta(minutes=6))
    status = system_status(bot)
    assert status["color"] == "yellow" and status["code"] in (DATA_OUTAGE_PAUSE,)


async def test_chain_specific_problem_is_a_chip_not_a_global_warning(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    bot = await make_system(db, settings)
    bot.warnings.raise_(DATA_SOURCE_DOWN, "rpc-ethereum", "timeout")
    fake_clock.set(clock.now() + timedelta(hours=1))
    status = system_status(bot)
    assert status["color"] == "green"
    assert status["chains"] == {"ethereum": [DATA_SOURCE_DOWN]}


async def test_network_outage_is_one_card(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    bot = await make_system(db, settings)
    for client in (bot.sources.dexscreener, bot.sources.geckoterminal, bot.sources.goplus):
        client.health.consecutive_failures = 3
        client.health.last_error_kind = "network"
        client.health.last_error = "ConnectError"
    await bot.update_data_health()
    status = system_status(bot)
    assert status["color"] == "yellow" and status["code"] == NETWORK_DOWN
    # One card instead of three "source unreachable" cards.
    assert all(o["code"] != DATA_SOURCE_DOWN for o in status["others"])
    assert bot.warnings.is_active(DATA_SOURCE_DOWN)  # still tracked internally
    for client in (bot.sources.dexscreener, bot.sources.geckoterminal, bot.sources.goplus):
        client.health.consecutive_failures = 0
        client.health.last_error_kind = None
    await bot.update_data_health()
    assert not bot.warnings.is_active(NETWORK_DOWN)


def test_new_codes_are_in_the_catalog_in_both_languages() -> None:
    for code in (NETWORK_DOWN, WARMING_UP):
        entry = CATALOG[code]
        for text in (entry.title, entry.what, entry.serious, entry.action):
            assert text.de.strip() and text.en.strip() and text.de != text.en


def test_readme_faq_lists_every_code_in_both_languages() -> None:
    root = Path(__file__).resolve().parents[2]
    for name in ("README.md", "README.en.md", "docs/TROUBLESHOOTING.md"):
        text = (root / name).read_text(encoding="utf-8")
        missing = [code for code in CATALOG if code not in text]
        assert not missing, (name, missing)


# ------------------------------------------------------------------- exchange rate
async def test_fx_rate_survives_a_restart(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    bot = await make_system(db, settings)
    bot.fx.rate = None
    with respx.mock:
        respx.get("https://api.frankfurter.dev/v1/latest").mock(
            return_value=httpx.Response(
                200,
                json={"amount": 1.0, "base": "USD", "date": "2026-11-26", "rates": {"EUR": 0.93}},
            )
        )
        await bot.fx_cycle()
    assert bot.fx.current() is not None
    # "Restart": a new bot on the same database, Frankfurter unreachable.
    fake_clock.set(clock.now() + timedelta(hours=2))
    again = await make_system(db, settings)
    again.fx.rate = None
    await again.startup()
    rate = again.fx.current()
    assert rate is not None and rate.usd_to_eur == Decimal("0.93")
    # Too old (> fx_max_age_hours) -> not used.
    fake_clock.set(clock.now() + timedelta(hours=settings.fx_max_age_hours + 1))
    third = await make_system(db, settings)
    third.fx.rate = None
    await third.startup()
    assert third.fx.current() is None


@respx.mock
async def test_fx_falls_back_to_ecb() -> None:
    respx.get("https://api.frankfurter.dev/v1/latest").mock(side_effect=httpx.ConnectError("x"))
    respx.get(f"{fx.ECB_URL}{fx.ECB_PATH}").mock(
        return_value=httpx.Response(
            200,
            text="KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\n"
            "EXR.D.USD.EUR.SP00.A,D,USD,EUR,SP00,A,2026-12-08,1.0870\n",
        )
    )
    service = FxService(fx.make_client(), 96, fx.make_fallback_client())
    rate = await service.refresh()
    assert rate.source == "ecb" and rate.rate_date == "2026-12-08"
    assert rate.usd_to_eur == Decimal("0.919963")  # 1 / 1.0870


@respx.mock
async def test_fx_fallback_keeps_plausibility_check() -> None:
    respx.get("https://api.frankfurter.dev/v1/latest").mock(side_effect=httpx.ConnectError("x"))
    respx.get(f"{fx.ECB_URL}{fx.ECB_PATH}").mock(
        return_value=httpx.Response(200, text="TIME_PERIOD,OBS_VALUE\n2026-12-08,0.1\n")
    )
    service = FxService(fx.make_client(), 96, fx.make_fallback_client())
    try:
        await service.refresh()
    except Exception as exc:
        assert "fallback" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("implausible rate accepted")
    assert service.current() is None


def test_restore_rejects_implausible_or_garbage() -> None:
    service = FxService(fx.make_client(), 96)
    assert not service.restore(FxRate.from_json("not json"))
    assert not service.restore(FxRate(Decimal("5"), "2026-01-01", clock.now()))
    assert service.restore(FxRate(Decimal("0.9"), "2026-01-01", clock.now()))


# --------------------------------------------------------------- simulated blip (C)
def test_two_minute_fx_blip_does_not_turn_the_light_yellow(real_sleep: None) -> None:
    """v1.0.0: 30 min yellow (simulated). Now: warm-up, then green."""
    with tempfile.TemporaryDirectory(prefix="tulipa-test-") as tmp:

        def job() -> Any:
            return bench_pipeline.simulate("fx_blip", 1, 0.25, Path(tmp))

        result: bench_pipeline.Result = vtime.run(job)
    assert result.light_colors.get("yellow", 0.0) == 0.0, result.light_colors
    assert result.light_colors.get("red", 0.0) == 0.0


async def test_startup_self_test_reports_each_source(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    bot = await make_system(db, settings)

    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.rugcheck.xyz":
            raise httpx.ConnectError("offline")
        if request.url.host == "api.honeypot.is":
            return httpx.Response(429, headers={"Retry-After": "1"})
        return httpx.Response(200, json={"ok": True})

    for client in bot.sources.all():
        client.transport = httpx.MockTransport(handler)
    await bot.self_test()
    assert bot.selftest_done
    assert bot.selftest["goplus"]["ok"] is True
    assert bot.selftest["rugcheck"]["ok"] is False
    assert bot.selftest["honeypot.is"]["ok"] is True  # answered (limit) = reachable
    assert system_status(bot)["warmup"]["selftest"] == bot.selftest
