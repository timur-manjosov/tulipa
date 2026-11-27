"""Currently active warnings/errors shown as plain-language cards in the dashboard.

Logs are history; this is "what is wrong *right now*". Each warning has a catalog code
and a scope (e.g. the data source name) so the same problem is shown only once.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from core import clock
from core.errors import entry
from core.events import EventBus


@dataclass
class ActiveWarning:
    code: str
    scope: str
    since: str
    details: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "scope": self.scope,
            "since": self.since,
            "details": self.details,
            "severity": entry(self.code).severity,
        }


class WarningCenter:
    def __init__(self, bus: EventBus) -> None:
        self.bus = bus
        self._active: dict[tuple[str, str], ActiveWarning] = {}

    def raise_(self, code: str, scope: str = "", details: str = "") -> bool:
        """Activate a warning. Returns True if it is new (caller may log it)."""
        key = (code, scope)
        if key in self._active:
            self._active[key].details = details or self._active[key].details
            return False
        self._active[key] = ActiveWarning(code, scope, clock.iso(clock.now()), details)
        self.bus.publish("warning", {"action": "raised", **self._active[key].as_dict()})
        return True

    def clear(self, code: str, scope: str = "") -> bool:
        removed = self._active.pop((code, scope), None)
        if removed is not None:
            self.bus.publish("warning", {"action": "cleared", **removed.as_dict()})
            return True
        return False

    def is_active(self, code: str, scope: str | None = None) -> bool:
        if scope is not None:
            return (code, scope) in self._active
        return any(c == code for c, _ in self._active)

    def active(self) -> list[ActiveWarning]:
        return sorted(self._active.values(), key=lambda w: w.since, reverse=True)
