"""Finding 10: reads from other tasks must not see uncommitted data of an open transaction.

Before v1.1.0 API reads ran on the single write connection without the lock, so a
dashboard request in the middle of e.g. a fill transaction could see half-written state.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from database.db import Database


@pytest.fixture(params=["file", "memory"])
async def database(request: pytest.FixtureRequest, tmp_path: Path) -> AsyncIterator[Database]:
    db = Database(tmp_path / "iso.db" if request.param == "file" else ":memory:")
    await db.connect()
    yield db
    await db.close()


async def test_other_task_does_not_see_uncommitted_writes(database: Database) -> None:
    written = asyncio.Event()
    release = asyncio.Event()

    async def writer() -> None:
        async with database.transaction():
            await database.set_setting("half", "written")
            assert await database.get_setting("half") == "written"  # own writes are visible
            written.set()
            await release.wait()

    task = asyncio.create_task(writer())
    try:
        await written.wait()
        reader = asyncio.create_task(database.get_setting("half"))
        await asyncio.wait({reader}, timeout=0.3)  # asyncio.sleep is patched in tests
        if database.path == ":memory:":
            # No second connection possible: the read waits until the commit.
            assert not reader.done()
        else:
            # The read-only connection answers at once with the committed state.
            assert reader.done()
            assert reader.result() is None
    finally:
        release.set()
        await asyncio.wait_for(task, timeout=5)
    assert await reader == ("written" if database.path == ":memory:" else None)
    assert await database.get_setting("half") == "written"


async def test_rolled_back_writes_are_never_visible(database: Database) -> None:
    async def failing() -> None:
        async with database.transaction():
            await database.set_setting("ghost", "1")
            raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        await failing()
    assert await database.get_setting("ghost") is None


@pytest.fixture
async def file_db(tmp_path: Path) -> AsyncIterator[Database]:
    db = Database(tmp_path / "wait.db")
    await db.connect()
    yield db
    await db.close()


async def test_reads_see_committed_state_without_waiting(file_db: Database) -> None:
    db = file_db
    await db.set_setting("k", "old")
    inside = asyncio.Event()
    release = asyncio.Event()

    async def writer() -> None:
        async with db.transaction():
            await db.set_setting("k", "new")
            inside.set()
            await release.wait()

    task = asyncio.create_task(writer())
    try:
        await inside.wait()
        reader = asyncio.create_task(db.get_setting("k"))
        await asyncio.wait({reader}, timeout=0.3)  # asyncio.sleep is patched in tests
        assert reader.done()
        assert reader.result() == "old"
    finally:
        release.set()
        await asyncio.wait_for(task, timeout=5)
    assert await db.get_setting("k") == "new"
