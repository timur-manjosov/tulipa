"""SCOUT agent: finds new memecoin pairs on all chains and watches the market.

* ``discover_step()`` – ONE planned GeckoTerminal request (v1.1): the per-minute budget is
  spread evenly over the chains instead of three requests in a burst followed by a long
  pause. The public new-pools lists only change once a minute, so each chain's first page
  is asked at most once per minute; spare requests go to a *cold start* (trending pools and
  page 2) while the watchlist is empty. DexScreener token profiles are read once a minute.
* ``discover()`` – one full sweep (all chains + profiles), used at startup and in tests.
* ``observe()`` – refreshes price, liquidity and volume of all watched tokens
  (DexScreener, batched 30 per request) and stores snapshots for the ANALYST.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from agents.base import Agent
from agents.logger import LoggerAgent
from chains.models import Candidate, PairSnapshot
from chains.provider import ChainDataProvider
from chains.registry import dexscreener_chain_map
from chains.sources import dexscreener
from core import clock
from core.errors import DATA_SOURCE_DOWN
from core.events import EventBus
from core.http import SourceError
from database import repo
from database.db import Database

Job = tuple[str, str, int]  # (chain, list kind, page)

LIST_REFRESH_S = 60.0  # GeckoTerminal refreshes its public lists once per minute
COLD_REPEAT_S = 300.0  # while nothing is watched: trending + page 2 every 5 minutes
PROFILES_EVERY_S = 60.0


@dataclass
class DiscoveryPlanner:
    """Decides which single GeckoTerminal request is the most useful next one."""

    chains: list[str]
    last: dict[Job, float] = field(default_factory=dict)
    _last_kind: str = ""

    def _due(self, job: Job, now: float, every: float) -> float | None:
        """How long the job is overdue (None = not due)."""
        last = self.last.get(job)
        if last is None:
            return float("inf")
        overdue = now - last - every
        return overdue if overdue >= 0 else None

    def next_job(self, now: float, cold: bool) -> Job | None:
        regular = [(c, "new_pools", 1) for c in self.chains]
        extras = (
            [(c, "trending_pools", 1) for c in self.chains]
            + [(c, "new_pools", 2) for c in self.chains]
            if cold
            else []
        )
        due_regular = [
            (d, j) for j in regular if (d := self._due(j, now, LIST_REFRESH_S)) is not None
        ]
        due_extra = [(d, j) for j in extras if (d := self._due(j, now, COLD_REPEAT_S)) is not None]
        # Alternate while cold so the first trending pools arrive early; otherwise the
        # first pages always come first.
        prefer_extra = cold and due_extra and (self._last_kind == "regular" or not due_regular)
        pool = due_extra if prefer_extra else (due_regular or due_extra)
        if not pool:
            return None
        pool.sort(key=lambda item: (-item[0], self.chains.index(item[1][0])))
        job = pool[0][1]
        self._last_kind = "extra" if job in extras else "regular"
        return job

    def done(self, job: Job, now: float) -> None:
        self.last[job] = now

    def seconds_until_next(self, now: float, cold: bool) -> float:
        waits = [
            LIST_REFRESH_S - (now - self.last[(c, "new_pools", 1)])
            for c in self.chains
            if (c, "new_pools", 1) in self.last
        ]
        if len(waits) < len(self.chains):
            return 0.0
        return max(0.0, min(waits))


class ScoutAgent(Agent):
    name = "SCOUT"

    def __init__(
        self,
        db: Database,
        bus: EventBus,
        logger: LoggerAgent,
        providers: dict[str, ChainDataProvider],
        max_watch_per_chain: int,
    ) -> None:
        super().__init__(db, bus)
        self.logger = logger
        self.providers = providers
        self.max_watch_per_chain = max_watch_per_chain
        self.source_errors: dict[str, SourceError] = {}
        self.last_observe_ok: dict[str, bool] = {}
        self.planner = DiscoveryPlanner(list(providers))
        self._last_profiles: float | None = None
        self.found_total = 0
        self.last_found_at: str | None = None

    # ------------------------------------------------------------------ errors (B11)
    async def _source_failed(self, key: str, exc: SourceError) -> None:
        """Log a discovery source problem ONCE per outage phase (no spam on retries)."""
        first = key not in self.source_errors
        self.source_errors[key] = exc
        if first and not exc.circuit_open:
            await self.logger.log_code("warning", self.name, DATA_SOURCE_DOWN, f"{key}: {exc}")

    async def _source_ok(self, key: str) -> None:
        if self.source_errors.pop(key, None) is not None:
            await self.logger.log(
                "info",
                self.name,
                f"Datenquelle wieder erreichbar: {key}",
                f"Data source reachable again: {key}",
            )

    # -------------------------------------------------------------------- discovery
    async def _store(self, found: list[Candidate]) -> list[Candidate]:
        new: list[Candidate] = []
        seen: set[tuple[str, str]] = set()
        for c in found:
            provider = self.providers.get(c.chain)
            if provider is None or (c.chain, c.address) in seen:
                continue
            if c.address == provider.wrapped_native:
                continue
            seen.add((c.chain, c.address))
            if await repo.insert_candidate(self.db, c):
                new.append(c)
        if new:
            self.state.processed += len(new)
            self.found_total += len(new)
            self.last_found_at = clock.iso(clock.now())
            per_chain = {ch: sum(1 for c in new if c.chain == ch) for ch in self.providers}
            summary = ", ".join(f"{ch}: {n}" for ch, n in per_chain.items() if n)
            await self.logger.log(
                "info",
                self.name,
                f"{len(new)} neue Token gefunden ({summary})",
                f"Found {len(new)} new tokens ({summary})",
            )
        return new

    async def _pool_list(self, chain: str, kind: str, page: int) -> list[Candidate]:
        key = f"geckoterminal:{chain}"
        try:
            found = await self.providers[chain].discover(kind, page)
        except SourceError as exc:
            await self._source_failed(key, exc)
            return []
        await self._source_ok(key)
        return found

    async def _profiles(self) -> list[Candidate]:
        try:
            found = await dexscreener.latest_profiles(
                self.providers[next(iter(self.providers))].sources.dexscreener_profiles,
                dexscreener_chain_map(self.providers),
            )
        except SourceError as exc:
            await self._source_failed("dexscreener-profiles", exc)
            return []
        await self._source_ok("dexscreener-profiles")
        return found

    async def discover_step(self, cold: bool) -> list[Candidate]:
        """Run the next planned discovery request(s). Returns the newly stored tokens."""
        now = clock.monotonic()
        found: list[Candidate] = []
        if self._last_profiles is None or now - self._last_profiles >= PROFILES_EVERY_S:
            self._last_profiles = now
            found.extend(await self._profiles())
        job = self.planner.next_job(now, cold)
        if job is not None:
            chain, kind, page = job
            await self.report(
                "working",
                f"Sucht neue Token ({chain})",
                f"Searching new tokens ({chain})",
            )
            found.extend(await self._pool_list(chain, kind, page))
            self.planner.done(job, clock.monotonic())
        new = await self._store(found)
        if job is not None or new:
            await self.report(
                "idle",
                f"Sucht laufend neue Token ({self.found_total} gefunden seit Start)",
                f"Searching continuously ({self.found_total} found since start)",
            )
        return new

    async def discover(self) -> list[Candidate]:
        """One full sweep: first page of every chain plus the newest token profiles."""
        await self.report(
            "working", "Sucht neue Token auf allen Chains", "Searching new tokens on all chains"
        )
        found: list[Candidate] = []
        for chain in self.providers:
            found.extend(await self._pool_list(chain, "new_pools", 1))
            self.planner.done((chain, "new_pools", 1), clock.monotonic())
        found.extend(await self._profiles())
        self._last_profiles = clock.monotonic()
        new = await self._store(found)
        await self.report(
            "idle",
            f"Wartet auf nächste Suche ({len(new)} neu gefunden)",
            f"Waiting for next search ({len(new)} new found)",
        )
        return new

    # ---------------------------------------------------------------------- watching
    async def observe(self) -> dict[str, list[PairSnapshot]]:
        """Refresh market data for all watched tokens, grouped by chain."""
        rows = await repo.watched_tokens(self.db)
        now = clock.now()
        result: dict[str, list[PairSnapshot]] = {}
        by_chain: dict[str, list[str]] = {}
        expired: list[tuple[str, str]] = []
        for row in rows:
            if row["watch_until"] and clock.parse_iso(row["watch_until"]) < now:
                expired.append((row["chain"], row["address"]))
                continue
            if len(by_chain.setdefault(row["chain"], [])) < self.max_watch_per_chain:
                by_chain[row["chain"]].append(row["address"])
        for chain, address in expired:
            await repo.set_status(self.db, chain, address, repo.EXPIRED)
        if not by_chain:
            return result
        await self.report(
            "working",
            f"Beobachtet {sum(map(len, by_chain.values()))} Token",
            f"Watching {sum(map(len, by_chain.values()))} tokens",
        )
        for chain, addresses in by_chain.items():
            provider = self.providers.get(chain)
            if provider is None:
                continue
            key = f"dexscreener:{chain}"
            try:
                snaps = await provider.pairs_for_tokens(addresses)
            except SourceError as exc:
                await self._source_failed(key, exc)
                self.last_observe_ok[chain] = False
                continue
            await self._source_ok(key)
            self.last_observe_ok[chain] = True
            # One transaction per chain instead of two commits per token (B10).
            await repo.record_market(self.db, list(snaps.values()))
            result[chain] = list(snaps.values())
        await self.report("idle", "Beobachtet den Markt", "Watching the market")
        return result
