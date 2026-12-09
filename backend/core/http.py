"""Shared, polite HTTP client for public, read-only data APIs.

Every source gets: timeouts, a rate limiter that stays *below* the documented limit,
a small TTL cache, a circuit breaker and a clear User-Agent. Only GET requests (and
read-only JSON-RPC POSTs such as ``eth_gasPrice``) are made.

Budget scheduling (v1.1): each source has ONE limiter (a token bucket of size 1, i.e.
evenly spaced requests – this can never exceed a per-minute limit). Waiting requests are
served by priority: open positions > watchlist > security checks > search. Waiting
requests age, so a low priority is delayed but never starved. The priority comes from a
context variable that each agent loop sets once (see ``priority()``).
"""

from __future__ import annotations

import asyncio
import contextlib
import heapq
import itertools
import json
import random
from collections import deque
from collections.abc import Iterator
from contextvars import ContextVar
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any

import httpx

from core import clock

USER_AGENT = "Tulipa-PaperTradingBot/1.1 (+https://github.com/; read-only, paper trading only)"


class Priority(IntEnum):
    POSITION = 0  # open positions: stop-loss / take-profit need fresh prices
    WATCH = 1  # watchlist market data, fees, exchange rate
    SECURITY = 2  # FILTER: market check + security sources of new tokens
    SEARCH = 3  # SCOUT discovery, backtest candles


_PRIORITY: ContextVar[Priority] = ContextVar("tulipa_request_priority", default=Priority.WATCH)
AGING_S = 20.0  # every 20 s of waiting moves a request up one priority class


@contextlib.contextmanager
def priority(level: Priority) -> Iterator[None]:
    """Run the block (and tasks started in it) with this request priority."""
    token = _PRIORITY.set(level)
    try:
        yield
    finally:
        _PRIORITY.reset(token)


def set_priority(level: Priority) -> None:
    """Set the priority for the rest of the current task (agent loops)."""
    _PRIORITY.set(level)


def current_priority() -> Priority:
    return _PRIORITY.get()


class SourceError(Exception):
    """A data source failed (network error, bad status, invalid JSON, circuit open)."""

    def __init__(
        self,
        source: str,
        message: str,
        *,
        rate_limited: bool = False,
        network: bool = False,
        circuit_open: bool = False,
    ) -> None:
        super().__init__(f"{source}: {message}")
        self.source = source
        self.rate_limited = rate_limited
        self.network = network
        self.circuit_open = circuit_open


@dataclass(order=True)
class _Waiter:
    priority: int
    enqueued: float
    seq: int
    future: asyncio.Future[None] = field(compare=False)


class RateLimiter:
    """Evenly spaced requests (at most ``per_minute``), granted by priority with aging."""

    _seq = itertools.count()

    def __init__(self, per_minute: float) -> None:
        self.per_minute = per_minute
        self.interval = 60.0 / per_minute
        self._next = 0.0
        self._waiters: list[_Waiter] = []
        self._dispatcher: asyncio.Task[None] | None = None
        self._grants: deque[float] = deque()

    async def wait(self, level: Priority | None = None) -> None:
        prio = current_priority() if level is None else level
        now = clock.monotonic()
        if not self._waiters and now >= self._next:
            self._grant(now)
            return
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        heapq.heappush(self._waiters, _Waiter(int(prio), now, next(self._seq), future))
        if self._dispatcher is None or self._dispatcher.done():
            self._dispatcher = asyncio.create_task(self._dispatch())
        await future

    def _grant(self, now: float) -> None:
        self._next = max(now, self._next) + self.interval
        self._grants.append(now)

    def _pick(self, now: float) -> _Waiter | None:
        """Best waiter: lowest effective priority, then oldest. Positions never lose."""
        best: tuple[float, float, int] | None = None
        chosen: _Waiter | None = None
        for w in self._waiters:
            if w.future.done():
                continue
            effective = float(w.priority)
            if w.priority > Priority.POSITION:
                effective = max(1.0, w.priority - (now - w.enqueued) // AGING_S)
            key = (effective, w.enqueued, w.seq)
            if best is None or key < best:
                best, chosen = key, w
        return chosen

    async def _dispatch(self) -> None:
        while True:
            self._waiters = [w for w in self._waiters if not w.future.done()]
            if not self._waiters:
                return
            target = self._next
            delay = target - clock.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
                if self._next > target:
                    continue  # pushed back (HTTP 429) meanwhile
            now = clock.monotonic()
            waiter = self._pick(now)
            if waiter is None:
                continue
            self._waiters.remove(waiter)
            heapq.heapify(self._waiters)
            self._grant(now)
            waiter.future.set_result(None)

    def push_back(self, seconds: float) -> None:
        """After a 429, pause the whole source for a while."""
        self._next = max(self._next, clock.monotonic() + seconds)

    def utilization(self) -> float:
        """Share of the own per-minute budget used in the last 60 seconds (0..1)."""
        now = clock.monotonic()
        while self._grants and self._grants[0] <= now - 60:
            self._grants.popleft()
        return min(1.0, len(self._grants) / self.per_minute)

    @property
    def queued(self) -> int:
        return sum(1 for w in self._waiters if not w.future.done())


@dataclass
class SourceHealth:
    name: str
    ok_count: int = 0
    error_count: int = 0
    consecutive_failures: int = 0
    last_ok_at: str | None = None
    last_error_at: str | None = None
    last_error: str | None = None
    last_error_kind: str | None = None  # network | timeout | rate_limited | server | invalid
    failing_since: str | None = None  # first failure of the current failure streak
    rate_limited_count: int = 0
    latency_ms: float | None = None  # moving average of answered requests
    breaker_open_until: float | None = None  # monotonic seconds
    breaker_opened_at: str | None = None

    @property
    def healthy(self) -> bool:
        return self.breaker_open_until is None and self.consecutive_failures < 3

    @property
    def state(self) -> str:
        if self.breaker_open_until is not None or self.consecutive_failures >= 3:
            return "down"
        if self.consecutive_failures:
            return "degraded"
        if self.ok_count == 0:
            return "unknown"
        return "ok"

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "healthy": self.healthy,
            "state": self.state,
            "ok_count": self.ok_count,
            "error_count": self.error_count,
            "consecutive_failures": self.consecutive_failures,
            "last_ok_at": self.last_ok_at,
            "last_error_at": self.last_error_at,
            "last_error": self.last_error,
            "last_error_kind": self.last_error_kind,
            "failing_since": self.failing_since,
            "rate_limited_count": self.rate_limited_count,
            "latency_ms": None if self.latency_ms is None else round(self.latency_ms),
            "circuit_open": self.breaker_open_until is not None,
        }


