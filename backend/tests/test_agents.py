"""SCOUT, FILTER, ANALYST and LOGGER agents (multi-chain, mocked data)."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

import httpx
import respx

from agents.analyst import AnalystAgent, score_snapshot
from agents.filter import (
    FilterAgent,
    FilterRules,
    check_liquidity_trend,
    check_market,
    check_security,
)
from agents.logger import LoggerAgent
from agents.scout import ScoutAgent
from chains.models import Candidate, SecurityFlag, SecurityReport
from chains.sources.security import SecurityFindings
from core import clock
from core.config import Settings
from core.events import EventBus
from core.warnings import WarningCenter
from database import repo
from database.db import Database
from tests.fakes import FakeProvider, make_snap


def _logger(db: Database, settings: Settings) -> LoggerAgent:
    bus = EventBus()
    return LoggerAgent(db, bus, settings, WarningCenter(bus))


# ------------------------------------------------------------------ FILTER (pure rules)
def test_market_checks(fake_clock: object) -> None:
    rules = FilterRules()
    now = clock.now()
    assert check_market(make_snap(), rules, now).accepted
    assert check_market(make_snap(liquidity="100"), rules, now).code == "LOW_LIQUIDITY"
    assert check_market(make_snap(volume_h1=Decimal(10)), rules, now).code == "LOW_VOLUME"
    young = make_snap(pair_created_at=now - timedelta(minutes=2))
    assert check_market(young, rules, now).code == "TOO_NEW"
    assert check_market(make_snap(change_h1=Decimal(500)), rules, now).code == "PUMP_PATTERN"
    assert check_market(make_snap(change_h1=Decimal(-60)), rules, now).code == "DUMP_PATTERN"
    wash = make_snap(volume_h1=Decimal(2_000_000), liquidity="100000")
    assert check_market(wash, rules, now).code == "SUSPICIOUS_VOLUME"
    nosell = make_snap(buys_h1=50, sells_h1=0)
    assert check_market(nosell, rules, now).code == "NO_SELLS"


def test_rejection_reasons_are_bilingual(fake_clock: object) -> None:
    v = check_market(make_snap(liquidity="100"), FilterRules(), clock.now())
    assert "Liquidität" in v.de and "liquidity" in v.en


def test_liquidity_drain_detected(fake_clock: object) -> None:
    now = clock.now()
    history = [(now - timedelta(minutes=10), Decimal(100000))]
    assert check_liquidity_trend(history, Decimal(60000), FilterRules()).code == "LIQUIDITY_DRAIN"
    assert check_liquidity_trend(history, Decimal(95000), FilterRules()).accepted


def test_security_rules(fake_clock: object) -> None:
    rules = FilterRules()
    base = SecurityReport("solana", "A", clock.now(), sources_ok=["goplus"])
    assert check_security(base, rules).accepted
    missing = SecurityReport("solana", "A", clock.now(), sources_failed=["goplus"])
    assert check_security(missing, rules).code == "SECURITY_UNAVAILABLE"
    crit = SecurityReport(
        "solana",
        "A",
        clock.now(),
        sources_ok=["goplus"],
        flags=[SecurityFlag("MINT_AUTHORITY", True, "x", "y")],
    )
    assert check_security(crit, rules).code == "MINT_AUTHORITY"
    conc = SecurityReport("ethereum", "A", clock.now(), sources_ok=["g"], top10_pct=Decimal(80))
    assert check_security(conc, rules).code == "CONCENTRATED"
    few = SecurityReport("ethereum", "A", clock.now(), sources_ok=["g"], holder_count=10)
    assert check_security(few, rules).code == "FEW_HOLDERS"
    warn = SecurityReport(
        "solana",
        "A",
        clock.now(),
        sources_ok=["r"],
        flags=[SecurityFlag("RUGCHECK:x", False, "x", "y")],
    )
    assert check_security(warn, rules).accepted  # non-critical warnings do not exclude


# ------------------------------------------------------------------------------ ANALYST
def test_score_is_bounded_and_explained(fake_clock: object) -> None:
    a = score_snapshot(make_snap())
    assert 0 <= a.score <= 100
    assert "Score" in a.reason_de and "Score" in a.reason_en
    weak = score_snapshot(
        make_snap(
            change_h1=Decimal(-10),
            change_m5=Decimal(-2),
            buys_h1=10,
            sells_h1=40,
            volume_h1=Decimal(2500),
        )
    )
    assert weak.score < a.score


def test_score_comparable_across_chains(fake_clock: object) -> None:
    s1 = score_snapshot(make_snap(chain="solana"))
    s2 = score_snapshot(make_snap(chain="base", address="0xabc"))
    assert s1.score == s2.score


async def test_analyst_stores_analysis(db: Database, fake_clock: object) -> None:
    agent = AnalystAgent(db, EventBus())
    await agent.analyse(make_snap())
    rows = await db.fetchall("SELECT * FROM token_analyses WHERE agent = 'ANALYST'")
    assert len(rows) == 1 and rows[0]["score"] is not None


# -------------------------------------------------------------------------------- SCOUT
@respx.mock
async def test_scout_finds_tokens_on_all_chains(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    respx.get("https://api.dexscreener.com/token-profiles/latest/v1").mock(
        return_value=httpx.Response(200, json=[{"chainId": "base", "tokenAddress": "0xP"}])
    )
    sol, eth, base = FakeProvider("solana"), FakeProvider("ethereum"), FakeProvider("base")
    now = clock.now()
    sol.candidates = [Candidate("solana", "S1", "geckoterminal", now)]
    eth.candidates = [Candidate("ethereum", "0xE1", "geckoterminal", now)]
    base.candidates = [Candidate("base", "0xE1", "geckoterminal", now)]  # same addr, other chain
    scout = ScoutAgent(
        db, EventBus(), _logger(db, settings), {"solana": sol, "ethereum": eth, "base": base}, 60
    )
    new = await scout.discover()
    keys = {(c.chain, c.address) for c in new}
    assert keys == {("solana", "S1"), ("ethereum", "0xE1"), ("base", "0xE1"), ("base", "0xP")}
    assert await scout.discover() == []  # duplicates are ignored


async def test_scout_observe_and_expire(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    sol = FakeProvider("solana")
    sol.snaps["S1"] = make_snap(address="S1")
    await repo.insert_candidate(db, Candidate("solana", "S1", "t", clock.now()))
    await repo.insert_candidate(db, Candidate("solana", "S2", "t", clock.now()))
    await repo.set_status(
        db, "solana", "S1", repo.WATCH, watch_until=clock.now() + timedelta(hours=1)
    )
    await repo.set_status(
        db, "solana", "S2", repo.WATCH, watch_until=clock.now() - timedelta(minutes=1)
    )
    scout = ScoutAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 60)
    result = await scout.observe()
    assert [s.token_address for s in result["solana"]] == ["S1"]
    s2 = await repo.known_token(db, "solana", "S2")
    assert s2 is not None and s2["status"] == repo.EXPIRED


# ------------------------------------------------------------------------- FILTER agent
async def test_filter_accepts_and_rejects_with_reason(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    sol = FakeProvider("solana")
    sol.snaps["GOOD"] = make_snap(address="GOOD")
    sol.snaps["BAD"] = make_snap(address="BAD")
    sol.snaps["THIN"] = make_snap(address="THIN", liquidity="500")
    bad = SecurityFindings()
    bad.add("FREEZE_AUTHORITY", True, "Freeze aktiv", "Freeze active")
    sol.security_flags["BAD"] = bad
    for a in ("GOOD", "BAD", "THIN"):
        await repo.insert_candidate(db, Candidate("solana", a, "t", clock.now()))
    agent = FilterAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 120)
    assert await agent.process_pending() == 1
    good = await repo.known_token(db, "solana", "GOOD")
    badrow = await repo.known_token(db, "solana", "BAD")
    thin = await repo.known_token(db, "solana", "THIN")
    assert good is not None and good["status"] == repo.WATCH
    assert badrow is not None and badrow["status"] == repo.REJECTED
    assert badrow["reject_code"] == "FREEZE_AUTHORITY"
    assert badrow["reject_reason_de"] == "Freeze aktiv"
    assert thin is not None and thin["reject_code"] == "LOW_LIQUIDITY"


async def test_filter_security_unavailable_is_retryable(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    sol = FakeProvider("solana")
    sol.snaps["X"] = make_snap(address="X")
    sol.security_flags["X"] = None  # source failed
    await repo.insert_candidate(db, Candidate("solana", "X", "t", clock.now()))
    agent = FilterAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 120)
    await agent.process_pending()
    row = await repo.known_token(db, "solana", "X")
    assert row is not None and row["status"] == repo.RETRY


# ------------------------------------------------------------------------------- LOGGER
async def test_logger_writes_and_streams(db: Database, settings: Settings) -> None:
    logger = _logger(db, settings)
    queue = logger.bus.subscribe()
    await logger.log_code("warning", "SCOUT", "TUL-101", "dexscreener down")
    row = await db.fetchone("SELECT * FROM logs")
    assert row is not None and row["code"] == "TUL-101"
    event = queue.get_nowait()
    assert event["type"] == "log" and event["data"]["code"] == "TUL-101"


async def test_logger_prunes_old_logs_but_never_trades(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    logger = _logger(db, settings)
    old = clock.iso(clock.now() - timedelta(days=91))
    await db.execute(
        "INSERT INTO logs(ts, level, agent, message_de, message_en) "
        "VALUES(?, 'info', 'X', 'a', 'b')",
        (old,),
    )
    await logger.log("info", "X", "neu", "new")
    assert await logger.prune() == 1
    rows = await db.fetchall("SELECT * FROM logs")
    assert len(rows) == 1


async def test_daily_backup_keeps_last_seven(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    logger = _logger(db, settings)
    for _day in range(10):
        fake_clock.set(clock.now() + timedelta(days=1))  # type: ignore[attr-defined]
        await logger.daily_backup_if_due()
    files = sorted(settings.backup_dir.glob("tulipa-*.db"))
    assert len(files) == 7
    assert await logger.daily_backup_if_due() is None  # already done today


async def test_not_yet_ready_tokens_are_rechecked_but_scams_are_not(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    sol = FakeProvider("solana")
    sol.snaps["YOUNG"] = make_snap(address="YOUNG", pair_created_at=clock.now())
    sol.snaps["SCAM"] = make_snap(address="SCAM")
    scam = SecurityFindings()
    scam.add("HONEYPOT", True, "Honeypot", "Honeypot")
    sol.security_flags["SCAM"] = scam
    for a in ("YOUNG", "SCAM"):
        await repo.insert_candidate(db, Candidate("solana", a, "t", clock.now()))
    agent = FilterAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 120)
    await agent.process_pending()
    young = await repo.known_token(db, "solana", "YOUNG")
    assert young is not None and young["status"] == repo.RETRY and young["reject_code"] == "TOO_NEW"
    # 20 minutes later the young token is old enough and gets accepted on the re-check.
    fake_clock.set(clock.now() + timedelta(minutes=20))  # type: ignore[attr-defined]
    sol.snaps["YOUNG"].pair_created_at = clock.now() - timedelta(minutes=30)
    await agent.process_pending()
    young = await repo.known_token(db, "solana", "YOUNG")
    scam_row = await repo.known_token(db, "solana", "SCAM")
    assert young is not None and young["status"] == repo.WATCH
    assert scam_row is not None and scam_row["status"] == repo.REJECTED
