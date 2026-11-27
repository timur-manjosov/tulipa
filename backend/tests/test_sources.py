"""Data source parsing and HTTP behaviour – all responses are mocked (respx)."""

from __future__ import annotations

from decimal import Decimal

import httpx
import pytest
import respx

from chains.registry import build_providers, build_sources
from chains.sources import dexscreener, fx, geckoterminal, rpc, security
from core.config import Settings
from core.http import SourceClient, SourceError

PAIR = {
    "chainId": "solana",
    "dexId": "raydium",
    "url": "https://dexscreener.com/solana/pair1",
    "pairAddress": "pair1",
    "baseToken": {"address": "TokenA", "name": "Token A", "symbol": "TKA"},
    "quoteToken": {"address": "So11111111111111111111111111111111111111112", "symbol": "SOL"},
    "priceUsd": "0.0012",
    "txns": {"m5": {"buys": 10, "sells": 5}, "h1": {"buys": 100, "sells": 60}},
    "volume": {"m5": 1000, "h1": 20000, "h24": 90000},
    "priceChange": {"m5": 2.5, "h1": 15},
    "liquidity": {"usd": 50000.5, "base": 1, "quote": 2},
    "fdv": 120000,
    "pairCreatedAt": 1795770000000,
}


def test_parse_pair_uses_decimal() -> None:
    snap = dexscreener.parse_pair(PAIR, "solana")
    assert snap is not None
    assert snap.price_usd == Decimal("0.0012")
    assert isinstance(snap.liquidity_usd, Decimal)
    assert snap.buys_h1 == 100 and snap.sells_h1 == 60
    assert snap.chain == "solana" and snap.is_complete()


def test_parse_pair_rejects_missing_price() -> None:
    broken = {**PAIR, "priceUsd": None}
    assert dexscreener.parse_pair(broken, "solana") is None
    assert dexscreener.parse_pair("garbage", "solana") is None


@respx.mock
async def test_pairs_for_tokens_picks_most_liquid() -> None:
    low = {**PAIR, "pairAddress": "pair2", "liquidity": {"usd": 10}}
    respx.get("https://api.dexscreener.com/tokens/v1/solana/TokenA").mock(
        return_value=httpx.Response(200, json=[low, PAIR])
    )
    _, client = dexscreener.make_clients()
    result = await dexscreener.pairs_for_tokens(client, "solana", "solana", ["TokenA"])
    assert result["TokenA"].pair_address == "pair1"


@respx.mock
async def test_latest_profiles_filters_chains() -> None:
    respx.get("https://api.dexscreener.com/token-profiles/latest/v1").mock(
        return_value=httpx.Response(
            200,
            json=[
                {"chainId": "solana", "tokenAddress": "A"},
                {"chainId": "bsc", "tokenAddress": "B"},
                {"chainId": "base", "tokenAddress": "0xC"},
            ],
        )
    )
    client, _ = dexscreener.make_clients()
    found = await dexscreener.latest_profiles(client, {"solana": "solana", "base": "base"})
    assert [(c.chain, c.address) for c in found] == [("solana", "A"), ("base", "0xC")]


@respx.mock
async def test_geckoterminal_new_pools_and_ohlcv_sorted() -> None:
    respx.get("https://api.geckoterminal.com/api/v2/networks/base/new_pools").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "attributes": {
                            "address": "0xpool",
                            "name": "DOG / WETH",
                            "base_token_price_usd": "0.5",
                        },
                        "relationships": {"base_token": {"data": {"id": "base_0xdog"}}},
                    }
                ]
            },
        )
    )
    respx.get("https://api.geckoterminal.com/api/v2/networks/base/pools/0xpool/ohlcv/minute").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": {
                    "attributes": {
                        "ohlcv_list": [
                            [200, 2, 3, 1, 2.5, 10],
                            [100, 1, 2, 0.5, 2, 5],
                        ]
                    }
                }
            },
        )
    )
    client = geckoterminal.make_client()
    pools = await geckoterminal.new_pools(client, "base", "base")
    assert pools[0].address == "0xdog" and pools[0].symbol == "DOG"
    assert pools[0].reference_price_usd == Decimal("0.5")
    candles = await geckoterminal.ohlcv(client, "base", "0xpool")
    assert [c.ts for c in candles] == [100, 200]  # ascending


def test_goplus_evm_critical_flags() -> None:
    data = {
        "code": 1,
        "result": {
            "0xtok": {
                "is_honeypot": "1",
                "is_open_source": "1",
                "buy_tax": "0.02",
                "sell_tax": "0.25",
                "holder_count": "321",
                "owner_address": "0x000000000000000000000000000000000000dead",
                "is_mintable": "1",
                "holders": [
                    {"address": "0xpair", "percent": "0.5", "is_locked": 0},
                    {"address": "0xwhale", "percent": "0.2", "is_locked": 0},
                    {"address": "0xlocked", "percent": "0.1", "is_locked": 1},
                ],
            }
        },
    }
    f = security.parse_goplus_evm(data, "0xTOK", "0xPAIR")
    codes = {fl.code for fl in f.flags if fl.critical}
    assert "HONEYPOT" in codes and "HIGH_TAX" in codes
    assert "MINTABLE" not in codes  # owner renounced
    assert f.holder_count == 321
    assert f.top10_pct == Decimal("20.0")  # pair and locked excluded
    assert f.sell_tax_pct == Decimal("25.00")


def test_goplus_solana_authorities() -> None:
    data = {
        "code": 1,
        "result": {
            "Mint": {
                "mintable": {"status": "1"},
                "freezable": {"status": "0"},
                "transfer_hook": [],
                "holders": [{"token_account": "acc", "percent": "0.3"}],
            }
        },
    }
    f = security.parse_goplus_solana(data, "Mint", "pool")
    codes = {fl.code for fl in f.flags}
    assert codes == {"MINT_AUTHORITY"}
    assert f.top10_pct == Decimal("30.0")


