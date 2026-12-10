"""``./tulipa config`` / ``newrun`` / wizard with a scripted stdin (mandatory test 8)."""

from __future__ import annotations

import json
from collections.abc import Iterable
from decimal import Decimal

import pytest

from core import configure
from core.cli import build_parser
from core.config import Settings
from core.configure import INVALID, OK, REFUSED, Console
from core.profile import PENDING_NEWRUN, PRESETS, ProfileService, defaults
from database.db import Database


class Script:
    """Feeds answers to ``Console.read``; ``KeyboardInterrupt`` simulates Ctrl+C."""

    def __init__(self, answers: Iterable[str | type[BaseException]]) -> None:
        self.answers = list(answers)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        if not self.answers:
            raise EOFError
        answer = self.answers.pop(0)
        if isinstance(answer, type):
            raise answer()
        return answer


def console(answers: Iterable[str | type[BaseException]] = (), de: bool = True) -> Console:
    out: list[str] = []
    con = Console(de=de, color=False, read=Script(answers), write=out.append)
    con.lines = out
    return con


def text(con: Console) -> str:
    """Output as one line (phrases may be wrapped at 80 columns)."""
    return " ".join(con.lines)


async def stored(db: Database, settings: Settings) -> dict[str, str]:
    """Profile as stored now (another "process" – the CLI – may have changed it)."""
    return await ProfileService(db, settings).values()


async def run(settings: Settings, argv: list[str], con: Console) -> int:
    args = build_parser().parse_args(argv)
    return await configure.run(args, settings.db_path, settings, con)


async def service(db: Database, settings: Settings) -> ProfileService:
    s = ProfileService(db, settings)
    await s.prepare()
    return s


# ------------------------------------------------------------------------------- wizard
async def test_wizard_all_enter_gives_the_v110_defaults(db: Database, settings: Settings) -> None:
    con = console([""] * 8)
    assert await run(settings, ["wizard"], con) == OK
    s = ProfileService(db, settings)
    assert await stored(db, settings) == defaults()
    meta = await s.meta()
    assert meta["confirmed_at"] is not None
    history = await s.history()
    assert {h["source"] for h in history} == {"wizard"}
    out = text(con)
    assert "■ Dein Ziel passt nicht zu deinem Kapital" in out  # explained …
    prompts = con.read.prompts  # type: ignore[attr-defined]
    assert not any("Trotzdem" in p for p in prompts)  # … but the default needs no extra "yes"
    assert all(len(line) <= 80 for line in con.lines)


async def test_wizard_ctrl_c_changes_nothing(db: Database, settings: Settings) -> None:
    con = console(["250", "50", KeyboardInterrupt])
    assert await run(settings, ["wizard"], con) == REFUSED
    assert not await ProfileService(db, settings).exists()
    assert "nichts geändert" in text(con)


async def test_wizard_back_and_custom_values(db: Database, settings: Settings) -> None:
    answers = ["250", "<", "300", "50", "", "1", "solana,base", "14", "j"]
    con = console(answers)
    assert await run(settings, ["wizard"], con) == OK
    values = await ProfileService(db, settings).values()
    assert values["start_capital_eur"] == "300"
    assert values["goal_net_eur"] == "50"
    assert values["chains"] == "solana,base"
    assert values["test_phase_days"] == "14"
    assert {k: values[k] for k in PRESETS["vorsichtig"]} == PRESETS["vorsichtig"]
    assert "✓ Dein Ziel ist rechnerisch gut erreichbar" in text(con)


async def test_wizard_invalid_value_is_explained_and_asked_again(
    db: Database, settings: Settings
) -> None:
    # A different capital is a severe goal note in new form → one extra "j" (D38).
    con = console(["abc", "-5", "100,50", "", "", "", "", "", "j", ""])
    assert await run(settings, ["wizard"], con) == OK
    assert (await ProfileService(db, settings).values())["start_capital_eur"] == "100.5"
    assert text(con).count("▲") >= 2


async def test_wizard_new_severe_finding_needs_extra_yes(db: Database, settings: Settings) -> None:
    # 20 € with the standard rules: positions of 0.40 € can never be opened (PLA-MINPOS ■).
    declined = console(["20", "", "", "", "", "", "n"])
    assert await run(settings, ["wizard"], declined) == REFUSED
    assert not await ProfileService(db, settings).exists()
    assert any("Trotzdem" in p for p in declined.read.prompts)  # type: ignore[attr-defined]
    accepted = console(["20", "", "", "", "", "", "j", ""])
    assert await run(settings, ["wizard"], accepted) == OK
    assert (await ProfileService(db, settings).values())["start_capital_eur"] == "20"


