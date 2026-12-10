"""Currently active warnings/errors shown as plain-language cards in the dashboard.

Logs are history; this is "what is wrong *right now*". Each warning has a catalog code
and a scope (e.g. the data source name) so the same problem is shown only once.

v1.1.0 (decision D21): the *shown* severity depends on impact and duration. A short
source problem is only "info"; it becomes a "warning" after ``GRACE`` (5 min). Problems of
one chain only (its RPC) are shown as a chip on that chain, never as a global warning. A
global network problem (TUL-107) replaces the single "source unreachable" cards. Safety
states (red) are not affected by any of this.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from core import clock
from core.errors import (
    DATA_OUTAGE_PAUSE,
    DATA_SOURCE_DOWN,
    FX_UNAVAILABLE,
    NETWORK_DOWN,
    Severity,
    entry,
)
from core.events import EventBus

GRACE = timedelta(minutes=5)
# Self-healing problems that stay "info" for the first GRACE minutes.
GRACE_CODES = frozenset({DATA_SOURCE_DOWN, FX_UNAVAILABLE, DATA_OUTAGE_PAUSE})
_RANK: dict[str, int] = {"info": 0, "warning": 1, "critical": 2}


def chain_of(scope: str) -> str | None:
    """Scopes like ``rpc-ethereum`` belong to one chain only."""
    return scope[4:] if scope.startswith("rpc-") else None


@dataclass
class ActiveWarning:
    code: str
    scope: str
    since: str
    details: str

    def effective_severity(self, now: datetime | None = None) -> Severity:
        base = entry(self.code).severity
        if self.code == DATA_SOURCE_DOWN and chain_of(self.scope):
            return "info"  # shown as a chip on that chain
        if self.code in GRACE_CODES:
            age = (now or clock.now()) - clock.parse_iso(self.since)
            if age < GRACE:
                return "info"
            if self.code == DATA_OUTAGE_PAUSE:
                return "warning"  # trading paused for more than 5 min
        return base

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "scope": self.scope,
            "since": self.since,
            "details": self.details,
            "severity": self.effective_severity(),
            "base_severity": entry(self.code).severity,
            "chain": chain_of(self.scope) if self.code == DATA_SOURCE_DOWN else None,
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

    def visible(self) -> list[ActiveWarning]:
        """What the dashboard shows: most severe first; one network card instead of many
        "source unreachable" cards."""
        items = self.active()
        if self.is_active(NETWORK_DOWN):
            items = [w for w in items if w.code != DATA_SOURCE_DOWN or chain_of(w.scope)]
        now = clock.now()
        return sorted(items, key=lambda w: -_RANK[w.effective_severity(now)])
