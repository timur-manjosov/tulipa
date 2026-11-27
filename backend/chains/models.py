"""Chain-independent data models. A token is always identified by ``(chain, address)``."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from core.money import ZERO


@dataclass(frozen=True)
class TokenKey:
    chain: str
    address: str

    def __str__(self) -> str:
        return f"{self.chain}:{self.address}"


@dataclass
class Candidate:
    """A token the SCOUT found and hands to the FILTER."""

    chain: str
    address: str
    source: str
    seen_at: datetime
    symbol: str = ""
    pool_address: str = ""
    reference_price_usd: Decimal | None = None  # second-source price (GeckoTerminal)

    @property
    def key(self) -> TokenKey:
        return TokenKey(self.chain, self.address)


@dataclass
class PairSnapshot:
    """Market data for a token's most liquid pair at one moment."""

    chain: str
    token_address: str
    symbol: str
    name: str
    pair_address: str
    dex_id: str
    url: str
    price_usd: Decimal
    liquidity_usd: Decimal
    fetched_at: datetime
    volume_m5: Decimal = ZERO
    volume_h1: Decimal = ZERO
    volume_h6: Decimal = ZERO
    volume_h24: Decimal = ZERO
    change_m5: Decimal = ZERO
    change_h1: Decimal = ZERO
    change_h6: Decimal = ZERO
    change_h24: Decimal = ZERO
    buys_m5: int = 0
    sells_m5: int = 0
    buys_h1: int = 0
    sells_h1: int = 0
    buys_h24: int = 0
    sells_h24: int = 0
    fdv_usd: Decimal | None = None
    pair_created_at: datetime | None = None
    quote_symbol: str = ""

    @property
    def key(self) -> TokenKey:
        return TokenKey(self.chain, self.token_address)

    def is_complete(self) -> bool:
        return self.price_usd > 0 and self.liquidity_usd > 0 and bool(self.pair_address)


@dataclass(frozen=True)
class SecurityFlag:
    code: str
    critical: bool
    de: str
    en: str


@dataclass
class SecurityReport:
    chain: str
    address: str
    checked_at: datetime
    sources_ok: list[str] = field(default_factory=list)
    sources_failed: list[str] = field(default_factory=list)
    flags: list[SecurityFlag] = field(default_factory=list)
    holder_count: int | None = None
    top10_pct: Decimal | None = None
    buy_tax_pct: Decimal | None = None
    sell_tax_pct: Decimal | None = None
    lp_locked_pct: Decimal | None = None

    @property
    def complete(self) -> bool:
        """At least one security source answered."""
        return bool(self.sources_ok)

    @property
    def critical_flags(self) -> list[SecurityFlag]:
        return [f for f in self.flags if f.critical]


@dataclass(frozen=True)
class Candle:
    ts: int  # unix seconds, candle open
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
