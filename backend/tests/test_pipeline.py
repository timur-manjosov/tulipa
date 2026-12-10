"""v1.1 data pipeline: budget scheduler, circuit breaker, parallel security checks, fair
queue, planned re-checks and the discovery planner. Timing tests run deterministically
on the virtual-time loop from ``bench.vtime`` (no real waiting, no internet)."""

from __future__ import annotations

import asyncio
import itertools
from datetime import timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest

from agents.filter import RETRY_STEPS, FilterAgent, Verdict
from agents.logger import LoggerAgent
from agents.scout import COLD_REPEAT_S, LIST_REFRESH_S, DiscoveryPlanner
from bench import vtime
from chains.models import Candidate
from chains.registry import build_providers, build_sources
from core import clock
from core.config import Settings
from core.events import EventBus
from core.http import AGING_S, Priority, RateLimiter, SourceClient, SourceError, priority
from core.warnings import WarningCenter
from database import repo
from database.db import Database
from tests.fakes import FakeProvider, make_snap


def _logger(db: Database, settings: Settings) -> LoggerAgent:
    bus = EventBus()
    return LoggerAgent(db, bus, settings, WarningCenter(bus))


# ------------------------------------------------------------------ budget scheduler
def test_limiter_serves_by_priority(real_sleep: None) -> None:
    order: list[str] = []

    async def main() -> None:
        limiter = RateLimiter(per_minute=60)  # one request per second
        await limiter.wait(Priority.WATCH)  # consumes the free slot

        async def ask(name: str, level: Priority) -> None:
            await limiter.wait(level)
            order.append(name)

        await asyncio.gather(
            ask("search", Priority.SEARCH),
            ask("security", Priority.SECURITY),
            ask("watch", Priority.WATCH),
            ask("position", Priority.POSITION),
        )

    vtime.run(main)
    assert order == ["position", "watch", "security", "search"]


def test_limiter_low_priority_is_never_starved(real_sleep: None) -> None:
    """A flood of watchlist requests delays a search request, but only for a while."""
    granted: dict[str, float] = {}

    async def main() -> None:
        loop = asyncio.get_running_loop()
        limiter = RateLimiter(per_minute=60)

        async def flood() -> None:
            while loop.time() < 300:
                await limiter.wait(Priority.WATCH)

        async def search() -> None:
            await asyncio.sleep(0.5)
            await limiter.wait(Priority.SEARCH)
            granted["search"] = loop.time()

        floods = [asyncio.create_task(flood()) for _ in range(5)]
        await search()
        for task in floods:
            task.cancel()
        await asyncio.gather(*floods, return_exceptions=True)

    vtime.run(main)
    # SEARCH ages one class per AGING_S: it reaches the WATCH class after 2 * AGING_S and
    # then wins on age. Without aging it would wait the full 300 s.
    assert granted["search"] <= 2 * AGING_S + 2


def test_limiter_positions_always_go_first(real_sleep: None) -> None:
    waits: list[float] = []

    async def main() -> None:
        loop = asyncio.get_running_loop()
        limiter = RateLimiter(per_minute=30)  # every 2 s

        async def flood(level: Priority) -> None:
            while loop.time() < 200:
                await limiter.wait(level)

        floods = [asyncio.create_task(flood(p)) for p in (Priority.SEARCH, Priority.WATCH) * 3]
        for _ in range(20):
            await asyncio.sleep(7)
            start = loop.time()
            await limiter.wait(Priority.POSITION)
            waits.append(loop.time() - start)
        for task in floods:
            task.cancel()
        await asyncio.gather(*floods, return_exceptions=True)

    vtime.run(main)
    assert max(waits) <= 2.0 + 1e-6  # never more than one slot