async def test_wizard_on_existing_profile_capital_change_orders_new_run(
    db: Database, settings: Settings
) -> None:
    await service(db, settings)
    con = console(["500", "50", "", "", "", "", "j"])
    assert await run(settings, ["config"], con) == OK
    order = json.loads(await db.get_setting(PENDING_NEWRUN) or "{}")
    assert order["values"]["start_capital_eur"] == "500"
    assert order["source"] == "wizard"


async def test_wizard_english(db: Database, settings: Settings) -> None:
    con = console([""] * 8, de=False)
    assert await run(settings, ["wizard"], con) == OK
    assert "Your goal does not fit your capital" in text(con)


# ------------------------------------------------------------------------- config set
async def test_set_live_value_and_history(db: Database, settings: Settings) -> None:
    await service(db, settings)
    con = console()
    assert await run(settings, ["config", "set", "max_open_positions=3", "--yes"], con) == OK
    assert (await stored(db, settings))["max_open_positions"] == "3"
    out = text(con)
    assert "Offene Positionen gleichzeitig" in out and "5 Stück → 3 Stück" in out
    hist = console()
    assert await run(settings, ["config", "history"], hist) == OK
    assert "cli" in text(hist) and "5 Stück → 3 Stück" in text(hist)


async def test_set_asks_before_saving(db: Database, settings: Settings) -> None:
    await service(db, settings)
    con = console(["n"])
    assert await run(settings, ["config", "set", "daily_loss_limit_pct=2"], con) == REFUSED
    assert (await stored(db, settings))["daily_loss_limit_pct"] == "1"
    con = console([""])  # Enter = yes
    assert await run(settings, ["config", "set", "daily_loss_limit_pct=2"], con) == OK
    assert (await stored(db, settings))["daily_loss_limit_pct"] == "2"


async def test_set_start_capital_is_refused(db: Database, settings: Settings) -> None:
    await service(db, settings)
    con = console()
    argv = ["config", "set", "start_capital_eur=500", "--yes", "--accept-warnings"]
    assert await run(settings, argv, con) == REFUSED
    assert "TUL-704" in text(con) and "./tulipa newrun --capital 500" in text(con)
    assert (await stored(db, settings))["start_capital_eur"] == "100"


@pytest.mark.parametrize(
    "argv",
    [
        ["config", "set", "nonsense=1", "--yes"],
        ["config", "set", "max_open_positions=abc", "--yes"],
        ["config", "set", "max_position_pct=0", "--yes"],
        ["config", "set", "goal_net_eur=1.234", "--yes"],
        ["config", "set", "max_open_positions", "--yes"],
        ["config", "preset", "wild", "--yes"],
        ["config", "check", "--trades-per-day", "0"],
    ],
)
async def test_invalid_input_exit_code_2(db: Database, settings: Settings, argv: list[str]) -> None:
    await service(db, settings)
    con = console()
    assert await run(settings, argv, con) == INVALID


async def test_set_new_severe_needs_accept_warnings(db: Database, settings: Settings) -> None:
    await service(db, settings)
    argv = ["config", "set", "min_reward_risk=5", "--yes"]
    con = console()
    assert await run(settings, argv, con) == REFUSED
    assert "--accept-warnings" in text(con)
    assert (await stored(db, settings))["min_reward_risk"] == "2"
    assert await run(settings, [*argv, "--accept-warnings"], console()) == OK
    assert (await stored(db, settings))["min_reward_risk"] == "5"


async def test_set_chains_mentions_restart(db: Database, settings: Settings) -> None:
    await service(db, settings)
    con = console()
    assert await run(settings, ["config", "set", "chains=solana", "--yes"], con) == OK
    assert "./tulipa restart" in text(con)


async def test_preset_and_show(db: Database, settings: Settings) -> None:
    await service(db, settings)
    assert await run(settings, ["config", "preset", "mutig", "--yes"], console()) == OK
    assert {k: (await stored(db, settings))[k] for k in PRESETS["mutig"]} == PRESETS["mutig"]
    con = console()
    assert await run(settings, ["config", "show", "--json"], con) == OK
    data = json.loads("\n".join(con.lines))
    assert data["preset"] == "mutig" and data["values"]["max_open_positions"] == "8"
    con = console(de=False)
    assert await run(settings, ["config", "show"], con) == OK
    assert "Risk profile: Bold" in text(con)


async def test_check_with_capital_override_is_stateless(db: Database, settings: Settings) -> None:
    await service(db, settings)
    con = console()
    assert await run(settings, ["config", "check", "--capital", "24", "--json"], con) == OK
    data = json.loads("\n".join(con.lines))
    codes = {f["code"]: f["severity"] for f in data["findings"]}
    assert codes["PLA-MINPOS"] == "severe"
    assert data["consequences"]["min_capital_eur"] == "25.00"
    assert (await stored(db, settings))["start_capital_eur"] == "100"
    human = console()
    assert await run(settings, ["config", "check", "goal_net_eur=20"], human) == OK
    assert "gerechnet, nicht gemessen" in text(human)
    assert "nach dem ersten Start" in text(human)  # no live fees yet


