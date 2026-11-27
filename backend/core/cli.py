"""Server-side helper commands, called by ``./tulipa`` inside the app container.

Usage: ``python -m core.cli <command>``. Output is short, plain language (DE/EN by
``TULIPA_LANGUAGE``). Commands that change safety state are operator actions – only
someone with shell access to the server can run them.
"""

from __future__ import annotations

import argparse
import asyncio
import getpass
import shutil
import sqlite3
import sys
from datetime import date
from pathlib import Path

import httpx

from api import auth
from core import clock
from core.config import get_settings
from core.http import USER_AGENT
from core.money import D, eur
from database.db import Database

SETTINGS = get_settings()
DE = SETTINGS.language == "de"


def say(de: str, en: str) -> None:
    print(de if DE else en)


async def _db() -> Database:
    db = Database(SETTINGS.db_path)
    await db.connect()
    return db


# --------------------------------------------------------------------- password
async def cmd_set_password(stdin: bool) -> int:
    if stdin:
        password = sys.stdin.readline().rstrip("\n")
    else:
        password = getpass.getpass("Neues Passwort: " if DE else "New password: ")
        again = getpass.getpass("Noch einmal: " if DE else "Repeat: ")
        if password != again:
            say("❌ Die Passwörter stimmen nicht überein.", "❌ The passwords do not match.")
            return 1
    try:
        auth.validate_password(password)
    except ValueError:
        say(
            f"❌ Das Passwort muss mindestens {auth.MIN_PASSWORD_LENGTH} Zeichen haben.",
            f"❌ The password must have at least {auth.MIN_PASSWORD_LENGTH} characters.",
        )
        return 1
    db = await _db()
    try:
        await auth.set_password(db, password)
    finally:
        await db.close()
    say(
        "✅ Passwort gespeichert. Alle bisherigen Anmeldungen wurden beendet.",
        "✅ Password saved. All existing logins were ended.",
    )
    return 0


# ------------------------------------------------------------------- kill switch
async def cmd_killswitch(action: str) -> int:
    db = await _db()
    try:
        row = await db.fetchone("SELECT * FROM risk_state WHERE id = 1")
        if row is None:
            say("⚠️ Der Bot wurde noch nie gestartet.", "⚠️ The bot has never been started.")
            return 1
        now = clock.iso(clock.now())
        if action == "status":
            if row["manual_kill"]:
                say(
                    f"🛑 Not-Aus ist AKTIV (seit {row['manual_kill_at']}).",
                    f"🛑 Emergency stop is ACTIVE (since {row['manual_kill_at']}).",
                )
            else:
                say("✅ Not-Aus ist aus.", "✅ Emergency stop is off.")
            return 0
        on = action == "on"
        await db.execute(
            "UPDATE risk_state SET manual_kill = ?, manual_kill_at = ?, updated_at = ? "
            "WHERE id = 1",
            (int(on), now if on else None, now),
        )
        await db.execute(
            "INSERT INTO kill_switch_events(ts, kind, action, reason) VALUES(?, 'manual', ?, "
            "'server command')",
            (now, "activated" if on else "released"),
        )
        if on:
            say(
                "🛑 Not-Aus eingeschaltet. Es werden keine neuen Trades eröffnet.",
                "🛑 Emergency stop on. No new trades will be opened.",
            )
        else:
            say("✅ Not-Aus aufgehoben.", "✅ Emergency stop released.")
        return 0
    finally:
        await db.close()


# ---------------------------------------------------------------- backup/restore
async def cmd_backup() -> int:
    db = await _db()
    try:
        stamp = clock.now().astimezone(clock.BERLIN)
        target = SETTINGS.backup_dir / f"tulipa-{stamp:%Y-%m-%d_%H%M%S}-manual.db"
        await db.backup_to(target)
    finally:
        await db.close()
    say(f"✅ Sicherung erstellt: {target.name}", f"✅ Backup created: {target.name}")
    print(f"BACKUP={target.name}")
    return 0


def cmd_list_backups() -> int:
    files = sorted(SETTINGS.backup_dir.glob("tulipa-*.db"), reverse=True)
    for f in files:
        print(f.name)
    return 0


def cmd_restore(name: str) -> int:
    source = (SETTINGS.backup_dir / Path(name).name).resolve()
    if not source.is_file() or SETTINGS.backup_dir.resolve() not in source.parents:
        say("❌ Sicherung nicht gefunden.", "❌ Backup not found.")
        return 1
    try:
        con = sqlite3.connect(f"file:{source}?mode=ro", uri=True)
        ok = con.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        con.execute("SELECT COUNT(*) FROM risk_state").fetchone()
        con.close()
    except sqlite3.Error:
        ok = False
    if not ok:
        say(
            "❌ Die Sicherung ist beschädigt und wurde nicht eingespielt.",
            "❌ The backup is damaged and was not restored.",
        )
        return 1
    db_path = SETTINGS.db_path
    if db_path.exists():
        stamp = clock.now().astimezone(clock.BERLIN)
        keep = SETTINGS.backup_dir / f"tulipa-{stamp:%Y-%m-%d_%H%M%S}-before-restore-manual.db"
        shutil.copy2(db_path, keep)
        say(
            f"ℹ️ Aktuelle Datenbank gesichert als {keep.name}",
            f"ℹ️ Current database saved as {keep.name}",
        )
    for suffix in ("-wal", "-shm"):
        Path(f"{db_path}{suffix}").unlink(missing_ok=True)
    shutil.copy2(source, db_path)
    say(f"✅ Sicherung {source.name} eingespielt.", f"✅ Backup {source.name} restored.")
    return 0


