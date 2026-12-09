"""Time helpers. The trading day is the calendar day in Europe/Berlin.

A replaceable clock makes midnight resets and the 30-day test phase testable.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

BERLIN = ZoneInfo("Europe/Berlin")

_now: Callable[[], datetime] = lambda: datetime.now(UTC)  # noqa: E731


def now() -> datetime:
    """Current time, timezone-aware UTC."""
    return _now()


def set_clock(fn: Callable[[], datetime]) -> None:
    """Tests only: replace the clock."""
    global _now
    _now = fn


def reset_clock() -> None:
    global _now
    _now = lambda: datetime.now(UTC)  # noqa: E731


# Monotonic seconds for rate limiters, caches and timers. Replaceable so the pipeline
# simulation (``bench/``) can run hours of virtual time in seconds.
_monotonic: Callable[[], float] = time.monotonic


def monotonic() -> float:
    return _monotonic()


def set_monotonic(fn: Callable[[], float]) -> None:
    """Simulation/tests only: replace the monotonic clock."""
    global _monotonic
    _monotonic = fn


def reset_monotonic() -> None:
    global _monotonic
    _monotonic = time.monotonic


async def sleep(seconds: float) -> None:
    """``asyncio.sleep`` behind one seam (virtual in the simulation, real in production)."""
    await asyncio.sleep(seconds)


def berlin_today(at: datetime | None = None) -> date:
    return (at or now()).astimezone(BERLIN).date()


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat()


def parse_iso(text: str) -> datetime:
    dt = datetime.fromisoformat(text)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt
