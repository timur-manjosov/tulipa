"""Test-run report (Markdown, German or English). Honest summary, no forecasts.

After the last day of the test phase (default 30 days, set in the profile) it is generated
automatically once (both languages), stored as a file in ``data/reports`` and in the
database. The bot keeps running in paper mode – nothing switches.

v1.2: goal amount and period come from the profile; the report also lists the start
profile of this run, rule changes during the run and earlier (archived) runs. With the
standard profile every v1.1.0 sentence stays word for word the same (tests).
"""

from __future__ import annotations

from decimal import Decimal
from typing import TYPE_CHECKING, Any

from core import clock, testphase
from core import plausibility as P
from core.configure import fmt_value
from core.errors import REPORT_READY
from core.money import D
from core.plausibility_context import run_check
from core.profile import SPECS, archived_runs, from_settings
from goals.goal import PERIOD_DAYS, days_since, evaluate_goal
from trading import metrics

if TYPE_CHECKING:
    from agents.orchestrator import Orchestrator

T: dict[str, dict[str, Any]] = {
    "de": {
        "title": "# Y NOT AI TRADING – {days}-Tage-Bericht",
        "interim": (
            "> **Zwischenstand** – die {total}-Tage-Testphase läuft noch (Tag {day} von {total})."
        ),
        "disclaimer": (
            "> **Nur Paper-Trading mit virtuellem Geld. Keine Finanzberatung.** Paper-Ergebnisse "
            "sind optimistischer als echter Handel (Sniper-Bots, MEV, Latenz) und beweisen nicht, "
            "dass die Strategie mit echtem Geld funktioniert."
        ),
        "period": "Zeitraum",
        "created": "Erstellt",
        "summary": "## Zusammenfassung",
        "start": "Startkapital",
        "end": "Kapital jetzt",
        "net": "Nettoergebnis nach allen Kosten",
        "overall": "## Kennzahlen gesamt",
        "by_chain": "## Nach Chain",
        "by_strategy": "## Nach Strategie",
        "kills": "## Kill-Switch-Ereignisse",
        "outages": "## Datenausfälle",
        "goal": "## Ziel „{target} netto pro Monat“",
        "goal_days": "## Ziel „{target} netto in {days} Tagen“",
        "goal_none": "## Ziel",
        "no_goal": "Kein Gewinnziel gesetzt – es gibt nichts zu vergleichen.",
        "profile": "## Startprofil dieses Testlaufs",
        "setting": "Einstellung",
        "changes": "## Regeländerungen während des Testlaufs",
        "change_line": "- {ts} – {title}: {old} → {new} ({source})",
        "archive": "## Frühere Testläufe",
        "archive_head": "| Start | Ende | Startkapital | Netto | Trades |",
        "sources": {
            "wizard": "Assistent",
            "dashboard": "Dashboard",
            "cli": "Kommandozeile",
            "seed": "Übernahme",
            "newrun": "Neuer Testlauf",
        },
        "conclusion": "## Ehrliches Fazit",
        "none": "Keine.",
        "metric": "Kennzahl",
        "value": "Wert",
        "trades": "Abgeschlossene Trades",
        "win_rate": "Win Rate",
        "avg_win": "Ø Gewinn",
        "avg_loss": "Ø Verlust",
        "pf": "Profit Factor",
        "dd": "Max. Drawdown",
        "hold": "Ø Haltedauer",
        "fees": "Gebühren gesamt",
        "slip": "Slippage-Kosten",
        "pnl": "Netto-P&L",
        "required": "Nötige Monatsrendite beim aktuellen Kapital",
        "required_days": "Nötige Rendite in {days} Tagen beim aktuellen Kapital",
        "actual": "Tatsächliche Monatsrendite (hochgerechnet aus Paper-Daten)",
        "actual_days": "Tatsächliche Rendite pro {days} Tage (hochgerechnet aus Paper-Daten)",
        "too_little": "Zu wenig Daten für eine Aussage (mindestens {t} abgeschlossene Trades und "
        "{d} Tage nötig).",
        "c_none": "Es wurden keine Trades abgeschlossen. Der Bot hat die Risikoregeln eingehalten "
        "und keine Gelegenheit gefunden, die alle Prüfungen bestanden hat. Das ist kein "
        "Fehler, sondern zeigt, wie streng die Filter und Kostenregeln sind.",
        "c_neg": "Das Paper-Ergebnis ist nach allen Kosten **negativ** ({net} €). Mit diesen "
        "Regeln wäre im Testzeitraum Geld verloren gegangen.",
        "c_pos": "Das Paper-Ergebnis ist nach allen Kosten **positiv** ({net} €). Das ist kein "
        "Beweis für echten Handel: Echte Ausführungen wären wahrscheinlich schlechter.",
        "c_costs": "Kosten (Gebühren + Slippage) betrugen {costs} € – das sind {share} des "
        "Ergebnisses vor Kosten.",
        "c_goal": "Für {target} netto pro Monat wäre beim aktuellen Kapital eine Monatsrendite von "
        "{req} % nötig.",
        "c_goal_days": "Für {target} netto in {days} Tagen wäre beim aktuellen Kapital eine "
        "Rendite von {req} % nötig.",
        "c_unrealistic": " Das ist mit diesem Kapital realistisch nicht erreichbar.",
        "c_end": "Es gibt keine Prognose. Der Bot läuft unverändert im Paper-Modus weiter.",
        "minutes": "Min.",
    },
    "en": {
        "title": "# Y NOT AI TRADING – {days}-day report",
        "interim": (
            "> **Interim** – the {total}-day test phase is still running (day {day} of {total})."
        ),
        "disclaimer": (
            "> **Paper trading with virtual money only. Not financial advice.** Paper results are "
            "more optimistic than real trading (sniper bots, MEV, latency) and do not prove that "
            "the strategy works with real money."
        ),
        "period": "Period",
        "created": "Created",
        "summary": "## Summary",
        "start": "Starting capital",
        "end": "Capital now",
        "net": "Net result after all costs",
        "overall": "## Overall metrics",
        "by_chain": "## By chain",
        "by_strategy": "## By strategy",
        "kills": "## Kill switch events",
        "outages": "## Data outages",
        "goal": '## Goal "{target} net per month"',
        "goal_days": '## Goal "{target} net in {days} days"',
        "goal_none": "## Goal",
        "no_goal": "No profit goal set – nothing to compare.",
        "profile": "## Start profile of this test run",
        "setting": "Setting",
        "changes": "## Rule changes during the test run",
        "change_line": "- {ts} – {title}: {old} → {new} ({source})",
        "archive": "## Earlier test runs",
        "archive_head": "| Start | End | Start capital | Net | Trades |",
        "sources": {
            "wizard": "wizard",
            "dashboard": "dashboard",
            "cli": "command line",
            "seed": "taken over",
            "newrun": "new test run",
        },
        "conclusion": "## Honest conclusion",
        "none": "None.",
        "metric": "Metric",
        "value": "Value",
        "trades": "Closed trades",
        "win_rate": "Win rate",
        "avg_win": "Avg win",
        "avg_loss": "Avg loss",
        "pf": "Profit factor",
        "dd": "Max drawdown",
        "hold": "Avg holding time",
        "fees": "Total fees",
        "slip": "Slippage costs",
        "pnl": "Net P&L",
        "required": "Required monthly return at current capital",
        "required_days": "Required return in {days} days at current capital",
        "actual": "Actual monthly return (extrapolated from paper data)",
        "actual_days": "Actual return per {days} days (extrapolated from paper data)",
        "too_little": "Not enough data for a statement (at least {t} closed trades and {d} days "
        "needed).",
        "c_none": "No trades were closed. The bot followed the risk rules and found no "
        "opportunity that passed all checks. This is not an error; it shows how strict "
        "the filters and cost rules are.",
        "c_neg": "The paper result after all costs is **negative** (€{net}). With these rules "
        "money would have been lost in the test period.",
        "c_pos": "The paper result after all costs is **positive** (€{net}). This is no proof "
        "for real trading: real fills would most likely be worse.",
        "c_costs": "Costs (fees + slippage) were €{costs} – that is {share} of the result before "
        "costs.",
        "c_goal": "For {target} net per month the current capital would need a monthly return of "
        "{req} %.",
        "c_goal_days": "For {target} net in {days} days the current capital would need a return "
        "of {req} %.",
        "c_unrealistic": " That is not realistically achievable with this capital.",
        "c_end": "There is no forecast. The bot keeps running unchanged in paper mode.",
        "minutes": "min",
    },
}


