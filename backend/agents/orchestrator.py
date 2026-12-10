"""Runs the six agents with asyncio and connects them.

SCOUT -> FILTER -> ANALYST -> (strategy signal) -> RISK MANAGER -> EXECUTOR,
LOGGER records everything. Open positions are monitored independently of new trades.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from agents.analyst import AnalystAgent
from agents.base import Agent
from agents.executor import ExecutorAgent
from agents.filter import FilterAgent
from agents.logger import LoggerAgent
from agents.scout import ScoutAgent
from agents.status import loops_status, sources_status, system_status
from chains.models import PairSnapshot
from chains.provider import ChainDataProvider, Sources
from chains.sources.fx import FxRate, FxService
from core import clock
from core.config import Settings
from core.errors import (
    DATA_SOURCE_DOWN,
    DATA_STALE,
    FX_UNAVAILABLE,
    INTERNAL_ERROR,
    NETWORK_DOWN,
    NO_CANDIDATES,
    RATE_LIMITED,
    RESTART_RECOVERED,
)
from core.events import EventBus
from core.http import Priority, SourceClient, SourceError, set_priority
from core.money import D
from core.profile import ProfileService
from core.warnings import WarningCenter
from database import repo
from database.db import Database, Row
from risk.manager import RiskManager
from risk.orders import ApprovedOrder, ExitRequest, OrderRequest, Rejection
from trading.strategies import StrategyStore

log = logging.getLogger("tulipa")

# Sources whose outage pauses new trades (market prices + exchange rate are essential).
CRITICAL_SOURCES = ("dexscreener",)
POSITION_STALE_AFTER = timedelta(minutes=10)
FX_SETTING = "fx_last"
RUNTIME_SETTING = "runtime_status"  # read by ./tulipa watch
SNAPSHOT_EVERY = timedelta(seconds=10)
# TUL-107: this many sources failing with network errors at once = our connection.
NETWORK_DOWN_SOURCES = 3
NETWORK_KINDS = frozenset({"network", "timeout"})
# The same Base token ./tulipa check-sources uses for the honeypot.is probe.
SELFTEST_EVM_TOKEN = "0x4ed4E862860beD51a9570b96d89aF5E1B0Efefed"
FX_RETRY_S = 60.0
NO_CANDIDATES_AFTER = timedelta(minutes=30)

# Request priority per loop (budget scheduler, see core/http.py):
# open positions > watchlist > security checks > search.
LOOP_PRIORITY = {
    "monitor": Priority.POSITION,
    "watch": Priority.WATCH,
    "fx": Priority.WATCH,
    "health": Priority.WATCH,
    "maintenance": Priority.WATCH,
    "filter": Priority.SECURITY,
    "discovery": Priority.SEARCH,
}


@dataclass
class LoopStatus:
    """What each independent loop did last (shown in the cockpit)."""

    name: str
    interval_s: float
    runs: int = 0
    last_ok_at: str | None = None
    last_error_at: str | None = None
    last_error: str | None = None
    last_duration_s: float | None = None
    running_since: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "interval_s": self.interval_s,
            "runs": self.runs,
            "last_ok_at": self.last_ok_at,
            "last_error_at": self.last_error_at,
            "last_error": self.last_error,
            "last_duration_s": None
            if self.last_duration_s is None
            else round(self.last_duration_s, 2),
            "running": self.running_since is not None,
        }


class Orchestrator:
    def __init__(
        self,
        settings: Settings,
        db: Database,
        bus: EventBus,
        sources: Sources,
        providers: dict[str, ChainDataProvider],
    ) -> None:
        self.settings = settings
        self.db = db
        self.bus = bus
        self.sources = sources
        self.providers = providers
        self.warnings = WarningCenter(bus)
        self.fx = FxService(sources.fx, settings.fx_max_age_hours, sources.fx_fallback)
        self.logger = LoggerAgent(db, bus, settings, self.warnings)
        # v1.2.0: only enabled chains search and check new tokens. Monitor, executor and risk
        # keep ALL providers, so open positions on a switched-off chain are still watched and
        # closed normally (decision D39). Fewer chains = more search budget per chain.
        self.active_providers = {
            c: p for c, p in providers.items() if c in settings.chain_list
        } or providers
        self.scout = ScoutAgent(
            db, bus, self.logger, self.active_providers, settings.max_watchlist_per_chain
        )
        self.filter = FilterAgent(
            db,
            bus,
            self.logger,
            self.active_providers,
            settings.watch_minutes,
            workers=settings.security_workers,
        )
        self.analyst = AnalystAgent(db, bus)
        self.risk = RiskManager(db, bus, settings, self.logger, self.warnings, providers, self.fx)
        self.executor = ExecutorAgent(db, bus, settings, self.logger, self.risk, providers)
        self.strategies = StrategyStore(db)
        self.agents: list[Agent] = [
            self.scout,
            self.filter,
            self.analyst,
            self.executor,
            self.risk,
            self.logger,
        ]
        self.reference_prices: dict[tuple[str, str], tuple[Decimal, datetime]] = {}
        self.hooks: list[Callable[[], Awaitable[None]]] = []  # e.g. report, optimizer
        self._tasks: list[asyncio.Task[None]] = []
        self._outages: dict[str, int] = {}
        self.started_at = clock.now()
        self.last_cycle: dict[str, str] = {}
        self.loops: dict[str, LoopStatus] = {}
        self._last_perf: datetime | None = None
        self._last_candidate_at = clock.now()
        self.running_since: datetime | None = None  # set when the loops start
        self.selftest: dict[str, dict[str, object]] = {}
        self.selftest_done = False
        self._last_snapshot: datetime | None = None
        # Set by the app (api/main.py): picks up ./tulipa config changes from the DB.
        self.profile: ProfileService | None = None

    # ------------------------------------------------------------------- lifecycle
    async def startup(self) -> None:
        restarted = await self.risk.load()
        # v1.1.0: the last good exchange rate survives a restart (no yellow light while
        # Frankfurter is briefly unreachable right after a start).
        if self.fx.restore(FxRate.from_json(await self.db.get_setting(FX_SETTING, "") or "")):
            log.info("restored stored USD/EUR rate %s", self.fx.rate)
        await self.strategies.ensure_defaults()
        if self.risk.rstate.manual_kill:
            self.warnings.raise_("TUL-301", "manual")
        if self.risk.rstate.system_halt:
            self.warnings.raise_("TUL-303", "system", self.risk.rstate.system_halt_reason or "")
        if self.risk.rstate.daily_limit_active:
            self.warnings.raise_("TUL-302", "daily")
        await self.risk.verify_consistency()
        await self.risk.roll_day_if_needed()
        if restarted:
            positions = await self.risk.open_positions()
            await self.logger.log_code(
                "info",
                "LOGGER",
                RESTART_RECOVERED,
                f"cash {self.risk.rstate.cash_eur:.4f} EUR, {len(positions)} open positions",
            )
            self.warnings.raise_(RESTART_RECOVERED, "restart")
        else:
            await self.logger.log(
                "info",
                "LOGGER",
                f"Erster Start: {self.settings.start_capital_eur} € virtuelles Startkapital.",
                f"First start: €{self.settings.start_capital_eur} virtual starting capital.",
            )
        for agent in self.agents:
            await agent.report("idle", "Bereit", "Ready")
        if not self.settings.agents_enabled:
            for agent in self.agents:
                await agent.report("stopped", "Agenten deaktiviert", "Agents disabled")

    def start(self) -> None:
        if not self.settings.agents_enabled:
            return
        st = self.settings
        loops: list[tuple[str, Callable[[], Awaitable[float | None]], float]] = [
            ("fx", self.fx_cycle, 1800),
            ("discovery", self.discovery_cycle, 15),
            ("filter", self.filter_cycle, st.filter_interval_s),
            ("watch", self.watch_cycle, st.watch_interval_s),
            ("monitor", self.monitor_cycle, st.monitor_interval_s),
            ("health", self.health_cycle, 5),
            ("maintenance", self.maintenance_cycle, 3600),
        ]
        self.running_since = clock.now()
        for name, fn, interval in loops:
            self.loops[name] = LoopStatus(name, interval)
            self._tasks.append(asyncio.create_task(self._loop(name, fn, interval), name=name))
        self._tasks.append(asyncio.create_task(self.self_test(), name="selftest"))

    async def self_test(self) -> None:
        """One probe per security source right after the start (like ./tulipa
        check-sources, but through the normal rate limiters). Market sources, the
        exchange rate and the fee RPCs are judged by their first real request."""
        set_priority(Priority.SEARCH)
        probes: dict[str, tuple[SourceClient, str, dict[str, object] | None]] = {
            "goplus": (self.sources.goplus, "/api/v1/supported_chains", None),
            "rugcheck": (self.sources.rugcheck, "/v1/stats/new_tokens", None),
            "honeypot.is": (
                self.sources.honeypot,
                "/v2/IsHoneypot",
                {"address": SELFTEST_EVM_TOKEN, "chainID": 8453},
            ),
        }

        async def probe(name: str, client: SourceClient, path: str, params: Any) -> None:
            started = clock.monotonic()
            ok: bool
            error: str | None = None
            try:
                await client.get_json(path, params)
                ok = True
            except SourceError as exc:
                # Answered with an HTTP error or a limit -> reachable all the same.
                ok = not (exc.network or exc.circuit_open)
                error = str(exc)
            self.selftest[name] = {
                "ok": ok,
                "latency_ms": round((clock.monotonic() - started) * 1000),
                "error": error,
                "checked_at": clock.iso(clock.now()),
            }

        try:
            await asyncio.gather(*(probe(n, *p) for n, p in probes.items()))
        finally:
            self.selftest_done = True

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            with contextlib.suppress(asyncio.CancelledError):
                await task
        self._tasks.clear()

    async def _loop(
        self, name: str, fn: Callable[[], Awaitable[float | None]], interval: float
    ) -> None:
        """One independent loop. A slow or hanging source in one loop never blocks the
        others; every loop reports its last successful run."""
        set_priority(LOOP_PRIORITY.get(name, Priority.WATCH))
        status = self.loops.setdefault(name, LoopStatus(name, interval))
        await asyncio.sleep(1)
        while True:
            delay: float | None = None
            started = time.perf_counter()
            status.running_since = clock.iso(clock.now())
            try:
                delay = await fn()
                now = clock.iso(clock.now())
                self.last_cycle[name] = now
                status.last_ok_at = now
                status.runs += 1
                self.warnings.clear(INTERNAL_ERROR, name)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # never crash the bot loop; report in plain language
                log.exception("cycle %s failed", name)
                status.last_error_at = clock.iso(clock.now())
                status.last_error = f"{type(exc).__name__}: {exc}"
                if self.warnings.raise_(INTERNAL_ERROR, name, f"{type(exc).__name__}: {exc}"):
                    await self.logger.log_code(
                        "error", "LOGGER", INTERNAL_ERROR, f"{name}: {type(exc).__name__}: {exc}"
                    )
            finally:
                status.running_since = None
                status.last_duration_s = time.perf_counter() - started
            await asyncio.sleep(interval if delay is None else delay)

    # -------------------------------------------------------------------- health
    async def update_data_health(self) -> None:
        """Turn source health into warnings, outage records and the data pause."""
        for client in self.sources.all():
            await self._track_source(client)
        offline = [
            c.name
            for c in self.sources.all()
            if c.health.consecutive_failures and c.health.last_error_kind in NETWORK_KINDS
        ]
        if len(offline) >= NETWORK_DOWN_SOURCES:
            if self.warnings.raise_(NETWORK_DOWN, "network", ", ".join(offline)):
                await self.logger.log_code("warning", "SCOUT", NETWORK_DOWN, ", ".join(offline))
        elif len(offline) <= 1 and self.warnings.clear(NETWORK_DOWN, "network"):
            await self.logger.log(
                "info",
                "SCOUT",
                "Internetverbindung wieder da.",
                "Internet connection is back.",
            )
        critical_down = [
            c.name
            for c in self.sources.all()
            if c.name in CRITICAL_SOURCES and not c.health.healthy
        ]
        await self.risk.set_data_pause(bool(critical_down), ", ".join(critical_down))

    async def _track_source(self, client: SourceClient) -> None:
        health = client.health
        if not health.healthy:
            if self.warnings.raise_(DATA_SOURCE_DOWN, client.name, health.last_error or ""):
                await self.logger.log_code(
                    "warning", "SCOUT", DATA_SOURCE_DOWN, f"{client.name}: {health.last_error}"
                )
                self._outages[client.name] = await self.db.execute(
                    "INSERT INTO outages(source, started_at) VALUES(?, ?)",
                    (client.name, clock.iso(clock.now())),
                )
        else:
            if self.warnings.clear(DATA_SOURCE_DOWN, client.name):
                outage = self._outages.pop(client.name, None)
                if outage:
                    await self.db.execute(
                        "UPDATE outages SET ended_at = ? WHERE id = ?",
                        (clock.iso(clock.now()), outage),
                    )
        if health.rate_limited_count and health.last_error and "429" in health.last_error:
            self.warnings.raise_(RATE_LIMITED, client.name)
        elif health.consecutive_failures == 0:
            self.warnings.clear(RATE_LIMITED, client.name)

    # --------------------------------------------------------------------- cycles
    async def health_cycle(self) -> None:
        """Every 5 s: turn source health into warnings at once (v1.0.0: end of a cycle)."""
        await self.update_data_health()
        if self.profile is not None:
            await self.profile.sync()
        now = clock.now()
        if self._last_snapshot is None or now - self._last_snapshot >= SNAPSHOT_EVERY:
            self._last_snapshot = now
            await self.write_runtime_snapshot()

    async def write_runtime_snapshot(self) -> None:
        """Compact live state for ``./tulipa watch`` / ``status`` (separate process)."""
        light = system_status(self)
        snapshot = {
            "at": clock.iso(clock.now()),
            "running_since": clock.iso(self.running_since) if self.running_since else None,
            "light": {k: light[k] for k in ("color", "code", "reason")},
            "warmup": light["warmup"]["active"],
            "warnings": [w["code"] for w in light["others"]],
            "loops": loops_status(self),
            "sources": [
                {k: s[k] for k in ("name", "label", "state", "latency_ms", "utilization_pct")}
                for s in sources_status(self)
            ],
            # Last live network fee per swap (USD) – read by ./tulipa config check (v1.2.0).
            "fees_usd": {c: str(fee) for c, fee in sorted(self.risk.fee_cache.items())},
        }
        await self.db.set_setting(RUNTIME_SETTING, json.dumps(snapshot))

    async def fx_cycle(self) -> float | None:
        try:
            rate = await self.fx.refresh()
            await self.db.set_setting(FX_SETTING, rate.to_json())
            self.warnings.clear(FX_UNAVAILABLE, "fx")
        except SourceError as exc:
            if self.fx.current() is None:
                if self.warnings.raise_(FX_UNAVAILABLE, "fx", str(exc)):
                    await self.logger.log_code("warning", "RISK", FX_UNAVAILABLE, str(exc))
                return FX_RETRY_S  # no usable rate: try again soon instead of in 30 min
        return None

    async def discovery_cycle(self) -> float | None:
        """ONE planned discovery request; the GeckoTerminal limiter sets the pace."""
        cold = not await repo.watched_tokens(self.db)
        new = await self.scout.discover_step(cold)
        for c in new:
            if c.reference_price_usd:
                self.reference_prices[(c.chain, c.address)] = (c.reference_price_usd, c.seen_at)
        if len(self.reference_prices) > 5000:
            self.reference_prices.clear()
        now = clock.monotonic()
        return min(15.0, max(1.0, self.scout.planner.seconds_until_next(now, cold)))

    async def filter_cycle(self) -> float | None:
        accepted = await self.filter.process_pending()
        now = clock.now()
        if accepted or await repo.watched_tokens(self.db):
            self._last_candidate_at = now
        if now - self._last_candidate_at >= NO_CANDIDATES_AFTER:
            self.warnings.raise_(NO_CANDIDATES, "filter")
        else:
            self.warnings.clear(NO_CANDIDATES, "filter")
        return None

    async def watch_cycle(self) -> float | None:
        by_chain = await self.scout.observe()
        active = await self.strategies.active()
        for snaps in by_chain.values():
            for snap in snaps:
                if not await self.filter.recheck_watched(snap):
                    continue
                analysis = await self.analyst.analyse(snap)
                history = await repo.liquidity_history(
                    self.db, snap.chain, snap.token_address, timedelta(hours=2)
                )
                for item in active:
                    signal = item.strategy.evaluate(
                        snap, analysis.score, history, item.params, item.version
                    )
                    if signal is None:
                        continue
                    await self.try_entry(
                        snap,
                        analysis.score,
                        signal.strategy,
                        signal.version,
                        signal.stop_pct,
                        signal.tp_pct,
                        signal.time_stop_min,
                        signal.reason_de,
                        signal.reason_en,
                    )
                    break  # one strategy per token per cycle
        return None

    async def try_entry(
        self,
        snap: PairSnapshot,
        score: int,
        strategy: str,
        version: int,
        stop_pct: Decimal,
        tp_pct: Decimal,
        time_stop_min: int,
        reason_de: str,
        reason_en: str,
    ) -> int | None:
        ref = self.reference_prices.get((snap.chain, snap.token_address))
        req = OrderRequest(
            chain=snap.chain,
            address=snap.token_address,
            symbol=snap.symbol,
            pair_address=snap.pair_address,
            strategy=strategy,
            strategy_version=version,
            stop_pct=stop_pct,
            tp_pct=tp_pct,
            time_stop_min=time_stop_min,
            score=score,
            snapshot=snap,
            reason_de=reason_de,
            reason_en=reason_en,
            reference_price_usd=ref[0] if ref else None,
            reference_at=ref[1] if ref else None,
        )
        await self.risk.report(
            "working",
            f"Prüft Order {snap.symbol} ({snap.chain})",
            f"Checking order {snap.symbol} ({snap.chain})",
        )
        await self.risk.sync_from_db()
        decision = await self.risk.evaluate_entry(req)
        await self.risk.report(
            "idle",
            "Überwacht Kapital, Limits und Not-Aus",
            "Watching capital, limits and emergency stop",
        )
        if isinstance(decision, Rejection):
            await repo.add_analysis(
                self.db,
                snap.chain,
                snap.token_address,
                "RISK",
                "blocked",
                f"Signal {strategy} abgelehnt: {decision.de}",
                f"Signal {strategy} rejected: {decision.en}",
                score=score,
                details={"code": decision.code},
            )
            await self.logger.log(
                "decision",
                "RISK",
                f"{snap.symbol} ({snap.chain}): {decision.de}",
                f"{snap.symbol} ({snap.chain}): {decision.en}",
                code=None,
                details=decision.code,
                chain=snap.chain,
                address=snap.token_address,
            )
            return None
        assert isinstance(decision, ApprovedOrder)
        return await self.executor.execute_entry(decision)

    async def monitor_cycle(self) -> float | None:
        await self.risk.sync_from_db()
        await self.risk.roll_day_if_needed()
        positions = await self.risk.open_positions()
        if positions:
            await self.risk.refresh_fees()
            await self._monitor_positions(positions)
        limit_hit_now = (
            not self.risk.rstate.daily_limit_active and await self.risk.check_daily_limit()
        )
        if limit_hit_now:
            for pos_id in self.risk.exits_after_daily_limit(await self.risk.open_positions()):
                pos = await self.db.fetchone("SELECT * FROM positions WHERE id = ?", (pos_id,))
                if pos is not None:
                    await self._exit(pos, "daily_limit", self._snapshot_from_row(pos))
        await self._record_performance()
        for hook in self.hooks:
            await hook()
        return None

    async def _monitor_positions(self, positions: list[Row]) -> None:
        by_chain: dict[str, list[Row]] = {}
        for p in positions:
            by_chain.setdefault(p["chain"], []).append(p)
        now = clock.now()
        for chain, rows in by_chain.items():
            try:
                snaps = await self.providers[chain].pairs_for_tokens([r["address"] for r in rows])
            except SourceError:
                snaps = {}
            for pos in rows:
                snap = snaps.get(pos["address"])
                if snap is None:
                    if now - clock.parse_iso(pos["last_price_at"]) > POSITION_STALE_AFTER:
                        if self.warnings.raise_(DATA_STALE, f"position-{pos['id']}"):
                            await self.logger.log_code(
                                "warning", "RISK", DATA_STALE, f"{pos['symbol']} ({chain})"
                            )
                    continue
                self.warnings.clear(DATA_STALE, f"position-{pos['id']}")
                await self.db.execute(
                    "UPDATE positions SET last_price_usd = ?, last_price_at = ?, "
                    "liquidity_usd = ? WHERE id = ?",
                    (str(snap.price_usd), clock.iso(now), str(snap.liquidity_usd), pos["id"]),
                )
                reason = self.exit_reason(pos, snap.price_usd, now)
                if reason:
                    await self._exit(pos, reason, snap)

    @staticmethod
    def exit_reason(pos: Row, price: Decimal, now: datetime) -> str | None:
        if price <= D(pos["stop_price_usd"]):
            return "stop_loss"
        if price >= D(pos["tp_price_usd"]):
            return "take_profit"
        if now >= clock.parse_iso(pos["time_stop_at"]):
            return "time_stop"
        return None

    def _snapshot_from_row(self, pos: Row) -> PairSnapshot:
        return PairSnapshot(
            chain=pos["chain"],
            token_address=pos["address"],
            symbol=pos["symbol"],
            name=pos["symbol"],
            pair_address=pos["pair_address"],
            dex_id="",
            url="",
            price_usd=D(pos["last_price_usd"]),
            liquidity_usd=D(pos["liquidity_usd"]),
            fetched_at=clock.parse_iso(pos["last_price_at"]),
        )

    async def _exit(self, pos: Row, reason: str, snap: PairSnapshot) -> None:
        request = ExitRequest(int(pos["id"]), reason, snap)  # type: ignore[arg-type]
        await self.executor.execute_exit(request, pos)

    async def close_position_manually(self, position_id: int) -> Decimal | None:
        pos = await self.db.fetchone(
            "SELECT * FROM positions WHERE id = ? AND status = 'open'", (position_id,)
        )
        if pos is None:
            return None
        request = ExitRequest(position_id, "manual", self._snapshot_from_row(pos))
        return await self.executor.execute_exit(request, pos)

    async def _record_performance(self, force: bool = False) -> None:
        now = clock.now()
        if not force and self._last_perf and now - self._last_perf < timedelta(minutes=5):
            return
        self._last_perf = now
        view = await self.risk.equity()
        await self.db.execute(
            "INSERT INTO performance(ts, equity_eur, cash_eur, open_value_eur) VALUES(?, ?, ?, ?)",
            (clock.iso(now), str(view.equity_eur), str(view.cash_eur), str(view.open_value_eur)),
        )
        self.bus.publish("equity", {"ts": clock.iso(now), "equity_eur": str(view.equity_eur)})

    async def maintenance_cycle(self) -> float | None:
        await self.logger.maintenance()
        return None
