"""30-day test phase: start date, day counter and progress. Nothing switches afterwards –
the bot simply keeps running in paper mode."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from core import clock
from database.db import Database


@dataclass(frozen=True)
class Progress:
    started_at: datetime
    start_day: date
    day: int  # 1-based, keeps counting after day 30
    total_days: int
    finished: bool
    report_generated_at: str | None

    @property
    def percent(self) -> int:
        return min(
            100,
            round((min(self.day, self.total_days) - 1) / self.total_days * 100)
            if not self.finished
            else 100,
        )

    def as_dict(self) -> dict[str, object]:
        return {
            "started_at": clock.iso(self.started_at),
            "start_day": self.start_day.isoformat(),
            "day": self.day,
            "total_days": self.total_days,
            "finished": self.finished,
            "percent": self.percent,
            "report_generated_at": self.report_generated_at,
            "ends_at": clock.iso(self.started_at + timedelta(days=self.total_days)),
        }


async def ensure_started(db: Database) -> None:
    row = await db.fetchone("SELECT 1 FROM test_phase WHERE id = 1")
    if row is None:
        now = clock.now()
        await db.execute(
            "INSERT INTO test_phase(id, started_at, start_day) VALUES(1, ?, ?)",
            (clock.iso(now), clock.berlin_today(now).isoformat()),
        )


async def progress(db: Database, total_days: int) -> Progress:
    await ensure_started(db)
    row = await db.fetchone("SELECT * FROM test_phase WHERE id = 1")
    assert row is not None
    started = clock.parse_iso(row["started_at"])
    start_day = date.fromisoformat(row["start_day"])
    day = (clock.berlin_today() - start_day).days + 1
    finished = clock.now() >= started + timedelta(days=total_days)
    return Progress(started, start_day, day, total_days, finished, row["report_generated_at"])