def _fmt(value: Any, suffix: str = "", digits: int = 2) -> str:
    if value is None:
        return "–"
    return f"{D(value):,.{digits}f}{suffix}"


def _amount(value: Decimal, lang: str) -> str:
    """Goal amount in running text: "1.000 €" / "€1,000" (decimals only when needed)."""
    return P.eur(value, lang, 0 if value == value.to_integral_value() else 2)


def _ts(value: str | None) -> str:
    return (value or "…")[:16].replace("T", " ")


async def _profile_sections(bot: Orchestrator, t: dict[str, Any], lang: str) -> list[str]:
    """Start profile, rule changes during this run, earlier runs (v1.2)."""
    if bot.profile is None:
        return []
    meta = await bot.profile.meta()
    lines: list[str] = []
    start_values: dict[str, str] = meta.get("run_profile") or {}
    if start_values:
        lines += [t["profile"], "", f"| {t['setting']} | {t['value']} |", "|---|---|"]
        for key, spec in SPECS.items():
            if key in start_values:
                title = getattr(spec.title, lang)
                lines.append(f"| {title} | {fmt_value(key, start_values[key], lang)} |")
        lines.append("")
    since = meta.get("run_started_at")
    changes = [
        c
        for c in reversed(await bot.profile.history(limit=500, since=since))
        if c["source"] not in ("seed", "newrun") and c["key"] in SPECS
    ]
    lines += [t["changes"], ""]
    for c in changes:
        key = c["key"]
        old = fmt_value(key, c["old"], lang) if c["old"] is not None else "–"
        lines.append(
            t["change_line"].format(
                ts=_ts(c["ts"]),
                title=getattr(SPECS[key].title, lang),
                old=old,
                new=fmt_value(key, c["new"], lang),
                source=t["sources"].get(c["source"], c["source"]),
            )
        )
    if not changes:
        lines.append(t["none"])
    lines.append("")
    runs = await archived_runs(bot.db)
    if runs:
        lines += [t["archive"], "", t["archive_head"], "|---|---|---|---|---|"]
        for r in runs:
            lines.append(
                f"| {_ts(r['started_at'])} | {_ts(r['ended_at'])} | "
                f"{_fmt(r['start_capital_eur'], ' €')} | {_fmt(r['net_pnl_eur'], ' €', 4)} | "
                f"{r['trades']} |"
            )
        lines.append("")
    return lines


