"""Builds all chain providers. Add a new chain here (plus its provider module)."""

from __future__ import annotations

from chains.evm import BaseProvider, EthereumProvider
from chains.provider import ChainDataProvider, Sources
from chains.solana import SolanaProvider
from chains.sources import dexscreener, fx, geckoterminal, rpc, security
from core.config import Settings

CHAINS = ("solana", "ethereum", "base")


def build_sources(coingecko_demo_key: str | None = None) -> Sources:
    profiles, pairs = dexscreener.make_clients()
    goplus, rugcheck, honeypot = security.make_clients()
    return Sources(
        dexscreener_profiles=profiles,
        dexscreener=pairs,
        geckoterminal=geckoterminal.make_client(coingecko_demo_key),
        goplus=goplus,
        rugcheck=rugcheck,
        honeypot=honeypot,
        fx=fx.make_client(),
        rpc={chain: rpc.make_client(chain) for chain in ("ethereum", "base")},
        fx_fallback=fx.make_fallback_client(),
    )


def build_providers(settings: Settings, sources: Sources) -> dict[str, ChainDataProvider]:
    providers: list[ChainDataProvider] = [
        SolanaProvider(sources, settings.solana_priority_fee_sol),
        EthereumProvider(sources, settings.evm_swap_gas_units, settings.evm_priority_gwei_eth),
        BaseProvider(sources, settings.evm_swap_gas_units, settings.evm_priority_gwei_base),
    ]
    return {p.chain: p for p in providers}


def dexscreener_chain_map(providers: dict[str, ChainDataProvider]) -> dict[str, str]:
    return {p.dexscreener_id: p.chain for p in providers.values()}
