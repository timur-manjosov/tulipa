"""Pipeline numbers for the cockpit ("Trichter" / funnel), read from existing tables only.

Nothing here is stored separately: every number is derived from ``tokens``,
``token_analyses`` and ``trades`` (indexes added in migration 2), so the funnel is
correct after a restart and needs no extra bookkeeping.

Funnel stages per window (1 h and 24 h):

* ``found``    – tokens SCOUT saw for the first time in the window
* ``checked``  – different tokens FILTER finished a check for (accepted or rejected)
* ``watched``  – different tokens that passed FILTER and went on the watchlist
* ``blocked``  – entry signals the Risk Manager refused
* ``bought``   – paper buys

``checks`` counts every FILTER check including planned re-checks (throughput).
"""

from __future__ import annotations

import statistics
from datetime import datetime, timedelta
from typing import Any

from core import clock
from database.db import Database

WINDOWS: dict[str, timedelta] = {"1h": timedelta(hours=1), "24h": timedelta(hours=24)}
TOP_REASONS = 5
MAX_ROWS = 5000  # upper bound for wait-time samples per window

# Short plain-language labels for FILTER reasons (details of a single token stay in the
# token list). Unknown codes (security flags) fall back to their latest stored text.
REASON_LABELS: dict[str, tuple[str, str]] = {
    "TOO_NEW": ("Noch zu jung – wird später erneut geprüft", "Too new – checked again later"),
    "TOO_OLD": ("Zu alt für die Strategie", "Too old for the strategy"),
    "LOW_LIQUIDITY": ("Zu wenig Liquidität", "Not enough liquidity"),
    "LOW_VOLUME": ("Zu wenig Handelsvolumen", "Not enough trading volume"),
    "INCOMPLETE_DATA": ("Marktdaten unvollständig", "Market data incomplete"),
    "UNKNOWN_AGE": ("Alter des Handelspaars unbekannt", "Pair age unknown"),
    "SUSPICIOUS_VOLUME": ("Verdächtiges Handelsvolumen", "Suspicious trading volume"),
    "PUMP_PATTERN": ("Kurs schon stark gestiegen (Pump)", "Price already pumped"),
    "DUMP_PATTERN": ("Kurs stark gefallen (Dump)", "Price dumped"),
    "NO_SELLS": ("Niemand verkauft – mögliche Falle", "Nobody sells – possible trap"),
    "LIQUIDITY_DRAIN": ("Liquidität wird abgezogen", "Liquidity being pulled"),
    "SECURITY_UNAVAILABLE": (
        "Sicherheitsprüfung gerade nicht möglich",
        "Security check not possible right now",
    ),
    "FEW_HOLDERS": ("Zu wenige Holder", "Too few holders"),
    "CONCENTRATED": ("Zu wenige Wallets halten zu viel", "Too few wallets hold too much"),
}


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 1) if values else None


def _p90(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return round(ordered[min(len(ordered) - 1, int(len(ordered) * 0.9))], 1)


def _seconds(later: str, earlier: str) -> float:
    return max(0.0, (clock.parse_iso(later) - clock.parse_iso(earlier)).total_seconds())


async def _window(db: Database, since: datetime, hours: float) -> dict[str, Any]:
    s = clock.iso(since)
    found = await db.fetchone("SELECT COUNT(*) AS n FROM tokens WHERE first_seen >= ?", (s,))
    filter_rows = await db.fetchone(
        "SELECT COUNT(*) AS checks, "
        "COUNT(DISTINCT chain || ':' || address) AS checked, "
        "COUNT(DISTINCT CASE WHEN verdict = 'accepted' THEN chain || ':' || address END) "
        "AS watched FROM token_analyses WHERE agent = 'FILTER' AND ts >= ?",
        (s,),
    )
    blocked = await db.fetchone(
        "SELECT COUNT(*) AS n FROM token_analyses WHERE agent = 'RISK' AND ts >= ?", (s,)
    )
    bought = await db.fetchone(
        "SELECT COUNT(*) AS n FROM trades WHERE side = 'buy' AND ts >= ?", (s,)
    )
    # Wait from "first seen" to the first finished check / to being watched.
    waits = await db.fetchall(
        "SELECT t.first_seen AS seen, MIN(a.ts) AS first_check, "
        "MIN(CASE WHEN a.verdict = 'accepted' THEN a.ts END) AS watched_at "
        "FROM tokens t JOIN token_analyses a "
        "ON a.chain = t.chain AND a.address = t.address AND a.agent = 'FILTER' "
        "WHERE t.first_seen >= ? GROUP BY t.chain, t.address LIMIT ?",
        (s, MAX_ROWS),
    )
    to_check = [_seconds(r["first_check"], r["seen"]) for r in waits]
    to_watch = [_seconds(r["watched_at"], r["seen"]) for r in waits if r["watched_at"]]
    reasons = await db.fetchall(
        "SELECT json_extract(details, '$.code') AS code, COUNT(*) AS n, "
        "MAX(id) AS last_id FROM token_analyses "
        "WHERE agent = 'FILTER' AND verdict = 'rejected' AND ts >= ? "
        "GROUP BY code ORDER BY n DESC, code LIMIT ?",
        (s, TOP_REASONS),
    )
    top: list[dict[str, Any]] = []
    for r in reasons:
        code = r["code"] or "UNKNOWN"
        label = REASON_LABELS.get(code)
        if label is None:
            last = await db.fetchone(
                "SELECT reason_de, reason_en FROM token_analyses WHERE id = ?", (r["last_id"],)
            )
            label = (last["reason_de"], last["reason_en"]) if last else (code, code)
        top.append({"code": code, "count": r["n"], "label": {"de": label[0], "en": label[1]}})
    checks = int(filter_rows["checks"]) if filter_rows else 0
    return {
        "funnel": {
            "found": int(found["n"]) if found else 0,
            "checked": int(filter_rows["checked"]) if filter_rows else 0,
            "watched": int(filter_rows["watched"]) if filter_rows else 0,
            "blocked": int(blocked["n"]) if blocked else 0,
            "bought": int(bought["n"]) if bought else 0,
        },
        "checks": checks,
        "checks_per_hour": round(checks / hours, 1),
        "found_per_hour": round((int(found["n"]) if found else 0) / hours, 1),
        "wait_to_check_s": {"median": _median(to_check), "p90": _p90(to_check)},
        "wait_to_watch_s": {"median": _median(to_watch), "p90": _p90(to_watch)},
        "top_rejections": top,
    }


async def queue(db: Database) -> dict[str, int]:
    """What is waiting right now."""
    now = clock.iso(clock.now())
    rows = await db.fetchall(
        "SELECT status, "
        "SUM(CASE WHEN retry_at IS NULL OR retry_at <= ? THEN 1 ELSE 0 END) AS due, "
        "COUNT(*) AS n FROM tokens WHERE status IN ('new', 'retry', 'watch') GROUP BY status",
        (now,),
    )
    by = {r["status"]: r for r in rows}
    new, retry, watch = by.get("new"), by.get("retry"), by.get("watch")
    return {
        "waiting": int(new["due"] or 0) if new else 0,
        "scheduled": (int(new["n"]) - int(new["due"] or 0) if new else 0)
        + (int(retry["n"]) if retry else 0),
        "watching": int(watch["n"]) if watch else 0,
    }


async def pipeline_stats(db: Database) -> dict[str, Any]:
    now = clock.now()
    windows = {
        key: await _window(db, now - span, span.total_seconds() / 3600)
        for key, span in WINDOWS.items()
    }
    return {"generated_at": clock.iso(now), "windows": windows, "queue": await queue(db)}
