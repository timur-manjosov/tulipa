"""EXECUTOR agent: performs **virtual** trades only. Nothing is ever sent to a blockchain.

Flow for an entry:  RISK approval (sealed) -> simulated latency -> re-read price ->
re-quote with the chain's cost model -> RISK confirmation -> ledger booking.
Duplicate orders (same order id) are ignored – orders are idempotent.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

from agents.base import Agent
from agents.logger import LoggerAgent
from chains.models import PairSnapshot
from chains.provider import ChainDataProvider
from core.config import Settings
from core.events import EventBus
from core.http import SourceError
from core.money import D, eur
from database.db import Database, Row
from risk.manager import RiskManager, RiskViolation
from risk.orders import ApprovedOrder, ExitRequest
from trading import ledger
from trading.costs import CostModel

EXIT_TEXT = {
    "stop_loss": ("Stop-Loss ausgelöst", "Stop-loss triggered"),
    "take_profit": ("Kursziel erreicht", "Take-profit reached"),
    "time_stop": ("Zeitstopp (Haltedauer abgelaufen)", "Time stop (holding time over)"),
    "daily_limit": ("Gewinn gesichert (Tageslimit)", "Profit locked in (daily limit)"),
    "manual": ("Manuell geschlossen", "Closed manually"),
}


class ExecutorAgent(Agent):
    name = "EXECUTOR"

    def __init__(
        self,
        db: Database,
        bus: EventBus,
        settings: Settings,
        logger: LoggerAgent,
        risk: RiskManager,
        providers: dict[str, ChainDataProvider],
    ) -> None:
        super().__init__(db, bus)
        self.settings = settings
        self.logger = logger
        self.risk = risk
        self.providers = providers
        self._in_flight: set[str] = set()

    async def _fresh_snapshot(self, chain: str, address: str) -> PairSnapshot | None:
        if self.settings.fill_latency_s > 0:
            await asyncio.sleep(self.settings.fill_latency_s)  # simulated delay
        try:
            snaps = await self.providers[chain].pairs_for_tokens([address])
        except SourceError:
            return None
        return snaps.get(address)

    async def execute_entry(self, approved: ApprovedOrder) -> int | None:
        req = approved.request
        if approved.order_id in self._in_flight:
            return None
        if not self.risk.verify(approved):
            await self.logger.log(
                "error",
                self.name,
                "Ungültige Freigabe abgewiesen.",
                "Rejected an invalid approval.",
            )
            return None
        self._in_flight.add(approved.order_id)
        try:
            await self.report(
                "working",
                f"Simuliert Kauf {req.symbol} ({req.chain})",
                f"Simulating buy {req.symbol} ({req.chain})",
            )
            snap = await self._fresh_snapshot(req.chain, req.address)
            if snap is None:
                await self._skip(
                    req.symbol,
                    req.chain,
                    "Kein aktueller Preis zur Ausführung.",
                    "No current price for the fill.",
                )
                return None
            model = CostModel(self.providers[req.chain].cost, approved.network_fee_usd)
            quote = model.buy(
                approved.spend_usd, snap.price_usd, snap.liquidity_usd, snap.change_m5
            )
            try:
                fill = await self.risk.confirm_entry(approved, quote, snap)
                position_id = await ledger.book_entry(self.db, self.risk, fill)
            except RiskViolation as exc:
                await self._skip(req.symbol, req.chain, exc.rejection.de, exc.rejection.en)
                return None
            if position_id is None:
                return None  # duplicate
            self.state.processed += 1
            cost = eur(quote.net_usd * approved.fx_usd_eur)
            fees = eur(quote.costs.total * approved.fx_usd_eur)
            await self.logger.log(
                "trade",
                self.name,
                f"Paper-Kauf {req.symbol} ({req.chain}) für {cost} € – Kosten {fees} €. "
                f"Strategie {req.strategy}. {req.reason_de}",
                f"Paper buy {req.symbol} ({req.chain}) for €{cost} – costs €{fees}. "
                f"Strategy {req.strategy}. {req.reason_en}",
                chain=req.chain,
                address=req.address,
            )
            self.bus.publish("trade", {"side": "buy", "position_id": position_id})
            return position_id
        finally:
            self._in_flight.discard(approved.order_id)
            await self.report(
                "idle", "Wartet auf freigegebene Orders", "Waiting for approved orders"
            )

    async def _skip(self, symbol: str, chain: str, de: str, en: str) -> None:
        await self.logger.log(
            "decision",
            self.name,
            f"Kauf {symbol} ({chain}) abgebrochen: {de}",
            f"Buy {symbol} ({chain}) cancelled: {en}",
            chain=chain,
        )

    async def execute_exit(self, request: ExitRequest, pos: Row) -> Decimal | None:
        approved = self.risk.approve_exit(request)
        if approved.order_id in self._in_flight:
            return None
        self._in_flight.add(approved.order_id)
        try:
            await self.report(
                "working", f"Simuliert Verkauf {pos['symbol']}", f"Simulating sell {pos['symbol']}"
            )
            snap = request.snapshot
            later = await self._fresh_snapshot(pos["chain"], pos["address"])
            if later is not None:
                snap = later  # price after the simulated latency (can gap below the stop)
            provider = self.providers[pos["chain"]]
            fee = self.risk.fee_cache.get(pos["chain"])
            if fee is None:
                try:
                    fee = await provider.network_fee_usd()
                except SourceError:
                    fee = D(0)
                    await self.logger.log_code(
                        "warning", self.name, "TUL-106", "exit booked without network fee estimate"
                    )
            quote = CostModel(provider.cost, fee).sell(
                D(pos["qty"]), snap.price_usd, snap.liquidity_usd, snap.change_m5
            )
            fill = self.risk.confirm_exit(approved, quote, self.risk.exit_fx(pos))
            pnl = await ledger.book_exit(self.db, self.risk, fill)
            if pnl is None:
                return None
            self.state.processed += 1
            de, en = EXIT_TEXT[request.reason]
            await self.logger.log(
                "trade",
                self.name,
                f"Paper-Verkauf {pos['symbol']} ({pos['chain']}): {de}. Ergebnis {eur(pnl)} €.",
                f"Paper sell {pos['symbol']} ({pos['chain']}): {en}. Result €{eur(pnl)}.",
                chain=pos["chain"],
                address=pos["address"],
            )
            self.bus.publish("trade", {"side": "sell", "position_id": request.position_id})
            return pnl
        finally:
            self._in_flight.discard(approved.order_id)
            await self.report(
                "idle", "Wartet auf freigegebene Orders", "Waiting for approved orders"
            )
