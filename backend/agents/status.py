"""System light ("Ampel") and warm-up state – one place for dashboard, WebSocket and CLI.

Order (most important first, decision D21):

1. red    – emergency stop, safety stop, daily loss limit (unchanged from v1.0.0)
2. yellow – the server's internet connection is disrupted (TUL-107, at once)
3. blue   – warm-up (TUL-108): right after the start, until the exchange rate, the first
            search and the first market data are there – at most ``WARMUP_MAX``
4. yellow – any problem whose *shown* severity is "warning" (see ``core.warnings``)
5. yellow – agents disabled
6. green

Besides the main message, ``others`` lists every other visible warning (C5) and
``chains`` the per-chain chips (e.g. the fee RPC of one chain is unreachable).
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any

from core import clock
from core.errors import CATALOG, NETWORK_DOWN, WARMING_UP
from core.warnings import chain_of

if TYPE_CHECKING:
    from agents.orchestrator import Orchestrator

WARMUP_MAX = timedelta(minutes=5)

STEPS: dict[str, tuple[str, str]] = {
    "fx": ("Wechselkurs geladen", "Exchange rate loaded"),
    "sources": ("Datenquellen geprüft", "Data sources checked"),
    "search": ("Erste Suche nach neuen Token", "First search for new tokens"),
    "market": ("Erste Marktdaten empfangen", "First market data received"),
}


def warmup(bot: Orchestrator) -> dict[str, Any]:
    src = bot.sources
    done = {
        "fx": bot.fx.current() is not None,
        "sources": bot.selftest_done,
        "search": src.geckoterminal.health.last_ok_at is not None
        or src.dexscreener_profiles.health.last_ok_at is not None,
        "market": src.dexscreener.health.last_ok_at is not None,
    }
    started = bot.running_since
    elapsed = (clock.now() - started).total_seconds() if started else None
    active = (
        started is not None
        and bot.settings.agents_enabled
        and elapsed is not None
        and elapsed < WARMUP_MAX.total_seconds()
        and not all(done.values())
    )
    return {
        "active": active,
        "elapsed_s": None if elapsed is None else round(elapsed),
        "max_s": int(WARMUP_MAX.total_seconds()),
        "steps": [
            {"key": key, "done": done[key], "label": {"de": de, "en": en}}
            for key, (de, en) in STEPS.items()
        ],
        "selftest": bot.selftest,
    }


def _light(color: str, code: str | None, de: str, en: str) -> dict[str, Any]:
    return {"color": color, "code": code, "reason": {"de": de, "en": en}}


def _main(bot: Orchestrator, warm: dict[str, Any], visible: list[Any]) -> dict[str, Any]:
    rs = bot.risk.rstate
    if rs.manual_kill:
        return _light(
            "red",
            "TUL-301",
            "Gestoppt: Der Not-Aus ist eingeschaltet.",
            "Stopped: the emergency stop is on.",
        )
    if rs.system_halt:
        return _light(
            "red",
            "TUL-303",
            "Gestoppt: Sicherheitsstopp wegen einer Unstimmigkeit.",
            "Stopped: safety stop due to an inconsistency.",
        )
    if rs.daily_limit_active:
        return _light(
            "red",
            "TUL-302",
            "Gestoppt bis Mitternacht: Tagesverlustgrenze erreicht.",
            "Stopped until midnight: daily loss limit reached.",
        )
    if bot.warnings.is_active(NETWORK_DOWN):
        e = CATALOG[NETWORK_DOWN]
        return _light("yellow", NETWORK_DOWN, f"Warnung: {e.title.de}.", f"Warning: {e.title.en}.")
    if warm["active"]:
        done = sum(1 for s in warm["steps"] if s["done"])
        total = len(warm["steps"])
        return _light(
            "blue",
            WARMING_UP,
            f"Aufwärmen – {done} von {total} Schritten erledigt.",
            f"Warming up – {done} of {total} steps done.",
        )
    now = clock.now()
    serious = [w for w in visible if w.effective_severity(now) != "info"]
    if serious:
        e = CATALOG.get(serious[0].code, CATALOG["TUL-901"])
        return _light(
            "yellow", serious[0].code, f"Warnung: {e.title.de}.", f"Warning: {e.title.en}."
        )
    if not bot.settings.agents_enabled:
        return _light("yellow", None, "Agenten sind deaktiviert.", "Agents are disabled.")
    return _light(
        "green",
        None,
        "Alles in Ordnung – der Bot arbeitet im Paper-Modus.",
        "All good – the bot is working in paper mode.",
    )


def system_status(bot: Orchestrator) -> dict[str, Any]:
    warm = warmup(bot)
    visible = bot.warnings.visible()
    light = _main(bot, warm, visible)
    chains: dict[str, list[str]] = {}
    for w in visible:
        chain = chain_of(w.scope)
        if chain:
            chains.setdefault(chain, []).append(w.code)
    light["others"] = [w.as_dict() for w in visible if w.code != light["code"]]
    light["chains"] = chains
    light["warmup"] = warm
    return light


# ------------------------------------------------------------------------- sources
SOURCE_LABELS: dict[str, tuple[str, str]] = {
    "dexscreener-profiles": ("DexScreener (Token-Profile)", "DexScreener (token profiles)"),
    "dexscreener": ("DexScreener (Handelspaare)", "DexScreener (pairs)"),
    "geckoterminal": ("GeckoTerminal", "GeckoTerminal"),
    "goplus": ("GoPlus", "GoPlus"),
    "rugcheck": ("RugCheck", "RugCheck"),
    "honeypot.is": ("Honeypot.is", "Honeypot.is"),
    "frankfurter": ("Frankfurter (EZB-Kurs)", "Frankfurter (ECB rate)"),
    "ecb": ("EZB Data Portal (Ersatz)", "ECB Data Portal (fallback)"),
    "rpc-ethereum": ("RPC Ethereum", "RPC Ethereum"),
    "rpc-base": ("RPC Base", "RPC Base"),
}


def source_label(name: str) -> dict[str, str]:
    de, en = SOURCE_LABELS.get(name, (name, name))
    return {"de": de, "en": en}


ERROR_TEXT: dict[str, tuple[str, str]] = {
    "network": ("Keine Verbindung zur Quelle", "No connection to the source"),
    "timeout": ("Quelle antwortet zu langsam", "Source answers too slowly"),
    "rate_limited": ("Abfrage-Limit erreicht – der Bot wartet", "Rate limit reached – waiting"),
    "server": ("Fehler beim Anbieter", "Error at the provider"),
    "invalid": ("Unerwartete Antwort", "Unexpected answer"),
}

STATE_TEXT: dict[str, tuple[str, str]] = {
    "ok": ("Erreichbar", "Reachable"),
    "degraded": ("Hakt gerade", "Having trouble"),
    "down": ("Nicht erreichbar – Pause", "Unreachable – paused"),
    "unknown": ("Noch nicht gefragt", "Not asked yet"),
}


def sources_status(bot: Orchestrator) -> list[dict[str, Any]]:
    out = []
    for client in bot.sources.all():
        h = client.health
        kind = h.last_error_kind
        err = ERROR_TEXT.get(kind or "")
        state = STATE_TEXT[h.state]
        out.append(
            {
                "name": client.name,
                "label": source_label(client.name),
                "chain": chain_of(client.name),
                "state": h.state,
                "state_text": {"de": state[0], "en": state[1]},
                "healthy": h.healthy,
                "latency_ms": None if h.latency_ms is None else round(h.latency_ms),
                "utilization_pct": round(client.utilization() * 100),
                "per_minute": client.per_minute,
                "queued": client.limiter.queued,
                "ok_count": h.ok_count,
                "error_count": h.error_count,
                "rate_limited_count": h.rate_limited_count,
                "circuit_open": h.breaker_open_until is not None,
                "last_ok_at": h.last_ok_at,
                "last_error_at": h.last_error_at,
                "last_error": {"de": err[0], "en": err[1]} if err and h.last_error else None,
                "last_error_details": h.last_error,
            }
        )
    return out


def loops_status(bot: Orchestrator) -> list[dict[str, object]]:
    return [status.as_dict() for status in bot.loops.values()]