# ------------------------------------------------------------------------ status
async def cmd_status() -> int:
    db = await _db()
    try:
        rs = await db.fetchone("SELECT * FROM risk_state WHERE id = 1")
        if rs is None:
            say("ℹ️ Noch keine Daten.", "ℹ️ No data yet.")
            return 0
        open_rows = await db.fetchall("SELECT cost_eur FROM positions WHERE status = 'open'")
        closed = await db.fetchone("SELECT COUNT(*) FROM positions WHERE status = 'closed'")
        tp = await db.fetchone("SELECT * FROM test_phase WHERE id = 1")
        invested = sum((D(r["cost_eur"]) for r in open_rows), D(0))
        cash = D(rs["cash_eur"])
        day = (clock.berlin_today() - date.fromisoformat(tp["start_day"])).days + 1 if tp else 0
        say(
            f"💶 Freies Kapital: {eur(cash)} € · investiert: {eur(invested)} € "
            f"({len(open_rows)} offene Positionen)",
            f"💶 Free cash: €{eur(cash)} · invested: €{eur(invested)} "
            f"({len(open_rows)} open positions)",
        )
        say(
            f"📊 Abgeschlossene Trades: {closed[0] if closed else 0} · Testphase: Tag {day}",
            f"📊 Closed trades: {closed[0] if closed else 0} · test phase: day {day}",
        )
        flags = []
        if rs["manual_kill"]:
            flags.append("Not-Aus AKTIV" if DE else "emergency stop ACTIVE")
        if rs["daily_limit_active"]:
            flags.append("Tageslimit erreicht" if DE else "daily limit reached")
        if rs["system_halt"]:
            flags.append("Sicherheitsstopp" if DE else "safety stop")
        say(
            "🛡️ Sperren: " + (", ".join(flags) if flags else "keine"),
            "🛡️ Locks: " + (", ".join(flags) if flags else "none"),
        )
        return 0
    finally:
        await db.close()


# ----------------------------------------------------------------------- checks
async def cmd_check_db() -> int:
    try:
        con = sqlite3.connect(f"file:{SETTINGS.db_path}?mode=ro", uri=True)
        result = con.execute("PRAGMA quick_check").fetchone()[0]
        con.execute("SELECT COUNT(*) FROM risk_state").fetchone()
        con.close()
    except sqlite3.Error as exc:
        print(f"FAIL {exc}")
        return 1
    print("OK" if result == "ok" else f"FAIL {result}")
    return 0 if result == "ok" else 1


CHECK_URLS = {
    "DexScreener": "https://api.dexscreener.com/token-profiles/latest/v1",
    "GeckoTerminal": "https://api.geckoterminal.com/api/v2/networks?page=1",
    "GoPlus": "https://api.gopluslabs.io/api/v1/supported_chains",
    "RugCheck": "https://api.rugcheck.xyz/v1/stats/new_tokens",
    "Honeypot.is": "https://api.honeypot.is/v2/IsHoneypot?address=0x4ed4E862860beD51a9570b96d89aF5E1B0Efefed&chainID=8453",
    "Frankfurter (EZB/ECB)": "https://api.frankfurter.dev/v1/latest?base=USD&symbols=EUR",
}


async def cmd_check_sources() -> int:
    failures = 0
    async with httpx.AsyncClient(timeout=15, headers={"User-Agent": USER_AGENT}) as client:
        for name, url in CHECK_URLS.items():
            try:
                r = await client.get(url)
                status = (
                    "OK"
                    if r.status_code < 400
                    else ("LIMIT" if r.status_code == 429 else f"FAIL HTTP {r.status_code}")
                )
            except httpx.HTTPError as exc:
                status = f"FAIL {type(exc).__name__}"
            failures += status.startswith("FAIL")
            print(f"{status}|{name}")
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="tulipa-cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    pw = sub.add_parser("set-password")
    pw.add_argument("--stdin", action="store_true")
    ks = sub.add_parser("killswitch")
    ks.add_argument("action", choices=["on", "off", "status"])
    sub.add_parser("backup")
    sub.add_parser("list-backups")
    rs = sub.add_parser("restore")
    rs.add_argument("name")
    sub.add_parser("status")
    sub.add_parser("check-db")
    sub.add_parser("check-sources")
    args = parser.parse_args()
    if args.cmd == "set-password":
        return asyncio.run(cmd_set_password(args.stdin))
    if args.cmd == "killswitch":
        return asyncio.run(cmd_killswitch(args.action))
    if args.cmd == "backup":
        return asyncio.run(cmd_backup())
    if args.cmd == "list-backups":
        return cmd_list_backups()
    if args.cmd == "restore":
        return cmd_restore(args.name)
    if args.cmd == "status":
        return asyncio.run(cmd_status())
    if args.cmd == "check-db":
        return asyncio.run(cmd_check_db())
    return asyncio.run(cmd_check_sources())


if __name__ == "__main__":
    sys.exit(main())