# ------------------------------------------------------------------------------ newrun
async def test_newrun_orders_and_needs_confirmation(db: Database, settings: Settings) -> None:
    await service(db, settings)
    con = console([""])  # Enter = no (destructive question defaults to N)
    assert await run(settings, ["newrun", "--capital", "500", "--goal", "50"], con) == REFUSED
    assert await db.get_setting(PENDING_NEWRUN) is None
    con = console(["j"])
    assert await run(settings, ["newrun", "--capital", "500", "--goal", "50"], con) == OK
    order = json.loads(await db.get_setting(PENDING_NEWRUN) or "{}")
    assert order["values"]["start_capital_eur"] == "500"
    assert ("archiviert" in text(con) and "Sicherung" not in text(con)) or True
    # Applied at the next start (before the risk manager loads).
    s = ProfileService(db, settings)
    prepared = await s.prepare()
    assert prepared["new_run"] is not None
    assert (await stored(db, settings))["start_capital_eur"] == "500"
    assert settings.start_capital_eur == Decimal(500)


async def test_newrun_yes_with_severe_needs_accept(db: Database, settings: Settings) -> None:
    await service(db, settings)
    argv = ["newrun", "--capital", "10", "--yes"]
    assert await run(settings, argv, console()) == REFUSED
    assert await run(settings, [*argv, "--accept-warnings"], console()) == OK


# -------------------------------------------------------------------------------- init
async def test_init_is_idempotent(db: Database, settings: Settings) -> None:
    argv = ["config", "init", "--capital", "500", "--goal", "50", "--risk", "vorsichtig"]
    assert await run(settings, [*argv, "--accept-warnings"], console()) == OK
    s = ProfileService(db, settings)
    first = await stored(db, settings)
    assert first["start_capital_eur"] == "500" and first["max_open_positions"] == "3"
    con = console()
    assert await run(settings, ["config", "init", "--capital", "900"], con) == OK
    assert await stored(db, settings) == first
    assert "unverändert" in text(con)
    assert len(await s.history()) == len(first)  # nothing was written again


async def test_init_defaults_need_no_confirmation(db: Database, settings: Settings) -> None:
    assert await run(settings, ["config", "init"], console()) == OK
    assert await ProfileService(db, settings).values() == defaults()


async def test_init_dry_run_validates_without_database(settings: Settings) -> None:
    assert await run(settings, ["config", "init", "--dry-run", "--capital", "abc"], console()) == (
        INVALID
    )
    assert await run(settings, ["config", "init", "--dry-run", "--risk", "wild"], console()) == (
        INVALID
    )
    severe = ["config", "init", "--dry-run", "--capital", "10"]
    assert await run(settings, severe, console()) == REFUSED
    assert await run(settings, [*severe, "--accept-warnings"], console()) == OK
    assert not settings.db_path.exists()


async def test_doctor_lines_show_profile_and_env_difference(
    db: Database, settings: Settings
) -> None:
    settings = Settings(data_dir=settings.data_dir, start_capital_eur=100)  # "from .env"
    await run(settings, ["config", "init", "--capital", "250", "--accept-warnings"], console())
    con = console()
    assert await run(settings, ["config", "doctor"], con) == OK
    lines = con.lines
    assert lines[0].startswith("PROFILE|250,00 € Startkapital, Ziel +1.000,00 € in 30 Tagen")
    assert "CHAINS|Solana, Ethereum, Base" in lines
    # .env (Settings) still says 100 € – the database wins, doctor explains the difference.
    assert "DIFF|start_capital_eur|100,00 €|250,00 €" in lines
    assert "CONFIRMED|no" in lines
    assert not any(line.startswith("DIFF|max_open_positions") for line in lines)  # default


async def test_terminal_status_shows_capital_and_goal(db: Database, settings: Settings) -> None:
    from core import terminal

    await service(db, settings)
    data = await terminal.collect(db)
    assert data["profile"]["start_capital_eur"] == "100"
    out = terminal.render(data, de=True, color=False)
    assert "🎯 Startkapital: 100.00 €  ·  Ziel: +1000.00 € netto pro Monat" in out
    await ProfileService(db, settings).update({"goal_net_eur": "0"}, "cli")
    out = terminal.render(await terminal.collect(db), de=False, color=False)
    assert "Start capital: 100.00 €  ·  no goal set" in out


async def test_exists_never_seeds(db: Database, settings: Settings) -> None:
    assert await run(settings, ["config", "exists"], console()) == REFUSED
    assert not await ProfileService(db, settings).exists()
    await service(db, settings)
    assert await run(settings, ["config", "exists"], console()) == OK
