"""LOGGER agent: writes every event to SQLite, streams it live, and keeps data tidy.

* Logs (and other short-lived diagnostics) older than ``log_retention_days`` are deleted.
  Trades, positions and reports are **never** deleted.
* A database backup is made once per day; the newest ``backup_keep`` automatic backups are
  kept.
"""

from __future__ import annotations

import logging
import shutil
from datetime import timedelta
from pathlib import Path
from typing import Any, Literal

from agents.base import Agent
from core import clock
from core.config import Settings
from core.errors import BACKUP_FAILED, DISK_LOW, entry
from core.events import EventBus
from core.warnings import WarningCenter
from database.db import Database

Level = Literal["info", "warning", "error", "trade", "decision"]

log = logging.getLogger("tulipa")

MIN_FREE_BYTES = 1_000_000_000  # 1 GB
MIN_FREE_RATIO = 0.05


class LoggerAgent(Agent):
    name = "LOGGER"

    def __init__(
        self, db: Database, bus: EventBus, settings: Settings, warnings: WarningCenter
    ) -> None:
        super().__init__(db, bus)
        self.settings = settings
        self.warnings = warnings

    async def log(
        self,
        level: Level,
        agent: str,
        message_de: str,
        message_en: str,
        *,
        code: str | None = None,
        details: str | None = None,
        chain: str | None = None,
        address: str | None = None,
    ) -> None:
        ts = clock.iso(clock.now())
        # Same code in container logs, dashboard and README FAQ.
        log.log(
            logging.WARNING if level in ("warning", "error") else logging.INFO,
            "[%s]%s %s%s",
            agent,
            f" {code}" if code else "",
            message_en,
            f" ({details})" if details else "",
        )
        row_id = await self.db.execute(
            "INSERT INTO logs(ts, level, agent, code, message_de, message_en, details, chain, "
            "address) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (ts, level, agent, code, message_de, message_en, details, chain, address),
        )
        self.state.processed += 1
        self.bus.publish(
            "log",
            {
                "id": row_id,
                "ts": ts,
                "level": level,
                "agent": agent,
                "code": code,
                "message": {"de": message_de, "en": message_en},
                "details": details,
                "chain": chain,
                "address": address,
            },
        )

    async def log_code(
        self, level: Level, agent: str, code: str, details: str | None = None, **kw: Any
    ) -> None:
        """Log using the catalog title as message."""
        e = entry(code)
        await self.log(level, agent, e.title.de, e.title.en, code=code, details=details, **kw)

    # ---------------------------------------------------------------- maintenance
    async def prune(self) -> int:
        cutoff = clock.iso(clock.now() - timedelta(days=self.settings.log_retention_days))
        before = await self.db.fetchone("SELECT COUNT(*) FROM logs WHERE ts < ?", (cutoff,))
        await self.db.execute("DELETE FROM logs WHERE ts < ?", (cutoff,))
        await self.db.execute("DELETE FROM token_analyses WHERE ts < ?", (cutoff,))
        snap_cutoff = clock.iso(clock.now() - timedelta(days=3))
        await self.db.execute("DELETE FROM snapshots WHERE ts < ?", (snap_cutoff,))
        await self.db.execute(
            "DELETE FROM login_attempts WHERE ts < ?",
            (clock.iso(clock.now() - timedelta(days=1)),),
        )
        await self.db.execute(
            "DELETE FROM sessions WHERE expires_at < ?", (clock.iso(clock.now()),)
        )
        return int(before[0]) if before else 0

    async def backup(self, manual: bool = False) -> Path:
        now = clock.now()
        stamp = now.astimezone(clock.BERLIN)
        name = (
            f"tulipa-{stamp:%Y-%m-%d_%H%M%S}-manual.db" if manual else f"tulipa-{stamp:%Y-%m-%d}.db"
        )
        target = self.settings.backup_dir / name
        await self.db.backup_to(target)
        self._rotate()
        return target

    def _rotate(self) -> None:
        autos = sorted(
            p for p in self.settings.backup_dir.glob("tulipa-*.db") if "manual" not in p.name
        )
        for old in autos[: -self.settings.backup_keep]:
            old.unlink(missing_ok=True)

    async def daily_backup_if_due(self) -> Path | None:
        today = clock.berlin_today()
        target = self.settings.backup_dir / f"tulipa-{today:%Y-%m-%d}.db"
        if target.exists():
            return None
        try:
            path = await self.backup()
        except Exception as exc:  # disk full, permissions …
            if self.warnings.raise_(BACKUP_FAILED, "daily", str(exc)):
                await self.log_code("error", self.name, BACKUP_FAILED, str(exc))
            return None
        self.warnings.clear(BACKUP_FAILED, "daily")
        await self.log(
            "info",
            self.name,
            f"Tägliche Sicherung erstellt: {path.name}",
            f"Daily backup created: {path.name}",
        )
        return path

    async def check_disk(self) -> bool:
        self.settings.data_dir.mkdir(parents=True, exist_ok=True)
        usage = shutil.disk_usage(self.settings.data_dir)
        low = usage.free < MIN_FREE_BYTES or usage.free / usage.total < MIN_FREE_RATIO
        if low:
            if self.warnings.raise_(DISK_LOW, "disk", f"{usage.free // 1_000_000} MB free"):
                await self.log_code("warning", self.name, DISK_LOW)
        else:
            self.warnings.clear(DISK_LOW, "disk")
        return not low

    async def maintenance(self) -> None:
        await self.report("working", "Datenpflege und Sicherung", "Housekeeping and backup")
        removed = await self.prune()
        if removed:
            await self.log(
                "info",
                self.name,
                f"{removed} alte Log-Einträge gelöscht",
                f"Deleted {removed} old log entries",
            )
        await self.check_disk()
        await self.daily_backup_if_due()
        await self.report(
            "idle",
            "Speichert alle Ereignisse und streamt sie live",
            "Stores all events and streams them live",
        )
