"""Virtual time for asyncio: hours of simulated bot activity in seconds of real time.

How it works: a ``SelectorEventLoop`` whose ``time()`` is a virtual counter. Whenever the
loop would block waiting for the next timer, the selector *jumps* the virtual clock to that
timer instead of sleeping. Real I/O still happens (the self-pipe used by worker threads);
while a database call is running in aiosqlite's worker thread the loop waits for real and
the virtual clock stands still, so database work costs no virtual time. That makes the
simulation deterministic for a given random seed.
"""

from __future__ import annotations

import asyncio
import contextlib
import selectors
from collections.abc import Awaitable, Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any

import aiosqlite

from core import clock

# Number of aiosqlite calls currently executing in a worker thread.
_inflight = 0


class _VirtualSelector(selectors.BaseSelector):
    def __init__(self, loop_ref: Callable[[], VirtualTimeLoop]) -> None:
        self._real = selectors.DefaultSelector()
        self._loop_ref = loop_ref

    # --- delegate registration -------------------------------------------------
    def register(self, fileobj: Any, events: int, data: Any = None) -> selectors.SelectorKey:
        return self._real.register(fileobj, events, data)

    def unregister(self, fileobj: Any) -> selectors.SelectorKey:
        return self._real.unregister(fileobj)

    def modify(self, fileobj: Any, events: int, data: Any = None) -> selectors.SelectorKey:
        return self._real.modify(fileobj, events, data)

    def get_map(self) -> Any:
        return self._real.get_map()

    def close(self) -> None:
        self._real.close()

    def select(self, timeout: float | None = None) -> list[tuple[selectors.SelectorKey, int]]:
        ready = self._real.select(0)
        if ready or timeout == 0:
            return ready
        if _inflight > 0:
            # A database call runs in a real thread: wait for it in real time.
            return self._real.select(5.0 if timeout is None else min(timeout, 5.0) or 5.0)
        if timeout is None:
            return self._real.select(0.05)
        self._loop_ref().advance(timeout)
        return []


class VirtualTimeLoop(asyncio.SelectorEventLoop):
    def __init__(self) -> None:
        self._vt = 0.0
        super().__init__(_VirtualSelector(lambda: self))

    def time(self) -> float:
        return self._vt

    def advance(self, seconds: float) -> None:
        self._vt += max(0.0, seconds)


# Every aiosqlite entry point that waits for its worker thread. ``_connect`` and ``close``
# do not go through ``_execute``; without them, opening a connection (e.g. the backup
# target or the read-only connection) let the virtual clock jump ahead by a timer
# interval, depending on how fast the real thread happened to be (CI failure, D32).
_TRACKED = ("_execute", "_connect", "close")


@contextlib.contextmanager
def _patched_aiosqlite() -> Iterator[None]:
    originals = {name: getattr(aiosqlite.Connection, name) for name in _TRACKED}

    def tracked(original: Any) -> Any:
        async def wrapper(self: aiosqlite.Connection, *args: Any, **kwargs: Any) -> Any:
            global _inflight
            _inflight += 1
            try:
                return await original(self, *args, **kwargs)
            finally:
                _inflight -= 1

        return wrapper

    for name, original in originals.items():
        setattr(aiosqlite.Connection, name, tracked(original))
    try:
        yield
    finally:
        for name, original in originals.items():
            setattr(aiosqlite.Connection, name, original)


EPOCH = datetime(2026, 12, 1, 9, 0, tzinfo=UTC)


def run[T](main: Callable[[], Awaitable[T]], epoch: datetime = EPOCH) -> T:
    """Run ``main()`` on a virtual-time loop; wall clock and monotonic clock follow it."""
    loop = VirtualTimeLoop()
    clock.set_clock(lambda: epoch + timedelta(seconds=loop.time()))
    clock.set_monotonic(loop.time)
    try:
        with _patched_aiosqlite():
            return loop.run_until_complete(main())
    finally:
        clock.reset_clock()
        clock.reset_monotonic()
        loop.close()
