"""Shared fixtures. Tests never touch the internet: every external API is mocked."""

from __future__ import annotations

import socket
from collections.abc import AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest

from core import clock
from core.config import Settings
from database.db import Database


@pytest.fixture(autouse=True)
def no_internet(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail loudly if any test tries to open a real network connection."""

    def guard(*args: object, **kwargs: object) -> None:
        raise RuntimeError("Tests must not use the internet – mock the API instead.")

    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)


@pytest.fixture(autouse=True)
def fast_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retries/backoff and the simulated fill latency should not slow tests down."""
    import asyncio

    real_sleep = asyncio.sleep

    async def quick(delay: float, result: object = None) -> object:
        return await real_sleep(0, result)

    monkeypatch.setattr("core.http.asyncio.sleep", quick)


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.current = start

    def __call__(self) -> datetime:
        return self.current

    def set(self, value: datetime) -> None:
        self.current = value


@pytest.fixture
def fake_clock() -> Iterator[FakeClock]:
    fc = FakeClock(datetime(2026, 11, 27, 10, 0, tzinfo=UTC))
    clock.set_clock(fc)
    yield fc
    clock.reset_clock()


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", fill_latency_s=0)


@pytest.fixture
async def db(settings: Settings) -> AsyncIterator[Database]:
    database = Database(settings.db_path)
    await database.connect()
    yield database
    await database.close()


@pytest.fixture
def real_sleep(monkeypatch: pytest.MonkeyPatch) -> None:
    """For tests that run on the virtual-time loop (bench.vtime): undo ``fast_sleep``."""
    import asyncio

    monkeypatch.setattr(asyncio, "sleep", asyncio.tasks.sleep)
