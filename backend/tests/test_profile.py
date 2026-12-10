"""Profile core (v1.2.0): registry, seeding, upgrade from v1.1.0, live changes, new test
run and chain selection. Mandatory tests 2–6 of the v1.2.0 prompt."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import auth
from api.main import create_app
from chains.registry import build_sources
from core import clock, testphase
from core.config import Settings
from core.profile import (
    PENDING_NEWRUN,
    PRESETS,
    REGISTRY,
    ProfileError,
    ProfileService,
    apply_to_settings,
    defaults,
    parse_value,
    preset_of,
)
from database.db import Database
from risk.orders import Rejection
from tests.fakes import FakeProvider, make_snap
from tests.system import make_system, request
from tests.test_risk import _open

FIXTURE_V11 = Path(__file__).parent / "fixtures" / "v1_1_0.sql"
PASSWORD = "correct-horse-battery"


# ------------------------------------------------------------------------ registry
def test_defaults_are_exactly_the_v1_1_settings() -> None:
    s = Settings()
    values = defaults()
    assert Decimal(values["start_capital_eur"]) == s.start_capital_eur == Decimal(100)
    assert Decimal(values["max_risk_per_trade_pct"]) == s.max_risk_per_trade_pct
    assert Decimal(values["max_position_pct"]) == s.max_position_pct
    assert Decimal(values["daily_loss_limit_pct"]) == s.daily_loss_limit_pct
    assert int(values["max_open_positions"]) == s.max_open_positions
    assert Decimal(values["min_reward_risk"]) == s.min_reward_risk
    assert int(values["reentry_cooldown_hours"]) == s.reentry_cooldown_hours
    assert int(values["test_phase_days"]) == s.test_phase_days == 30
    assert values["goal_net_eur"] == "1000" and values["goal_days"] == "30"
    assert values["chains"] == "solana,ethereum,base"
    assert preset_of(values) == "standard"
    assert PRESETS["standard"] == {k: values[k] for k in PRESETS["standard"]}


def test_applying_the_default_profile_changes_nothing_on_settings() -> None:
    before = Settings().model_dump()
    s = Settings()
    apply_to_settings(s, defaults())
    assert s.model_dump() == before


@pytest.mark.parametrize(
    ("key", "raw", "expected"),
    [
        ("start_capital_eur", "500", "500"),
        ("start_capital_eur", "1.234,56", "1234.56"),
        ("start_capital_eur", " 99,5 € ", "99.5"),
        ("max_risk_per_trade_pct", "0,25 %", "0.25"),
        ("max_open_positions", "8", "8"),
        ("goal_net_eur", "0", "0"),
        ("chains", "Base, solana", "solana,base"),
        ("chains", ["ethereum"], "ethereum"),
    ],
)
def test_parse_value_normalizes(key: str, raw: object, expected: str) -> None:
    assert parse_value(key, raw) == expected


@pytest.mark.parametrize(
    ("key", "raw"),
    [
        ("start_capital_eur", "abc"),
        ("start_capital_eur", "0"),
        ("start_capital_eur", "10.555"),  # more than 2 decimals for euros
        ("start_capital_eur", "NaN"),
        ("start_capital_eur", "Infinity"),
        ("start_capital_eur", "1e400"),
        ("start_capital_eur", "100000001"),
        ("max_risk_per_trade_pct", "0"),  # must be > 0
        ("max_risk_per_trade_pct", "-1"),
        ("max_position_pct", "101"),
        ("max_open_positions", "0"),
        ("max_open_positions", "2.5"),
        ("max_open_positions", "51"),
        ("chains", ""),
        ("chains", "solana,dogechain"),
        ("unknown_key", "1"),
    ],
)
def test_hard_limits_reject_only_nonsense(key: str, raw: str) -> None:
    with pytest.raises(ProfileError) as err:
        parse_value(key, raw)
    assert err.value.code == "TUL-705"
    assert err.value.de and err.value.en


def test_every_spec_is_bilingual_and_has_a_valid_default() -> None:
    for spec in REGISTRY:
        assert parse_value(spec.key, spec.default) == spec.default, spec.key
        for text in (spec.title, spec.help, spec.example):
            assert text.de.strip() and text.en.strip(), spec.key


def test_presets_are_recognized_and_custom_otherwise() -> None:
    values = defaults()
    for name, preset in PRESETS.items():
        assert preset_of({**values, **preset}) == name
    assert preset_of({**values, "max_open_positions": "6"}) == "custom"


# ------------------------------------------------------------------- seed / startup
async def test_fresh_start_seeds_the_default_profile_once(db: Database, settings: Settings) -> None:
    service = ProfileService(db, settings)
    first = await service.prepare()
    assert first["seeded"] and await service.values() == defaults()
    rows = await db.fetchall("SELECT key, source FROM profile_changes")
    assert {r["source"] for r in rows} == {"seed"} and len(rows) == len(REGISTRY)
    second = await ProfileService(db, settings).prepare()
    assert not second["seeded"]
    assert len(await db.fetchall("SELECT 1 FROM profile_changes")) == len(REGISTRY)


async def test_seed_takes_environment_values_on_first_start(
    db: Database, settings: Settings
) -> None:
    settings.start_capital_eur = Decimal(500)
    settings.max_open_positions = 3
    service = ProfileService(db, settings)
    await service.prepare()
    values = await service.values()
    assert values["start_capital_eur"] == "500" and values["max_open_positions"] == "3"


async def test_the_database_wins_over_the_environment_afterwards(
    db: Database, settings: Settings
) -> None:
    service = ProfileService(db, settings)
    await service.prepare()
    await service.update({"max_open_positions": "3"}, "cli")
    restarted = Settings(data_dir=settings.data_dir, max_open_positions=7)
    await ProfileService(db, restarted).prepare()
    assert restarted.max_open_positions == 3


async def test_broken_stored_value_falls_back_to_default_without_crash(
    db: Database, settings: Settings
) -> None:
    service = ProfileService(db, settings)
    await service.prepare()
    await db.execute("UPDATE profile SET value = 'lots' WHERE key = 'max_open_positions'")
    fresh = Settings(data_dir=settings.data_dir)
    again = ProfileService(db, fresh)
    await again.prepare()
    assert fresh.max_open_positions == 5
    assert again.invalid_keys == {"max_open_positions"}
    log = await db.fetchone("SELECT code FROM logs WHERE agent = 'CONFIG' ORDER BY id DESC")
    assert log is not None and log["code"] == "TUL-701"


# ------------------------------------------------------------- upgrade from v1.1.0
def _load_v11(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(FIXTURE_V11.read_text())
    con.execute("PRAGMA user_version=2")
    con.commit()
    con.close()


@pytest.fixture
def v11_client(settings: Settings, tmp_path: Path) -> Iterator[TestClient]:
    _load_v11(settings.db_path)
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>Y NOT AI TRADING</html>")
    settings.frontend_dir = dist
    # .env still says 100 € (default) – the ledger was started with 250 €.
    assert settings.start_capital_eur == Decimal(100)
    providers = {c: FakeProvider(c) for c in ("solana", "ethereum", "base")}
    app = create_app(settings, build_sources(), providers, start_agents=False)  # type: ignore[arg-type]
    with TestClient(app, base_url="http://testserver") as c:
        c.portal.call(auth.set_password, app.state.db, PASSWORD)  # type: ignore[union-attr]
        yield c


def test_v1_1_upgrade_reconstructs_start_capital_and_never_halts(
    v11_client: TestClient, settings: Settings
) -> None:
    con = sqlite3.connect(settings.db_path)
    before_positions = con.execute("SELECT * FROM positions ORDER BY id").fetchall()
    statuses = sorted(r[0] for r in con.execute("SELECT status FROM positions"))
    halt = con.execute("SELECT system_halt, system_halt_reason FROM risk_state").fetchone()
    start = con.execute("SELECT value FROM profile WHERE key = 'start_capital_eur'").fetchone()
    source = con.execute(
        "SELECT source FROM profile_changes WHERE key = 'start_capital_eur'"
    ).fetchone()
    version = con.execute("PRAGMA user_version").fetchone()[0]
    con.close()
    assert version == 3
    assert statuses == ["closed", "open", "open"] and len(before_positions) == 3
    assert start[0] == "250" and source[0] == "seed"
    assert halt == (0, None)  # no "Kapital-Abgleich passt nicht"
    assert settings.start_capital_eur == Decimal(250)
    assert v11_client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    overview = v11_client.get("/api/overview").json()
    assert overview["start_capital_eur"] == "250"
    assert overview["system"]["code"] != "TUL-303"
    open_positions = v11_client.get("/api/positions?status=open").json()["positions"]
    assert sorted(p["address"] for p in open_positions) == ["TokenA", "TokenC"]


async def test_v1_1_upgrade_consistency_check_passes(settings: Settings) -> None:
    _load_v11(settings.db_path)
    db = Database(settings.db_path)
    await db.connect()
    try:
        await ProfileService(db, settings).prepare()
        orch = await make_system(db, settings)
        assert await orch.risk.verify_consistency()
        assert not orch.risk.rstate.system_halt
    finally:
        await db.close()


# ------------------------------------------------------------------ live changes
async def test_start_capital_change_is_refused_without_new_run(
    db: Database, settings: Settings
) -> None:
    service = ProfileService(db, settings)
    await service.prepare()
    with pytest.raises(ProfileError) as err:
        await service.update({"start_capital_eur": "500"}, "dashboard")
    assert err.value.code == "TUL-704"
    assert (await service.values())["start_capital_eur"] == "100"
    assert settings.start_capital_eur == Decimal(100)
    # the same value again is harmless (e.g. a form that sends everything)
    await service.update({"start_capital_eur": "100.00", "max_open_positions": "4"}, "dashboard")
    assert settings.max_open_positions == 4


async def test_live_change_reaches_the_next_risk_decision(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    service = ProfileService(db, settings)
    await service.prepare()
    orch = await make_system(db, settings)
    orch.profile = service
    await _open(orch, "TokenA")
    result = await service.update({"max_open_positions": "1"}, "dashboard", note="test")
    assert result.changed == {"max_open_positions": ("5", "1")}
    assert settings.max_open_positions == 1  # same object the risk manager reads
    decision = await orch.risk.evaluate_entry(request(address="TokenB"))
    assert isinstance(decision, Rejection) and decision.code == "MAX_POSITIONS"
    history = await service.history()
    assert history[0]["key"] == "max_open_positions" and history[0]["source"] == "dashboard"
    assert history[0]["old"] == "5" and history[0]["new"] == "1"


async def test_cli_change_in_a_second_process_is_picked_up_by_the_health_loop(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    service = ProfileService(db, settings)
    await service.prepare()
    orch = await make_system(db, settings)
    orch.profile = service
    await _open(orch, "TokenA")
    # "./tulipa config set" runs in another process with its own connection + Settings
    other_db = Database(settings.db_path)
    await other_db.connect()
    try:
        cli = ProfileService(other_db, Settings(data_dir=settings.data_dir))
        await cli.prepare()
        await cli.update({"max_open_positions": "1"}, "cli")
    finally:
        await other_db.close()
    assert settings.max_open_positions == 5  # not yet
    await orch.health_cycle()  # ≤ 1 health cycle (5 s)
    assert settings.max_open_positions == 1
    decision = await orch.risk.evaluate_entry(request(address="TokenB"))
    assert isinstance(decision, Rejection) and decision.code == "MAX_POSITIONS"


async def test_restart_keys_are_not_applied_live(db: Database, settings: Settings) -> None:
    service = ProfileService(db, settings)
    await service.prepare()
    result = await service.update({"chains": "solana"}, "dashboard")
    assert result.restart_required
    assert settings.chains == "solana,ethereum,base"  # takes effect after the restart
    fresh = Settings(data_dir=settings.data_dir)
    await ProfileService(db, fresh).prepare()
    assert fresh.chain_list == ["solana"]


# ------------------------------------------------------------------- new test run
async def test_new_run_end_to_end(settings: Settings, fake_clock: object) -> None:
    db = Database(settings.db_path)
    await db.connect()
    service = ProfileService(db, settings)
    await service.prepare()
    await testphase.ensure_started(db)
    orch = await make_system(db, settings)
    await _open(orch, "TokenA")
    await _open(orch, "TokenB")
    orch.providers["solana"].snaps["TokenB"] = make_snap(address="TokenB", price="0.5")
    await orch.monitor_cycle()  # TokenB stops out -> realized loss
    await service.update({"max_open_positions": "4"}, "cli")
    await service.request_newrun({"start_capital_eur": "500", "goal_net_eur": "50"}, "cli")
    assert await db.get_setting(PENDING_NEWRUN)
    await db.close()

    # --- restart: the order is applied before the risk manager loads
    fake_clock.set(clock.now() + timedelta(hours=1))  # type: ignore[attr-defined]
    fresh = Settings(data_dir=settings.data_dir, fill_latency_s=0)
    db = Database(settings.db_path)
    await db.connect()
    try:
        service = ProfileService(db, fresh)
        prepared = await service.prepare()
        run = prepared["new_run"]
        assert run is not None
        backup = fresh.backup_dir / run["backup_file"]
        assert backup.exists() and backup.stat().st_size > 0
        archived = await db.fetchall("SELECT * FROM archived_runs")
        assert len(archived) == 1
        old = archived[0]
        assert old["start_capital_eur"] == "100" and old["trades"] == 1
        assert Decimal(old["net_pnl_eur"]) < 0
        assert json.loads(old["profile_json"])["max_open_positions"] == "4"
        for table in ("positions", "trades", "fees", "risk_state", "test_phase", "daily_stats"):
            assert await db.fetchall(f"SELECT 1 FROM {table}") == [], table
        assert fresh.start_capital_eur == Decimal(500)
        assert fresh.goal_net_eur == Decimal(50)
        assert fresh.max_open_positions == 4  # rules carry over
        assert await db.get_setting(PENDING_NEWRUN) is None
        orch = await make_system(db, fresh)
        assert orch.risk.rstate.cash_eur == Decimal(500)
        assert await orch.risk.verify_consistency()
        meta = await service.meta()
        assert meta["run_profile"]["start_capital_eur"] == "500"
        # a second restart does not apply anything again
        again = await ProfileService(db, Settings(data_dir=settings.data_dir)).prepare()
        assert again["new_run"] is None
        assert len(await db.fetchall("SELECT 1 FROM archived_runs")) == 1
    finally:
        await db.close()


async def test_manual_emergency_stop_survives_a_new_run(
    settings: Settings, fake_clock: object
) -> None:
    db = Database(settings.db_path)
    await db.connect()
    service = ProfileService(db, settings)
    await service.prepare()
    orch = await make_system(db, settings)
    await orch.risk.activate_manual("test")
    await service.request_newrun({"start_capital_eur": "300"}, "dashboard")
    await db.close()
    fresh = Settings(data_dir=settings.data_dir, fill_latency_s=0)
    db = Database(settings.db_path)
    await db.connect()
    try:
        await ProfileService(db, fresh).prepare()
        orch = await make_system(db, fresh)
        assert orch.risk.rstate.manual_kill
        assert orch.risk.rstate.cash_eur == Decimal(300)
        assert await orch.risk.verify_consistency()
    finally:
        await db.close()


async def test_invalid_new_run_order_is_dropped(db: Database, settings: Settings) -> None:
    await db.set_setting(PENDING_NEWRUN, json.dumps({"values": {"start_capital_eur": "-5"}}))
    prepared = await ProfileService(db, settings).prepare()
    assert prepared["new_run"] is None
    assert await db.get_setting(PENDING_NEWRUN) is None
    assert settings.start_capital_eur == Decimal(100)


# ------------------------------------------------------------------------- chains
async def test_disabled_chain_searches_nothing_but_open_positions_are_closed(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    orch = await make_system(db, settings)
    await _open(orch, "TokenC", chain="base")  # opened while base was still enabled
    # ... then base is switched off (restart key -> new process)
    settings.chains = "solana"
    orch2 = await make_system(db, settings, orch.providers)
    assert list(orch2.active_providers) == ["solana"]
    assert list(orch2.scout.providers) == ["solana"]
    assert list(orch2.filter.providers) == ["solana"]
    assert orch2.scout.planner.chains == ["solana"]
    base = orch2.providers["base"]
    assert isinstance(base, FakeProvider)
    # the open base position is still monitored and closed at its stop-loss
    base.snaps["TokenC"] = make_snap(chain="base", address="TokenC", price="0.5")
    await orch2.monitor_cycle()
    row = await db.fetchone("SELECT status, exit_reason FROM positions WHERE address = 'TokenC'")
    assert row is not None and row["status"] == "closed"


def _cold_jobs_until_idle(chains: list[str]) -> int:
    from agents.scout import DiscoveryPlanner

    planner = DiscoveryPlanner(chains)
    count = 0
    while (job := planner.next_job(0.0, cold=True)) is not None:
        planner.done(job, 0.0)
        count += 1
    return count


def test_scout_planner_uses_the_freed_budget_with_fewer_chains() -> None:
    # Cold start: first page, trending and page 2 per chain. With one chain the planner
    # needs 3 requests instead of 9 – under the SAME GeckoTerminal limiter it is done three
    # times sooner. Limits are not raised (core/http.py is untouched).
    assert _cold_jobs_until_idle(["solana"]) == 3
    assert _cold_jobs_until_idle(["solana", "ethereum", "base"]) == 9
