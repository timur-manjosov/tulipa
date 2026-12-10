"""``./tulipa config`` / ``./tulipa newrun`` / setup wizard (v1.2.0).

Runs in the app container (``python -m core.cli config …``); the Bash wrapper contains no
math. Order for every change: **check and show → ask → save**. Nothing is forbidden except
nonsense values; a "severe" finding in new form needs an explicit confirmation (``j/N`` or
``--accept-warnings``).

Exit codes: 0 = done (or nothing to do), 1 = not saved (declined, needs confirmation or not
allowed – explained), 2 = invalid input.

All I/O goes through ``Console`` so tests can drive it with a scripted stdin.
"""

from __future__ import annotations

import json
import os
import sys
import textwrap
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from core import plausibility as P
from core.plausibility_context import build_context
from core.profile import (
    PRESET_TITLES,
    PRESETS,
    RULE_KEYS,
    SPECS,
    ProfileError,
    ProfileService,
    defaults,
    parse_value,
    preset_of,
    preset_values,
    severe_signature,
    validate,
)
from database.db import Database

OK, REFUSED, INVALID = 0, 1, 2
WIDTH = 78  # ≤ 80 columns
SEV_COLOR = {"ok": "32", "info": "36", "warn": "33", "severe": "31"}
CHAIN_NAMES = {"solana": "Solana", "ethereum": "Ethereum", "base": "Base"}
BACK = "<"


class Abort(Exception):
    """Ctrl+C / end of input: leave without changing anything."""


class Back(Exception):
    """The operator typed ``<``: go one wizard step back."""


