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
    """Insert a newly found token. Returns False if it was already known."""
    now = clock.iso(clock.now())
    row = await known_token(db, c.chain, c.address)
    if row is not None:
        retry_ok = row["status"] in (RETRY, EXPIRED) and row["updated_at"] < clock.iso(
            clock.now() - timedelta(minutes=30)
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


async def pending_tokens(db: Database, limit: int) -> list[Row]:
    return await db.fetchall(
        "SELECT * FROM tokens WHERE status = ? ORDER BY first_seen DESC LIMIT ?", (NEW, limit)
    )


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


async def requeue_retries(db: Database, after: timedelta, max_age: timedelta) -> int:
    """Put tokens that were 'not yet ready' back into the FILTER queue.

    Only non-critical reasons are retried (too new, too little volume …); tokens with
    security problems stay rejected forever.
    """
    now = clock.now()
    rows = await db.fetchall(
        "SELECT chain, address FROM tokens WHERE status = ? AND updated_at < ? AND first_seen > ?",
        (RETRY, clock.iso(now - after), clock.iso(now - max_age)),
    )
    for row in rows:
        await db.execute(
            "UPDATE tokens SET status = ?, updated_at = ? WHERE chain = ? AND address = ?",
            (NEW, clock.iso(now), row["chain"], row["address"]),
        )
    return len(rows)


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
    await db.execute(
        "UPDATE tokens SET symbol = ?, name = ?, pair_address = ?, dex_id = ?, price_usd = ?, "
        "liquidity_usd = ?, pair_created_at = ? WHERE chain = ? AND address = ?",
        (
            snap.symbol,
            snap.name,
            snap.pair_address,
            snap.dex_id,
            str(snap.price_usd),
            str(snap.liquidity_usd),
            clock.iso(snap.pair_created_at) if snap.pair_created_at else None,
            snap.chain,
            snap.token_address,
        ),
    )


async def watched_tokens(db: Database) -> list[Row]:
    return await db.fetchall(
        "SELECT * FROM tokens WHERE status = ? ORDER BY watch_until DESC", (WATCH,)
    )


async def add_snapshot(db: Database, snap: PairSnapshot) -> None:
    await db.execute(
        "INSERT INTO snapshots(chain, address, ts, price_usd, liquidity_usd, volume_m5, "
        "volume_h1) VALUES(?, ?, ?, ?, ?, ?, ?)",
        (
            snap.chain,
            snap.token_address,
            clock.iso(snap.fetched_at),
            str(snap.price_usd),
            str(snap.liquidity_usd),
            str(snap.volume_m5),
            str(snap.volume_h1),
        ),
    )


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
