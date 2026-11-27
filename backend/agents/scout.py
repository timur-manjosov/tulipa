"""SCOUT agent: finds new memecoin pairs on all chains and watches the market.

* ``discover()`` – new pools (GeckoTerminal, per chain) + newest token profiles
  (DexScreener). New tokens are stored with status ``new`` for the FILTER.
* ``observe()`` – refreshes price, liquidity and volume of all watched tokens
  (DexScreener, batched 30 per request) and stores snapshots for the ANALYST.
"""

from __future__ import annotations

from datetime import timedelta

from agents.base import Agent
from agents.logger import LoggerAgent
from chains.models import Candidate, PairSnapshot
from chains.provider import ChainDataProvider
from chains.registry import dexscreener_chain_map
from chains.sources import dexscreener
from core import clock
from core.events import EventBus
from core.http import SourceError
from database import repo
from database.db import Database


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

    async def discover(self) -> list[Candidate]:
        await self.report(
            "working", "Sucht neue Token auf allen Chains", "Searching new tokens on all chains"
        )
        found: list[Candidate] = []
        self.source_errors = {}
        for provider in self.providers.values():
            try:
                found.extend(await provider.discover())
            except SourceError as exc:
                self.source_errors[f"geckoterminal:{provider.chain}"] = exc
        try:
            found.extend(
                await dexscreener.latest_profiles(
                    self.providers[next(iter(self.providers))].sources.dexscreener_profiles,
                    dexscreener_chain_map(self.providers),
                )
            )
        except SourceError as exc:
            self.source_errors["dexscreener-profiles"] = exc

        new: list[Candidate] = []
        seen: set[tuple[str, str]] = set()
        for c in found:
            if (c.chain, c.address) in seen or c.address == self.providers[c.chain].wrapped_native:
                continue
            seen.add((c.chain, c.address))
            if await repo.insert_candidate(self.db, c):
                new.append(c)
        self.state.processed += len(new)
        await repo.expire_stale_new(self.db, timedelta(minutes=30))
        if new:
            per_chain = {ch: sum(1 for c in new if c.chain == ch) for ch in self.providers}
            summary = ", ".join(f"{ch}: {n}" for ch, n in per_chain.items() if n)
            await self.logger.log(
                "info",
                self.name,
                f"{len(new)} neue Token gefunden ({summary})",
                f"Found {len(new)} new tokens ({summary})",
            )
        await self.report(
            "idle",
            f"Wartet auf nächste Suche ({len(new)} neu gefunden)",
            f"Waiting for next search ({len(new)} new found)",
        )
        return new

    async def observe(self) -> dict[str, list[PairSnapshot]]:
        """Refresh market data for all watched tokens, grouped by chain."""
        rows = await repo.watched_tokens(self.db)
        now = clock.now()
        result: dict[str, list[PairSnapshot]] = {}
        by_chain: dict[str, list[str]] = {}
        for row in rows:
            if row["watch_until"] and clock.parse_iso(row["watch_until"]) < now:
                await repo.set_status(self.db, row["chain"], row["address"], repo.EXPIRED)
                continue
            if len(by_chain.setdefault(row["chain"], [])) < self.max_watch_per_chain:
                by_chain[row["chain"]].append(row["address"])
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
            try:
                snaps = await provider.pairs_for_tokens(addresses)
            except SourceError as exc:
                self.source_errors[f"dexscreener:{chain}"] = exc
                self.last_observe_ok[chain] = False
                continue
            self.last_observe_ok[chain] = True
            for snap in snaps.values():
                await repo.add_snapshot(self.db, snap)
                await repo.update_market(self.db, snap)
            result[chain] = list(snaps.values())
        await self.report("idle", "Beobachtet den Markt", "Watching the market")
        return result