@dataclass
class Console:
    de: bool
    color: bool = False
    read: Callable[[str], str] = input
    write: Callable[[str], None] = print
    lines: list[str] = field(default_factory=list)

    @classmethod
    def system(cls, de: bool) -> Console:
        color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
        return cls(de=de, color=color)

    @property
    def lang(self) -> str:
        return "de" if self.de else "en"

    def t(self, de: str, en: str) -> str:
        return de if self.de else en

    def out(self, text: str = "") -> None:
        """Print; lines longer than 80 columns are wrapped (keeping their indentation)."""
        for line in text.split("\n"):
            if len(line) <= WIDTH or "\033[" in line:
                self.write(line)
                continue
            indent = line[: len(line) - len(line.lstrip(" "))]
            for part in wrap(line.strip(), WIDTH, indent):
                self.write(part)

    def raw(self, text: str) -> None:
        """Machine output (JSON): never wrapped."""
        for line in text.split("\n"):
            self.write(line)

    def para(self, text: str) -> None:
        """Running text, wrapped to the terminal width (≤ 80 columns)."""
        for paragraph in text.split("\n"):
            for line in wrap(paragraph, WIDTH) or [""]:
                self.write(line)

    def c(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.color else text

    def ask(self, prompt: str, default: str = "", back: bool = False) -> str:
        try:
            answer = self.read(prompt).strip()
        except (EOFError, KeyboardInterrupt) as exc:
            raise Abort from exc
        if back and answer == BACK:
            raise Back
        return answer or default

    def yes(self, prompt: str, default: bool) -> bool:
        answer = self.ask(prompt, "j" if default else "n").lower()
        return answer in ("j", "ja", "y", "yes")


# ------------------------------------------------------------------------- formatting
def fmt_value(key: str, value: str, lang: str) -> str:
    spec = SPECS[key]
    if spec.kind == "set":
        return ", ".join(CHAIN_NAMES.get(c, c) for c in value.split(",") if c)
    d = Decimal(value)
    if spec.kind == "money":
        return P.eur(d, lang)
    text = _plain(d, lang)
    if spec.kind == "percent":
        return f"{text} %"
    if spec.kind == "days":
        return f"{text} {'Tage' if lang == 'de' else 'days'}" if d != 1 else text
    if spec.key == "min_reward_risk":
        return f"{text} : 1"
    unit = getattr(spec.unit, lang)
    return f"{text} {unit}".strip()


def _plain(d: Decimal, lang: str) -> str:
    text = format(d, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text.replace(".", ",") if lang == "de" else text


def wrap(text: str, width: int, indent: str = "") -> list[str]:
    """textwrap without breaking "25,2 %" or "1,00 €" apart (non-breaking while wrapping)."""
    glued = text.replace(" %", "\u00a0%").replace(" €", "\u00a0€").replace(" $", "\u00a0$")
    lines = textwrap.wrap(
        glued, width, initial_indent=indent, subsequent_indent=indent, break_on_hyphens=False
    )
    return [line.replace("\u00a0", " ") for line in lines]


def box(con: Console, title: str, body: str, severity: str = "info") -> str:
    inner = WIDTH - 4
    sym = con.c(SEV_COLOR[severity], P.SYMBOL[severity])
    head_text = f" {P.SYMBOL[severity]} {title} "
    top = "┌─" + head_text + "─" * max(0, WIDTH - 3 - len(head_text)) + "┐"
    top = top.replace(P.SYMBOL[severity], sym, 1)
    out = [top]
    for para in body.split("\n"):
        for line in wrap(para, inner) or [""]:
            out.append(f"│ {line:<{inner}} │")
    out.append("└" + "─" * (WIDTH - 2) + "┘")
    return "\n".join(out)


def finding_block(con: Console, f: P.Finding, boxed: bool = False) -> str:
    if boxed:
        return box(con, f.title(con.lang), f.text(con.lang), f.severity)
    sym = con.c(SEV_COLOR[f.severity], f.symbol)
    lines = [f"{sym} {f.title(con.lang)}"]
    for para in f.text(con.lang).split("\n"):
        lines.extend(wrap(para, WIDTH - 2, "  "))
    return "\n".join(lines)


def show_findings(con: Console, findings: Iterable[P.Finding], box_from: str = "warn") -> None:
    for f in findings:
        boxed = P.SEVERITY_RANK[f.severity] >= P.SEVERITY_RANK[box_from]
        con.out(finding_block(con, f, boxed))


def show_profile(con: Console, values: Mapping[str, str], meta: Mapping[str, Any]) -> None:
    lang = con.lang
    groups = (
        ("run", con.t("Mein Testlauf", "My test run")),
        ("goal", con.t("Ziel", "Goal")),
        ("risk", con.t("Risikoprofil", "Risk profile")),
        ("chains", con.t("Chains", "Chains")),
    )
    for group, title in groups:
        if group == "risk":
            title += f": {getattr(PRESET_TITLES[preset_of(values)], lang)}"
        con.out(con.c("1", title))
        for spec in SPECS.values():
            if spec.group != group:
                continue
            note = {
                "new_run": con.t("  (nur mit neuem Testlauf)", "  (only with a new test run)"),
                "restart": con.t("  (nach Neustart)", "  (after a restart)"),
            }.get(spec.apply_mode, "")
            label = getattr(spec.title, lang)
            con.out(f"  {label:<32} {fmt_value(spec.key, values[spec.key], lang)}{note}")
    if not meta.get("confirmed_at"):
        con.out("")
        con.out(
            con.t(
                "ℹ Noch nicht bestätigt – prüfe die Werte einmal (./tulipa config).",
                "ℹ Not confirmed yet – please check the values once (./tulipa config).",
            )
        )


def changes_table(con: Console, old: Mapping[str, str], new: Mapping[str, str]) -> list[str]:
    lines = []
    for key in SPECS:
        if old.get(key) != new.get(key):
            label = getattr(SPECS[key].title, con.lang)
            before = fmt_value(key, old[key], con.lang) if key in old else "–"
            lines.append(f"  {label:<30} {before} → {fmt_value(key, new[key], con.lang)}")
    return lines


def error(con: Console, exc: ProfileError) -> None:
    con.out(con.c("31", f"■ {exc.de if con.de else exc.en}") + f" ({exc.code})")


# ------------------------------------------------------------------------------ logic
async def findings_for(
    db: Database, values: Mapping[str, str], trades_per_day: Decimal = P.DEFAULT_TRADES_PER_DAY
) -> list[P.Finding]:
    return P.check(values, await build_context(db), trades_per_day)


def needs_confirmation(new: list[P.Finding], seen: list[P.Finding]) -> bool:
    return bool(severe_signature(new) - severe_signature(seen))


def parse_pairs(pairs: Iterable[str]) -> dict[str, str]:
    raw: dict[str, str] = {}
    for pair in pairs:
        if "=" not in pair:
            raise ProfileError(
                "TUL-705",
                pair,
                f"„{pair}“ ist keine Zuweisung. Beispiel: max_open_positions=3",
                f"“{pair}” is not an assignment. Example: max_open_positions=3",
            )
        key, value = pair.split("=", 1)
        key = key.strip().replace("-", "_")
        if key not in SPECS:
            raise ProfileError(
                "TUL-705",
                key,
                f"Unbekannte Einstellung „{key}“. Möglich: {', '.join(SPECS)}",
                f"Unknown setting “{key}”. Possible: {', '.join(SPECS)}",
            )
        raw[key] = value
    return validate(raw)


def option_values(
    capital: str | None = None,
    goal: str | None = None,
    goal_days: str | None = None,
    risk: str | None = None,
    chains: str | None = None,
    test_days: str | None = None,
) -> dict[str, str]:
    """Installer / newrun options → validated profile values (raises ProfileError)."""
    raw: dict[str, object] = {}
    if risk:
        raw.update(preset_values(risk))
    for key, value in (
        ("start_capital_eur", capital),
        ("goal_net_eur", goal),
        ("goal_days", goal_days),
        ("chains", chains),
        ("test_phase_days", test_days),
    ):
        if value is not None and value != "":
            raw[key] = value
    return validate(raw)


async def _confirm_and_save(
    con: Console,
    findings: list[P.Finding],
    seen: list[P.Finding],
    accept: bool,
    assume_yes: bool,
    question: tuple[str, str],
    default_yes: bool = True,
) -> bool:
    """The shared "ask" step. Returns True when the operator agreed."""
    if needs_confirmation(findings, seen) and not accept:
        if assume_yes:
            con.out(
                con.t(
                    "Nicht gespeichert: ein schwerer Hinweis (■) braucht eine ausdrückliche "
                    "Bestätigung. Mit --accept-warnings geht es trotzdem.",
                    "Not saved: a severe note (■) needs an explicit confirmation. "
                    "Use --accept-warnings to save anyway.",
                )
            )
            return False
        if not con.yes(
            con.t(
                "■ Trotzdem so übernehmen? Das ist erlaubt, aber rechnerisch fraglich. [j/N] ",
                "■ Use it anyway? Allowed, but questionable by the numbers. [y/N] ",
            ),
            default=False,
        ):
            return False
    if assume_yes:
        return True
    hint = "[J/n]" if default_yes else "[j/N]"
    if not con.de:
        hint = "[Y/n]" if default_yes else "[y/N]"
    return con.yes(f"{con.t(*question)} {hint} ", default=default_yes)


async def cmd_show(con: Console, service: ProfileService, as_json: bool) -> int:
    values = await service.values()
    meta = await service.meta()
    if as_json:
        con.raw(
            json.dumps(
                {"values": values, "preset": preset_of(values), "meta": meta},
                ensure_ascii=False,
                indent=2,
            )
        )
        return OK
    show_profile(con, values, meta)
    return OK


async def cmd_set(
    con: Console,
    service: ProfileService,
    changes: Mapping[str, str],
    accept: bool = False,
    assume_yes: bool = False,
    as_json: bool = False,
    source: str = "cli",
) -> int:
    current = await service.values()
    if "start_capital_eur" in changes and Decimal(changes["start_capital_eur"]) != Decimal(
        current["start_capital_eur"]
    ):
        error(
            con,
            ProfileError(
                "TUL-704",
                "start_capital_eur",
                "Das Startkapital gehört zum Testlauf. Ändern mit: ./tulipa newrun --capital "
                f"{changes['start_capital_eur']}",
                "The start capital belongs to the test run. Change it with: ./tulipa newrun "
                f"--capital {changes['start_capital_eur']}",
            ),
        )
        return REFUSED
    candidate = {**current, **changes}
    lines = changes_table(con, current, candidate)
    if not lines:
        con.out(con.t("Keine Änderung – alles bleibt, wie es ist.", "No change – nothing to do."))
        return OK
    findings = await findings_for(service.db, candidate)
    seen = await findings_for(service.db, current)
    if not as_json:
        con.out(con.c("1", con.t("Änderung", "Change")))
        con.out("\n".join(lines))
        con.out("")
        show_findings(con, findings)
        con.out("")
    agreed = await _confirm_and_save(
        con, findings, seen, accept, assume_yes, ("Speichern?", "Save?")
    )
    if not agreed:
        if not as_json:
            con.out(con.t("Nichts geändert.", "Nothing changed."))
        return REFUSED
    try:
        result = await service.update(changes, source, accept_warnings=True)  # type: ignore[arg-type]
    except ProfileError as exc:
        error(con, exc)
        return INVALID if exc.code == "TUL-705" else REFUSED
    if as_json:
        con.raw(json.dumps(result.as_dict(), ensure_ascii=False, indent=2, default=_jsonable))
        return OK
    con.out(
        con.c("32", "✓ ")
        + con.t(
            "Gespeichert. Läuft der Bot, gilt es spätestens in 5 Sekunden.",
            "Saved. If the bot is running it applies within 5 seconds.",
        )
    )
    if result.restart_required:
        con.out(
            con.t(
                "ℹ Die Chains wirken nach einem Neustart: ./tulipa restart",
                "ℹ The chains apply after a restart: ./tulipa restart",
            )
        )
    return OK


def _jsonable(obj: object) -> object:
    if isinstance(obj, P.Finding):
        return obj.as_dict()
    return str(obj)


async def cmd_check(
    con: Console,
    service: ProfileService,
    overrides: Mapping[str, str],
    as_json: bool = False,
    trades_per_day: Decimal = P.DEFAULT_TRADES_PER_DAY,
) -> int:
    values = {**(await service.values()), **overrides}
    findings = await findings_for(service.db, values, trades_per_day)
    if as_json:
        con.raw(
            json.dumps(
                {
                    "values": values,
                    "preset": preset_of(values),
                    "max_severity": P.max_severity(findings),
                    "findings": [f.as_dict() for f in findings],
                    "consequences": P.consequences(values),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return OK
    con.out(
        con.c("1", con.t("Einordnung", "Assessment"))
        + con.t(
            f"  (Annahme: {_plain(trades_per_day, 'de')} Trades pro Tag – gerechnet, "
            "nicht gemessen)",
            f"  (assumption: {_plain(trades_per_day, 'en')} trades per day – calculated, "
            "not measured)",
        )
    )
    show_findings(con, findings)
    ctx = await build_context(service.db)
    if not ctx.fees_usd:
        con.out(
            con.t(
                "ℹ Gebühren werden nach dem ersten Start mit echten Werten geprüft.",
                "ℹ Fees are checked with real values after the first start.",
            )
        )
    return OK


async def cmd_history(con: Console, service: ProfileService, as_json: bool) -> int:
    rows = await service.history(limit=100)
    if as_json:
        con.raw(json.dumps(rows, ensure_ascii=False, indent=2))
        return OK
    if not rows:
        con.out(con.t("Noch keine Änderungen.", "No changes yet."))
        return OK
    for r in rows:
        spec = SPECS.get(r["key"])
        label = getattr(spec.title, con.lang) if spec else r["key"]
        old = fmt_value(r["key"], r["old"], con.lang) if spec and r["old"] is not None else "–"
        new = fmt_value(r["key"], r["new"], con.lang) if spec else r["new"]
        con.out(f"{r['ts'][:16].replace('T', ' ')}  {r['source']:<9} {label}: {old} → {new}")
    return OK


async def run_summary(db: Database) -> dict[str, Any]:
    rs = await db.fetchone("SELECT cash_eur FROM risk_state WHERE id = 1")
    opened = await db.fetchall("SELECT cost_eur FROM positions WHERE status = 'open'")
    closed = await db.fetchall("SELECT pnl_eur FROM positions WHERE status = 'closed'")
    cash = Decimal(rs["cash_eur"]) if rs else Decimal(0)
    open_cost = sum((Decimal(r["cost_eur"]) for r in opened), Decimal(0))
    return {
        "equity_eur": cash + open_cost,
        "open_positions": len(opened),
        "closed_trades": len(closed),
        "net_eur": sum((Decimal(r["pnl_eur"]) for r in closed), Decimal(0)),
    }


async def cmd_newrun(
    con: Console,
    service: ProfileService,
    changes: Mapping[str, str],
    accept: bool = False,
    assume_yes: bool = False,
    source: str = "cli",
) -> int:
    current = await service.values()
    candidate = {**current, **changes}
    summary = await run_summary(service.db)
    lang = con.lang
    con.out(con.c("1", con.t("Neuer Testlauf", "New test run")))
    con.out(
        con.t(
            f"Der aktuelle Lauf wird archiviert (Stand {P.eur(summary['equity_eur'], lang)}, "
            f"{summary['closed_trades']} abgeschlossene Trades, netto "
            f"{P.eur(summary['net_eur'], lang)}). Offene Positionen ({summary['open_positions']}) "
            "werden zum Einstandswert geschlossen. Vorher wird automatisch gesichert.",
            f"The current run is archived (equity {P.eur(summary['equity_eur'], lang)}, "
            f"{summary['closed_trades']} closed trades, net {P.eur(summary['net_eur'], lang)}). "
            f"Open positions ({summary['open_positions']}) are closed at cost. A backup is made "
            "first.",
        )
    )
    lines = changes_table(con, current, candidate)
    if lines:
        con.out("\n".join(lines))
    con.out("")
    findings = await findings_for(service.db, candidate)
    show_findings(con, findings)
    con.out("")
    seen = await findings_for(service.db, current)
    agreed = await _confirm_and_save(
        con,
        findings,
        seen,
        accept,
        assume_yes,
        ("Neuen Testlauf wirklich starten?", "Really start a new test run?"),
        default_yes=False,
    )
    if not agreed:
        con.out(con.t("Nichts geändert.", "Nothing changed."))
        return REFUSED
    await service.request_newrun(candidate, source)  # type: ignore[arg-type]
    con.out(
        con.c("32", "✓ ")
        + con.t(
            "Auftrag gespeichert. Der neue Testlauf beginnt beim nächsten Start der App.",
            "Order saved. The new test run begins at the next start of the app.",
        )
    )
    return OK


async def cmd_init(
    con: Console,
    service: ProfileService | None,
    options: Mapping[str, str],
    accept: bool,
    dry_run: bool = False,
) -> int:
    """Installer: create the profile once (idempotent). With ``dry_run`` only validate and
    check the options (no database access) – used before anything is installed."""
    candidate = {**defaults(), **options}
    findings = P.check(candidate)
    baseline = P.check(defaults())
    if needs_confirmation(findings, baseline) and not accept:
        show_findings(con, [f for f in findings if f.severity == "severe"])
        con.out(
            con.t(
                "Nicht eingerichtet: ein schwerer Hinweis (■) braucht --accept-warnings.",
                "Not set up: a severe note (■) needs --accept-warnings.",
            )
        )
        return REFUSED
    if dry_run or service is None:
        return OK
    if await service.exists():
        if options:
            con.out(
                con.t(
                    "ℹ Es gibt schon ein Profil – es bleibt unverändert. Ändern: ./tulipa config",
                    "ℹ A profile exists already – it stays unchanged. Change: ./tulipa config",
                )
            )
        return OK
    values = await service.seed(candidate if options else None, "seed")
    worst = P.max_severity(P.check(values))
    con.out(
        con.t(
            f"✓ Profil angelegt: {P.eur(Decimal(values['start_capital_eur']), 'de')} Startkapital, "
            f"Risikoprofil {PRESET_TITLES[preset_of(values)].de}.",
            f"✓ Profile created: {P.eur(Decimal(values['start_capital_eur']), 'en')} start "
            f"capital, risk profile {PRESET_TITLES[preset_of(values)].en}.",
        )
    )
    if worst in ("warn", "severe"):
        con.out(
            con.t(
                "ℹ Die Einordnung hat Hinweise – ansehen mit ./tulipa config check",
                "ℹ The assessment has notes – see ./tulipa config check",
            )
        )
    return OK


# ------------------------------------------------------------------------------ wizard
def _risk_line(con: Console, values: Mapping[str, str]) -> str:
    c = P.consequences(values)
    lang = con.lang
    return con.t(
        f"Position bis {P.eur(Decimal(c['position_eur']), lang)}, Verlust am Stop ≈ "
        f"{P.eur(Decimal(c['loss_at_stop_eur']), lang)}, Tagesstopp bei −"
        f"{P.eur(Decimal(c['daily_stop_eur']), lang)}, bis {c['max_open_positions']} gleichzeitig",
        f"position up to {P.eur(Decimal(c['position_eur']), lang)}, loss at stop ≈ "
        f"{P.eur(Decimal(c['loss_at_stop_eur']), lang)}, daily stop at −"
        f"{P.eur(Decimal(c['daily_stop_eur']), lang)}, up to {c['max_open_positions']} at once",
    )


def _ask_value(con: Console, key: str, values: dict[str, str], prompt: tuple[str, str]) -> None:
    spec = SPECS[key]
    default = values[key]
    shown = default.replace(".", ",") if con.de and spec.kind != "set" else default
    while True:
        raw = con.ask(f"{con.t(*prompt)} [{shown}]: ", default, back=True)
        try:
            values[key] = parse_value(key, raw)
            return
        except ProfileError as exc:
            con.out(con.c("33", "▲ ") + (exc.de if con.de else exc.en))


async def wizard(con: Console, service: ProfileService) -> int:
    """Interactive setup. Ctrl+C at any point changes nothing."""
    try:
        return await _wizard(con, service)
    except Abort:
        con.out("")
        con.out(con.t("Abgebrochen – nichts geändert.", "Cancelled – nothing changed."))
        return REFUSED


async def _wizard(con: Console, service: ProfileService) -> int:
    exists = await service.exists()
    current = await service.values() if exists else defaults()
    values = dict(current)
    con.out(con.c("1", con.t("Tulipa einrichten", "Set up Tulipa")))
    con.para(
        con.t(
            "Tulipa handelt nur mit Spielgeld (Paper-Trading). Du legst fest, mit wie viel "
            "virtuellem Geld der Test startet, was du dir als Ziel vornimmst und wie vorsichtig "
            "der Bot sein soll. Ich rechne dir zu jedem Schritt vor, was das bedeutet – "
            "verboten ist nichts.\nEnter übernimmt den Vorschlag in [ ]. < geht einen Schritt "
            "zurück, Strg+C bricht ab (dann bleibt alles, wie es ist).",
            "Tulipa only trades with play money (paper trading). You decide how much virtual "
            "money the test starts with, what goal you set yourself and how careful the bot "
            "should be. For every step I show you what it means by the numbers – nothing is "
            "forbidden.\nEnter takes the suggestion in [ ]. < goes one step back, Ctrl+C "
            "cancels (then nothing changes).",
        )
    )
    step = 0
    steps = ("capital", "goal", "risk", "chains", "days", "summary")
    while step < len(steps):
        try:
            name = steps[step]
            con.out("")
            con.out(con.c("1", f"{step + 1}/{len(steps)} ") + _step_title(con, name))
            if name == "capital":
                if exists:
                    con.out(
                        con.t(
                            "Ein anderes Startkapital startet einen neuen Testlauf (der "
                            "jetzige wird archiviert).",
                            "A different start capital starts a new test run (the current "
                            "one is archived).",
                        )
                    )
                _ask_value(
                    con, "start_capital_eur", values, ("Startkapital in €", "Start capital in €")
                )
                for f in P.check(values):
                    if f.code == "PLA-MINPOS":
                        con.out(finding_block(con, f, f.severity == "severe"))
            elif name == "goal":
                _ask_value(
                    con,
                    "goal_net_eur",
                    values,
                    ("Gewinnziel netto in € (0 = kein Ziel)", "Net profit goal in € (0 = none)"),
                )
                if Decimal(values["goal_net_eur"]) > 0:
                    _ask_value(
                        con, "goal_days", values, ("in wie vielen Tagen?", "in how many days?")
                    )
                goal = [f for f in P.check(values) if f.code == "PLA-GOAL"]
                for f in goal:
                    con.out(finding_block(con, f, boxed=True))
            elif name == "risk":
                _risk_step(con, values)
            elif name == "chains":
                con.out(
                    con.t(
                        "Auf welchen Chains soll der Bot suchen? (solana, ethereum, base – "
                        "mit Komma getrennt)",
                        "Which chains should the bot search? (solana, ethereum, base – "
                        "separated by commas)",
                    )
                )
                _ask_value(con, "chains", values, ("Chains", "Chains"))
            elif name == "days":
                _ask_value(
                    con, "test_phase_days", values, ("Testdauer in Tagen", "Test duration in days")
                )
            else:
                return await _summary(con, service, exists, current, values)
            step += 1
        except Back:
            step = max(0, step - 1)
    return OK  # pragma: no cover


def _step_title(con: Console, name: str) -> str:
    return {
        "capital": con.t("Startkapital (virtuell)", "Start capital (virtual)"),
        "goal": con.t("Dein Ziel", "Your goal"),
        "risk": con.t("Risikoprofil", "Risk profile"),
        "chains": con.t("Chains", "Chains"),
        "days": con.t("Testdauer", "Test duration"),
        "summary": con.t("Zusammenfassung", "Summary"),
    }[name]


def _risk_step(con: Console, values: dict[str, str]) -> None:
    names = ("vorsichtig", "standard", "mutig")
    for i, name in enumerate(names, 1):
        preview = {**values, **PRESETS[name]}
        title = getattr(PRESET_TITLES[name], con.lang)
        con.out(f"  {i}) {title}")
        con.out("\n".join(wrap(_risk_line(con, preview), WIDTH - 2, "     ")))
    con.out(
        f"  4) {getattr(PRESET_TITLES['custom'], con.lang):<11} "
        + con.t("jeden Wert selbst festlegen", "set every value yourself")
    )
    current = preset_of(values)
    default = str(names.index(current) + 1) if current in names else "4"
    while True:
        choice = con.ask(
            con.t(f"Auswahl [{default}]: ", f"Choice [{default}]: "), default, back=True
        )
        if choice in ("1", "2", "3"):
            values.update(PRESETS[names[int(choice) - 1]])
            return
        if choice == "4":
            for key in RULE_KEYS:
                spec = SPECS[key]
                _ask_value(con, key, values, (spec.title.de, spec.title.en))
            con.out("  " + _risk_line(con, values))
            return
        con.out(con.t("Bitte 1, 2, 3 oder 4 eingeben.", "Please enter 1, 2, 3 or 4."))


async def _summary(
    con: Console,
    service: ProfileService,
    exists: bool,
    current: dict[str, str],
    values: dict[str, str],
) -> int:
    show_profile(con, values, {"confirmed_at": "now"})
    con.out("")
    findings = await findings_for(service.db, values)
    show_findings(con, findings)
    if not any(f.code == "PLA-FEES" for f in findings):
        ctx = await build_context(service.db)
        if not ctx.fees_usd:
            con.out(
                con.t(
                    "ℹ Gebühren: wird nach dem ersten Start mit echten Werten geprüft.",
                    "ℹ Fees: checked with real values after the first start.",
                )
            )
    con.out("")
    baseline = await findings_for(service.db, current if exists else defaults())
    capital_changed = exists and Decimal(values["start_capital_eur"]) != Decimal(
        current["start_capital_eur"]
    )
    question = (
        ("Neuen Testlauf mit diesen Werten starten?", "Start a new test run with these values?")
        if capital_changed
        else ("So übernehmen?", "Use these settings?")
    )
    if not await _confirm_and_save(
        con, findings, baseline, False, False, question, default_yes=not capital_changed
    ):
        con.out(con.t("Nichts geändert.", "Nothing changed."))
        return REFUSED
    if not exists:
        await service.seed(values, "wizard")
        con.out(con.c("32", "✓ ") + con.t("Profil gespeichert.", "Profile saved."))
        return OK
    if capital_changed:
        await service.request_newrun(values, "wizard")
        con.out(
            con.c("32", "✓ ")
            + con.t(
                "Neuer Testlauf beauftragt – er beginnt beim nächsten Start der App.",
                "New test run ordered – it begins at the next start of the app.",
            )
        )
        return OK
    changes = {k: v for k, v in values.items() if current.get(k) != v}
    result = await service.update(changes, "wizard", accept_warnings=True)
    con.out(con.c("32", "✓ ") + con.t("Gespeichert.", "Saved."))
    if result.restart_required:
        con.out(
            con.t(
                "ℹ Chains wirken nach: ./tulipa restart", "ℹ Chains apply after: ./tulipa restart"
            )
        )
    return OK


async def cmd_doctor(con: Console, service: ProfileService, settings: Any) -> int:
    """Machine-readable lines for ``./tulipa doctor`` (Bash only prints them)."""
    from core.profile import from_settings

    values = await service.values()
    lang = con.lang
    goal = Decimal(values["goal_net_eur"])
    goal_text = (
        con.t(
            f"Ziel +{P.eur(goal, lang)} in {values['goal_days']} Tagen",
            f"goal +{P.eur(goal, lang)} in {values['goal_days']} days",
        )
        if goal > 0
        else con.t("kein Ziel", "no goal")
    )
    con.raw(
        "PROFILE|"
        + con.t(
            f"{P.eur(Decimal(values['start_capital_eur']), lang)} Startkapital, {goal_text}, "
            f"Risikoprofil {PRESET_TITLES[preset_of(values)].de}",
            f"{P.eur(Decimal(values['start_capital_eur']), lang)} start capital, {goal_text}, "
            f"risk profile {PRESET_TITLES[preset_of(values)].en}",
        )
    )
    con.raw("CHAINS|" + fmt_value("chains", values["chains"], lang))
    env = from_settings(settings)
    explicit: set[str] = getattr(settings, "model_fields_set", set())  # from env / .env
    for key, value in env.items():
        if SPECS[key].settings_attr not in explicit:
            continue  # a built-in default is not a difference worth mentioning
        same = (
            value == values[key]
            if SPECS[key].kind == "set"
            else Decimal(value) == Decimal(values[key])
        )
        if not same:
            con.raw(f"DIFF|{key}|{fmt_value(key, value, lang)}|{fmt_value(key, values[key], lang)}")
    meta = await service.meta()
    con.raw(f"CONFIRMED|{'yes' if meta.get('confirmed_at') else 'no'}")
    return OK


# ------------------------------------------------------------------------- entry point
async def run(args: Any, db_path: str | Path, settings: Any, con: Console | None = None) -> int:
    """Dispatch for ``python -m core.cli config|newrun|wizard`` (see core/cli.py)."""
    con = con or Console.system(settings.language == "de")
    try:
        overrides = option_values(
            getattr(args, "capital", None),
            getattr(args, "goal", None),
            getattr(args, "goal_days", None),
            getattr(args, "risk", None),
            getattr(args, "chains", None),
            getattr(args, "test_days", None),
        )
        overrides.update(parse_pairs(getattr(args, "pairs", None) or []))
    except ProfileError as exc:
        error(con, exc)
        return INVALID
    action = getattr(args, "action", None) or args.cmd
    if action == "init" and getattr(args, "dry_run", False):
        return await cmd_init(con, None, overrides, args.accept_warnings, dry_run=True)
    db = Database(db_path)
    await db.connect()
    try:
        service = ProfileService(db, settings)
        if action == "init":
            return await cmd_init(con, service, overrides, args.accept_warnings)
        if action == "exists":  # installer: 0 = a profile exists, 1 = none (never seeds)
            return OK if await service.exists() else REFUSED
        if action in ("wizard", "config"):
            return await wizard(con, service)  # creates the profile only when confirmed
        if not await service.exists():
            await service.seed()
        if action == "show":
            return await cmd_show(con, service, args.json)
        if action == "set":
            if not overrides:
                con.out(
                    con.t(
                        "Beispiel: ./tulipa config set max_open_positions=3",
                        "Example: ./tulipa config set max_open_positions=3",
                    )
                )
                return INVALID
            return await cmd_set(con, service, overrides, args.accept_warnings, args.yes, args.json)
        if action == "preset":
            try:
                preset = preset_values(args.name)
            except ProfileError as exc:
                error(con, exc)
                return INVALID
            return await cmd_set(con, service, preset, args.accept_warnings, args.yes, args.json)
        if action == "check":
            tpd = Decimal(str(getattr(args, "trades_per_day", None) or P.DEFAULT_TRADES_PER_DAY))
            if not tpd.is_finite() or tpd <= 0 or tpd > 10_000:
                con.out(con.t("--trades-per-day: Zahl > 0", "--trades-per-day: number > 0"))
                return INVALID
            return await cmd_check(con, service, overrides, args.json, tpd)
        if action == "history":
            return await cmd_history(con, service, args.json)
        if action == "doctor":
            return await cmd_doctor(con, service, settings)
        if action == "newrun":
            return await cmd_newrun(con, service, overrides, args.accept_warnings, args.yes)
        return INVALID
    finally:
        await db.close()
