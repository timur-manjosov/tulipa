"""GeckoTerminal public API (https://api.geckoterminal.com/api/v2) – no key needed.

The keyless public API is limited to roughly 10 calls/minute (checked 2026-11-27),
so Tulipa uses at most 5/minute. With a *free* CoinGecko demo key (optional), the
same data is read from ``api.coingecko.com/api/v3/onchain`` with a higher limit.
OHLCV lists are returned newest first; we sort them ascending.
"""

from __future__ import annotations

from typing import Any

from chains.models import Candidate, Candle
from core import clock
from core.http import SourceClient, SourceError
from core.money import D

PUBLIC_URL = "https://api.geckoterminal.com/api/v2"
DEMO_URL = "https://api.coingecko.com/api/v3/onchain"


def make_client(demo_key: str | None = None) -> SourceClient:
    if demo_key:
        return SourceClient(
            "geckoterminal",
            DEMO_URL,
            per_minute=25,
            cache_ttl_s=30,
            headers={"x-cg-demo-api-key": demo_key},
        )
    return SourceClient("geckoterminal", PUBLIC_URL, per_minute=5, cache_ttl_s=30, retries=1)


def _token_address(relationship: Any, network: str) -> str:
    try:
        token_id = str(relationship["data"]["id"])
    except (KeyError, TypeError):
        return ""
    prefix = f"{network}_"
    return token_id[len(prefix) :] if token_id.startswith(prefix) else ""


async def new_pools(client: SourceClient, network: str, our_chain: str) -> list[Candidate]:
    data = await client.get_json(f"/networks/{network}/new_pools", {"page": 1})
    pools = data.get("data") if isinstance(data, dict) else None
    if not isinstance(pools, list):
        raise SourceError(client.name, "unexpected response shape")
    now = clock.now()
    out: list[Candidate] = []
    for pool in pools:
        if not isinstance(pool, dict):
            continue
        attrs = pool.get("attributes") or {}
        rel = pool.get("relationships") or {}
        address = _token_address(rel.get("base_token"), network)
        if not address:
            continue
        name = str(attrs.get("name", ""))
        out.append(
            Candidate(
                chain=our_chain,
                address=address,
                source="geckoterminal",
                seen_at=now,
                symbol=name.split(" / ")[0][:32],
                pool_address=str(attrs.get("address", "")),
                reference_price_usd=D(attrs.get("base_token_price_usd"), D(0)) or None,
            )
        )
    return out


async def ohlcv(
    client: SourceClient,
    network: str,
    pool: str,
    timeframe: str = "minute",
    aggregate: int = 5,
    limit: int = 1000,
    before_timestamp: int | None = None,
) -> list[Candle]:
    params: dict[str, Any] = {"aggregate": aggregate, "limit": min(limit, 1000), "currency": "usd"}
    if before_timestamp:
        params["before_timestamp"] = before_timestamp
    data = await client.get_json(
        f"/networks/{network}/pools/{pool}/ohlcv/{timeframe}", params, cache_ttl_s=300
    )
    try:
        rows = data["data"]["attributes"]["ohlcv_list"]
    except (KeyError, TypeError) as exc:
        raise SourceError(client.name, "unexpected OHLCV shape") from exc
    candles: list[Candle] = []
    for row in rows:
        try:
            ts, o, h, low, c, v = row
            candles.append(Candle(int(ts), D(o), D(h), D(low), D(c), D(v)))
        except (TypeError, ValueError):
            continue
    candles.sort(key=lambda candle: candle.ts)
    return candles
