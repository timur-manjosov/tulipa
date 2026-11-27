"""Chain-specific cost model for simulated (paper) fills. Everything is only calculated.

Costs of one swap:
* network fee incl. priority fee (fixed USD per swap, from the chain provider)
* DEX fee (percent of the swapped amount)
* spread (half of the configured spread per side)
* slippage (base + more when the price moves fast)
* price impact of a constant-product AMM: ``x / (R + x)`` with ``R`` ≈ half the pool
  liquidity (the reserve on the side we trade into)
The simulated latency between decision and fill is handled by the EXECUTOR, which
re-reads the price after the delay.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

from chains.provider import ChainCostParams
from core.money import HUNDRED, ZERO

MAX_VOL_SLIPPAGE_PCT = Decimal(3)
VOL_SLIPPAGE_FACTOR = Decimal("0.1")  # +0.1 % slippage per 1 % move in the last 5 minutes


@dataclass(frozen=True)
class CostBreakdown:
    """All values in USD."""

    network_fee: Decimal = ZERO
    dex_fee: Decimal = ZERO
    spread: Decimal = ZERO
    slippage: Decimal = ZERO
    price_impact: Decimal = ZERO

    @property
    def total(self) -> Decimal:
        return self.network_fee + self.dex_fee + self.spread + self.slippage + self.price_impact

    @property
    def fees(self) -> Decimal:
        """Explicit fees (network + DEX)."""
        return self.network_fee + self.dex_fee

    @property
    def slippage_like(self) -> Decimal:
        """Implicit costs from a worse price (spread + slippage + price impact)."""
        return self.spread + self.slippage + self.price_impact

    def as_dict(self) -> dict[str, Decimal]:
        return {
            "network_fee": self.network_fee,
            "dex_fee": self.dex_fee,
            "spread": self.spread,
            "slippage": self.slippage,
            "price_impact": self.price_impact,
        }


@dataclass(frozen=True)
class Quote:
    side: Literal["buy", "sell"]
    mid_price: Decimal
    fill_price: Decimal  # effective token price (incl. spread, slippage, impact)
    qty: Decimal
    gross_usd: Decimal  # buy: amount swapped incl. DEX fee; sell: qty * mid
    net_usd: Decimal  # buy: total USD spent incl. network fee; sell: USD received
    costs: CostBreakdown


class CostModel:
    def __init__(self, params: ChainCostParams, network_fee_usd: Decimal) -> None:
        if network_fee_usd < 0:
            raise ValueError("network fee must not be negative")
        self.params = params
        self.network_fee_usd = network_fee_usd

    def slippage_fraction(self, change_m5_pct: Decimal) -> Decimal:
        vol = min(abs(change_m5_pct) * VOL_SLIPPAGE_FACTOR, MAX_VOL_SLIPPAGE_PCT)
        return (self.params.base_slippage_pct + vol) / HUNDRED

    @staticmethod
    def impact_fraction(trade_usd: Decimal, liquidity_usd: Decimal) -> Decimal:
        reserve = liquidity_usd / 2
        if reserve <= 0:
            raise ValueError("no liquidity")
        return trade_usd / (reserve + trade_usd)

    def _adverse(
        self, trade_usd: Decimal, liquidity_usd: Decimal, change_m5_pct: Decimal
    ) -> tuple[Decimal, Decimal, Decimal]:
        spread = self.params.spread_pct / HUNDRED / 2
        slippage = self.slippage_fraction(change_m5_pct)
        impact = self.impact_fraction(trade_usd, liquidity_usd)
        return spread, slippage, impact

    def buy(
        self,
        spend_usd: Decimal,
        mid: Decimal,
        liquidity_usd: Decimal,
        change_m5_pct: Decimal = ZERO,
    ) -> Quote:
        """Quote buying for ``spend_usd`` (network fee is paid on top)."""
        if spend_usd <= 0 or mid <= 0:
            raise ValueError("invalid buy")
        dex_fee = spend_usd * self.params.dex_fee_pct / HUNDRED
        swap_in = spend_usd - dex_fee
        spread, slippage, impact = self._adverse(swap_in, liquidity_usd, change_m5_pct)
        adverse = spread + slippage + impact
        fill = mid * (1 + adverse)
        qty = swap_in / fill
        shortfall = swap_in - qty * mid  # value lost to a worse price
        return Quote(
            side="buy",
            mid_price=mid,
            fill_price=fill,
            qty=qty,
            gross_usd=spend_usd,
            net_usd=spend_usd + self.network_fee_usd,
            costs=CostBreakdown(
                network_fee=self.network_fee_usd,
                dex_fee=dex_fee,
                spread=shortfall * spread / adverse,
                slippage=shortfall * slippage / adverse,
                price_impact=shortfall * impact / adverse,
            ),
        )

    def sell(
        self, qty: Decimal, mid: Decimal, liquidity_usd: Decimal, change_m5_pct: Decimal = ZERO
    ) -> Quote:
        """Quote selling ``qty`` tokens. ``net_usd`` may be negative if fees exceed value."""
        if qty <= 0 or mid <= 0:
            raise ValueError("invalid sell")
        gross = qty * mid
        spread, slippage, impact = self._adverse(gross, liquidity_usd, change_m5_pct)
        adverse = spread + slippage + impact
        fill = mid * (1 - adverse)
        out = qty * fill
        dex_fee = out * self.params.dex_fee_pct / HUNDRED
        shortfall = gross - out
        return Quote(
            side="sell",
            mid_price=mid,
            fill_price=fill,
            qty=qty,
            gross_usd=gross,
            net_usd=out - dex_fee - self.network_fee_usd,
            costs=CostBreakdown(
                network_fee=self.network_fee_usd,
                dex_fee=dex_fee,
                spread=shortfall * spread / adverse,
                slippage=shortfall * slippage / adverse,
                price_impact=shortfall * impact / adverse,
            ),
        )
