"""30-day report (Markdown, German or English). Honest summary, no forecasts.

After day 30 it is generated automatically once (both languages), stored as a file in
``data/reports`` and in the database. The bot keeps running in paper mode – nothing
switches.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from core import clock, testphase
from core.errors import REPORT_READY
from core.money import D
from goals.goal import days_since, evaluate_goal
from trading import metrics

if TYPE_CHECKING:
    from agents.orchestrator import Orchestrator

T = {
    "de": {
        "title": "# Y NOT AI TRADING – 30-Tage-Bericht",
        "interim": (
            "> **Zwischenstand** – die 30-Tage-Testphase läuft noch (Tag {day} von {total})."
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
        "goal": "## Ziel „1.000 € netto pro Monat“",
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
        "actual": "Tatsächliche Monatsrendite (hochgerechnet aus Paper-Daten)",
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
        "c_goal": "Für 1.000 € netto pro Monat wäre beim aktuellen Kapital eine Monatsrendite von "
        "{req} % nötig. Das ist mit diesem Kapital realistisch nicht erreichbar.",
        "c_end": "Es gibt keine Prognose. Der Bot läuft unverändert im Paper-Modus weiter.",
        "minutes": "Min.",
    },
    "en": {
        "title": "# Y NOT AI TRADING – 30-day report",
        "interim": "> **Interim** – the 30-day test phase is still running (day {day} of {total}).",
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
        "goal": '## Goal "€1,000 net per month"',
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
        "actual": "Actual monthly return (extrapolated from paper data)",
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
        "c_goal": "For €1,000 net per month the current capital would need a monthly return of "
        "{req} %. That is not realistically achievable with this capital.",
        "c_end": "There is no forecast. The bot keeps running unchanged in paper mode.",
        "minutes": "min",
    },
}


def _fmt(value: Any, suffix: str = "", digits: int = 2) -> str:
    if value is None:
        return "–"
    return f"{D(value):,.{digits}f}{suffix}"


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
    goal = evaluate_goal(
        view.equity_eur, settings.start_capital_eur, days_since(clock.iso(progress.started_at)), m
    )
    net = view.equity_eur - settings.start_capital_eur
    lines = [t["title"], ""]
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
    lines += [
        "",
        t["goal"],
        "",
        f"- {t['required']}: {_fmt(goal['required_monthly_return_pct'], ' %', 0)}",
    ]
    if goal["enough_data"]:
        lines.append(f"- {t['actual']}: {_fmt(goal['actual_monthly_return_pct'], ' %', 2)}")
    else:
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
    lines += [
        "",
        t["c_goal"].format(req=_fmt(goal["required_monthly_return_pct"], "", 0)),
        "",
        t["c_end"],
        "",
    ]
    return "\n".join(lines)


async def generate_final_if_due(bot: Orchestrator) -> bool:
    """Create the final report once, after day 30. Returns True if it was created now."""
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