@dataclass
class _CacheItem:
    expires: float
    value: Any


# Circuit breaker: after BREAKER_FAILURES failures in a row the source is skipped (calls
# fail immediately, no rate-limit slot is used) for a cooldown with jitter; then ONE probe
# request decides whether it is back.
BREAKER_FAILURES = 3
BREAKER_BASE_S = 30.0
BREAKER_MAX_S = 300.0


@dataclass
class SourceClient:
    """HTTP client for exactly one data source."""

    name: str
    base_url: str
    per_minute: float
    timeout_s: float = 15.0
    retries: int = 1  # only for HTTP 5xx / invalid JSON; network errors fail fast
    cache_ttl_s: float = 0.0
    headers: dict[str, str] = field(default_factory=dict)
    transport: httpx.AsyncBaseTransport | None = None

    def __post_init__(self) -> None:
        self.limiter = RateLimiter(self.per_minute)
        self.health = SourceHealth(self.name)
        self._cache: dict[str, _CacheItem] = {}
        self._client: httpx.AsyncClient | None = None
        self._breaker_opens = 0
        self._probe_running = False

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=self.timeout_s,
                headers={"User-Agent": USER_AGENT, "Accept": "application/json", **self.headers},
                transport=self.transport,
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def utilization(self) -> float:
        return self.limiter.utilization()

    async def get_json(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        cache_ttl_s: float | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        return await self._request(
            "GET", path, params=params, cache_ttl_s=cache_ttl_s, headers=headers
        )

    async def get_text(
        self, path: str, params: dict[str, Any] | None = None, *, cache_ttl_s: float | None = None
    ) -> str:
        value = await self._request(
            "GET", path, params=params, cache_ttl_s=cache_ttl_s, as_text=True
        )
        return str(value)

    async def post_json(
        self, path: str, body: dict[str, Any], *, cache_ttl_s: float | None = None
    ) -> Any:
        """Only for read-only JSON-RPC calls (e.g. eth_gasPrice)."""
        return await self._request("POST", path, body=body, cache_ttl_s=cache_ttl_s)

    # ------------------------------------------------------------------ breaker
    def _breaker_allows(self) -> bool:
        """False while the breaker is open; after the cooldown exactly one probe passes."""
        until = self.health.breaker_open_until
        if until is None:
            return True
        if clock.monotonic() < until or self._probe_running:
            return False
        self._probe_running = True
        return True

    def _open_breaker(self) -> None:
        self._breaker_opens += 1
        cooldown = min(BREAKER_MAX_S, BREAKER_BASE_S * 2 ** (self._breaker_opens - 1))
        cooldown *= random.uniform(0.8, 1.2)
        if self.health.breaker_open_until is None:
            self.health.breaker_opened_at = clock.iso(clock.now())
        self.health.breaker_open_until = clock.monotonic() + cooldown

    # ------------------------------------------------------------------ request
    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        cache_ttl_s: float | None = None,
        headers: dict[str, str] | None = None,
        as_text: bool = False,
    ) -> Any:
        ttl = self.cache_ttl_s if cache_ttl_s is None else cache_ttl_s
        key = f"{method} {path} {json.dumps(params, sort_keys=True)} {json.dumps(body)}"
        if ttl > 0:
            item = self._cache.get(key)
            if item and item.expires > clock.monotonic():
                return item.value

        if not self._breaker_allows():
            raise SourceError(self.name, "paused after repeated failures", circuit_open=True)
        probe = self._probe_running
        try:
            return await self._attempts(method, path, params, body, headers, ttl, key, as_text)
        finally:
            if probe:
                self._probe_running = False

    async def _attempts(
        self,
        method: str,
        path: str,
        params: dict[str, Any] | None,
        body: dict[str, Any] | None,
        headers: dict[str, str] | None,
        ttl: float,
        key: str,
        as_text: bool,
    ) -> Any:
        last_error = "unknown error"
        kind = "server"
        for attempt in range(self.retries + 1):
            await self.limiter.wait()
            started = clock.monotonic()
            try:
                response = await self._http().request(
                    method, path, params=params, json=body, headers=headers
                )
            except httpx.TimeoutException:
                # Fail fast: a retry would block this loop for another full timeout.
                self._record_error("timeout", "timeout", count_breaker=True)
                raise SourceError(self.name, "timeout", network=True) from None
            except httpx.TransportError as exc:
                self._record_error(
                    f"network error: {type(exc).__name__}", "network", count_breaker=True
                )
                raise SourceError(
                    self.name, f"network error: {type(exc).__name__}", network=True
                ) from None
            self._record_latency(clock.monotonic() - started)
            if response.status_code == 429:
                # Respect Retry-After: the whole source pauses (the next attempt waits in the
                # limiter). Not a breaker failure: the source works, we only have to wait.
                self.health.rate_limited_count += 1
                self.limiter.push_back(_retry_after(response))
                self._record_error("rate limited (HTTP 429)", "rate_limited", count_breaker=False)
                if attempt < self.retries:
                    continue
                raise SourceError(self.name, "rate limited (HTTP 429)", rate_limited=True)
            if response.status_code >= 500:
                last_error, kind = f"server error HTTP {response.status_code}", "server"
            elif response.status_code >= 400:
                # Client errors are not retried (wrong address etc.) and say nothing
                # about the health of the source.
                self._record_ok()
                raise SourceError(self.name, f"HTTP {response.status_code}")
            else:
                try:
                    value: Any = response.text if as_text else response.json()
                except ValueError:
                    last_error, kind = "invalid JSON", "invalid"
                else:
                    self._record_ok()
                    if ttl > 0:
                        self._cache[key] = _CacheItem(clock.monotonic() + ttl, value)
                    return value
            if attempt < self.retries:
                await asyncio.sleep(_backoff(attempt))
        self._record_error(last_error, kind, count_breaker=True)
        raise SourceError(self.name, last_error)

    def _record_latency(self, seconds: float) -> None:
        ms = seconds * 1000
        prev = self.health.latency_ms
        self.health.latency_ms = ms if prev is None else prev * 0.7 + ms * 0.3

    def _record_ok(self) -> None:
        self.health.ok_count += 1
        self.health.consecutive_failures = 0
        self.health.failing_since = None
        self.health.last_ok_at = clock.iso(clock.now())
        self.health.breaker_open_until = None
        self.health.breaker_opened_at = None
        self._breaker_opens = 0

    def _record_error(self, message: str, kind: str, *, count_breaker: bool) -> None:
        now = clock.iso(clock.now())
        self.health.error_count += 1
        self.health.last_error_at = now
        self.health.last_error = message
        self.health.last_error_kind = kind
        if not count_breaker:
            return
        if self.health.consecutive_failures == 0:
            self.health.failing_since = now
        self.health.consecutive_failures += 1
        if self.health.consecutive_failures >= BREAKER_FAILURES:
            self._open_breaker()

    def record_invalid(self, message: str) -> None:
        """A parser found an unexpected response shape (logged, no breaker)."""
        self._record_error(message, "invalid", count_breaker=False)


def _backoff(attempt: int, base: float = 1.0, cap: float = 30.0) -> float:
    """Exponential backoff with full jitter."""
    return float(random.uniform(0, min(cap, base * (2**attempt))))


def _retry_after(response: httpx.Response) -> float:
    value = response.headers.get("Retry-After")
    try:
        return max(1.0, min(300.0, float(value))) if value else 30.0
    except ValueError:
        return 30.0