def test_limiter_never_exceeds_its_rate(real_sleep: None) -> None:
    stamps: list[float] = []

    async def main() -> None:
        loop = asyncio.get_running_loop()
        limiter = RateLimiter(per_minute=10)

        async def worker(level: Priority) -> None:
            for _ in range(40):
                await limiter.wait(level)
                stamps.append(loop.time())

        await asyncio.gather(*(worker(Priority(i % 4)) for i in range(8)))

    vtime.run(main)
    assert len(stamps) == 320
    for i, t in enumerate(stamps):
        in_window = [s for s in stamps[i:] if s < t + 60 - 1e-9]
        assert len(in_window) <= 10


def test_limiter_respects_push_back(real_sleep: None) -> None:
    times: list[float] = []

    async def main() -> None:
        loop = asyncio.get_running_loop()
        limiter = RateLimiter(per_minute=60)
        await limiter.wait()
        limiter.push_back(30)  # HTTP 429 with Retry-After: 30
        await limiter.wait()
        times.append(loop.time())

    vtime.run(main)
    assert times[0] >= 30


def test_priority_context_is_inherited_by_requests(real_sleep: None) -> None:
    seen: list[Priority] = []

    class Spy(RateLimiter):
        async def wait(self, level: Priority | None = None) -> None:
            from core.http import current_priority

            seen.append(current_priority())

    async def main() -> None:
        client = SourceClient(
            "spy",
            "https://example.test",
            per_minute=60,
            transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})),
        )
        client.limiter = Spy(60)
        with priority(Priority.POSITION):
            await client.get_json("/a")
        await client.get_json("/b")
        await client.close()

    vtime.run(main)
    assert seen == [Priority.POSITION, Priority.WATCH]


# ------------------------------------------------------------------- circuit breaker
def test_circuit_breaker_opens_skips_and_recovers(real_sleep: None) -> None:
    calls: list[float] = []
    state = {"up": False}
    results: dict[str, Any] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(asyncio.get_running_loop().time())
        if not state["up"]:
            raise httpx.ConnectError("down", request=request)
        return httpx.Response(200, json={"ok": True})

    async def main() -> None:
        client = SourceClient(
            "t", "https://example.test", per_minute=600, transport=httpx.MockTransport(handler)
        )
        for _ in range(3):
            with pytest.raises(SourceError) as err:
                await client.get_json("/x")
            assert err.value.network
        assert len(calls) == 3  # network errors fail fast: no retries
        assert not client.health.healthy and client.health.state == "down"
        assert client.health.failing_since is not None
        # While open: no request reaches the source, no rate-limit slot is used.
        with pytest.raises(SourceError) as err:
            await client.get_json("/x")
        assert err.value.circuit_open and len(calls) == 3
        # After the cooldown (30 s ± 20 %) one probe goes through and closes the breaker.
        await asyncio.sleep(40)
        state["up"] = True
        results["value"] = await client.get_json("/x")
        results["healthy"] = client.health.healthy
        await client.close()

    vtime.run(main)
    assert results == {"value": {"ok": True}, "healthy": True}
    assert len(calls) == 4


def test_failed_probe_reopens_with_longer_cooldown(real_sleep: None) -> None:
    calls: list[float] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        calls.append(asyncio.get_running_loop().time())
        return httpx.Response(503)

    async def main() -> None:
        client = SourceClient(
            "t",
            "https://example.test",
            per_minute=600,
            retries=0,
            transport=httpx.MockTransport(handler),
        )
        for _ in range(3):
            with pytest.raises(SourceError):
                await client.get_json("/x")
        first_until = client.health.breaker_open_until
        await asyncio.sleep(40)
        with pytest.raises(SourceError):
            await client.get_json("/x")  # probe fails -> open again, 2x cooldown
        assert client.health.breaker_open_until is not None and first_until is not None
        assert client.health.breaker_open_until - first_until > 40
        await client.close()

    vtime.run(main)
    assert len(calls) == 4


