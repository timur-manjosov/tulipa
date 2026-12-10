"""In-memory fakes for chain providers – no network."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from chains.models import Candidate, PairSnapshot, SecurityReport
from chains.provider import ChainCostParams, ChainDataProvider
from chains.registry import build_sources
from chains.sources.security import SecurityFindings
from core import clock
from core.http import SourceError


def make_snap(
    chain: str = "solana",
    address: str = "TokenA",
    price: str = "1",
    liquidity: str = "100000",
    **kw: Any,
) -> PairSnapshot:
    defaults: dict[str, Any] = dict(
        symbol="TKA",
        name="Token A",
        pair_address=f"pair-{address}",
        dex_id="raydium",
        url="https://dexscreener.com/x",
        volume_m5=Decimal(3000),
        volume_h1=Decimal(30000),
        volume_h6=Decimal(90000),
        change_m5=Decimal(4),
        change_h1=Decimal(20),
        change_h6=Decimal(40),
        buys_m5=30,
        sells_m5=15,
        buys_h1=300,
        sells_h1=150,
        pair_created_at=clock.now() - timedelta(hours=2),
    )
    defaults.update(kw)
    return PairSnapshot(
        chain=chain,
        token_address=address,
        price_usd=Decimal(price),
        liquidity_usd=Decimal(liquidity),
        fetched_at=clock.now(),
        **defaults,
    )


class FakeProvider(ChainDataProvider):
    def __init__(self, chain: str = "solana", fee_usd: str | None = "0.02") -> None:
        super().__init__(build_sources())
        self.chain = chain
        self.display_name = chain.title()
        self.dexscreener_id = chain
        self.geckoterminal_network = chain
        self.wrapped_native = "NATIVE"
        self.cost = ChainCostParams(Decimal("0.30"), Decimal("0.10"), Decimal("0.30"), "SOL")
        self.fee_usd = fee_usd
        self.candidates: list[Candidate] = []
        self.snaps: dict[str, PairSnapshot] = {}
        self.security_flags: dict[str, SecurityFindings | None] = {}
        self.fail_pairs = False
        self.pair_calls = 0
        self.discover_calls: list[tuple[str, int]] = []

    async def discover(self, kind: str = "new_pools", page: int = 1) -> list[Candidate]:
        self.discover_calls.append((kind, page))
        return list(self.candidates) if kind == "new_pools" and page == 1 else []

    async def pairs_for_tokens(self, addresses: Any) -> dict[str, PairSnapshot]:
        self.pair_calls += 1
        if self.fail_pairs:
            raise SourceError("dexscreener", "down")
        out = {}
        for a in addresses:
            if a in self.snaps:
                snap = self.snaps[a]
                snap.fetched_at = clock.now()
                out[a] = snap
        return out

    async def network_fee_usd(self) -> Decimal:
        if self.fee_usd is None:
            raise SourceError("rpc", "unknown")
        return Decimal(self.fee_usd)

    async def _security_checks(
        self, address: str, pair_address: str
    ) -> list[tuple[str, SecurityFindings | None]]:
        return [("fake", self.security_flags.get(address, SecurityFindings()))]

    async def security(self, address: str, pair_address: str) -> SecurityReport:
        return await super().security(address, pair_address)
