"""FILTER agent: excludes risky tokens. Critical risks = automatic exclusion.

Checks (every exclusion gets a plain-language reason in German and English):
liquidity (level + trend), volume, pair age, holder count/distribution, concentration
of large wallets, Solana mint/freeze authority, EVM owner rights/proxy/blacklist/taxes,
honeypot, rug-pull pattern (liquidity drain), pump-and-dump pattern, suspicious volume.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from agents.base import Agent
from agents.logger import LoggerAgent
from chains.models import PairSnapshot, SecurityReport
from chains.provider import ChainDataProvider
from core import clock
from core.events import EventBus
from core.http import SourceError
from core.money import de_int
from database import repo
from database.db import Database

# Not-yet-ready reasons: the token is re-checked later instead of being excluded forever.
RETRYABLE = frozenset(
    {
        "TOO_NEW",
        "LOW_VOLUME",
        "LOW_LIQUIDITY",
        "INCOMPLETE_DATA",
        "UNKNOWN_AGE",
        "SECURITY_UNAVAILABLE",
    }
)


@dataclass(frozen=True)
class FilterRules:
    min_liquidity_usd: Decimal = Decimal(8000)
    min_volume_h1_usd: Decimal = Decimal(2000)
    min_pair_age: timedelta = timedelta(minutes=10)
    max_pair_age: timedelta = timedelta(days=7)
    max_volume_to_liquidity_h1: Decimal = Decimal(8)
    max_pump_h1_pct: Decimal = Decimal(300)
    max_pump_h6_pct: Decimal = Decimal(1000)
    max_dump_h1_pct: Decimal = Decimal(-40)
    max_liquidity_drop_pct: Decimal = Decimal(25)
    min_holders: int = 100
    max_top10_pct: Decimal = Decimal(45)
    max_checks_per_cycle: int = 4


@dataclass(frozen=True)
class Verdict:
    accepted: bool
    code: str
    de: str
    en: str

    @staticmethod
    def ok() -> Verdict:
        return Verdict(True, "OK", "Alle Prüfungen bestanden.", "All checks passed.")


def _no(code: str, de: str, en: str) -> Verdict:
    return Verdict(False, code, de, en)


def check_market(snap: PairSnapshot, rules: FilterRules, now: datetime) -> Verdict:
    """Pure market-data checks (no network)."""
    if not snap.is_complete():
        return _no("INCOMPLETE_DATA", "Marktdaten unvollständig.", "Market data incomplete.")
    if snap.liquidity_usd < rules.min_liquidity_usd:
        return _no(
            "LOW_LIQUIDITY",
            f"Zu wenig Liquidität ({de_int(snap.liquidity_usd)} $ < "
            f"{de_int(rules.min_liquidity_usd)} $).",
            f"Not enough liquidity (${snap.liquidity_usd:,.0f} < ${rules.min_liquidity_usd:,.0f}).",
        )
    if snap.volume_h1 < rules.min_volume_h1_usd:
        return _no(
            "LOW_VOLUME",
            f"Zu wenig Handelsvolumen in der letzten Stunde ({de_int(snap.volume_h1)} $).",
            f"Too little trading volume in the last hour (${snap.volume_h1:,.0f}).",
        )
    if snap.pair_created_at is None:
        return _no("UNKNOWN_AGE", "Alter des Handelspaars unbekannt.", "Pair age unknown.")
    age = now - snap.pair_created_at
    if age < rules.min_pair_age:
        return _no(
            "TOO_NEW",
            "Zu neu: In den ersten Minuten dominieren Sniper-Bots.",
            "Too new: sniper bots dominate the first minutes.",
        )
    if age > rules.max_pair_age:
        return _no(
            "TOO_OLD",
            "Kein neuer Memecoin mehr (älter als 7 Tage).",
            "Not a new memecoin anymore (older than 7 days).",
        )
    if snap.volume_h1 / snap.liquidity_usd > rules.max_volume_to_liquidity_h1:
        return _no(
            "SUSPICIOUS_VOLUME",
            "Auffälliges Volumen: viel mehr Umsatz als Liquidität (Verdacht auf Wash-Trading).",
            "Suspicious volume: far more turnover than liquidity (possible wash trading).",
        )
    if snap.change_h1 > rules.max_pump_h1_pct or snap.change_h6 > rules.max_pump_h6_pct:
        return _no(
            "PUMP_PATTERN",
            "Pump-and-Dump-Muster: Kurs ist extrem schnell gestiegen.",
            "Pump-and-dump pattern: price rose extremely fast.",
        )
    if snap.change_h1 < rules.max_dump_h1_pct:
        return _no(
            "DUMP_PATTERN",
            "Kurs ist in der letzten Stunde eingebrochen.",
            "Price crashed in the last hour.",
        )
    if snap.buys_h1 >= 20 and snap.sells_h1 == 0:
        return _no(
            "NO_SELLS",
            "Viele Käufe, aber kein einziger Verkauf – typisches Honeypot-Zeichen.",
            "Many buys but not a single sell – a typical honeypot sign.",
        )
    return Verdict.ok()


def check_liquidity_trend(
    history: list[tuple[datetime, Decimal]], current: Decimal, rules: FilterRules
) -> Verdict:
    """Rug-pull pattern: liquidity falling sharply from its observed peak."""
    if not history:
        return Verdict.ok()
    peak = max(value for _, value in history)
    if peak > 0 and (peak - current) / peak * 100 > rules.max_liquidity_drop_pct:
        drop = (peak - current) / peak * 100
        return _no(
            "LIQUIDITY_DRAIN",
            f"Rug-Pull-Muster: Liquidität ist um {drop:.0f} % gefallen.",
            f"Rug-pull pattern: liquidity dropped by {drop:.0f} %.",
        )
    return Verdict.ok()


def check_security(report: SecurityReport, rules: FilterRules) -> Verdict:
    if not report.complete:
        return _no(
            "SECURITY_UNAVAILABLE",
            "Sicherheitsprüfung nicht möglich (Datenquellen nicht erreichbar).",
            "Security check not possible (data sources unreachable).",
        )
    critical = report.critical_flags
    if critical:
        first = critical[0]
        more_de = f" (+{len(critical) - 1} weitere)" if len(critical) > 1 else ""
        more_en = f" (+{len(critical) - 1} more)" if len(critical) > 1 else ""
        return _no(first.code, first.de + more_de, first.en + more_en)
    if report.holder_count is not None and report.holder_count < rules.min_holders:
        return _no(
            "FEW_HOLDERS",
            f"Zu wenige Holder ({report.holder_count}).",
            f"Too few holders ({report.holder_count}).",
        )
    if report.top10_pct is not None and report.top10_pct > rules.max_top10_pct:
        return _no(
            "CONCENTRATED",
            f"Die 10 größten Wallets halten {report.top10_pct:.0f} % – Gefahr eines Abverkaufs.",
            f"The 10 largest wallets hold {report.top10_pct:.0f} % – dump risk.",
        )
    return Verdict.ok()


class FilterAgent(Agent):
    name = "FILTER"

    def __init__(
        self,
        db: Database,
        bus: EventBus,
        logger: LoggerAgent,
        providers: dict[str, ChainDataProvider],
        watch_minutes: int,
        rules: FilterRules | None = None,
    ) -> None:
        super().__init__(db, bus)
        self.logger = logger
        self.providers = providers
        self.rules = rules or FilterRules()
        self.watch_minutes = watch_minutes
        self.accepted_total = 0
        self.rejected_total = 0

    async def _reject(self, chain: str, address: str, v: Verdict, retry: bool = False) -> None:
        status = repo.RETRY if retry else repo.REJECTED
        await repo.set_status(
            self.db, chain, address, status, reject_code=v.code, reason_de=v.de, reason_en=v.en
        )
        await repo.add_analysis(
            self.db, chain, address, self.name, "rejected", v.de, v.en, details={"code": v.code}
        )
        self.rejected_total += 1
        self.bus.publish(
            "token",
            {
                "chain": chain,
                "address": address,
                "verdict": "rejected",
                "code": v.code,
                "reason": {"de": v.de, "en": v.en},
            },
        )

    async def process_pending(self) -> int:
        """Check waiting tokens. Returns number accepted."""
        await repo.requeue_retries(self.db, after=timedelta(minutes=15), max_age=timedelta(hours=6))
        pending = await repo.pending_tokens(self.db, limit=60)
        if not pending:
            await self.report("idle", "Wartet auf neue Token", "Waiting for new tokens")
            return 0
        await self.report(
            "working", f"Prüft {len(pending)} Token", f"Checking {len(pending)} tokens"
        )
        by_chain: dict[str, list[str]] = {}
        for row in pending:
            by_chain.setdefault(row["chain"], []).append(row["address"])

        accepted = 0
        checks_left = self.rules.max_checks_per_cycle
        now = clock.now()
        for chain, addresses in by_chain.items():
            provider = self.providers.get(chain)
            if provider is None:
                continue
            try:
                snaps = await provider.pairs_for_tokens(addresses)
            except SourceError:
                continue  # stays "new"; retried next cycle
            for address in addresses:
                snap = snaps.get(address)
                if snap is None:
                    # DexScreener has not indexed it yet – try again later.
                    continue
                await repo.update_market(self.db, snap)
                verdict = check_market(snap, self.rules, now)
                if not verdict.accepted:
                    await self._reject(chain, address, verdict, retry=verdict.code in RETRYABLE)
                    continue
                if checks_left <= 0:
                    continue  # security APIs are rate-limited; next cycle
                checks_left -= 1
                await self.report(
                    "working",
                    f"Sicherheitsprüfung {snap.symbol} ({chain})",
                    f"Security check {snap.symbol} ({chain})",
                )
                report = await provider.security(address, snap.pair_address)
                verdict = check_security(report, self.rules)
                if not verdict.accepted:
                    await self._reject(chain, address, verdict, retry=verdict.code in RETRYABLE)
                    continue
                await repo.add_snapshot(self.db, snap)
                await repo.set_status(
                    self.db,
                    chain,
                    address,
                    repo.WATCH,
                    watch_until=now + timedelta(minutes=self.watch_minutes),
                )
                details = {
                    "holders": report.holder_count,
                    "top10_pct": report.top10_pct,
                    "buy_tax": report.buy_tax_pct,
                    "sell_tax": report.sell_tax_pct,
                    "sources": report.sources_ok,
                    "warnings": [f.en for f in report.flags if not f.critical],
                }
                await repo.add_analysis(
                    self.db,
                    chain,
                    address,
                    self.name,
                    "accepted",
                    "Alle Sicherheits- und Qualitätsprüfungen bestanden.",
                    "Passed all safety and quality checks.",
                    details=details,
                )
                self.bus.publish(
                    "token",
                    {
                        "chain": chain,
                        "address": address,
                        "verdict": "accepted",
                        "symbol": snap.symbol,
                    },
                )
                accepted += 1
                self.accepted_total += 1
                self.state.processed += 1
        await self.report("idle", "Wartet auf neue Token", "Waiting for new tokens")
        return accepted

    async def recheck_watched(self, snap: PairSnapshot) -> bool:
        """Re-validate a watched token. Returns False (and rejects) if it turned bad."""
        verdict = check_market(snap, self.rules, clock.now())
        if verdict.accepted:
            history = await repo.liquidity_history(
                self.db, snap.chain, snap.token_address, timedelta(hours=2)
            )
            verdict = check_liquidity_trend(history, snap.liquidity_usd, self.rules)
        if not verdict.accepted and verdict.code not in ("TOO_OLD",):
            await self._reject(snap.chain, snap.token_address, verdict)
            return False
        return True