async def test_rate_limit_is_not_an_outage() -> None:
    client = SourceClient(
        "t",
        "https://example.test",
        per_minute=6000,
        retries=0,
        transport=httpx.MockTransport(lambda r: httpx.Response(429, headers={"Retry-After": "1"})),
    )
    for _ in range(5):
        with pytest.raises(SourceError) as err:
            await client.get_json("/x")
        assert err.value.rate_limited
    assert client.health.healthy and client.health.rate_limited_count == 5
    await client.close()


async def test_latency_and_utilization_are_tracked() -> None:
    client = SourceClient(
        "t",
        "https://example.test",
        per_minute=6000,
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[])),
    )
    await client.get_json("/x")
    await client.get_json("/y")
    data = client.health.as_dict()
    assert data["latency_ms"] is not None and data["state"] == "ok"
    assert 0 < client.utilization() <= 1
    await client.close()


# ------------------------------------------------------------ parallel security check
def _security_world(goplus_up: bool) -> httpx.MockTransport:
    async def handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(1.0)  # every source needs 1 s (virtual)
        host = request.url.host
        if host == "api.gopluslabs.io":
            if not goplus_up:
                raise httpx.ConnectError("down", request=request)
            mint = request.url.params["contract_addresses"]
            return httpx.Response(
                200,
                json={"code": 1, "result": {mint: {"mintable": {"status": "0"}}}},
            )
        if host == "api.rugcheck.xyz":
            return httpx.Response(200, json={"risks": [], "lpLockedPct": 100})
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.mark.parametrize("goplus_up", [True, False])
def test_security_sources_are_asked_in_parallel(
    real_sleep: None, settings: Settings, goplus_up: bool
) -> None:
    result: dict[str, Any] = {}

    async def main() -> None:
        loop = asyncio.get_running_loop()
        sources = build_sources()
        for c in sources.all():
            c.transport = _security_world(goplus_up)
        solana = build_providers(settings, sources)["solana"]
        start = loop.time()
        report = await solana.security("MintA", "PairA")
        result["seconds"] = loop.time() - start
        result["ok"], result["failed"] = report.sources_ok, report.sources_failed
        result["complete"] = report.complete
        await sources.close()

    vtime.run(main)
    assert result["seconds"] < 1.5  # v1.0.0: one after the other = 2 s
    if goplus_up:
        assert sorted(result["ok"]) == ["goplus", "rugcheck"] and result["failed"] == []
    else:
        # A failing source is "None" exactly as before: the other one still answers.
        assert result["ok"] == ["rugcheck"] and result["failed"] == ["goplus"]
        assert result["complete"]


# ---------------------------------------------------------------- fair queue / retry_at
async def test_fair_queue_serves_due_rechecks_before_fresh_flood(
    db: Database, fake_clock: Any
) -> None:
    start = clock.now()
    # 30 tokens that were postponed earlier and are due now …
    for i in range(30):
        await repo.insert_candidate(db, Candidate("solana", f"OLD{i}", "t", start))
        await repo.schedule_retry(
            db,
            "solana",
            f"OLD{i}",
            start + timedelta(minutes=5),
            reject_code="TOO_NEW",
            reason_de="x",
            reason_en="y",
        )
    fake_clock.set(start + timedelta(minutes=6))
    # … and a flood of 200 fresh ones (v1.0.0 took the newest 60 -> the old ones starved).
    for i in range(200):
        await repo.insert_candidate(
            db, Candidate(("solana", "base")[i % 2], f"NEW{i}", "t", clock.now())
        )
    assert await repo.requeue_due(db, max_age=timedelta(hours=6)) == 30
    batch = await repo.pending_tokens(db, per_chain=60)
    addresses = [r["address"] for r in batch]
    assert {f"OLD{i}" for i in range(30)} <= set(addresses)  # all within ONE pass
    # Chains are interleaved round-robin.
    assert {batch[0]["chain"], batch[1]["chain"]} == {"solana", "base"}


