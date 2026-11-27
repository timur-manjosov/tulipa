"""Common agent plumbing: status + current task, persisted and streamed to the dashboard.

The "AI agents" are deterministic, rule-based Python modules – no LLM is used, so
nothing costs money and every decision can be explained.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from core import clock
from core.events import EventBus
from database.db import Database

Status = Literal["idle", "working", "waiting", "error", "stopped"]

AGENT_NAMES = ("SCOUT", "FILTER", "ANALYST", "EXECUTOR", "RISK", "LOGGER")


@dataclass
class AgentState:
    name: str
    status: Status = "idle"
    task_de: str = "Startet …"
    task_en: str = "Starting …"
    processed: int = 0
    last_error: str | None = None


class Agent:
    name: str = "AGENT"

    def __init__(self, db: Database, bus: EventBus) -> None:
        self.db = db
        self.bus = bus
        self.state = AgentState(self.name)

    async def report(
        self, status: Status, task_de: str, task_en: str, *, error: str | None = None
    ) -> None:
        """Persist and broadcast what this agent is doing right now."""
        self.state.status = status
        self.state.task_de = task_de
        self.state.task_en = task_en
        if error is not None:
            self.state.last_error = error
        now = clock.iso(clock.now())
        await self.db.execute(
            "INSERT INTO agents(name, status, task_de, task_en, processed, last_error, "
            "updated_at) VALUES(?, ?, ?, ?, ?, ?, ?) ON CONFLICT(name) DO UPDATE SET "
            "status = excluded.status, task_de = excluded.task_de, task_en = excluded.task_en, "
            "processed = excluded.processed, last_error = excluded.last_error, "
            "updated_at = excluded.updated_at",
            (
                self.name,
                status,
                task_de,
                task_en,
                self.state.processed,
                self.state.last_error,
                now,
            ),
        )
        self.bus.publish(
            "agent",
            {
                "name": self.name,
                "status": status,
                "task": {"de": task_de, "en": task_en},
                "processed": self.state.processed,
                "updated_at": now,
            },
        )
