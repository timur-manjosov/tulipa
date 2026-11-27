"""Order objects. Approvals are sealed by the RISK MANAGER with an HMAC.

The EXECUTOR and the ledger only accept sealed objects and verify the seal, so a trade
cannot be booked without passing the risk manager – technically, not just by convention.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Literal

from chains.models import PairSnapshot
from trading.costs import Quote


@dataclass(frozen=True)
class OrderRequest:
    chain: str
    address: str
    symbol: str
    pair_address: str
    strategy: str
    strategy_version: int
    stop_pct: Decimal
    tp_pct: Decimal
    time_stop_min: int
    score: int
    snapshot: PairSnapshot
    reason_de: str = ""
    reason_en: str = ""
    reference_price_usd: Decimal | None = None
    reference_at: datetime | None = None


@dataclass(frozen=True)
class Rejection:
    code: str
    de: str
    en: str


@dataclass(frozen=True)
class ApprovedOrder:
    order_id: str
    request: OrderRequest
    spend_usd: Decimal
    quote: Quote
    fx_usd_eur: Decimal
    network_fee_usd: Decimal
    planned_loss_eur: Decimal
    expected_gain_eur: Decimal
    seal: str = field(default="", compare=False)

    def payload(self) -> str:
        r = self.request
        return (
            f"entry|{self.order_id}|{r.chain}|{r.address}|{r.strategy}|{self.spend_usd}|"
            f"{r.stop_pct}|{r.tp_pct}|{self.fx_usd_eur}"
        )


@dataclass(frozen=True)
class ExitRequest:
    position_id: int
    reason: Literal["stop_loss", "take_profit", "time_stop", "daily_limit", "manual"]
    snapshot: PairSnapshot


@dataclass(frozen=True)
class ApprovedExit:
    order_id: str
    request: ExitRequest
    seal: str = field(default="", compare=False)

    def payload(self) -> str:
        return f"exit|{self.order_id}|{self.request.position_id}|{self.request.reason}"


@dataclass(frozen=True)
class ConfirmedFill:
    """Final, re-checked fill. Only this can be written to the ledger."""

    order_id: str
    side: Literal["buy", "sell"]
    chain: str
    address: str
    quote: Quote
    fx_usd_eur: Decimal
    snapshot: PairSnapshot
    entry: ApprovedOrder | None = None
    exit: ApprovedExit | None = None
    seal: str = field(default="", compare=False)

    def payload(self) -> str:
        return (
            f"fill|{self.order_id}|{self.side}|{self.chain}|{self.address}|{self.quote.qty}|"
            f"{self.quote.fill_price}|{self.quote.net_usd}|{self.fx_usd_eur}"
        )


@dataclass(frozen=True)
class OperatorConfirmation:
    """Created only by the authenticated API or the server CLI – never by an agent."""

    source: Literal["dashboard", "cli"]
    confirmed: bool
