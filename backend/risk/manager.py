"""RISK MANAGER – the central, non-bypassable authority for every (paper) trade.

Rules (defaults, see ``core/config.py``):
* virtual start capital 100 €, all money as ``Decimal``
* max planned loss per trade 0.25 % of current capital, max position 2 %
* daily loss threshold 1 % of the day's starting capital -> kill switch "daily limit";
  resets automatically at midnight Europe/Berlin
* manual emergency stop – only released manually, with confirmation
* automatic stop on system errors, data outages or inconsistencies
* mandatory stop-loss, no averaging down, no rescue buys, no adding to losers
* no trades on stale/incomplete/conflicting data, unclear fees, thin liquidity or missing
  exchange rate
* reward:risk ≥ 2:1 and positive net gain at take-profit, both **after** all costs
* full state is restored from the database after every restart
"""

from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from agents.base import Agent
from agents.logger import LoggerAgent
from chains.provider import ChainDataProvider
from chains.sources.fx import FxService
from core import clock
from core.config import Settings
from core.errors import (
    DAILY_LIMIT,
    DATA_OUTAGE_PAUSE,
    KILL_SWITCH_MANUAL,
    SYSTEM_HALT,
)
from core.events import EventBus
from core.http import SourceError
from core.money import HUNDRED, ZERO, D
from core.warnings import WarningCenter
from database.db import Database, Row
from risk.orders import (
    ApprovedExit,
    ApprovedOrder,
    ConfirmedFill,
    ExitRequest,
    OperatorConfirmation,
    OrderRequest,
    Rejection,
)
from trading.costs import CostModel, Quote

MIN_POSITION_EUR = Decimal("0.50")
MAX_PRICE_IMPACT = Decimal("0.01")  # 1 % of price – more means the pool is too thin
MAX_FILL_DRIFT_PCT = Decimal(3)  # like a DEX slippage tolerance
REFERENCE_MAX_AGE = timedelta(minutes=5)


class RiskViolation(Exception):
    def __init__(self, rejection: Rejection) -> None:
        super().__init__(rejection.en)
        self.rejection = rejection


def _r(code: str, de: str, en: str) -> Rejection:
    return Rejection(code, de, en)


R_MANUAL = _r("KILL_MANUAL", "Not-Aus ist aktiv.", "Emergency stop is active.")
R_DAILY = _r("KILL_DAILY", "Tagesverlustgrenze erreicht.", "Daily loss limit reached.")
R_HALT = _r("SYSTEM_HALT", "Automatischer Sicherheitsstopp aktiv.", "Automatic safety stop.")
R_DATA = _r("DATA_PAUSE", "Datenausfall – Handel pausiert.", "Data outage – trading paused.")
R_FX = _r("FX_MISSING", "Kein aktueller Wechselkurs USD→EUR.", "No current USD→EUR rate.")
R_STALE = _r("DATA_STALE", "Marktdaten sind veraltet.", "Market data is stale.")
R_INCOMPLETE = _r("DATA_INCOMPLETE", "Marktdaten unvollständig.", "Market data incomplete.")
R_CONFLICT = _r(
    "DATA_CONFLICT",
    "Datenquellen widersprechen sich beim Preis.",
    "Data sources disagree on price.",
)
R_FEES = _r("FEES_UNKNOWN", "Netzwerkgebühr unbekannt.", "Network fee unknown.")
R_OPEN = _r(
    "ALREADY_OPEN",
    "Position in diesem Token besteht schon (kein Nachkaufen).",
    "Position already open (no adding).",
)
R_COOLDOWN = _r(
    "COOLDOWN",
    "Kürzlich mit Verlust gehandelt – keine Rettungskäufe.",
    "Recently traded at a loss – no rescue buys.",
)
R_MAXPOS = _r("MAX_POSITIONS", "Maximale Anzahl offener Positionen.", "Max open positions reached.")
R_NOSTOP = _r("NO_STOP", "Kein Stop-Loss angegeben.", "No stop-loss given.")
R_THIN = _r(
    "THIN_LIQUIDITY",
    "Zu wenig Liquidität – der Kauf würde den Preis zu stark bewegen.",
    "Liquidity too thin – the buy would move the price too much.",
)
R_SMALL = _r(
    "COSTS_TOO_HIGH",
    "Gebühren zu hoch für eine Position dieser Größe.",
    "Fees too high for a position of this size.",
)
R_RR = _r(
    "RR_TOO_LOW",
    "Chance-Risiko-Verhältnis nach Kosten unter 2:1.",
    "Reward:risk after costs below 2:1.",
)
R_NEG = _r(
    "NO_NET_GAIN",
    "Selbst am Kursziel bliebe nach Kosten kein Gewinn.",
    "Even at the target no profit would remain after costs.",
)
R_BUDGET = _r(
    "DAILY_BUDGET",
    "Möglicher Verlust passt nicht mehr ins Tagesbudget.",
    "Possible loss no longer fits the daily budget.",
)
R_CASH = _r("NO_CASH", "Nicht genug (virtuelles) Kapital frei.", "Not enough (virtual) cash.")
R_MOVED = _r(
    "PRICE_MOVED",
    "Preis hat sich bis zur Ausführung zu stark bewegt.",
    "Price moved too much before the fill.",
)
R_SEAL = _r("INVALID_APPROVAL", "Ungültige Freigabe.", "Invalid approval.")


