from __future__ import annotations

import pytest

from database.db import Database
from database.migrations import MIGRATIONS


async def test_migrations_create_all_tables(db: Database) -> None:
    rows = await db.fetchall("SELECT name FROM sqlite_master WHERE type='table'")
    names = {r["name"] for r in rows}
    required = {
        "tokens",
        "token_analyses",
        "trades",
        "positions",
        "agents",
        "strategies",
        "strategy_proposals",
        "performance",
        "fees",
        "logs",
        "risk_state",
        "daily_stats",
        "test_phase",
        "settings",
    }
    assert required <= names
    assert await db.schema_version() == len(MIGRATIONS)


async def test_wal_mode(db: Database) -> None:
    row = await db.fetchone("PRAGMA journal_mode")
    assert row is not None and str(row[0]).lower() == "wal"


async def test_migrate_is_idempotent(db: Database) -> None:
    await db.migrate()
    await db.migrate()
    assert await db.schema_version() == len(MIGRATIONS)


async def test_settings_roundtrip(db: Database) -> None:
    assert await db.get_setting("x") is None
    await db.set_setting("x", "1")
    await db.set_setting("x", "2")
    assert await db.get_setting("x") == "2"
    await db.delete_setting("x")
    assert await db.get_setting("x", "d") == "d"


async def test_transaction_rolls_back(db: Database) -> None:
    with pytest.raises(RuntimeError):
        async with db.transaction():
            await db.execute("INSERT INTO settings(key, value) VALUES('a', '1')")
            raise RuntimeError("boom")
    assert await db.get_setting("a") is None


async def test_chain_is_part_of_token_key(db: Database) -> None:
    sql = (
        "INSERT INTO tokens(chain, address, first_seen, updated_at) "
        "VALUES(?, ?, '2026-01-01', '2026-01-01')"
    )
    await db.execute(sql, ("ethereum", "0xabc"))
    await db.execute(sql, ("base", "0xabc"))  # same address, other chain: allowed
    with pytest.raises(Exception):  # noqa: B017 - sqlite IntegrityError
        await db.execute(sql, ("base", "0xabc"))


async def test_backup(db: Database, tmp_path: object) -> None:
    from pathlib import Path

    await db.set_setting("k", "v")
    target = Path(str(tmp_path)) / "b" / "backup.db"
    await db.backup_to(target)
    other = Database(target)
    await other.connect()
    assert await other.get_setting("k") == "v"
    await other.close()
