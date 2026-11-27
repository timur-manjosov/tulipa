"""Shared, polite HTTP client for public, read-only data APIs.

Every source gets: timeouts, a rate limiter that stays *below* the documented limit,
retries with exponential backoff + jitter, a small TTL cache and a clear User-Agent.
Only GET requests (and read-only JSON-RPC POSTs such as ``eth_gasPrice``) are made.
"""

from __future__ import annotations

import asyncio
import json
import random
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from core import clock

USER_AGENT = "Tulipa-PaperTradingBot/1.0 (+https://github.com/; read-only, paper trading only)"


class SourceError(Exception):
    """A data source failed (network error, bad status, invalid JSON)."""

    def __init__(self, source: str, message: str, *, rate_limited: bool = False) -> None:
        super().__init__(f"{source}: {message}")
        self.source = source
        self.rate_limited = rate_limited


class RateLimiter:
    """Simple spacing limiter: at most ``per_minute`` requests, evenly spaced."""

    def __init__(self, per_minute: float) -> None:
        self.interval = 60.0 / per_minute
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def wait(self) -> None:
        async with self._lock:
            now = time.monotonic()
            delay = self._next - now
            if delay > 0:
                await asyncio.sleep(delay)
                now = time.monotonic()
            self._next = max(now, self._next) + self.interval

    def push_back(self, seconds: float) -> None:
        """After a 429, pause the whole source for a while."""
        self._next = max(self._next, time.monotonic() + seconds)


@dataclass
class SourceHealth:
    name: str
    ok_count: int = 0
    error_count: int = 0
    consecutive_failures: int = 0
    last_ok_at: str | None = None
    last_error_at: str | None = None
    last_error: str | None = None
    rate_limited_count: int = 0

    @property
    def healthy(self) -> bool:
        return self.consecutive_failures < 3

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "healthy": self.healthy,
            "ok_count": self.ok_count,
            "error_count": self.error_count,
            "consecutive_failures": self.consecutive_failures,
            "last_ok_at": self.last_ok_at,
            "last_error_at": self.last_error_at,
            "last_error": self.last_error,
            "rate_limited_count": self.rate_limited_count,
        }


@dataclass
class _CacheItem:
    expires: float
    value: Any


@dataclass
class SourceClient:
    """HTTP client for exactly one data source."""

    name: str
    base_url: str
    per_minute: float
    timeout_s: float = 15.0
    retries: int = 3
    cache_ttl_s: float = 0.0
    headers: dict[str, str] = field(default_factory=dict)
    transport: httpx.AsyncBaseTransport | None = None

    def __post_init__(self) -> None:
        self.limiter = RateLimiter(self.per_minute)
        self.health = SourceHealth(self.name)
        self._cache: dict[str, _CacheItem] = {}
        self._client: httpx.AsyncClient | None = None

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

    async def post_json(
        self, path: str, body: dict[str, Any], *, cache_ttl_s: float | None = None
    ) -> Any:
        """Only for read-only JSON-RPC calls (e.g. eth_gasPrice)."""
        return await self._request("POST", path, body=body, cache_ttl_s=cache_ttl_s)

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        cache_ttl_s: float | None = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        ttl = self.cache_ttl_s if cache_ttl_s is None else cache_ttl_s
        key = f"{method} {path} {json.dumps(params, sort_keys=True)} {json.dumps(body)}"
        if ttl > 0:
            item = self._cache.get(key)
            if item and item.expires > time.monotonic():
                return item.value

        last_error = "unknown error"
        rate_limited = False
        for attempt in range(self.retries + 1):
            await self.limiter.wait()
            try:
                response = await self._http().request(
                    method, path, params=params, json=body, headers=headers
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = f"network error: {type(exc).__name__}"
            else:
                if response.status_code == 429:
                    rate_limited = True
                    self.health.rate_limited_count += 1
                    retry_after = _retry_after(response)
                    self.limiter.push_back(retry_after)
                    last_error = "rate limited (HTTP 429)"
                elif response.status_code >= 500:
                    last_error = f"server error HTTP {response.status_code}"
                elif response.status_code >= 400:
                    # Client errors are not retried (wrong address etc.).
                    self._record_error(f"HTTP {response.status_code}")
                    raise SourceError(self.name, f"HTTP {response.status_code}")
                else:
                    try:
                        value = response.json()
                    except ValueError:
                        last_error = "invalid JSON"
                    else:
                        self._record_ok()
                        if ttl > 0:
                            self._cache[key] = _CacheItem(time.monotonic() + ttl, value)
                        return value
            if attempt < self.retries:
                await asyncio.sleep(_backoff(attempt))
        self._record_error(last_error)
        raise SourceError(self.name, last_error, rate_limited=rate_limited)

    def _record_ok(self) -> None:
        self.health.ok_count += 1
        self.health.consecutive_failures = 0
        self.health.last_ok_at = clock.iso(clock.now())

    def _record_error(self, message: str) -> None:
        self.health.error_count += 1
        self.health.consecutive_failures += 1
        self.health.last_error_at = clock.iso(clock.now())
        self.health.last_error = message


def _backoff(attempt: int, base: float = 1.0, cap: float = 30.0) -> float:
    """Exponential backoff with full jitter."""
    return float(random.uniform(0, min(cap, base * (2**attempt))))


def _retry_after(response: httpx.Response) -> float:
    value = response.headers.get("Retry-After")
    try:
        return max(1.0, min(300.0, float(value))) if value else 30.0
    except ValueError:
        return 30.0
