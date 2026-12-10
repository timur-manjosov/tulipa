"""``./tulipa status`` and ``./tulipa watch``: the cockpit in the terminal (no extra deps).

Runs in its own process (``python -m core.cli``), so it cannot see the bot's memory. It
reads the database: positions, capital, the funnel (``database.pipeline_stats``) and the
compact live snapshot the bot writes every 10 s (``runtime_status``). If that snapshot is
older than ``STALE_AFTER``, the bot is probably not running – and the output says so.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import select
import sys
import time
from collections.abc import Callable, Iterator
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from core import clock
from core.money import D, eur
from database.db import Database
from database.pipeline_stats import pipeline_stats

STALE_AFTER_S = 60
COLORS = {"green": "32", "yellow": "33", "red": "31", "blue": "34"}
LIGHT_NAMES = {
    "green": ("Grün", "Green"),
    "yellow": ("Gelb", "Yellow"),
    "red": ("Rot", "Red"),
    "blue": ("Blau", "Blue"),
}


async def collect(db: Database) -> dict[str, Any]:
    """Everything the terminal cockpit shows, as plain JSON-able data."""
    now = clock.now()
    raw = await db.get_setting("runtime_status", "")
    runtime: dict[str, Any] | None = None
    age: float | None = None
    if raw:
        with contextlib.suppress(ValueError, TypeError):
            runtime = json.loads(raw)
            age = (now - clock.parse_iso(str(runtime["at"]))).total_seconds()
    rs = await db.fetchone("SELECT * FROM risk_state WHERE id = 1")
    tp = await db.fetchone("SELECT * FROM test_phase WHERE id = 1")
    rows = await db.fetchall("SELECT * FROM positions WHERE status = 'open' ORDER BY opened_at")
    closed = await db.fetchone("SELECT COUNT(*) AS n FROM positions WHERE status = 'closed'")
    positions = []
    for r in rows:
        entry, last = D(r["entry_price_usd"]), D(r["last_price_usd"])
        try:
            move = (last / entry - 1) * 100 if entry else None
        except InvalidOperation:
            move = None
        positions.append(
            {
                "id": r["id"],
                "symbol": r["symbol"],
                "chain": r["chain"],
                "cost_eur": r["cost_eur"],
                "entry_price_usd": r["entry_price_usd"],
                "last_price_usd": r["last_price_usd"],
                "stop_price_usd": r["stop_price_usd"],
                "tp_price_usd": r["tp_price_usd"],
                "price_move_pct": None if move is None else str(move.quantize(Decimal("0.1"))),
                "time_stop_in_s": round((clock.parse_iso(r["time_stop_at"]) - now).total_seconds()),
            }
        )
    invested = sum((D(p["cost_eur"]) for p in positions), D(0))
    day = (clock.berlin_today() - date.fromisoformat(tp["start_day"])).days + 1 if tp else None
    locks = []
    if rs is not None:
        locks = [
            name
            for name, flag in (
                ("emergency_stop", rs["manual_kill"]),
                ("daily_limit", rs["daily_limit_active"]),
                ("safety_stop", rs["system_halt"]),
            )
            if flag
        ]
    stats = await pipeline_stats(db)
    profile: dict[str, str] = {}
    with contextlib.suppress(Exception):  # v1.1.0 database without the profile table
        profile = {
            r["key"]: r["value"]
            for r in await db.fetchall("SELECT key, value FROM profile")
            if r["key"] in ("start_capital_eur", "goal_net_eur", "goal_days")
        }
    return {
        "profile": profile,
        "generated_at": clock.iso(now),
        "paper_only": True,
        "live": runtime is not None and age is not None and age <= STALE_AFTER_S,
        "snapshot_age_s": None if age is None else round(age),
        "runtime": runtime,
        "cash_eur": rs["cash_eur"] if rs else None,
        "invested_eur": str(invested),
        "open_positions": positions,
        "closed_trades": closed["n"] if closed else 0,
        "test_phase_day": day,
        "locks": locks,
        "pipeline": stats,
    }


def _c(code: str, text: str, color: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if color else text


def _ago(ts: str | None, now: float, de: bool) -> str:
    if not ts:
        return "–"
    secs = max(0, round(now - clock.parse_iso(ts).timestamp()))
    if secs < 120:
        return f"vor {secs} s" if de else f"{secs} s ago"
    return f"vor {secs // 60} min" if de else f"{secs // 60} min ago"


def _dur(secs: int, de: bool) -> str:
    if secs <= 0:
        return "jetzt" if de else "now"
    h, rest = divmod(secs, 3600)
    return f"{h} h {rest // 60} min" if h else f"{rest // 60} min"


def _language(de: bool) -> Callable[[str, str], str]:
    def t(german: str, english: str) -> str:
        return german if de else english

    return t


def render(data: dict[str, Any], de: bool, color: bool = True) -> str:
    t = _language(de)
    now = clock.parse_iso(data["generated_at"]).timestamp()
    out: list[str] = []
    out.append(
        _c("1", "Y NOT AI TRADING", color)
        + "  ·  "
        + _c("36", t("Nur Paper-Trading (Spielgeld)", "Paper trading only (play money)"), color)
    )
    rt = data["runtime"]
    if data["live"] and rt:
        light = rt["light"]
        name = LIGHT_NAMES.get(light["color"], (light["color"], light["color"]))
        dot = _c(COLORS.get(light["color"], "0"), "●", color)
        reason = light["reason"]["de" if de else "en"]
        out.append(f"{dot} {t('Ampel', 'Light')}: {t(name[0], name[1])} – {reason}")
        if rt.get("running_since"):
            up = round(now - clock.parse_iso(rt["running_since"]).timestamp())
            out.append(f"  {t('Läuft seit', 'Up for')} {_dur(up, de)}")
    else:
        age = data["snapshot_age_s"]
        out.append(
            _c("33", "●", color)
            + " "
            + t(
                "Keine Live-Daten – läuft der Bot? (./tulipa start)",
                "No live data – is the bot running? (./tulipa start)",
            )
            + (f" [{t('letzter Stand', 'last update')}: {age} s]" if age is not None else "")
        )
    cash = data["cash_eur"]
    out.append("")
    out.append(
        t("💶 Frei: ", "💶 Free: ")
        + (f"{eur(D(cash))} €" if cash else "–")
        + t("  ·  investiert: ", "  ·  invested: ")
        + f"{eur(D(data['invested_eur']))} €"
        + t("  ·  abgeschlossene Trades: ", "  ·  closed trades: ")
        + str(data["closed_trades"])
        + (
            f"  ·  {t('Testphase Tag', 'test phase day')} {data['test_phase_day']}"
            if data["test_phase_day"]
            else ""
        )
    )
    prof = data.get("profile") or {}
    if prof.get("start_capital_eur"):
        goal = D(prof.get("goal_net_eur", "0"))
        days = prof.get("goal_days", "30")
        if goal > 0:
            period = (
                t("netto pro Monat", "net per month")
                if days == "30"
                else t(f"netto in {days} Tagen", f"net in {days} days")
            )
            goal_text = f"{t('Ziel', 'goal')}: +{eur(goal)} € {period}"
        else:
            goal_text = t("kein Ziel gesetzt", "no goal set")
        out.append(
            t("🎯 Startkapital: ", "🎯 Start capital: ")
            + f"{eur(D(prof['start_capital_eur']))} €  ·  {goal_text}"
        )
    if data["locks"]:
        names = {
            "emergency_stop": t("Not-Aus AKTIV", "emergency stop ACTIVE"),
            "daily_limit": t("Tageslimit erreicht", "daily limit reached"),
            "safety_stop": t("Sicherheitsstopp", "safety stop"),
        }
        out.append(_c("31", "🛡️ " + ", ".join(names[x] for x in data["locks"]), color))
    # Funnel
    one = data["pipeline"]["windows"]["1h"]
    f = one["funnel"]
    q = data["pipeline"]["queue"]
    out.append("")
    out.append(_c("1", t("Trichter (letzte Stunde)", "Funnel (last hour)"), color))
    out.append(
        f"  {t('gefunden', 'found')} {f['found']} → {t('geprüft', 'checked')} {f['checked']}"
        f" → {t('beobachtet', 'watched')} {f['watched']} → {t('gekauft', 'bought')} {f['bought']}"
        f"   ({one['checks_per_hour']} {t('Prüfungen/h', 'checks/h')})"
    )
    wait = one["wait_to_check_s"]["median"]
    out.append(
        f"  {t('Warteschlange', 'Queue')}: {q['waiting']} {t('wartend', 'waiting')}, "
        f"{q['scheduled']} {t('später erneut', 'later again')}, "
        f"{q['watching']} {t('beobachtet', 'watched')}"
        + (f"  ·  {t('Wartezeit', 'wait')} ~{round(wait / 60, 1)} min" if wait else "")
    )
    for r in one["top_rejections"][:3]:
        out.append(f"  – {r['label']['de' if de else 'en']}: {r['count']}")
    # Positions
    out.append("")
    out.append(_c("1", t("Offene Positionen", "Open positions"), color))
    if not data["open_positions"]:
        out.append(
            "  "
            + t("Keine – der Bot wartet auf ein gutes Signal.", "None – waiting for a good signal.")
        )
    for p in data["open_positions"]:
        move = p["price_move_pct"]
        mv = "–" if move is None else f"{'+' if D(move) >= 0 else ''}{move} %"
        tone = "32" if move and D(move) >= 0 else "31"
        out.append(
            f"  {p['symbol']:<10} {p['chain']:<9} {t('Kurs seit Kauf', 'since entry')} "
            f"{_c(tone, mv, color)}  ·  {t('Zeit-Stopp in', 'time stop in')} "
            f"{_dur(p['time_stop_in_s'], de)}"
        )
    # Loops and sources
    if data["live"] and rt:
        out.append("")
        out.append(
            _c("1", t("Schleifen (letzter erfolgreicher Lauf)", "Loops (last success)"), color)
        )
        out.append(
            "  "
            + "  ".join(f"{lp['name']}: {_ago(lp['last_ok_at'], now, de)}" for lp in rt["loops"])
        )
        out.append(_c("1", t("Datenquellen", "Data sources"), color))
        for s in rt["sources"]:
            dot = {"ok": "32", "degraded": "33", "down": "31"}.get(s["state"], "2")
            lat = f"{s['latency_ms']} ms" if s["latency_ms"] is not None else "–"
            out.append(
                f"  {_c(dot, '●', color)} {s['label']['de' if de else 'en']:<28} {lat:>8}  "
                f"{t('Budget', 'budget')} {s['utilization_pct']} %"
            )
    return "\n".join(out)


@contextlib.contextmanager
def _cbreak() -> Iterator[bool]:
    """Single-key input (q) if stdin is a terminal; restores the terminal afterwards."""
    if not sys.stdin.isatty():
        yield False
        return
    import termios
    import tty

    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        yield True
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


async def watch(db: Database, de: bool, interval: float = 3.0) -> int:
    color = os.environ.get("NO_COLOR") is None
    hint = "  (q oder Strg+C beendet)" if de else "  (q or Ctrl+C quits)"
    try:
        with _cbreak() as keys:
            while True:
                text = render(await collect(db), de, color)
                sys.stdout.write("\033[H\033[2J" + text + "\n\n" + _c("2", hint, color) + "\n")
                sys.stdout.flush()
                deadline = time.monotonic() + interval
                while (left := deadline - time.monotonic()) > 0:
                    if keys:
                        ready, _, _ = select.select([sys.stdin], [], [], left)
                        if ready and sys.stdin.read(1).lower() == "q":
                            return 0
                    else:
                        await asyncio.sleep(left)
    except KeyboardInterrupt:
        return 0
