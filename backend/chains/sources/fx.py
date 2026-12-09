"""USD -> EUR exchange rate (ECB reference rates, no key needed).

Primary: Frankfurter API – https://frankfurter.dev, checked 2026-11-27:
``/v1/latest?base=USD&symbols=EUR`` returns
``{"amount":1.0,"base":"USD","date":"YYYY-MM-DD","rates":{"EUR":0.91}}``.

Fallback (v1.1.0): the ECB Data Portal itself – https://data.ecb.europa.eu/help/api/data,
checked 2026-12-09: ``/service/data/EXR/D.USD.EUR.SP00.A?lastNObservations=1&format=csvdata``
returns a CSV with ``TIME_PERIOD`` and ``OBS_VALUE`` (US dollars per 1 euro). No key, no
registration. Both publish the same ECB reference rate, so switching never changes the number.

The ECB publishes on working days, so a rate may legitimately be up to ~4 days old. The last
good rate is stored in the database (see ``Orchestrator``) and used again after a restart as
long as it is younger than ``fx_max_age_hours``.
"""

from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from core import clock
from core.http import SourceClient, SourceError
from core.money import D

FRANKFURTER_URL = "https://api.frankfurter.dev"
ECB_URL = "https://data-api.ecb.europa.eu"
ECB_PATH = "/service/data/EXR/D.USD.EUR.SP00.A"
MIN_RATE = Decimal("0.5")
MAX_RATE = Decimal("2")


def make_client() -> SourceClient:
    return SourceClient("frankfurter", FRANKFURTER_URL, per_minute=6, cache_ttl_s=3600)


def make_fallback_client() -> SourceClient:
    return SourceClient("ecb", ECB_URL, per_minute=6, cache_ttl_s=3600)


@dataclass(frozen=True)
class FxRate:
    usd_to_eur: Decimal
    rate_date: str
    fetched_at: datetime
    source: str = "frankfurter"

    def to_json(self) -> str:
        return json.dumps(
            {
                "usd_to_eur": str(self.usd_to_eur),
                "rate_date": self.rate_date,
                "fetched_at": clock.iso(self.fetched_at),
                "source": self.source,
            }
        )

    @staticmethod
    def from_json(text: str) -> FxRate | None:
        try:
            data = json.loads(text)
            return FxRate(
                D(data["usd_to_eur"]),
                str(data["rate_date"]),
                clock.parse_iso(str(data["fetched_at"])),
                str(data.get("source", "frankfurter")),
            )
        except (ValueError, KeyError, TypeError, InvalidOperation):
            return None


def plausible(value: Decimal) -> bool:
    return MIN_RATE < value < MAX_RATE


class FxService:
    """Keeps the last good rate. ``current()`` returns None when no fresh rate exists."""

    def __init__(
        self, client: SourceClient, max_age_hours: int, fallback: SourceClient | None = None
    ) -> None:
        self.client = client
        self.fallback = fallback
        self.max_age = timedelta(hours=max_age_hours)
        self.rate: FxRate | None = None

    async def refresh(self) -> FxRate:
        try:
            self.rate = await self._frankfurter()
        except SourceError:
            if self.fallback is None:
                raise
            try:
                self.rate = await self._ecb(self.fallback)
            except SourceError as exc:
                msg = f"primary and ECB fallback failed: {exc}"
                raise SourceError(self.client.name, msg) from exc
        return self.rate

    async def _frankfurter(self) -> FxRate:
        data = await self.client.get_json("/v1/latest", {"base": "USD", "symbols": "EUR"})
        try:
            value = D(data["rates"]["EUR"])
            rate_date = str(data["date"])
        except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
            raise SourceError(self.client.name, "unexpected response shape") from exc
        if not plausible(value):
            raise SourceError(self.client.name, f"implausible USD/EUR rate {value}")
        return FxRate(value, rate_date, clock.now(), "frankfurter")

    async def _ecb(self, client: SourceClient) -> FxRate:
        text = await client.get_text(ECB_PATH, {"lastNObservations": 1, "format": "csvdata"})
        try:
            rows = list(csv.DictReader(io.StringIO(text)))
            last = rows[-1]
            usd_per_eur = D(last["OBS_VALUE"])
            rate_date = str(last["TIME_PERIOD"])
            value = (Decimal(1) / usd_per_eur).quantize(Decimal("0.000001"))
        except (IndexError, KeyError, TypeError, ValueError, InvalidOperation, ZeroDivisionError):
            client.record_invalid("unexpected CSV shape")
            raise SourceError(client.name, "unexpected response shape") from None
        if not plausible(value):
            raise SourceError(client.name, f"implausible USD/EUR rate {value}")
        return FxRate(value, rate_date, clock.now(), "ecb")

    def restore(self, rate: FxRate | None) -> bool:
        """Use a stored rate after a restart if it is still fresh and plausible."""
        if rate is None or self.rate is not None or not plausible(rate.usd_to_eur):
            return False
        if clock.now() - rate.fetched_at > self.max_age:
            return False
        self.rate = rate
        return True

    def current(self) -> FxRate | None:
        if self.rate is None:
            return None
        if clock.now() - self.rate.fetched_at > self.max_age:
            return None
        return self.rate
