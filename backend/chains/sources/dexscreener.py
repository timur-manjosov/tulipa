"""DexScreener API (https://docs.dexscreener.com/api/reference) – no key needed.

Documented limits (checked 2026-12-09): 60 req/min for token-profiles. The official
reference names no limit for /tokens/v1 (third-party pages say 300/min – not confirmed).
Tulipa uses at most 30/min (profiles) and 120/min (pairs).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from chains.models import Candidate, PairSnapshot
from core import clock
from core.http import SourceClient, SourceError
from core.money import ZERO, D

BASE_URL = "https://api.dexscreener.com"
MAX_ADDRESSES_PER_CALL = 30


def make_clients() -> tuple[SourceClient, SourceClient]:
    """Two clients because the endpoints have different documented limits."""
    profiles = SourceClient("dexscreener-profiles", BASE_URL, per_minute=30, cache_ttl_s=30)
    pairs = SourceClient("dexscreener", BASE_URL, per_minute=120, cache_ttl_s=5)
    return profiles, pairs


async def latest_profiles(client: SourceClient, chain_ids: dict[str, str]) -> list[Candidate]:
    """Newest token profiles. ``chain_ids`` maps DexScreener chainId -> our chain name."""
    data = await client.get_json("/token-profiles/latest/v1")
    if not isinstance(data, list):
        client.record_invalid("unexpected response shape")
        raise SourceError(client.name, "unexpected response shape")
    now = clock.now()
    out: list[Candidate] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        chain = chain_ids.get(str(item.get("chainId", "")))
        address = str(item.get("tokenAddress", ""))
        if chain and address:
            out.append(Candidate(chain=chain, address=address, source="dexscreener", seen_at=now))
    return out


async def pairs_for_tokens(
    client: SourceClient, ds_chain: str, our_chain: str, addresses: Iterable[str]
) -> dict[str, PairSnapshot]:
    """Best (most liquid) pair per token address. Missing tokens are simply absent."""
    unique = list(dict.fromkeys(a for a in addresses if a))
    result: dict[str, PairSnapshot] = {}
    for start in range(0, len(unique), MAX_ADDRESSES_PER_CALL):
        chunk = unique[start : start + MAX_ADDRESSES_PER_CALL]
        data = await client.get_json(f"/tokens/v1/{ds_chain}/{','.join(chunk)}")
        if not isinstance(data, list):
            client.record_invalid("unexpected response shape")
            raise SourceError(client.name, "unexpected response shape")
        wanted = {a.lower(): a for a in chunk}
        for raw in data:
            snap = parse_pair(raw, our_chain)
            if snap is None:
                continue
            original = wanted.get(snap.token_address.lower())
            if original is None:
                continue  # token appears only as quote token in this pair
            snap.token_address = original
            best = result.get(original)
            if best is None or snap.liquidity_usd > best.liquidity_usd:
                result[original] = snap
    return result


def _num(obj: Any, key: str) -> Any:
    return obj.get(key) if isinstance(obj, dict) else None


def parse_pair(raw: Any, our_chain: str) -> PairSnapshot | None:
    """Parse one DexScreener Pair object. Returns None if essential fields are missing."""
    if not isinstance(raw, dict):
        return None
    base = raw.get("baseToken") or {}
    quote = raw.get("quoteToken") or {}
    try:
        price = D(raw.get("priceUsd"))
        liquidity = D(_num(raw.get("liquidity"), "usd"))
    except ValueError:
        return None
    if price <= 0 or liquidity < 0:
        return None
    volume = raw.get("volume") or {}
    change = raw.get("priceChange") or {}
    txns = raw.get("txns") or {}

    def tx(period: str, side: str) -> int:
        try:
            return int((txns.get(period) or {}).get(side) or 0)
        except (TypeError, ValueError):
            return 0

    created_ms = raw.get("pairCreatedAt")
    created = None
    if isinstance(created_ms, int | float) and created_ms > 0:
        created = datetime.fromtimestamp(created_ms / 1000, tz=UTC)
    fdv = raw.get("fdv")
    return PairSnapshot(
        chain=our_chain,
        token_address=str(base.get("address", "")),
        symbol=str(base.get("symbol", ""))[:32],
        name=str(base.get("name", ""))[:64],
        pair_address=str(raw.get("pairAddress", "")),
        dex_id=str(raw.get("dexId", "")),
        url=str(raw.get("url", "")),
        price_usd=price,
        liquidity_usd=liquidity,
        fetched_at=clock.now(),
        volume_m5=D(volume.get("m5"), ZERO),
        volume_h1=D(volume.get("h1"), ZERO),
        volume_h6=D(volume.get("h6"), ZERO),
        volume_h24=D(volume.get("h24"), ZERO),
        change_m5=D(change.get("m5"), ZERO),
        change_h1=D(change.get("h1"), ZERO),
        change_h6=D(change.get("h6"), ZERO),
        change_h24=D(change.get("h24"), ZERO),
        buys_m5=tx("m5", "buys"),
        sells_m5=tx("m5", "sells"),
        buys_h1=tx("h1", "buys"),
        sells_h1=tx("h1", "sells"),
        buys_h24=tx("h24", "buys"),
        sells_h24=tx("h24", "sells"),
        fdv_usd=D(fdv, ZERO) if fdv is not None else None,
        pair_created_at=created,
        quote_symbol=str(quote.get("symbol", ""))[:16],
    )
