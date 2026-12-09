"""Small data-access helpers shared by agents and API (tokens, snapshots, analyses)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from chains.models import Candidate, PairSnapshot
from core import clock
from core.money import D
from database.db import Database, Row

# Token status values
NEW = "new"  # found by SCOUT, waiting for FILTER
WATCH = "watch"  # passed FILTER, ANALYST watches it for an entry signal
REJECTED = "rejected"  # excluded by FILTER (reason stored)
RETRY = "retry"  # could not be checked (data missing) – may be re-checked later
EXPIRED = "expired"  # watched long enough without signal
TRADED = "traded"  # a position was opened


async def known_token(db: Database, chain: str, address: str) -> Row | None:
    return await db.fetchone(
        "SELECT * FROM tokens WHERE chain = ? AND address = ?", (chain, address)
    )


async def insert_candidate(db: Database, c: Candidate) -> bool:
    """Insert a newly found token. Returns False if it was already known.

    A known token that is waiting for a planned re-check (``retry``) is only put back into
    the queue when its re-check is due; an expired one after 30 minutes.
    """
    now_dt = clock.now()
    now = clock.iso(now_dt)
    row = await known_token(db, c.chain, c.address)
    if row is not None:
        if row["status"] == RETRY:
            due = row["retry_at"] or clock.iso(clock.parse_iso(row["updated_at"]) + REQUEUE_LEGACY)
            retry_ok = due <= now
        else:
            retry_ok = row["status"] == EXPIRED and row["updated_at"] < clock.iso(
                now_dt - timedelta(minutes=30)
            )
        if not retry_ok:
            return False
        await db.execute(
            "UPDATE tokens SET status = ?, updated_at = ?, source = ? "
            "WHERE chain = ? AND address = ?",
            (NEW, now, c.source, c.chain, c.address),
        )
        return True
    await db.execute(
        "INSERT INTO tokens(chain, address, symbol, pair_address, source, status, price_usd, "
        "first_seen, updated_at) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            c.chain,
            c.address,
            c.symbol,
            c.pool_address,
            c.source,
            NEW,
            str(c.reference_price_usd) if c.reference_price_usd else None,
            now,
            now,
        ),
    )
    return True


async def pending_tokens(db: Database, per_chain: int) -> list[Row]:
    """Fair FILTER queue: oldest *due* token first, chains interleaved round-robin.

    "Due" = never checked (``retry_at`` empty) or the planned re-check time has passed.
    Ordering by the time a token became due means re-checked tokens can never be pushed
    back by a flood of fresh ones (v1.0.0 took the newest 60, which starved them).
    """
    now = clock.iso(clock.now())
    chains = await db.fetchall("SELECT DISTINCT chain FROM tokens WHERE status = ?", (NEW,))
    queues: list[list[Row]] = []
    for row in chains:
        queues.append(
            await db.fetchall(
                "SELECT * FROM tokens WHERE status = ? AND chain = ? "
                "AND (retry_at IS NULL OR retry_at <= ?) "
                "ORDER BY COALESCE(retry_at, updated_at) ASC LIMIT ?",
                (NEW, row["chain"], now, per_chain),
            )
        )
    out: list[Row] = []
    for i in range(max((len(q) for q in queues), default=0)):
        out.extend(q[i] for q in queues if i < len(q))
    return out


async def expire_stale_new(db: Database, older_than: timedelta) -> int:
    cutoff = clock.iso(clock.now() - older_than)
    rows = await db.fetchall(
        "SELECT chain, address FROM tokens WHERE status = ? AND updated_at < ?", (NEW, cutoff)
    )
    await db.execute(
        "UPDATE tokens SET status = ?, updated_at = ? WHERE status = ? AND updated_at < ?",
        (EXPIRED, clock.iso(clock.now()), NEW, cutoff),
    )
    return len(rows)


# Tokens that were set to "retry" by v1.0.0 have no planned time: treat them as due 15
# minutes after their last update (the old fixed interval).
REQUEUE_LEGACY = timedelta(minutes=15)


async def requeue_due(db: Database, max_age: timedelta) -> int:
    """Put tokens whose planned re-check is due back into the FILTER queue.

    Only non-critical reasons are ever planned for a re-check (too new, too little
    volume …); tokens with security problems stay rejected forever. Tokens first seen
    longer than ``max_age`` ago are not re-checked any more.
    """
    now = clock.now()
    legacy_due = clock.iso(now - REQUEUE_LEGACY)
    rows = await db.fetchall(
        "SELECT chain, address FROM tokens WHERE status = ? AND first_seen > ? AND "
        "((retry_at IS NOT NULL AND retry_at <= ?) OR (retry_at IS NULL AND updated_at < ?))",
        (RETRY, clock.iso(now - max_age), clock.iso(now), legacy_due),
    )
    if rows:
        await db.executemany(
            "UPDATE tokens SET status = ?, updated_at = ? WHERE chain = ? AND address = ?",
            [(NEW, clock.iso(now), r["chain"], r["address"]) for r in rows],
        )
    return len(rows)


async def schedule_retry(
    db: Database,
    chain: str,
    address: str,
    retry_at: datetime,
    *,
    reject_code: str,
    reason_de: str,
    reason_en: str,
) -> None:
    """ "Not ready yet": re-check at a planned time instead of a fixed interval."""
    await db.execute(
        "UPDATE tokens SET status = ?, reject_code = ?, reject_reason_de = ?, "
        "reject_reason_en = ?, retry_at = ?, retry_count = retry_count + 1, updated_at = ? "
        "WHERE chain = ? AND address = ?",
        (
            RETRY,
            reject_code,
            reason_de,
            reason_en,
            clock.iso(retry_at),
            clock.iso(clock.now()),
            chain,
            address,
        ),
    )


async def defer(db: Database, chain: str, address: str, until: datetime) -> None:
    """Keep a token in the queue but skip it until ``until`` (e.g. not indexed yet)."""
    await db.execute(
        "UPDATE tokens SET retry_at = ? WHERE chain = ? AND address = ? AND status = ?",
        (clock.iso(until), chain, address, NEW),
    )


async def set_status(
    db: Database,
    chain: str,
    address: str,
    status: str,
    *,
    reject_code: str | None = None,
    reason_de: str | None = None,
    reason_en: str | None = None,
    watch_until: datetime | None = None,
    score: int | None = None,
) -> None:
    await db.execute(
        "UPDATE tokens SET status = ?, reject_code = ?, reject_reason_de = ?, "
        "reject_reason_en = ?, watch_until = COALESCE(?, watch_until), "
        "score = COALESCE(?, score), updated_at = ? WHERE chain = ? AND address = ?",
        (
            status,
            reject_code,
            reason_de,
            reason_en,
            clock.iso(watch_until) if watch_until else None,
            score,
            clock.iso(clock.now()),
            chain,
            address,
        ),
    )


async def update_market(db: Database, snap: PairSnapshot) -> None:
    await db.execute(_MARKET_SQL, _market_params(snap))


def _market_params(snap: PairSnapshot) -> tuple[Any, ...]:
    return (
        snap.symbol,
        snap.name,
        snap.pair_address,
        snap.dex_id,
        str(snap.price_usd),
        str(snap.liquidity_usd),
        clock.iso(snap.pair_created_at) if snap.pair_created_at else None,
        snap.chain,
        snap.token_address,
    )


_MARKET_SQL = (
    "UPDATE tokens SET symbol = ?, name = ?, pair_address = ?, dex_id = ?, price_usd = ?, "
    "liquidity_usd = ?, pair_created_at = ? WHERE chain = ? AND address = ?"
)
_SNAPSHOT_SQL = (
    "INSERT INTO snapshots(chain, address, ts, price_usd, liquidity_usd, volume_m5, "
    "volume_h1) VALUES(?, ?, ?, ?, ?, ?, ?)"
)


def _snapshot_params(snap: PairSnapshot) -> tuple[Any, ...]:
    return (
        snap.chain,
        snap.token_address,
        clock.iso(snap.fetched_at),
        str(snap.price_usd),
        str(snap.liquidity_usd),
        str(snap.volume_m5),
        str(snap.volume_h1),
    )


async def record_market(db: Database, snaps: list[PairSnapshot]) -> None:
    """Snapshots + market columns for many tokens in ONE transaction (one commit)."""
    if not snaps:
        return
    async with db.transaction():
        await db.executemany(_SNAPSHOT_SQL, [_snapshot_params(s) for s in snaps])
        await db.executemany(_MARKET_SQL, [_market_params(s) for s in snaps])


async def update_markets(db: Database, snaps: list[PairSnapshot]) -> None:
    if snaps:
        await db.executemany(_MARKET_SQL, [_market_params(s) for s in snaps])


async def watched_tokens(db: Database) -> list[Row]:
    return await db.fetchall(
        "SELECT * FROM tokens WHERE status = ? ORDER BY watch_until DESC", (WATCH,)
    )


async def add_snapshot(db: Database, snap: PairSnapshot) -> None:
    await db.execute(_SNAPSHOT_SQL, _snapshot_params(snap))


async def liquidity_history(
    db: Database, chain: str, address: str, since: timedelta
) -> list[tuple[datetime, Decimal]]:
    rows = await db.fetchall(
        "SELECT ts, liquidity_usd FROM snapshots WHERE chain = ? AND address = ? AND ts >= ? "
        "ORDER BY ts",
        (chain, address, clock.iso(clock.now() - since)),
    )
    return [(clock.parse_iso(r["ts"]), D(r["liquidity_usd"])) for r in rows]


async def add_analysis(
    db: Database,
    chain: str,
    address: str,
    agent: str,
    verdict: str,
    reason_de: str,
    reason_en: str,
    score: int | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    await db.execute(
        "INSERT INTO token_analyses(chain, address, ts, agent, verdict, score, reason_de, "
        "reason_en, details) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            chain,
            address,
            clock.iso(clock.now()),
            agent,
            verdict,
            score,
            reason_de,
            reason_en,
            json.dumps(details or {}, default=str),
        ),
    )