@dataclass
class RiskState:
    cash_eur: Decimal
    peak_equity_eur: Decimal
    trading_day: str
    day_start_equity_eur: Decimal
    daily_limit_active: bool
    manual_kill: bool
    manual_kill_at: str | None
    system_halt: bool
    system_halt_reason: str | None


@dataclass(frozen=True)
class EquityView:
    cash_eur: Decimal
    open_value_eur: Decimal
    open_cost_eur: Decimal

    @property
    def equity_eur(self) -> Decimal:
        return self.cash_eur + self.open_value_eur


class RiskManager(Agent):
    name = "RISK"

    def __init__(
        self,
        db: Database,
        bus: EventBus,
        settings: Settings,
        logger: LoggerAgent,
        warnings: WarningCenter,
        providers: dict[str, ChainDataProvider],
        fx: FxService,
    ) -> None:
        super().__init__(db, bus)
        self.settings = settings
        self.logger = logger
        self.warnings = warnings
        self.providers = providers
        self.fx = fx
        self._secret = os.urandom(32)  # per process; approvals never survive a restart
        self.rstate: RiskState = RiskState(
            settings.start_capital_eur,
            settings.start_capital_eur,
            "",
            settings.start_capital_eur,
            False,
            False,
            None,
            False,
            None,
        )
        self.data_pause = False
        self.data_pause_reason = ""
        self.fee_cache: dict[str, Decimal] = {}

    # ------------------------------------------------------------------ persistence
    async def load(self) -> bool:
        """Restore state from the DB. Returns True if state existed (= restart)."""
        row = await self.db.fetchone("SELECT * FROM risk_state WHERE id = 1")
        if row is None:
            start = self.settings.start_capital_eur
            today = clock.berlin_today().isoformat()
            self.rstate = RiskState(start, start, today, start, False, False, None, False, None)
            await self._insert_state()
            return False
        self.rstate = RiskState(
            cash_eur=D(row["cash_eur"]),
            peak_equity_eur=D(row["peak_equity_eur"]),
            trading_day=row["trading_day"],
            day_start_equity_eur=D(row["day_start_equity_eur"]),
            daily_limit_active=bool(row["daily_limit_active"]),
            manual_kill=bool(row["manual_kill"]),
            manual_kill_at=row["manual_kill_at"],
            system_halt=bool(row["system_halt"]),
            system_halt_reason=row["system_halt_reason"],
        )
        return True

    async def _insert_state(self) -> None:
        s = self.rstate
        await self.db.execute(
            "INSERT INTO risk_state(id, cash_eur, peak_equity_eur, trading_day, "
            "day_start_equity_eur, daily_limit_active, manual_kill, manual_kill_at, system_halt, "
            "system_halt_reason, updated_at) VALUES(1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(s.cash_eur),
                str(s.peak_equity_eur),
                s.trading_day,
                str(s.day_start_equity_eur),
                int(s.daily_limit_active),
                int(s.manual_kill),
                s.manual_kill_at,
                int(s.system_halt),
                s.system_halt_reason,
                clock.iso(clock.now()),
            ),
        )

    async def save(self) -> None:
        s = self.rstate
        await self.db.execute(
            "UPDATE risk_state SET peak_equity_eur = ?, trading_day = ?, "
            "day_start_equity_eur = ?, daily_limit_active = ?, manual_kill = ?, "
            "manual_kill_at = ?, system_halt = ?, system_halt_reason = ?, updated_at = ? "
            "WHERE id = 1",
            (
                str(s.peak_equity_eur),
                s.trading_day,
                str(s.day_start_equity_eur),
                int(s.daily_limit_active),
                int(s.manual_kill),
                s.manual_kill_at,
                int(s.system_halt),
                s.system_halt_reason,
                clock.iso(clock.now()),
            ),
        )

    async def sync_from_db(self) -> None:
        """Pick up kill-switch changes made by the server CLI (``./tulipa killswitch``)."""
        row = await self.db.fetchone("SELECT * FROM risk_state WHERE id = 1")
        if row is None:
            return
        manual = bool(row["manual_kill"])
        if manual != self.rstate.manual_kill:
            self.rstate.manual_kill = manual
            self.rstate.manual_kill_at = row["manual_kill_at"]
            if manual:
                self.warnings.raise_(KILL_SWITCH_MANUAL, "manual")
            else:
                self.warnings.clear(KILL_SWITCH_MANUAL, "manual")
            self.bus.publish("risk", {"kind": "manual", "action": "synced", "reason": "cli"})
        halt = bool(row["system_halt"])
        if halt != self.rstate.system_halt:
            self.rstate.system_halt = halt
            self.rstate.system_halt_reason = row["system_halt_reason"]
            if halt:
                self.warnings.raise_(SYSTEM_HALT, "system", row["system_halt_reason"] or "")
            else:
                self.warnings.clear(SYSTEM_HALT, "system")

    async def reload_cash(self) -> None:
        row = await self.db.fetchone("SELECT cash_eur FROM risk_state WHERE id = 1")
        if row is not None:
            self.rstate.cash_eur = D(row["cash_eur"])

    async def _event(self, kind: str, action: str, reason: str) -> None:
        await self.db.execute(
            "INSERT INTO kill_switch_events(ts, kind, action, reason) VALUES(?, ?, ?, ?)",
            (clock.iso(clock.now()), kind, action, reason),
        )
        self.bus.publish("risk", {"kind": kind, "action": action, "reason": reason})

    # -------------------------------------------------------------- consistency check
    async def verify_consistency(self) -> bool:
        """Cash must equal start capital + realized P&L − cost of open positions."""
        closed = await self.db.fetchall("SELECT pnl_eur FROM positions WHERE status = 'closed'")
        opened = await self.db.fetchall("SELECT cost_eur FROM positions WHERE status = 'open'")
        expected = (
            self.settings.start_capital_eur
            + sum((D(r["pnl_eur"]) for r in closed), ZERO)
            - sum((D(r["cost_eur"]) for r in opened), ZERO)
        )
        if abs(expected - self.rstate.cash_eur) > Decimal("0.000001"):
            await self.halt(
                f"Kapital-Abgleich passt nicht (erwartet {expected:.6f} €, "
                f"gespeichert {self.rstate.cash_eur:.6f} €)"
            )
            return False
        return True

    # ------------------------------------------------------------------ kill switches
    async def activate_manual(self, source: str, reason: str = "") -> None:
        if self.rstate.manual_kill:
            return
        self.rstate.manual_kill = True
        self.rstate.manual_kill_at = clock.iso(clock.now())
        await self.save()
        await self._event("manual", "activated", reason or source)
        self.warnings.raise_(KILL_SWITCH_MANUAL, "manual")
        await self.logger.log_code("warning", self.name, KILL_SWITCH_MANUAL, f"by {source}")

    async def release_manual(self, confirmation: OperatorConfirmation) -> None:
        """Only an authenticated operator (dashboard) or the server CLI may call this."""
        if not isinstance(confirmation, OperatorConfirmation) or not confirmation.confirmed:
            raise PermissionError("operator confirmation required")
        if not self.rstate.manual_kill:
            return
        self.rstate.manual_kill = False
        self.rstate.manual_kill_at = None
        await self.save()
        await self._event("manual", "released", confirmation.source)
        self.warnings.clear(KILL_SWITCH_MANUAL, "manual")
        await self.logger.log(
            "info",
            self.name,
            "Not-Aus aufgehoben.",
            "Emergency stop released.",
            details=f"by {confirmation.source}",
        )

    async def halt(self, reason: str) -> None:
        """Automatic stop on inconsistencies/system errors – released only manually."""
        if self.rstate.system_halt:
            return
        self.rstate.system_halt = True
        self.rstate.system_halt_reason = reason
        await self.save()
        await self._event("system", "activated", reason)
        self.warnings.raise_(SYSTEM_HALT, "system", reason)
        await self.logger.log_code("error", self.name, SYSTEM_HALT, reason)

    async def release_halt(self, confirmation: OperatorConfirmation) -> None:
        if not isinstance(confirmation, OperatorConfirmation) or not confirmation.confirmed:
            raise PermissionError("operator confirmation required")
        if not self.rstate.system_halt:
            return
        self.rstate.system_halt = False
        self.rstate.system_halt_reason = None
        await self.save()
        await self._event("system", "released", confirmation.source)
        self.warnings.clear(SYSTEM_HALT, "system")

    async def set_data_pause(self, paused: bool, reason: str = "") -> None:
        """Automatic, self-clearing pause while important data sources are down."""
        if paused == self.data_pause:
            self.data_pause_reason = reason or self.data_pause_reason
            return
        self.data_pause = paused
        self.data_pause_reason = reason
        if paused:
            self.warnings.raise_(DATA_OUTAGE_PAUSE, "data", reason)
            await self._event("data", "activated", reason)
            await self.logger.log_code("warning", self.name, DATA_OUTAGE_PAUSE, reason)
        else:
            self.warnings.clear(DATA_OUTAGE_PAUSE, "data")
            await self._event("data", "released", "data back")
            await self.logger.log(
                "info",
                self.name,
                "Daten wieder verfügbar – Handel läuft.",
                "Data available again – trading resumed.",
            )

    def blocking_reason(self) -> Rejection | None:
        if self.rstate.manual_kill:
            return R_MANUAL
        if self.rstate.system_halt:
            return R_HALT
        if self.rstate.daily_limit_active:
            return R_DAILY
        if self.data_pause:
            return R_DATA
        return None

    # ----------------------------------------------------------------- valuation
    async def open_positions(self) -> list[Row]:
        return await self.db.fetchall("SELECT * FROM positions WHERE status = 'open'")

    def _fx_for_valuation(self, fallback: Decimal) -> Decimal:
        current = self.fx.current()
        if current is not None:
            return current.usd_to_eur
        return self.fx.rate.usd_to_eur if self.fx.rate is not None else fallback

    def liquidation_value_eur(self, pos: Row) -> Decimal:
        """What the position would bring if sold now (after estimated exit costs)."""
        provider = self.providers.get(pos["chain"])
        fee = self.fee_cache.get(pos["chain"], ZERO)
        fx = self._fx_for_valuation(D(pos["fx_entry"]))
        if provider is None:
            return ZERO
        try:
            quote = CostModel(provider.cost, fee).sell(
                D(pos["qty"]), D(pos["last_price_usd"]), D(pos["liquidity_usd"])
            )
        except ValueError:
            return ZERO
        return max(quote.net_usd, ZERO) * fx

    async def equity(self) -> EquityView:
        await self.reload_cash()
        positions = await self.open_positions()
        value = sum((self.liquidation_value_eur(p) for p in positions), ZERO)
        cost = sum((D(p["cost_eur"]) for p in positions), ZERO)
        return EquityView(self.rstate.cash_eur, value, cost)

    async def refresh_fees(self) -> None:
        for chain, provider in self.providers.items():
            try:
                self.fee_cache[chain] = await provider.network_fee_usd()
            except SourceError:
                self.fee_cache.pop(chain, None)

    # ------------------------------------------------------------ day + daily limit
    async def roll_day_if_needed(self) -> bool:
        """At midnight Berlin time: reset the daily limit (NOT the manual stop)."""
        today = clock.berlin_today().isoformat()
        if self.rstate.trading_day == today:
            return False
        view = await self.equity()
        previous = self.rstate.trading_day
        await self._upsert_daily_stats(previous, end_equity=view.equity_eur)
        was_active = self.rstate.daily_limit_active
        self.rstate.trading_day = today
        self.rstate.day_start_equity_eur = view.equity_eur
        self.rstate.daily_limit_active = False
        await self.save()
        await self._upsert_daily_stats(
            today, start_equity=view.equity_eur, end_equity=view.equity_eur
        )
        if was_active:
            await self._event("daily", "released", "midnight Europe/Berlin")
            self.warnings.clear(DAILY_LIMIT, "daily")
            await self.logger.log(
                "info",
                self.name,
                "Neuer Handelstag: Tageslimit zurückgesetzt.",
                "New trading day: daily limit reset.",
            )
        return True

    async def _upsert_daily_stats(
        self, day: str, *, start_equity: Decimal | None = None, end_equity: Decimal | None = None
    ) -> None:
        if not day:
            return
        start = start_equity if start_equity is not None else self.rstate.day_start_equity_eur
        end = end_equity if end_equity is not None else start
        await self.db.execute(
            "INSERT INTO daily_stats(day, start_equity_eur, end_equity_eur) VALUES(?, ?, ?) "
            "ON CONFLICT(day) DO UPDATE SET end_equity_eur = excluded.end_equity_eur",
            (day, str(start), str(end)),
        )

    def daily_loss_eur(self, view: EquityView) -> Decimal:
        return max(self.rstate.day_start_equity_eur - view.equity_eur, ZERO)

    def daily_limit_eur(self) -> Decimal:
        return self.rstate.day_start_equity_eur * self.settings.daily_loss_limit_pct / HUNDRED

    async def check_daily_limit(self) -> bool:
        """Activate the daily kill switch once the loss reaches the threshold."""
        view = await self.equity()
        if view.equity_eur > self.rstate.peak_equity_eur:
            self.rstate.peak_equity_eur = view.equity_eur
            await self.save()
        await self._upsert_daily_stats(self.rstate.trading_day, end_equity=view.equity_eur)
        if self.rstate.daily_limit_active:
            return True
        loss = self.daily_loss_eur(view)
        if loss >= self.daily_limit_eur() and self.daily_limit_eur() > 0:
            self.rstate.daily_limit_active = True
            await self.save()
            await self.db.execute(
                "UPDATE daily_stats SET daily_limit_hit = 1 WHERE day = ?",
                (self.rstate.trading_day,),
            )
            reason = f"loss {loss:.4f} EUR >= limit {self.daily_limit_eur():.4f} EUR"
            await self._event("daily", "activated", reason)
            self.warnings.raise_(DAILY_LIMIT, "daily", reason)
            await self.logger.log_code("warning", self.name, DAILY_LIMIT, reason)
            return True
        return False

    def exits_after_daily_limit(self, positions: list[Row]) -> list[int]:
        """Which positions to close when the daily limit hits.

        Positions that are in profit after realistic exit costs are closed to lock the
        gain. Losing positions keep their stop-loss: selling them now would only realise
        the loss plus fees, while the stop-loss already caps the remaining risk.
        """
        out = []
        for pos in positions:
            if self.liquidation_value_eur(pos) > D(pos["cost_eur"]):
                out.append(int(pos["id"]))
        return out

    # ---------------------------------------------------------------------- sealing
    def _sign(self, payload: str) -> str:
        return hmac.new(self._secret, payload.encode(), hashlib.sha256).hexdigest()

    def verify(self, obj: ApprovedOrder | ApprovedExit | ConfirmedFill) -> bool:
        return bool(obj.seal) and hmac.compare_digest(obj.seal, self._sign(obj.payload()))

    @staticmethod
    def order_id(req: OrderRequest) -> str:
        # Same token + strategy within 10 minutes = same order -> duplicates are ignored.
        bucket = int(clock.now().timestamp() // 600)
        raw = f"{req.chain}|{req.address}|{req.strategy}|{req.strategy_version}|{bucket}"
        return "buy-" + hashlib.sha256(raw.encode()).hexdigest()[:24]

    # -------------------------------------------------------------------- entries
    async def _cooldown_active(self, chain: str, address: str) -> bool:
        cutoff = clock.iso(clock.now() - timedelta(hours=self.settings.reentry_cooldown_hours))
        row = await self.db.fetchone(
            "SELECT 1 FROM positions WHERE chain = ? AND address = ? AND status = 'closed' "
            "AND closed_at >= ? AND pnl_eur LIKE '-%'",
            (chain, address, cutoff),
        )
        return row is not None

    def _check_data(self, req: OrderRequest) -> Rejection | None:
        snap = req.snapshot
        if not snap.is_complete():
            return R_INCOMPLETE
        age = (clock.now() - snap.fetched_at).total_seconds()
        if age > self.settings.max_data_age_s or age < -5:
            return R_STALE
        if req.reference_price_usd and req.reference_at:
            if clock.now() - req.reference_at <= REFERENCE_MAX_AGE:
                diff = abs(snap.price_usd / req.reference_price_usd - 1) * HUNDRED
                if diff > self.settings.max_price_conflict_pct:
                    return R_CONFLICT
        return None

    async def evaluate_entry(self, req: OrderRequest) -> ApprovedOrder | Rejection:
        """Decide whether a new paper position may be opened, and how large."""
        blocked = self.blocking_reason()
        if blocked:
            return blocked
        if req.stop_pct <= 0 or req.tp_pct <= 0:
            return R_NOSTOP
        fx = self.fx.current()
        if fx is None:
            return R_FX
        data_problem = self._check_data(req)
        if data_problem:
            return data_problem
        provider = self.providers.get(req.chain)
        if provider is None:
            return R_INCOMPLETE
        try:
            fee = await provider.network_fee_usd()
        except SourceError:
            return R_FEES
        self.fee_cache[req.chain] = fee

        positions = await self.open_positions()
        if any(p["chain"] == req.chain and p["address"] == req.address for p in positions):
            return R_OPEN
        if len(positions) >= self.settings.max_open_positions:
            return R_MAXPOS
        if await self._cooldown_active(req.chain, req.address):
            return R_COOLDOWN

        view = await self.equity()
        equity = view.equity_eur
        rate = fx.usd_to_eur
        risk_budget = equity * self.settings.max_risk_per_trade_pct / HUNDRED
        day_left = self.daily_limit_eur() - self.daily_loss_eur(view)
        budget = min(risk_budget, day_left)
        if budget <= 0:
            return R_BUDGET
        max_spend_eur = min(equity * self.settings.max_position_pct / HUNDRED, view.cash_eur)

        model = CostModel(provider.cost, fee)
        snap = req.snapshot
        stop_mid = snap.price_usd * (1 - req.stop_pct / HUNDRED)
        tp_mid = snap.price_usd * (1 + req.tp_pct / HUNDRED)

        spend_eur = max_spend_eur
        for _ in range(12):
            if spend_eur < MIN_POSITION_EUR:
                break
            spend_usd = spend_eur / rate - fee  # network fee is paid on top of the swap
            if spend_usd <= 0:
                return R_SMALL
            buy = model.buy(spend_usd, snap.price_usd, snap.liquidity_usd, snap.change_m5)
            loss_usd = (
                buy.net_usd
                - model.sell(
                    buy.qty,
                    stop_mid * buy.fill_price / snap.price_usd,
                    snap.liquidity_usd,
                    snap.change_m5,
                ).net_usd
            )
            loss_eur = loss_usd * rate
            if loss_eur <= budget:
                break
            spend_eur = spend_eur * budget / loss_eur * Decimal("0.98")
        else:
            return R_SMALL
        if spend_eur < MIN_POSITION_EUR:
            return R_BUDGET if day_left < risk_budget else R_SMALL
        if buy.net_usd * rate > view.cash_eur:
            return R_CASH
        if model.impact_fraction(buy.gross_usd, snap.liquidity_usd) > MAX_PRICE_IMPACT:
            return R_THIN

        tp_exit = model.sell(
            buy.qty, tp_mid * buy.fill_price / snap.price_usd, snap.liquidity_usd, snap.change_m5
        )
        gain_eur = (tp_exit.net_usd - buy.net_usd) * rate
        if gain_eur <= 0:
            return R_NEG
        if gain_eur < self.settings.min_reward_risk * loss_eur:
            return R_RR

        approved = ApprovedOrder(
            order_id=self.order_id(req),
            request=req,
            spend_usd=spend_usd,
            quote=buy,
            fx_usd_eur=rate,
            network_fee_usd=fee,
            planned_loss_eur=loss_eur,
            expected_gain_eur=gain_eur,
        )
        return ApprovedOrder(**{**approved.__dict__, "seal": self._sign(approved.payload())})

    async def confirm_entry(
        self, approved: ApprovedOrder, quote: Quote, snapshot_after: object
    ) -> ConfirmedFill:
        """Final re-check right before booking (after the simulated latency)."""
        from chains.models import PairSnapshot

        if not self.verify(approved):
            raise RiskViolation(R_SEAL)
        blocked = self.blocking_reason()
        if blocked:
            raise RiskViolation(blocked)
        if not isinstance(snapshot_after, PairSnapshot) or not snapshot_after.is_complete():
            raise RiskViolation(R_INCOMPLETE)
        if self.fx.current() is None:
            raise RiskViolation(R_FX)
        drift = (quote.fill_price / approved.quote.fill_price - 1) * HUNDRED
        if drift > MAX_FILL_DRIFT_PCT:
            raise RiskViolation(R_MOVED)
        await self.reload_cash()
        if quote.net_usd * approved.fx_usd_eur > self.rstate.cash_eur:
            raise RiskViolation(R_CASH)
        fill = ConfirmedFill(
            order_id=approved.order_id,
            side="buy",
            chain=approved.request.chain,
            address=approved.request.address,
            quote=quote,
            fx_usd_eur=approved.fx_usd_eur,
            snapshot=snapshot_after,
            entry=approved,
        )
        return ConfirmedFill(**{**fill.__dict__, "seal": self._sign(fill.payload())})

    # ---------------------------------------------------------------------- exits
    def approve_exit(self, request: ExitRequest) -> ApprovedExit:
        """Exits reduce risk and are always allowed – but still sealed and logged."""
        approved = ApprovedExit(order_id=f"sell-{request.position_id}", request=request)
        return ApprovedExit(**{**approved.__dict__, "seal": self._sign(approved.payload())})

    def confirm_exit(self, approved: ApprovedExit, quote: Quote, fx: Decimal) -> ConfirmedFill:
        if not self.verify(approved):
            raise RiskViolation(R_SEAL)
        snap = approved.request.snapshot
        fill = ConfirmedFill(
            order_id=approved.order_id,
            side="sell",
            chain=snap.chain,
            address=snap.token_address,
            quote=quote,
            fx_usd_eur=fx,
            snapshot=snap,
            exit=approved,
        )
        return ConfirmedFill(**{**fill.__dict__, "seal": self._sign(fill.payload())})

    def exit_fx(self, pos: Row) -> Decimal:
        return self._fx_for_valuation(D(pos["fx_entry"]))
