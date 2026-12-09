"""Solana provider: GoPlus (Solana beta) + RugCheck for security."""

from __future__ import annotations

import asyncio
from decimal import Decimal

from chains.provider import ChainCostParams, ChainDataProvider, Sources, safe
from chains.sources import security
from chains.sources.security import SecurityFindings

LAMPORTS_PER_SOL = Decimal(1_000_000_000)
BASE_FEE_LAMPORTS = Decimal(5000)  # one signature


class SolanaProvider(ChainDataProvider):
    chain = "solana"
    display_name = "Solana"
    dexscreener_id = "solana"
    geckoterminal_network = "solana"
    wrapped_native = "So11111111111111111111111111111111111111112"
    cost = ChainCostParams(
        dex_fee_pct=Decimal("0.30"),
        spread_pct=Decimal("0.10"),
        base_slippage_pct=Decimal("0.30"),
        native_symbol="SOL",
    )

    def __init__(self, sources: Sources, priority_fee_sol: Decimal) -> None:
        super().__init__(sources)
        self.priority_fee_sol = priority_fee_sol

    async def network_fee_usd(self) -> Decimal:
        sol = BASE_FEE_LAMPORTS / LAMPORTS_PER_SOL + self.priority_fee_sol
        return sol * await self.native_price_usd()

    async def _security_checks(
        self, address: str, pair_address: str
    ) -> list[tuple[str, SecurityFindings | None]]:
        # Both sources at the same time (v1.0.0 asked them one after the other).
        results = await asyncio.gather(
            safe("goplus", security.goplus_solana(self.sources.goplus, address, pair_address)),
            safe("rugcheck", security.rugcheck(self.sources.rugcheck, address)),
        )
        return list(results)
