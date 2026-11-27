"""In-process publish/subscribe used to stream live events to WebSocket clients."""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

Event = dict[str, Any]


class EventBus:
    def __init__(self, max_queue: int = 500) -> None:
        self._subscribers: set[asyncio.Queue[Event]] = set()
        self._max_queue = max_queue

    def subscribe(self) -> asyncio.Queue[Event]:
        queue: asyncio.Queue[Event] = asyncio.Queue(maxsize=self._max_queue)
        self._subscribers.add(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[Event]) -> None:
        self._subscribers.discard(queue)

    def publish(self, kind: str, data: dict[str, Any]) -> None:
        event: Event = {"type": kind, "data": data}
        for queue in list(self._subscribers):
            if queue.full():
                # Slow client: drop its oldest event instead of blocking the bot.
                with contextlib.suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(event)

    @property
    def subscriber_count(self) -> int:
        return len(self._subscribers)


bus = EventBus()
