"""USD -> EUR exchange rate from the Frankfurter API (ECB reference rates, no key).

https://frankfurter.dev – checked 2026-11-27: ``/v1/latest?base=USD&symbols=EUR`` returns
``{"amount":1.0,"base":"USD","date":"YYYY-MM-DD","rates":{"EUR":0.91}}``.
The ECB publishes on working days, so a rate may legitimately be up to ~4 days old.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal

from core import clock
from core.http import SourceClient, SourceError
from core.money import D

FRANKFURTER_URL = "https://api.frankfurter.dev"


def make_client() -> SourceClient:
    return SourceClient("frankfurter", FRANKFURTER_URL, per_minute=6, cache_ttl_s=3600)


@dataclass(frozen=True)
class FxRate:
    usd_to_eur: Decimal
    rate_date: str
    fetched_at: datetime


class FxService:
    """Keeps the last good rate. ``current()`` returns None when no fresh rate exists."""

    def __init__(self, client: SourceClient, max_age_hours: int) -> None:
        self.client = client
        self.max_age = timedelta(hours=max_age_hours)
        self.rate: FxRate | None = None

    async def refresh(self) -> FxRate:
        data = await self.client.get_json("/v1/latest", {"base": "USD", "symbols": "EUR"})
        try:
            value = D(data["rates"]["EUR"])
            rate_date = str(data["date"])
        except (KeyError, TypeError, ValueError) as exc:
            raise SourceError(self.client.name, "unexpected response shape") from exc
        if not (Decimal("0.5") < value < Decimal("2")):
            raise SourceError(self.client.name, f"implausible USD/EUR rate {value}")
        self.rate = FxRate(value, rate_date, clock.now())
        return self.rate

    def current(self) -> FxRate | None:
        if self.rate is None:
            return None
        if clock.now() - self.rate.fetched_at > self.max_age:
            return None
        return self.rate
