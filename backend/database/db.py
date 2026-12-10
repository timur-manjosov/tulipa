"""Thin async SQLite wrapper (WAL mode, serialized writes, isolated reads).

One write connection with a lock avoids "database is locked" surprises.
``transaction()`` groups writes atomically – e.g. a fill, its fees and the cash update
are committed together or not at all.

Reads (v1.1.0, finding 10): a task inside its own transaction reads on the write
connection and sees its own changes. Every other read uses a second, read-only
connection, so it only ever sees committed data and never waits for a long
transaction (WAL allows concurrent readers). An in-memory database cannot have a
second connection; there, reads outside a transaction wait for the lock instead.
"""

from __future__ import annotations

import asyncio
import sqlite3
from collections.abc import AsyncGenerator, Iterable, Sequence
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

import aiosqlite

from database.migrations import MIGRATIONS

Row = sqlite3.Row
Params = Sequence[Any] | dict[str, Any]


class Database:
    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        # Read-only URI for the second (reader) connection; computed here, not in async code.
        self._reader_uri = ""
        if self.path != ":memory:":
            self._reader_uri = Path(self.path).absolute().as_uri() + "?mode=ro"
        self._conn: aiosqlite.Connection | None = None
        self._reader: aiosqlite.Connection | None = None
        self._lock = asyncio.Lock()
        # Per-task flag: only the task that opened the transaction joins it.
        self._in_tx_var: ContextVar[bool] = ContextVar(f"in_tx_{id(self)}", default=False)

    async def connect(self) -> None:
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        conn = await aiosqlite.connect(self.path)
        conn.row_factory = sqlite3.Row
        await conn.execute("PRAGMA journal_mode=WAL")
        await conn.execute("PRAGMA foreign_keys=ON")
        await conn.execute("PRAGMA busy_timeout=5000")
        await conn.execute("PRAGMA synchronous=NORMAL")
        self._conn = conn
        await self.migrate()
        if self.path != ":memory:":
            reader = await aiosqlite.connect(self._reader_uri, uri=True)
            reader.row_factory = sqlite3.Row
            await reader.execute("PRAGMA busy_timeout=5000")
            self._reader = reader

    async def close(self) -> None:
        if self._reader is not None:
            await self._reader.close()
            self._reader = None
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("database not connected")
        return self._conn

    async def migrate(self) -> int:
        cur = await self.conn.execute("PRAGMA user_version")
        row = await cur.fetchone()
        current = int(row[0]) if row else 0
        for index, script in enumerate(MIGRATIONS, start=1):
            if index <= current:
                continue
            await self.conn.executescript(
                f"BEGIN;\n{script}\nPRAGMA user_version={index};\nCOMMIT;"
            )
        return len(MIGRATIONS)

    async def schema_version(self) -> int:
        row = await self.fetchone("PRAGMA user_version")
        return int(row[0]) if row else 0

    @asynccontextmanager
    async def transaction(self) -> AsyncGenerator[None]:
        async with self._lock:
            token = self._in_tx_var.set(True)
            await self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield
            except BaseException:
                await self.conn.rollback()
                raise
            else:
                await self.conn.commit()
            finally:
                self._in_tx_var.reset(token)

    async def execute(self, sql: str, params: Params = ()) -> int:
        """Run a write. Inside ``transaction()`` it joins it, otherwise autocommits.

        Returns ``lastrowid``.
        """
        if self._in_tx_var.get():
            cur = await self.conn.execute(sql, params)
            return cur.lastrowid or 0
        async with self._lock:
            cur = await self.conn.execute(sql, params)
            await self.conn.commit()
            return cur.lastrowid or 0

    async def executemany(self, sql: str, rows: Iterable[Params]) -> None:
        if self._in_tx_var.get():
            await self.conn.executemany(sql, rows)
            return
        async with self._lock:
            await self.conn.executemany(sql, rows)
            await self.conn.commit()

    async def fetchall(self, sql: str, params: Params = ()) -> list[Row]:
        if self._in_tx_var.get():
            return list(await (await self.conn.execute(sql, params)).fetchall())
        if self._reader is not None:
            return list(await (await self._reader.execute(sql, params)).fetchall())
        async with self._lock:
            return list(await (await self.conn.execute(sql, params)).fetchall())

    async def fetchone(self, sql: str, params: Params = ()) -> Row | None:
        row: Row | None
        if self._in_tx_var.get():
            row = await (await self.conn.execute(sql, params)).fetchone()
        elif self._reader is not None:
            row = await (await self._reader.execute(sql, params)).fetchone()
        else:
            async with self._lock:
                row = await (await self.conn.execute(sql, params)).fetchone()
        return row

    async def get_setting(self, key: str, default: str | None = None) -> str | None:
        row = await self.fetchone("SELECT value FROM settings WHERE key = ?", (key,))
        return str(row["value"]) if row else default

    async def set_setting(self, key: str, value: str) -> None:
        await self.execute(
            "INSERT INTO settings(key, value) VALUES(?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )

    async def delete_setting(self, key: str) -> None:
        await self.execute("DELETE FROM settings WHERE key = ?", (key,))

    async def backup_to(self, target: Path) -> None:
        """Consistent online backup using SQLite's backup API."""
        target.parent.mkdir(parents=True, exist_ok=True)
        async with self._lock:
            dest = await aiosqlite.connect(str(target))
            try:
                await self.conn.backup(dest)
            finally:
                await dest.close()
