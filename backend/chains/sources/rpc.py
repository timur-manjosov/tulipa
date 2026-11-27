"""Read-only JSON-RPC for EVM gas prices.

Only the method ``eth_gasPrice`` is ever called. No accounts, no signing, no sending.
Endpoints (publicnode.com, keyless) were checked live on 2026-11-27.
"""

from __future__ import annotations

from decimal import Decimal

from core.http import SourceClient, SourceError

ALLOWED_METHODS = frozenset({"eth_gasPrice"})

RPC_URLS = {
    "ethereum": "https://ethereum-rpc.publicnode.com",
    "base": "https://base-rpc.publicnode.com",
}


def make_client(chain: str) -> SourceClient:
    return SourceClient(f"rpc-{chain}", RPC_URLS[chain], per_minute=6, cache_ttl_s=60)


async def _call(client: SourceClient, method: str) -> str:
    if method not in ALLOWED_METHODS:  # defence in depth – read-only only
        raise ValueError(f"RPC method not allowed: {method}")
    data = await client.post_json("/", {"jsonrpc": "2.0", "id": 1, "method": method, "params": []})
    if not isinstance(data, dict) or "result" not in data:
        raise SourceError(client.name, "RPC error")
    return str(data["result"])


async def gas_price_gwei(client: SourceClient) -> Decimal:
    result = await _call(client, "eth_gasPrice")
    try:
        wei = int(result, 16)
    except ValueError as exc:
        raise SourceError(client.name, "invalid gas price") from exc
    return Decimal(wei) / Decimal(10**9)
