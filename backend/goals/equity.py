"""Equity curve for the cockpit chart (v1.1.0, fixes "chart starts at day 25").

v1.0.0 sent the *last* 1500 rows of ``performance`` (one row per ~5 min ≈ 5 days), so a
30-day chart silently began near the end and the drawdown was computed from that slice
only. Now the server selects the requested range, downsamples it to at most
``MAX_POINTS`` while keeping every bucket's minimum and maximum (a dip never disappears),
and computes the maximum drawdown from *all* rows. The ``performance`` table is never
trimmed.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any, Literal

from core import clock
from core.money import D
from database.db import Database
from trading.metrics import max_drawdown_pct

Range = Literal["1d", "7d", "30d", "all"]
RANGES: dict[str, timedelta | None] = {
    "1d": timedelta(days=1),
    "7d": timedelta(days=7),
    "30d": timedelta(days=30),
    "all": None,
}
MAX_POINTS = 600

Point = tuple[str, Decimal]


def downsample(points: list[Point], max_points: int = MAX_POINTS) -> list[Point]:
    """Min/max bucketing: at most ``max_points`` points, first and last kept, and the
    lowest and highest value of every bucket kept in time order."""
    if len(points) <= max_points:
        return points
    first, last = points[0], points[-1]
    inner = points[1:-1]
    buckets = max(1, (max_points - 2) // 2)
    size = len(inner) / buckets
    out: list[Point] = [first]
    for b in range(buckets):
        chunk = inner[int(b * size) : int((b + 1) * size)]
        if not chunk:
            continue
        lo = min(range(len(chunk)), key=lambda i: chunk[i][1])
        hi = max(range(len(chunk)), key=lambda i: chunk[i][1])
        for i in sorted({lo, hi}):
            out.append(chunk[i])
    out.append(last)
    return out


async def equity_series(db: Database, start_capital: Decimal, rng: Range) -> dict[str, Any]:
    rows = await db.fetchall("SELECT ts, equity_eur FROM performance ORDER BY id")
    full: list[Point] = [(r["ts"], D(r["equity_eur"])) for r in rows]
    span = RANGES[rng]
    if span is not None:
        since = clock.iso(clock.now() - span)
        selected = [p for p in full if p[0] >= since]
    else:
        selected = full
    points = downsample(selected)
    return {
        "range": rng,
        "start_capital_eur": str(start_capital),
        "points": [{"ts": ts, "equity_eur": str(v)} for ts, v in points],
        "total_points": len(selected),
        "first_ts": full[0][0] if full else None,
        # Drawdown always from the full history (incl. start capital), never from a slice.
        "max_drawdown_pct": str(
            max_drawdown_pct([start_capital, *(v for _, v in full)]).quantize(Decimal("0.01"))
        ),
        "range_drawdown_pct": str(
            max_drawdown_pct(v for _, v in selected).quantize(Decimal("0.01"))
        ),
    }
