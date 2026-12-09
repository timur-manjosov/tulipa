"""The common ``ChainDataProvider`` interface.

A new chain only needs a new provider module (subclass) plus an entry in
``chains/registry.py``. Everything downstream (agents, risk, trading) is chain-agnostic.
"""

from __future__ import annotations

import abc
import asyncio
from collections.abc import Awaitable, Iterable
from dataclasses import dataclass
from decimal import Decimal

from chains.models import Candidate, Candle, PairSnapshot, SecurityReport
from chains.sources import dexscreener, geckoterminal
from chains.sources.security import SecurityFindings
from core import clock
from core.http import SourceClient, SourceError


@dataclass(frozen=True)
class ChainCostParams:
    """Static, chain-specific cost assumptions (percent values)."""

    dex_fee_pct: Decimal
    spread_pct: Decimal
    base_slippage_pct: Decimal
    native_symbol: str


@dataclass
class Sources:
    """Shared clients – one per external API, shared by all chains (one rate limit)."""

    dexscreener_profiles: SourceClient
    dexscreener: SourceClient
    geckoterminal: SourceClient
    goplus: SourceClient
    rugcheck: SourceClient
    honeypot: SourceClient
    fx: SourceClient
    rpc: dict[str, SourceClient]
    fx_fallback: SourceClient | None = None  # ECB Data Portal (v1.1.0)

    def all(self) -> list[SourceClient]:
        return [
            self.dexscreener_profiles,
            self.dexscreener,
            self.geckoterminal,
            self.goplus,
            self.rugcheck,
            self.honeypot,
            self.fx,
            *([self.fx_fallback] if self.fx_fallback is not None else []),
            *self.rpc.values(),
        ]

    async def close(self) -> None:
        for client in self.all():
            await client.close()


class ChainDataProvider(abc.ABC):
    chain: str  # our id: "solana", "ethereum", "base"
    display_name: str
    dexscreener_id: str
    geckoterminal_network: str
    cost: ChainCostParams
    wrapped_native: str  # address of the wrapped native token (SOL / WETH) for USD price

    def __init__(self, sources: Sources) -> None:
        self.sources = sources
        self._native_usd: tuple[Decimal, float] | None = None

    # --- discovery & market data ------------------------------------------------
    async def discover(self, kind: str = "new_pools", page: int = 1) -> list[Candidate]:
        """One GeckoTerminal pool list (``new_pools`` or ``trending_pools``) – ONE request."""
        return await geckoterminal.pools(
            self.sources.geckoterminal, self.geckoterminal_network, self.chain, kind, page
        )

    async def pairs_for_tokens(self, addresses: Iterable[str]) -> dict[str, PairSnapshot]:
        return await dexscreener.pairs_for_tokens(
            self.sources.dexscreener, self.dexscreener_id, self.chain, addresses
        )

    async def ohlcv(
        self,
        pool: str,
        timeframe: str = "minute",
        aggregate: int = 5,
        limit: int = 1000,
        before_timestamp: int | None = None,
    ) -> list[Candle]:
        return await geckoterminal.ohlcv(
            self.sources.geckoterminal,
            self.geckoterminal_network,
            pool,
            timeframe,
            aggregate,
            limit,
            before_timestamp,
        )

    def token_url(self, pair_address: str) -> str:
        return f"https://dexscreener.com/{self.dexscreener_id}/{pair_address}"

    async def native_price_usd(self) -> Decimal:
        loop = asyncio.get_running_loop()
        if self._native_usd and loop.time() - self._native_usd[1] < 120:
            return self._native_usd[0]
        pairs = await self.pairs_for_tokens([self.wrapped_native])
        snap = pairs.get(self.wrapped_native)
        if snap is None or snap.price_usd <= 0:
            raise SourceError("dexscreener", f"no {self.cost.native_symbol} price")
        self._native_usd = (snap.price_usd, loop.time())
        return snap.price_usd

    # --- chain specific ------------------------------------------------------------
    @abc.abstractmethod
    async def network_fee_usd(self) -> Decimal:
        """Estimated network fee (incl. priority fee) for ONE swap, in USD.

        Raises ``SourceError`` when the fee cannot be determined – the risk manager then
        refuses trades on this chain ("unclear fees").
        """

    @abc.abstractmethod
    async def _security_checks(
        self, address: str, pair_address: str
    ) -> list[tuple[str, SecurityFindings | None]]:
        """Run all security sources; ``None`` findings mean the source failed."""

    async def security(self, address: str, pair_address: str) -> SecurityReport:
        report = SecurityReport(chain=self.chain, address=address, checked_at=clock.now())
        for source, findings in await self._security_checks(address, pair_address):
            if findings is None:
                report.sources_failed.append(source)
                continue
            report.sources_ok.append(source)
            report.flags.extend(findings.flags)
            if findings.holder_count is not None:
                report.holder_count = max(report.holder_count or 0, findings.holder_count)
            if findings.top10_pct is not None:
                report.top10_pct = max(report.top10_pct or Decimal(0), findings.top10_pct)
            for attr in ("buy_tax_pct", "sell_tax_pct"):
                value = getattr(findings, attr)
                if value is not None:
                    current = getattr(report, attr)
                    setattr(report, attr, value if current is None else max(current, value))
            if findings.lp_locked_pct is not None:
                report.lp_locked_pct = findings.lp_locked_pct
        return report


async def safe(
    source: str, coro: Awaitable[SecurityFindings]
) -> tuple[str, SecurityFindings | None]:
    """Await a security check; a failing source becomes ``None`` instead of an exception."""
    try:
        return source, await coro
    except SourceError:
        return source, None
