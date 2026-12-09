"""EVM providers (Ethereum, Base): GoPlus + Honeypot.is for security, gas via eth_gasPrice."""

from __future__ import annotations

import asyncio
from decimal import Decimal

from chains.provider import ChainCostParams, ChainDataProvider, Sources, safe
from chains.sources import rpc, security
from chains.sources.security import SecurityFindings

GWEI = Decimal(10) ** -9


class EvmProvider(ChainDataProvider):
    chain_id: str  # numeric EVM chain id as used by GoPlus / Honeypot.is
    l1_data_fee_usd = Decimal(0)  # extra fixed fee for L2s

    def __init__(self, sources: Sources, gas_units: int, priority_gwei: Decimal) -> None:
        super().__init__(sources)
        self.gas_units = Decimal(gas_units)
        self.priority_gwei = priority_gwei

    async def network_fee_usd(self) -> Decimal:
        gas_gwei = await rpc.gas_price_gwei(self.sources.rpc[self.chain])
        native = (gas_gwei + self.priority_gwei) * self.gas_units * GWEI
        return native * await self.native_price_usd() + self.l1_data_fee_usd

    async def _security_checks(
        self, address: str, pair_address: str
    ) -> list[tuple[str, SecurityFindings | None]]:
        # Both sources at the same time (v1.0.0 asked them one after the other).
        results = await asyncio.gather(
            safe(
                "goplus",
                security.goplus_evm(self.sources.goplus, self.chain_id, address, pair_address),
            ),
            safe(
                "honeypot.is",
                security.honeypot(self.sources.honeypot, self.chain_id, address, pair_address),
            ),
        )
        return list(results)


class EthereumProvider(EvmProvider):
    chain = "ethereum"
    display_name = "Ethereum"
    dexscreener_id = "ethereum"
    geckoterminal_network = "eth"
    chain_id = "1"
    wrapped_native = "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2"
    cost = ChainCostParams(
        dex_fee_pct=Decimal("0.30"),
        spread_pct=Decimal("0.10"),
        base_slippage_pct=Decimal("0.30"),
        native_symbol="ETH",
    )


class BaseProvider(EvmProvider):
    chain = "base"
    display_name = "Base"
    dexscreener_id = "base"
    geckoterminal_network = "base"
    chain_id = "8453"
    wrapped_native = "0x4200000000000000000000000000000000000006"
    # Base also charges an L1 data fee per transaction; a conservative fixed estimate.
    l1_data_fee_usd = Decimal("0.01")
    cost = ChainCostParams(
        dex_fee_pct=Decimal("0.30"),
        spread_pct=Decimal("0.10"),
        base_slippage_pct=Decimal("0.30"),
        native_symbol="ETH",
    )