async def test_too_new_token_is_rechecked_exactly_when_old_enough(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    sol = FakeProvider("solana")
    created = clock.now() - timedelta(minutes=3)
    sol.snaps["YOUNG"] = make_snap(address="YOUNG", pair_created_at=created)
    await repo.insert_candidate(db, Candidate("solana", "YOUNG", "t", clock.now()))
    agent = FilterAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 120)
    await agent.process_pending()
    row = await repo.known_token(db, "solana", "YOUNG")
    assert row is not None and row["status"] == repo.RETRY
    # min pair age (10 min) + 1 min after creation – not a fixed 15 minutes.
    assert clock.parse_iso(row["retry_at"]) == created + timedelta(minutes=11)
    fake_clock.set(created + timedelta(minutes=10, seconds=30))
    assert await repo.requeue_due(db, max_age=timedelta(hours=6)) == 0  # not yet
    fake_clock.set(created + timedelta(minutes=11))
    assert await repo.requeue_due(db, max_age=timedelta(hours=6)) == 1
    assert await agent.process_pending() == 1


async def test_other_not_ready_reasons_are_staggered(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    sol = FakeProvider("solana")
    sol.snaps["QUIET"] = make_snap(address="QUIET", volume_h1=Decimal(10))
    await repo.insert_candidate(db, Candidate("solana", "QUIET", "t", clock.now()))
    agent = FilterAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 120)
    delays = []
    for _ in range(4):
        before = clock.now()
        await agent.process_pending()
        row = await repo.known_token(db, "solana", "QUIET")
        assert row is not None and row["status"] == repo.RETRY
        due = clock.parse_iso(row["retry_at"])
        delays.append(due - before)
        fake_clock.set(due)
        await repo.requeue_due(db, max_age=timedelta(hours=6))
    assert delays == [RETRY_STEPS[0], RETRY_STEPS[1], RETRY_STEPS[2], RETRY_STEPS[2]]


async def test_rechecks_stop_after_six_hours(db: Database, fake_clock: Any) -> None:
    start = clock.now()
    await repo.insert_candidate(db, Candidate("solana", "OLD", "t", start))
    await repo.schedule_retry(
        db,
        "solana",
        "OLD",
        start + timedelta(hours=7),
        reject_code="LOW_VOLUME",
        reason_de="x",
        reason_en="y",
    )
    fake_clock.set(start + timedelta(hours=7))
    assert await repo.requeue_due(db, max_age=timedelta(hours=6)) == 0


async def test_legacy_retry_rows_without_plan_are_requeued(db: Database, fake_clock: Any) -> None:
    """Rows written by v1.0.0 (status retry, no retry_at) keep the old 15-minute rule."""
    await repo.insert_candidate(db, Candidate("solana", "LEGACY", "t", clock.now()))
    await repo.set_status(db, "solana", "LEGACY", repo.RETRY, reject_code="LOW_VOLUME")
    fake_clock.set(clock.now() + timedelta(minutes=10))
    assert await repo.requeue_due(db, max_age=timedelta(hours=6)) == 0
    fake_clock.set(clock.now() + timedelta(minutes=6))
    assert await repo.requeue_due(db, max_age=timedelta(hours=6)) == 1


async def test_security_checks_best_quality_first_and_postponed_go_first(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    sol = FakeProvider("solana")
    checked: list[str] = []
    original = sol.security

    async def spy(address: str, pair: str) -> Any:
        checked.append(address)
        return await original(address, pair)

    sol.security = spy  # type: ignore[method-assign]
    for i in range(15):
        sol.snaps[f"T{i}"] = make_snap(address=f"T{i}", liquidity=str(10000 + i * 1000))
        await repo.insert_candidate(db, Candidate("solana", f"T{i}", "t", clock.now()))
    agent = FilterAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 120)
    budget = agent.security_budget()
    assert budget == 10  # GoPlus 10/min -> 10 checks per 60-s pass (was a fixed 4)
    await agent.process_pending()
    assert len(checked) == budget
    assert checked[0] == "T14"  # most liquid first (workers may finish in any order)
    assert set(checked) == {f"T{i}" for i in range(5, 15)}
    checked.clear()
    # A new, even better token arrives – the postponed ones still go first.
    sol.snaps["BEST"] = make_snap(address="BEST", liquidity="900000")
    await repo.insert_candidate(db, Candidate("solana", "BEST", "t", clock.now()))
    await agent.process_pending()
    assert set(checked[:5]) == {f"T{i}" for i in range(5)}