def _metrics_table(t: dict[str, str], m: dict[str, Any]) -> list[str]:
    rows = [
        (t["trades"], str(m["trades"])),
        (t["pnl"], _fmt(m["net_pnl_eur"], " €", 4)),
        (t["win_rate"], _fmt(m["win_rate_pct"], " %", 1)),
        (t["avg_win"], _fmt(m["avg_win_eur"], " €", 4)),
        (t["avg_loss"], _fmt(m["avg_loss_eur"], " €", 4)),
        (t["pf"], _fmt(m["profit_factor"], "", 2)),
        (t["dd"], _fmt(m["max_drawdown_pct"], " %", 2)),
        (t["hold"], _fmt(m["avg_hold_minutes"], f" {t['minutes']}", 0)),
        (t["fees"], _fmt(m["fees_eur"], " €", 4)),
        (t["slip"], _fmt(m["slippage_eur"], " €", 4)),
    ]
    return [f"| {t['metric']} | {t['value']} |", "|---|---|", *[f"| {a} | {b} |" for a, b in rows]]


async def build_report(bot: Orchestrator, lang: str, final: bool) -> str:
    t = T["en" if lang == "en" else "de"]
    db = bot.db
    settings = bot.settings
    progress = await testphase.progress(db, settings.test_phase_days)
    full = await metrics.full_report(db, settings.start_capital_eur)
    view = await bot.risk.equity()
    trades = await metrics.closed_trades(db)
    m = metrics.compute(trades)
    target = settings.goal_net_eur
    period = settings.goal_days
    goal = evaluate_goal(
        view.equity_eur,
        settings.start_capital_eur,
        days_since(clock.iso(progress.started_at)),
        m,
        target=target,
        period_days=period,
    )
    monthly = period == PERIOD_DAYS
    target_text = _amount(target, lang)
    # The "not realistic" sentence follows the mathematical check (PLA-GOAL ■), as on the
    # dashboard – with the standard profile that is the case, so the text equals v1.1.0.
    unrealistic = False
    if goal["has_goal"]:
        values = await bot.profile.values() if bot.profile else from_settings(settings)
        findings = await run_check(db, values)
        unrealistic = any(f.code == "PLA-GOAL" and f.severity == "severe" for f in findings)
    net = view.equity_eur - settings.start_capital_eur
    lines = [t["title"].format(days=progress.total_days), ""]
    if not final:
        lines += [t["interim"].format(day=progress.day, total=progress.total_days), ""]
    lines += [t["disclaimer"], ""]
    lines += [
        f"- **{t['period']}:** {progress.start_day.isoformat()} – "
        f"{clock.berlin_today().isoformat()}",
        f"- **{t['created']}:** {clock.now().astimezone(clock.BERLIN):%Y-%m-%d %H:%M} (Berlin)",
        "",
        t["summary"],
        "",
        f"- {t['start']}: {_fmt(settings.start_capital_eur, ' €')}",
        f"- {t['end']}: {_fmt(view.equity_eur, ' €', 4)}",
        f"- {t['net']}: {_fmt(net, ' €', 4)}",
        "",
        t["overall"],
        "",
        *_metrics_table(t, full["overall"]),
        "",
    ]
    lines += await _profile_sections(bot, t, lang)
    for key, title in (("by_chain", t["by_chain"]), ("by_strategy", t["by_strategy"])):
        lines += [title, ""]
        if not full[key]:
            lines += [t["none"], ""]
        for name, data in full[key].items():
            lines += [f"### {name}", "", *_metrics_table(t, data), ""]
    kills = await db.fetchall("SELECT * FROM kill_switch_events ORDER BY id")
    lines += [t["kills"], ""]
    lines += [
        f"- {k['ts'][:16].replace('T', ' ')} – {k['kind']}: {k['action']} ({k['reason']})"
        for k in kills
    ] or [t["none"]]
    outages = await db.fetchall("SELECT * FROM outages ORDER BY id")
    lines += ["", t["outages"], ""]
    lines += [
        f"- {o['source']}: {o['started_at'][:16].replace('T', ' ')} – "
        f"{(o['ended_at'] or '…')[:16].replace('T', ' ')}"
        for o in outages
    ] or [t["none"]]
    if not goal["has_goal"]:
        lines += ["", t["goal_none"], "", t["no_goal"]]
    else:
        title = t["goal"] if monthly else t["goal_days"]
        required = t["required"] if monthly else t["required_days"].format(days=period)
        lines += [
            "",
            title.format(target=target_text, days=period),
            "",
            f"- {required}: {_fmt(goal['required_period_return_pct'], ' %', 0)}",
        ]
    if goal["has_goal"] and goal["enough_data"]:
        actual = t["actual"] if monthly else t["actual_days"].format(days=period)
        lines.append(f"- {actual}: {_fmt(goal['actual_period_return_pct'], ' %', 2)}")
    elif goal["has_goal"]:
        lines.append(f"- {t['too_little'].format(t=goal['min_trades'], d=goal['min_days'])}")
    lines += ["", t["conclusion"], ""]
    if m.trades == 0:
        lines.append(t["c_none"])
    else:
        lines.append((t["c_neg"] if net < 0 else t["c_pos"]).format(net=_fmt(net, "", 4)))
        costs = m.fees_eur + m.slippage_eur
        gross = m.net_pnl_eur + costs
        share = f"{costs / gross * 100:.0f} %" if gross > 0 else "> 100 %"
        lines.append("")
        lines.append(t["c_costs"].format(costs=_fmt(costs, "", 4), share=share))
    if goal["has_goal"]:
        sentence = (t["c_goal"] if monthly else t["c_goal_days"]).format(
            target=target_text, days=period, req=_fmt(goal["required_period_return_pct"], "", 0)
        )
        lines += ["", sentence + (t["c_unrealistic"] if unrealistic else "")]
    lines += ["", t["c_end"], ""]
    return "\n".join(lines)


async def generate_final_if_due(bot: Orchestrator) -> bool:
    """Create the final report once, after the last test day. True if it was created now."""
    progress = await testphase.progress(bot.db, bot.settings.test_phase_days)
    if not progress.finished or progress.report_generated_at:
        return False
    bot.settings.report_dir.mkdir(parents=True, exist_ok=True)
    now = clock.iso(clock.now())
    for lang in ("de", "en"):
        content = await build_report(bot, lang, final=True)
        path = bot.settings.report_dir / f"tulipa-30-day-report-{lang}.md"
        path.write_text(content, encoding="utf-8")
        await bot.db.execute(
            "INSERT INTO reports(kind, lang, created_at, path, content) "
            "VALUES('final', ?, ?, ?, ?)",
            (lang, now, str(path), content),
        )
    await bot.db.execute("UPDATE test_phase SET report_generated_at = ? WHERE id = 1", (now,))
    bot.warnings.raise_(REPORT_READY, "report")
    await bot.logger.log_code("info", "LOGGER", REPORT_READY)
    return True