def test_goplus_no_data_raises() -> None:
    with pytest.raises(ValueError):
        security.parse_goplus_evm({"code": 1, "result": {}}, "0xa", "")


def test_rugcheck_levels() -> None:
    f = security.parse_rugcheck(
        {
            "risks": [
                {"name": "Mutable metadata", "level": "warn"},
                {"name": "Large Amount of LP Unlocked", "level": "danger"},
            ],
            "lpLockedPct": 12.5,
        }
    )
    assert [fl.critical for fl in f.flags] == [False, True]
    assert f.lp_locked_pct == Decimal("12.5")


def test_honeypot_parse() -> None:
    f = security.parse_honeypot(
        {
            "summary": {"risk": "honeypot", "riskLevel": 95},
            "simulationSuccess": True,
            "honeypotResult": {"isHoneypot": True},
            "simulationResult": {"buyTax": 0, "sellTax": 99},
            "token": {"totalHolders": 12},
        }
    )
    codes = {fl.code for fl in f.flags}
    assert {"HONEYPOT", "HIGH_RISK", "HIGH_TAX"} <= codes
    assert f.holder_count == 12


@respx.mock
async def test_fx_service_and_staleness(fake_clock: object) -> None:
    respx.get("https://api.frankfurter.dev/v1/latest").mock(
        return_value=httpx.Response(
            200,
            json={"amount": 1.0, "base": "USD", "date": "2026-11-26", "rates": {"EUR": 0.91116}},
        )
    )
    service = fx.FxService(fx.make_client(), max_age_hours=96)
    assert service.current() is None
    rate = await service.refresh()
    assert rate.usd_to_eur == Decimal("0.91116")
    from datetime import timedelta

    fake_clock.set(fake_clock.current + timedelta(hours=97))  # type: ignore[attr-defined]
    assert service.current() is None  # too old -> no trades


@respx.mock
async def test_fx_rejects_implausible_rate() -> None:
    respx.get("https://api.frankfurter.dev/v1/latest").mock(
        return_value=httpx.Response(200, json={"date": "x", "rates": {"EUR": 50}})
    )
    with pytest.raises(SourceError):
        await fx.FxService(fx.make_client(), 96).refresh()


@respx.mock
async def test_rpc_gas_price() -> None:
    respx.post("https://ethereum-rpc.publicnode.com/").mock(
        return_value=httpx.Response(200, json={"jsonrpc": "2.0", "id": 1, "result": "0x3b9aca00"})
    )
    assert await rpc.gas_price_gwei(rpc.make_client("ethereum")) == Decimal(1)


async def test_rpc_only_allows_read_methods() -> None:
    with pytest.raises(ValueError):
        await rpc._call(rpc.make_client("ethereum"), "eth_sendRawTransaction")


@respx.mock
async def test_retry_after_429_then_success() -> None:
    route = respx.get("https://example.test/x").mock(
        side_effect=[
            httpx.Response(429, headers={"Retry-After": "1"}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    client = SourceClient("t", "https://example.test", per_minute=6000)
    assert await client.get_json("/x") == {"ok": True}
    assert route.call_count == 2
    assert client.health.rate_limited_count == 1 and client.health.healthy


@respx.mock
async def test_gives_up_and_marks_unhealthy() -> None:
    respx.get("https://example.test/down").mock(return_value=httpx.Response(503))
    client = SourceClient("t", "https://example.test", per_minute=6000, retries=1)
    for _ in range(3):
        with pytest.raises(SourceError):
            await client.get_json("/down")
    assert not client.health.healthy


@respx.mock
async def test_client_error_not_retried_and_cache_works() -> None:
    bad = respx.get("https://example.test/404").mock(return_value=httpx.Response(404))
    good = respx.get("https://example.test/c").mock(return_value=httpx.Response(200, json=[1]))
    client = SourceClient("t", "https://example.test", per_minute=6000, cache_ttl_s=60)
    with pytest.raises(SourceError):
        await client.get_json("/404")
    assert bad.call_count == 1
    await client.get_json("/c")
    await client.get_json("/c")
    assert good.call_count == 1


@respx.mock
async def test_network_fee_models(settings: Settings) -> None:
    respx.post("https://ethereum-rpc.publicnode.com/").mock(
        return_value=httpx.Response(200, json={"result": hex(10 * 10**9)})  # 10 gwei
    )
    weth = {
        **PAIR,
        "chainId": "ethereum",
        "priceUsd": "2000",
        "pairAddress": "p",
        "baseToken": {"address": "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2", "symbol": "WETH"},
    }
    respx.get(url__startswith="https://api.dexscreener.com/tokens/v1/ethereum/").mock(
        return_value=httpx.Response(200, json=[weth])
    )
    sol = {
        **PAIR,
        "priceUsd": "100",
        "baseToken": {"address": "So11111111111111111111111111111111111111112"},
    }
    respx.get(url__startswith="https://api.dexscreener.com/tokens/v1/solana/").mock(
        return_value=httpx.Response(200, json=[sol])
    )
    providers = build_providers(settings, build_sources())
    eth_fee = await providers["ethereum"].network_fee_usd()
    # (10 + 0.05 gwei) * 180000 gas * 2000 USD = 3.618 USD
    assert eth_fee == Decimal("3.61800")
    sol_fee = await providers["solana"].network_fee_usd()
    # (0.000005 + 0.0002 SOL) * 100 USD
    assert sol_fee == Decimal("0.0205")