async def test_not_indexed_tokens_are_deferred_not_rejected(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    sol = FakeProvider("solana")  # knows no snapshot for "GHOST"
    await repo.insert_candidate(db, Candidate("solana", "GHOST", "t", clock.now()))
    agent = FilterAgent(db, EventBus(), _logger(db, settings), {"solana": sol}, 120)
    await agent.process_pending()
    assert await repo.pending_tokens(db, per_chain=60) == []  # deferred …
    row = await repo.known_token(db, "solana", "GHOST")
    assert row is not None and row["status"] == repo.NEW  # … but still in the queue
    fake_clock.set(clock.now() + timedelta(seconds=61))
    assert len(await repo.pending_tokens(db, per_chain=60)) == 1


def test_plan_retry_never_in_the_past(settings: Settings, fake_clock: Any) -> None:
    agent = FilterAgent(None, EventBus(), None, {}, 120)  # type: ignore[arg-type]
    snap = make_snap(pair_created_at=clock.now() - timedelta(minutes=30))
    assert agent.plan_retry("TOO_NEW", snap, 0, clock.now()) > clock.now()
    v = Verdict(False, "LOW_VOLUME", "x", "y")
    assert agent.plan_retry(v.code, None, 7, clock.now()) == clock.now() + RETRY_STEPS[-1]


# -------------------------------------------------------------------- discovery planner
def test_discovery_planner_spreads_requests_and_respects_list_refresh() -> None:
    planner = DiscoveryPlanner(["solana", "ethereum", "base"])
    jobs: list[tuple[float, tuple[str, str, int]]] = []
    t = 0.0
    while t < 600:  # 10 minutes, one request slot every 15 s (4/min)
        job = planner.next_job(t, cold=False)
        if job is not None:
            planner.done(job, t)
            jobs.append((t, job))
        t += 15
    firsts = [j for j in jobs if j[1][1] == "new_pools" and j[1][2] == 1]
    assert len(firsts) == len(jobs)  # warm: only first pages
    for chain in ("solana", "ethereum", "base"):
        times = [t for t, j in firsts if j[0] == chain]
        assert all(b - a >= LIST_REFRESH_S for a, b in itertools.pairwise(times))
        assert len(times) >= 7  # about once per minute each
    # Spread evenly instead of three requests in a burst.
    assert len({t for t, _ in jobs}) == len(jobs)


def test_discovery_planner_cold_start_adds_trending_and_page_two() -> None:
    planner = DiscoveryPlanner(["solana", "ethereum", "base"])
    jobs = []
    t = 0.0
    while t < 180:
        job = planner.next_job(t, cold=True)
        if job is not None:
            planner.done(job, t)
            jobs.append(job)
        t += 15
    kinds = {(j[1], j[2]) for j in jobs}
    assert ("trending_pools", 1) in kinds and ("new_pools", 2) in kinds
    assert jobs[1][1] == "trending_pools"  # trending comes early (older tokens)
    # Extras repeat at most every COLD_REPEAT_S.
    assert sum(1 for j in jobs if j == ("solana", "trending_pools", 1)) == 1
    assert COLD_REPEAT_S > 180


async def test_scout_logs_a_failing_source_once_per_outage(
    db: Database, settings: Settings, fake_clock: Any
) -> None:
    class Broken(FakeProvider):
        fail = True

        async def discover(self, kind: str = "new_pools", page: int = 1) -> list[Candidate]:
            if self.fail:
                raise SourceError("geckoterminal", "network error", network=True)
            return []

    from agents.scout import ScoutAgent

    provider = Broken("solana")
    scout = ScoutAgent(db, EventBus(), _logger(db, settings), {"solana": provider}, 60)
    scout._last_profiles = clock.monotonic() + 10**9  # profiles are not part of this test
    for _ in range(5):
        planner_reset = scout.planner.last.pop(("solana", "new_pools", 1), None)
        del planner_reset
        await scout.discover_step(cold=False)
    logs = await db.fetchall("SELECT * FROM logs WHERE code = 'TUL-101'")
    assert len(logs) == 1 and "geckoterminal:solana" in (logs[0]["details"] or "")
    provider.fail = False
    scout.planner.last.clear()
    await scout.discover_step(cold=False)
    assert "geckoterminal:solana" not in scout.source_errors


# ----------------------------------------------------------------------- /api/pipeline
async def test_pipeline_stats_funnel_waits_and_reasons(db: Database, fake_clock: Any) -> None:
    from database.pipeline_stats import pipeline_stats

    start = clock.now()
    # Old token (25 h ago) must not show up in either window.
    fake_clock.set(start - timedelta(hours=25))
    await repo.insert_candidate(db, Candidate("solana", "ANCIENT", "t", clock.now()))
    await repo.add_analysis(db, "solana", "ANCIENT", "FILTER", "rejected", "a", "b")
    # Three tokens 2 h ago (24 h window only): one checked after 2 min, then watched.
    fake_clock.set(start - timedelta(hours=2))
    for name in ("A", "B", "C"):
        await repo.insert_candidate(db, Candidate("base", name, "t", clock.now()))
    fake_clock.set(start - timedelta(hours=2) + timedelta(minutes=2))
    await repo.add_analysis(
        db, "base", "A", "FILTER", "accepted", "ok", "ok", details={"code": "OK"}
    )
    for name in ("B", "C"):
        await repo.add_analysis(
            db, "base", name, "FILTER", "rejected", "x", "x", details={"code": "LOW_LIQUIDITY"}
        )
    # Two tokens in the last hour: one too new (checked twice), one with a security flag.
    fake_clock.set(start - timedelta(minutes=30))
    await repo.insert_candidate(db, Candidate("solana", "D", "t", clock.now()))
    await repo.insert_candidate(db, Candidate("solana", "E", "t", clock.now()))
    fake_clock.set(start - timedelta(minutes=29))
    await repo.add_analysis(
        db, "solana", "D", "FILTER", "rejected", "jung", "young", details={"code": "TOO_NEW"}
    )
    await repo.add_analysis(
        db, "solana", "E", "FILTER", "rejected", "Honeypot", "Honeypot", details={"code": "HP"}
    )
    fake_clock.set(start - timedelta(minutes=10))
    await repo.add_analysis(
        db, "solana", "D", "FILTER", "rejected", "jung", "young", details={"code": "TOO_NEW"}
    )
    fake_clock.set(start)

    stats = await pipeline_stats(db)
    one, day = stats["windows"]["1h"], stats["windows"]["24h"]
    assert one["funnel"] == {"found": 2, "checked": 2, "watched": 0, "blocked": 0, "bought": 0}
    assert one["checks"] == 3 and one["checks_per_hour"] == 3.0
    assert one["wait_to_check_s"]["median"] == 60.0
    assert [r["code"] for r in one["top_rejections"]] == ["TOO_NEW", "HP"]
    assert one["top_rejections"][0]["label"]["en"].startswith("Too new")
    assert one["top_rejections"][1]["label"] == {"de": "Honeypot", "en": "Honeypot"}
    assert day["funnel"]["found"] == 5 and day["funnel"]["checked"] == 5
    assert day["funnel"]["watched"] == 1
    assert day["wait_to_watch_s"]["median"] == 120.0
    assert day["top_rejections"][0] == {
        "code": "LOW_LIQUIDITY",
        "count": 2,
        "label": {"de": "Zu wenig Liquidität", "en": "Not enough liquidity"},
    }
    assert stats["queue"]["waiting"] == 6  # all still "new" in this hand-made setup
