"""Profile = one test run (start capital) + the rules that drive future decisions (v1.2.0).

ONE place describes every user-adjustable setting (``REGISTRY``). Validation, API, CLI,
setup wizard, dashboard and docs are all fed from it, so a new setting needs only a new
``SettingSpec`` entry here.

Storage (migration 3): ``profile`` (current values as text), ``profile_changes``
(append-only history), ``profile_meta`` (revision counter, confirmation, the profile the
current test run started with) and ``archived_runs``.

Rules of the game (docs/DECISIONS.md D34–D38):

* The database wins. ``TULIPA_*`` environment values are only seeds for the very first
  start; afterwards ``./tulipa config`` or the dashboard change the profile.
* The values are copied onto the (mutable) ``Settings`` object. The risk manager, agents
  and tests keep reading ``settings.max_open_positions`` etc. – their logic is untouched.
* ``apply_mode``: ``live`` = next decision, ``restart`` = after an orderly restart,
  ``new_run`` = only with a new test run. The start capital is part of the ledger
  (``RiskManager.verify_consistency``), so changing it without a new run would trigger a
  safety stop; ``update()`` therefore refuses it (TUL-704).
* Hard limits only protect against crashes and nonsense. Everything else is allowed and
  gets an explanation from ``core.plausibility`` instead.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Literal

from core import clock
from core.config import Settings
from core.errors import (
    CAPITAL_NEEDS_NEW_RUN,
    INVALID_INPUT,
    NEW_RUN_STARTED,
    PROFILE_INVALID_STORED,
)
from core.money import ZERO, D
from database.db import Database

log = logging.getLogger("tulipa")

Kind = Literal["money", "percent", "number", "int", "days", "set"]
ApplyMode = Literal["live", "restart", "new_run"]
Source = Literal["wizard", "dashboard", "cli", "seed", "newrun"]
SOURCES: tuple[str, ...] = ("wizard", "dashboard", "cli", "seed", "newrun")

ALL_CHAINS: tuple[str, ...] = ("solana", "ethereum", "base")
PENDING_NEWRUN = "pending_newrun"  # key in ``settings``: a requested new test run (JSON)
_UPSERT = (
    "INSERT INTO profile(key, value, updated_at) VALUES(?, ?, ?) ON CONFLICT(key) "
    "DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at"
)
_CHANGE = "INSERT INTO profile_changes(ts, key, old, new, source, note) VALUES(?, ?, ?, ?, ?, ?)"

# TUL codes used by this module (catalog: core/errors.py).
INVALID_STORED = PROFILE_INVALID_STORED
INVALID_VALUE = INVALID_INPUT


@dataclass(frozen=True)
class Bilingual:
    de: str
    en: str

    def as_dict(self) -> dict[str, str]:
        return {"de": self.de, "en": self.en}


@dataclass(frozen=True)
class SettingSpec:
    """One adjustable setting. Values travel as normalized strings (Decimal-safe)."""

    key: str
    kind: Kind
    default: str
    group: Literal["run", "goal", "risk", "chains"]
    apply_mode: ApplyMode
    title: Bilingual
    help: Bilingual
    example: Bilingual
    unit: Bilingual
    hard_min: Decimal | None = None
    hard_max: Decimal | None = None
    min_exclusive: bool = False  # True: value must be > hard_min (e.g. percentages > 0)
    decimals: int = 0
    choices: tuple[str, ...] = ()
    attr: str = ""  # attribute on ``Settings`` (default: same as key)

    @property
    def settings_attr(self) -> str:
        return self.attr or self.key

    def as_dict(self) -> dict[str, object]:
        return {
            "key": self.key,
            "kind": self.kind,
            "default": self.default,
            "group": self.group,
            "apply_mode": self.apply_mode,
            "title": self.title.as_dict(),
            "help": self.help.as_dict(),
            "example": self.example.as_dict(),
            "unit": self.unit.as_dict(),
            "min": None if self.hard_min is None else str(self.hard_min),
            "max": None if self.hard_max is None else str(self.hard_max),
            "min_exclusive": self.min_exclusive,
            "decimals": self.decimals,
            "choices": list(self.choices),
        }


B = Bilingual
EUR = B("€", "€")
PCT = B("%", "%")
DAYS = B("Tage", "days")

# Why these hard limits: they only stop values that would break the program (division by
# zero, overflow, nonsense like 0 open positions). 100,000,000 € keeps every amount far
# inside Decimal's 28 digits; 3650 days = 10 years; 50 open positions is far beyond what
# the data pipeline can watch (90 tokens per chain) and keeps the monitor loop short.
REGISTRY: tuple[SettingSpec, ...] = (
    SettingSpec(
        "start_capital_eur",
        "money",
        "100",
        "run",
        "new_run",
        B("Startkapital", "Start capital"),
        B(
            "Virtuelles Spielgeld, mit dem der Testlauf beginnt. Ändern geht nur mit einem "
            "neuen Testlauf.",
            "Virtual play money the test run starts with. Changing it needs a new test run.",
        ),
        B("z. B. 100 oder 500", "e.g. 100 or 500"),
        EUR,
        Decimal(1),
        Decimal(100_000_000),
        decimals=2,
    ),
    SettingSpec(
        "test_phase_days",
        "days",
        "30",
        "run",
        "live",
        B("Testdauer", "Test duration"),
        B(
            "Nach so vielen Tagen erstellt Tulipa den Abschlussbericht. Der Bot läuft danach "
            "weiter.",
            "After this many days Tulipa writes the final report. The bot keeps running.",
        ),
        B("z. B. 30", "e.g. 30"),
        DAYS,
        Decimal(1),
        Decimal(3650),
    ),
    SettingSpec(
        "goal_net_eur",
        "money",
        "1000",
        "goal",
        "live",
        B("Gewinnziel (netto)", "Profit goal (net)"),
        B(
            "Wie viel Gewinn nach allen Kosten du erreichen möchtest. 0 = kein Ziel.",
            "How much profit after all costs you would like to reach. 0 = no goal.",
        ),
        B("z. B. 20", "e.g. 20"),
        EUR,
        Decimal(0),
        Decimal(1_000_000_000),
        decimals=2,
    ),
    SettingSpec(
        "goal_days",
        "days",
        "30",
        "goal",
        "live",
        B("Zeitraum für das Ziel", "Period for the goal"),
        B(
            "In wie vielen Tagen das Gewinnziel erreicht sein soll.",
            "In how many days the profit goal should be reached.",
        ),
        B("z. B. 30", "e.g. 30"),
        DAYS,
        Decimal(1),
        Decimal(3650),
    ),
    SettingSpec(
        "max_risk_per_trade_pct",
        "percent",
        "0.25",
        "risk",
        "live",
        B("Höchstes Risiko pro Trade", "Max risk per trade"),
        B(
            "So viel Prozent des Kapitals darf ein einzelner Trade höchstens verlieren, "
            "wenn der Stop-Loss greift (inklusive Kosten).",
            "The most a single trade may lose if its stop-loss triggers, in percent of "
            "capital (costs included).",
        ),
        B("0,25 % von 100 € = 0,25 €", "0.25 % of €100 = €0.25"),
        PCT,
        Decimal(0),
        Decimal(100),
        min_exclusive=True,
        decimals=4,
    ),
    SettingSpec(
        "max_position_pct",
        "percent",
        "2",
        "risk",
        "live",
        B("Höchste Positionsgröße", "Max position size"),
        B(
            "So viel Prozent des Kapitals darf in einer einzelnen Position stecken.",
            "The largest share of capital a single position may use.",
        ),
        B("2 % von 100 € = 2,00 €", "2 % of €100 = €2.00"),
        PCT,
        Decimal(0),
        Decimal(100),
        min_exclusive=True,
        decimals=4,
    ),
    SettingSpec(
        "daily_loss_limit_pct",
        "percent",
        "1",
        "risk",
        "live",
        B("Tagesverlust-Grenze", "Daily loss limit"),
        B(
            "Verliert der Bot an einem Tag so viel Prozent, stoppt er bis Mitternacht "
            "(Berliner Zeit).",
            "If the bot loses this much in one day, it stops until midnight (Berlin time).",
        ),
        B("1 % von 100 € = 1,00 €", "1 % of €100 = €1.00"),
        PCT,
        Decimal(0),
        Decimal(100),
        min_exclusive=True,
        decimals=4,
    ),
    SettingSpec(
        "max_open_positions",
        "int",
        "5",
        "risk",
        "live",
        B("Offene Positionen gleichzeitig", "Open positions at once"),
        B(
            "So viele Positionen dürfen gleichzeitig offen sein.",
            "How many positions may be open at the same time.",
        ),
        B("z. B. 5", "e.g. 5"),
        B("Stück", "positions"),
        Decimal(1),
        Decimal(50),
    ),
    SettingSpec(
        "min_reward_risk",
        "number",
        "2",
        "risk",
        "live",
        B("Mindest-Chance-Risiko", "Min reward:risk"),
        B(
            "Ein Trade wird nur eröffnet, wenn der mögliche Gewinn nach Kosten mindestens so "
            "viel Mal größer ist als der mögliche Verlust.",
            "A trade is only opened if the possible gain after costs is at least this many "
            "times the possible loss.",
        ),
        B("2 = Gewinnchance mindestens doppelt so groß", "2 = possible gain at least twice"),
        B(": 1", ": 1"),
        Decimal(1),
        Decimal(20),
        decimals=2,
    ),
    SettingSpec(
        "reentry_cooldown_hours",
        "int",
        "24",
        "risk",
        "live",
        B("Pause nach Verlust", "Pause after a loss"),
        B(
            "So viele Stunden kauft der Bot einen Token nicht erneut, nachdem er damit "
            "Verlust gemacht hat (keine Rettungskäufe).",
            "For this many hours the bot does not buy a token again after a loss on it "
            "(no rescue buys).",
        ),
        B("z. B. 24", "e.g. 24"),
        B("Stunden", "hours"),
        Decimal(0),
        Decimal(720),
    ),
    SettingSpec(
        "chains",
        "set",
        ",".join(ALL_CHAINS),
        "chains",
        "restart",
        B("Chains", "Chains"),
        B(
            "Auf welchen Blockchains der Bot nach neuen Token sucht. Offene Positionen einer "
            "abgewählten Chain werden weiter überwacht und regulär geschlossen.",
            "Which blockchains the bot searches for new tokens. Open positions on a chain "
            "you switch off are still monitored and closed normally.",
        ),
        B("z. B. solana,base", "e.g. solana,base"),
        B("", ""),
        choices=ALL_CHAINS,
    ),
)
SPECS: dict[str, SettingSpec] = {s.key: s for s in REGISTRY}
RULE_KEYS: tuple[str, ...] = (
    "max_risk_per_trade_pct",
    "max_position_pct",
    "daily_loss_limit_pct",
    "max_open_positions",
    "min_reward_risk",
    "reentry_cooldown_hours",
)

# Risk presets only set the six rule values. "standard" is exactly v1.1.0. The other two
# were checked with core.plausibility (no contradictions, max_open × position ≤ 100 %),
# see docs/DECISIONS.md D37.
PRESETS: dict[str, dict[str, str]] = {
    "vorsichtig": dict(
        zip(RULE_KEYS, ("0.1", "1", "0.5", "3", "2", "48"), strict=True),
    ),
    "standard": dict(
        zip(RULE_KEYS, ("0.25", "2", "1", "5", "2", "24"), strict=True),
    ),
    "mutig": dict(
        zip(RULE_KEYS, ("0.5", "5", "3", "8", "2", "12"), strict=True),
    ),
}
PRESET_ALIASES = {"cautious": "vorsichtig", "bold": "mutig", "default": "standard"}
PRESET_TITLES: dict[str, Bilingual] = {
    "vorsichtig": B("Vorsichtig", "Cautious"),
    "standard": B("Standard", "Standard"),
    "mutig": B("Mutig", "Bold"),
    "custom": B("Eigene Werte", "Custom"),
}


class ProfileError(ValueError):
    """A value or an operation the profile refuses. Carries a TUL code and DE/EN text."""

    def __init__(self, code: str, key: str, de: str, en: str) -> None:
        super().__init__(en)
        self.code = code
        self.key = key
        self.de = de
        self.en = en

    def as_dict(self) -> dict[str, object]:
        return {"code": self.code, "key": self.key, "message": {"de": self.de, "en": self.en}}


# ---------------------------------------------------------------------------- parsing
def _invalid(spec: SettingSpec, de: str, en: str) -> ProfileError:
    return ProfileError(INVALID_VALUE, spec.key, f"{spec.title.de}: {de}", f"{spec.title.en}: {en}")


def _decimal(spec: SettingSpec, raw: object) -> Decimal:
    if isinstance(raw, bool):
        raise _invalid(spec, "keine Zahl.", "not a number.")
    if isinstance(raw, int | Decimal):
        value = Decimal(raw)
    else:
        text = str(raw).strip().replace("€", "").replace("%", "").replace(" ", "")
        text = text.replace(" ", "")
        if "," in text and "." in text:  # German style 1.234,56
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", ".")
        try:
            value = Decimal(text)
        except InvalidOperation:
            raise _invalid(spec, "keine Zahl.", "not a number.") from None
    if not value.is_finite():
        raise _invalid(spec, "keine gültige Zahl.", "not a valid number.")
    return value


def _fmt_limit(value: Decimal) -> str:
    return format(value.normalize(), "f")


def parse_value(key: str, raw: object) -> str:
    """Validate one value against the hard limits; return its normalized string."""
    spec = SPECS.get(key)
    if spec is None:
        raise ProfileError(
            INVALID_VALUE, key, f"Unbekannte Einstellung: {key}", f"Unknown setting: {key}"
        )
    if spec.kind == "set":
        items = raw if isinstance(raw, list | tuple | set | frozenset) else str(raw).split(",")
        chosen = {str(i).strip().lower() for i in items if str(i).strip()}
        unknown = sorted(chosen - set(spec.choices))
        if unknown:
            raise _invalid(
                spec,
                f"unbekannt: {', '.join(unknown)} (möglich: {', '.join(spec.choices)}).",
                f"unknown: {', '.join(unknown)} (possible: {', '.join(spec.choices)}).",
            )
        if not chosen:
            raise _invalid(spec, "mindestens eine Chain auswählen.", "choose at least one chain.")
        return ",".join(c for c in spec.choices if c in chosen)
    value = _decimal(spec, raw)
    if spec.kind in ("int", "days") and value != value.to_integral_value():
        raise _invalid(spec, "bitte eine ganze Zahl.", "please enter a whole number.")
    exponent = value.normalize().as_tuple().exponent
    places = -exponent if isinstance(exponent, int) and exponent < 0 else 0
    if places > spec.decimals:
        raise _invalid(
            spec,
            f"höchstens {spec.decimals} Nachkommastellen.",
            f"at most {spec.decimals} decimal places.",
        )
    lo, hi = spec.hard_min, spec.hard_max
    if lo is not None and (value < lo or (spec.min_exclusive and value == lo)):
        op_de = "größer als" if spec.min_exclusive else "mindestens"
        op_en = "greater than" if spec.min_exclusive else "at least"
        raise _invalid(
            spec, f"muss {op_de} {_fmt_limit(lo)} sein.", f"must be {op_en} {_fmt_limit(lo)}."
        )
    if hi is not None and value > hi:
        raise _invalid(spec, f"höchstens {_fmt_limit(hi)}.", f"at most {_fmt_limit(hi)}.")
    if spec.kind in ("int", "days"):
        return str(int(value))
    return _fmt_limit(value)


def validate(changes: Mapping[str, object]) -> dict[str, str]:
    return {key: parse_value(key, raw) for key, raw in changes.items()}


def defaults() -> dict[str, str]:
    return {s.key: s.default for s in REGISTRY}


def from_settings(settings: Settings) -> dict[str, str]:
    """Seed values from ``Settings`` (environment / ``.env``); invalid ones fall back."""
    out: dict[str, str] = {}
    for spec in REGISTRY:
        raw = getattr(settings, spec.settings_attr)
        try:
            out[spec.key] = parse_value(spec.key, raw)
        except ProfileError:
            log.warning("TULIPA_%s=%r is not valid – using %s", spec.key.upper(), raw, spec.default)
            out[spec.key] = spec.default
    return out


def apply_to_settings(
    settings: Settings, values: Mapping[str, str], keys: Sequence[str] | None = None
) -> None:
    """Copy profile values onto the shared ``Settings`` object (typed like the fields)."""
    for key in keys if keys is not None else list(values):
        spec = SPECS.get(key)
        if spec is None or key not in values:
            continue
        raw = values[key]
        typed: object
        if spec.kind in ("int", "days"):
            typed = int(raw)
        elif spec.kind == "set":
            typed = raw
        else:
            typed = Decimal(raw)
        setattr(settings, spec.settings_attr, typed)


def preset_of(values: Mapping[str, str]) -> str:
    """Name of the preset the rule values match, or ``custom``."""
    for name, preset in PRESETS.items():
        if all(Decimal(values.get(k, "NaN")) == Decimal(v) for k, v in preset.items()):
            return name
    return "custom"


def preset_values(name: str) -> dict[str, str]:
    key = PRESET_ALIASES.get(name.strip().lower(), name.strip().lower())
    if key not in PRESETS:
        raise ProfileError(
            INVALID_VALUE,
            "preset",
            f"Unbekanntes Risikoprofil: {name} (vorsichtig, standard, mutig)",
            f"Unknown risk profile: {name} (vorsichtig/cautious, standard, mutig/bold)",
        )
    return dict(PRESETS[key])


def chain_list(value: str) -> list[str]:
    return [c for c in value.split(",") if c]


# ---------------------------------------------------------------------------- service
def severe_signature(findings: list[Any]) -> set[str]:
    """Identity of the severe findings (code + numbers) – what a confirmation refers to."""
    return {
        f"{getattr(f, 'code', '')}:{json.dumps(getattr(f, 'params', {}), sort_keys=True)}"
        for f in findings
        if getattr(f, "severity", "") == "severe"
    }


@dataclass
class ChangeResult:
    changed: dict[str, tuple[str, str]] = field(default_factory=dict)  # key -> (old, new)
    restart_required: bool = False
    findings: list[Any] = field(default_factory=list)

    def as_dict(self) -> dict[str, object]:
        return {
            "changed": {k: {"old": o, "new": n} for k, (o, n) in self.changed.items()},
            "restart_required": self.restart_required,
        }


Checker = Callable[[dict[str, str]], Awaitable[list[Any]]]


class ProfileService:
    """Reads, seeds, changes and syncs the profile. Used by the app, the CLI and the wizard."""

    def __init__(self, db: Database, settings: Settings) -> None:
        self.db = db
        self.settings = settings
        self.rev = 0
        self._values: dict[str, str] = {}
        # Plausibility hook (set by core.plausibility_context.attach): returns findings that have
        # ``severity``; "severe" ones need accept_warnings=True. Never blocks otherwise.
        self.checker: Checker | None = None
        self.listeners: list[Callable[[dict[str, tuple[str, str]], str], None]] = []
        self.invalid_keys: set[str] = set()  # stored values that were broken (TUL-701)

    # ---------------------------------------------------------------- reading
    async def exists(self) -> bool:
        return await self.db.fetchone("SELECT 1 FROM profile LIMIT 1") is not None

    async def _read(self) -> dict[str, str]:
        rows = await self.db.fetchall("SELECT key, value FROM profile")
        stored = {str(r["key"]): str(r["value"]) for r in rows}
        values: dict[str, str] = {}
        for spec in REGISTRY:
            raw = stored.get(spec.key)
            if raw is None:
                values[spec.key] = spec.default
                continue
            try:
                values[spec.key] = parse_value(spec.key, raw)
            except ProfileError:
                # Manually broken value: never crash – default + log + warning (TUL-701).
                log.warning(
                    "profile value %s=%r is invalid – using default %s", spec.key, raw, spec.default
                )
                await self._log(
                    "warning",
                    INVALID_STORED,
                    f"Ungültiger gespeicherter Wert {spec.key}={raw!r} – "
                    f"Standardwert {spec.default} genutzt.",
                    f"Invalid stored value {spec.key}={raw!r} – using default {spec.default}.",
                )
                values[spec.key] = spec.default
                self.invalid_keys.add(spec.key)
        return values

    async def values(self) -> dict[str, str]:
        if not self._values:
            self._values = await self._read()
        return dict(self._values)

    async def meta(self) -> dict[str, Any]:
        row = await self.db.fetchone("SELECT * FROM profile_meta WHERE id = 1")
        if row is None:
            return {"rev": 0, "confirmed_at": None, "run_started_at": None, "run_profile": {}}
        return {
            "rev": int(row["rev"]),
            "confirmed_at": row["confirmed_at"],
            "run_started_at": row["run_started_at"],
            "run_profile": json.loads(row["run_profile_json"] or "{}"),
        }

    async def history(self, limit: int = 50, since: str | None = None) -> list[dict[str, Any]]:
        sql = "SELECT * FROM profile_changes"
        params: tuple[Any, ...] = ()
        if since:
            sql += " WHERE ts >= ?"
            params = (since,)
        sql += " ORDER BY id DESC LIMIT ?"
        rows = await self.db.fetchall(sql, (*params, limit))
        return [
            {
                "id": r["id"],
                "ts": r["ts"],
                "key": r["key"],
                "old": r["old"],
                "new": r["new"],
                "source": r["source"],
                "note": r["note"],
            }
            for r in rows
        ]

    # ---------------------------------------------------------------- startup
    async def prepare(self) -> dict[str, Any]:
        """App start: load or seed once, apply a pending new run, copy onto Settings.

        Must run before the risk manager loads its state (``api/main.py`` lifespan).
        """
        self.invalid_keys = set()
        seeded = False
        if not await self.exists():
            await self.seed()
            seeded = True
        self._values = await self._read()
        newrun = await self.apply_pending_newrun()
        apply_to_settings(self.settings, self._values)
        self.rev = int((await self.meta())["rev"])
        return {"seeded": seeded, "new_run": newrun}

    async def reconstruct_start_capital(self) -> Decimal | None:
        """Upgrade path: start = cash + Σ open cost − Σ closed P&L (inverse of
        ``RiskManager.verify_consistency``). None if there is no ledger yet."""
        row = await self.db.fetchone("SELECT cash_eur FROM risk_state WHERE id = 1")
        if row is None:
            return None
        closed = await self.db.fetchall("SELECT pnl_eur FROM positions WHERE status = 'closed'")
        opened = await self.db.fetchall("SELECT cost_eur FROM positions WHERE status = 'open'")
        return (
            D(row["cash_eur"])
            + sum((D(r["cost_eur"]) for r in opened), ZERO)
            - sum((D(r["pnl_eur"]) for r in closed), ZERO)
        )

    async def seed(
        self, values: Mapping[str, str] | None = None, source: Source = "seed"
    ) -> dict[str, str]:
        """Write the first profile. On an upgraded database the start capital comes from
        the ledger, never from the environment – so an upgrade can never cause a halt."""
        seed = dict(values) if values is not None else from_settings(self.settings)
        start = await self.reconstruct_start_capital()
        if start is not None:
            # Ledger arithmetic is exact Decimal, so this is the original amount. Rounded to
            # cents (the registry's precision); verify_consistency tolerates 0.000001 €, and a
            # ledger that is off by more was already inconsistent in v1.1.0.
            text = _fmt_limit(start.quantize(Decimal("0.01")))
            if text != seed["start_capital_eur"]:
                log.info(
                    "start capital from the ledger (%s €) differs from TULIPA_START_CAPITAL_EUR "
                    "(%s €) – using the ledger",
                    text,
                    seed["start_capital_eur"],
                )
            seed["start_capital_eur"] = text
        now = clock.iso(clock.now())
        async with self.db.transaction():
            for key, value in seed.items():
                await self.db.execute(
                    _UPSERT,
                    (key, value, now),
                )
                await self.db.execute(
                    _CHANGE,
                    (now, key, None, value, source, ""),
                )
            run_started = await self._run_started_at() or now
            await self.db.execute(
                "INSERT INTO profile_meta(id, rev, confirmed_at, run_started_at, run_profile_json) "
                "VALUES(1, 1, ?, ?, ?) ON CONFLICT(id) DO UPDATE SET "
                "rev = profile_meta.rev + 1, run_started_at = excluded.run_started_at, "
                "run_profile_json = excluded.run_profile_json",
                (
                    now if source == "wizard" else None,
                    run_started,
                    json.dumps(seed, sort_keys=True),
                ),
            )
        self._values = dict(seed)
        return dict(seed)

    async def _run_started_at(self) -> str | None:
        row = await self.db.fetchone("SELECT started_at FROM test_phase WHERE id = 1")
        return str(row["started_at"]) if row else None

    # ---------------------------------------------------------------- changes
    async def check(self, candidate: Mapping[str, str]) -> list[Any]:
        return await self.checker(dict(candidate)) if self.checker else []

    async def update(
        self,
        changes: Mapping[str, object],
        source: Source,
        note: str = "",
        accept_warnings: bool = False,
    ) -> ChangeResult:
        """Change rules while the bot runs. Validates, stores profile + history in ONE
        transaction, bumps the revision and applies ``live`` values at once."""
        clean = validate(changes)
        current = await self.values()
        if "start_capital_eur" in clean and Decimal(clean["start_capital_eur"]) != Decimal(
            current["start_capital_eur"]
        ):
            raise ProfileError(
                CAPITAL_NEEDS_NEW_RUN,
                "start_capital_eur",
                "Das Startkapital gehört zum Testlauf. Ändern geht nur mit einem neuen Testlauf "
                "(./tulipa newrun oder Einstellungen → Neuen Testlauf starten).",
                "The start capital belongs to the test run. Change it with a new test run "
                "(./tulipa newrun or Settings → Start a new test run).",
            )
        clean.pop("start_capital_eur", None)
        candidate = {**current, **clean}
        result = ChangeResult(findings=await self.check(candidate))
        unseen = severe_signature(result.findings) - severe_signature(await self.check(current))
        if unseen and not accept_warnings:
            # Only a severe finding the operator has not seen in this exact form needs a
            # confirmation – otherwise every small change of a profile with an (accepted)
            # ambitious goal would ask again (D38).
            raise ProfileError(
                "CONFIRM",
                "accept_warnings",
                "Die Einordnung meldet einen schweren Hinweis (■). Speichern geht trotzdem – "
                "bitte ausdrücklich bestätigen.",
                "The check reports a severe note (■). You can still save – please confirm "
                "explicitly.",
            )
        changed = {k: (current[k], v) for k, v in clean.items() if current[k] != v}
        result.changed = changed
        result.restart_required = any(SPECS[k].apply_mode == "restart" for k in changed)
        now = clock.iso(clock.now())
        async with self.db.transaction():
            for key, (old, new) in changed.items():
                await self.db.execute(
                    _UPSERT,
                    (key, new, now),
                )
                await self.db.execute(
                    _CHANGE,
                    (now, key, old, new, source, note[:200]),
                )
            # Saving (even without changes) counts as "the operator looked at it".
            await self.db.execute(
                "UPDATE profile_meta SET rev = rev + ?, "
                "confirmed_at = COALESCE(confirmed_at, ?) WHERE id = 1",
                (1 if changed else 0, now if source in ("wizard", "dashboard", "cli") else None),
            )
        self._values = candidate
        if changed:
            self.rev = int((await self.meta())["rev"])
            live = [k for k in changed if SPECS[k].apply_mode == "live"]
            apply_to_settings(self.settings, self._values, live)
            text = ", ".join(f"{k}: {o} → {n}" for k, (o, n) in changed.items())
            await self._log(
                "info",
                None,
                f"Einstellungen geändert ({source}): {text}",
                f"Settings changed ({source}): {text}",
            )
            for listener in self.listeners:
                listener(changed, source)
        return result

    async def confirm(self) -> None:
        await self.db.execute(
            "UPDATE profile_meta SET confirmed_at = COALESCE(confirmed_at, ?) WHERE id = 1",
            (clock.iso(clock.now()),),
        )

    async def sync(self) -> dict[str, tuple[str, str]]:
        """Pick up changes made by another process (``./tulipa config``), like
        ``RiskManager.sync_from_db``. Called from the 5-second health loop."""
        row = await self.db.fetchone("SELECT rev FROM profile_meta WHERE id = 1")
        if row is None or int(row["rev"]) == self.rev:
            return {}
        old = dict(self._values)
        self._values = await self._read()
        self.rev = int(row["rev"])
        changed = {k: (old.get(k, ""), v) for k, v in self._values.items() if old.get(k) != v}
        live = [k for k in changed if SPECS[k].apply_mode == "live"]
        apply_to_settings(self.settings, self._values, live)
        if changed:
            for listener in self.listeners:
                listener(changed, "cli")
        return changed

    # ---------------------------------------------------------------- new test run
    async def request_newrun(self, values: Mapping[str, object], source: Source) -> dict[str, str]:
        """Store a new-run order; it is applied on the next start, before the risk
        manager loads (``apply_pending_newrun``). Returns the validated values."""
        clean = validate(values)
        candidate = {**(await self.values()), **clean}
        await self.db.set_setting(
            PENDING_NEWRUN,
            json.dumps(
                {"values": candidate, "source": source, "requested_at": clock.iso(clock.now())}
            ),
        )
        return candidate

    async def apply_pending_newrun(self) -> dict[str, Any] | None:
        raw = await self.db.get_setting(PENDING_NEWRUN)
        if not raw:
            return None
        try:
            order = json.loads(raw)
            values = validate(order["values"])
            source = order.get("source", "cli")
        except (ValueError, KeyError, TypeError, ProfileError) as exc:
            log.warning("ignoring invalid new-run order: %s", exc)
            await self.db.delete_setting(PENDING_NEWRUN)
            return None
        return await apply_new_run(self, values, source if source in SOURCES else "cli")

    # ---------------------------------------------------------------- helpers
    async def _log(self, level: str, code: str | None, de: str, en: str) -> None:
        await self.db.execute(
            "INSERT INTO logs(ts, level, agent, code, message_de, message_en, details, "
            "chain, address) VALUES(?, ?, 'CONFIG', ?, ?, ?, NULL, NULL, NULL)",
            (clock.iso(clock.now()), level, code, de, en),
        )


# Tables a new test run empties (trading data of the run). Kept: settings, profile,
# profile_changes, archived_runs, sessions, login_attempts, logs, strategies,
# strategy_proposals, candles, token_analyses, snapshots, agents, outages (D36).
RESET_TABLES: tuple[str, ...] = (  # order matters: fees -> trades -> positions (FKs)
    "fees",
    "trades",
    "positions",
    "performance",
    "daily_stats",
    "kill_switch_events",
    "test_phase",
    "reports",
    "risk_state",
)


async def apply_new_run(
    service: ProfileService, values: Mapping[str, str], source: Source
) -> dict[str, Any]:
    """Backup → archive the old run → reset trading data → new profile. One transaction
    after the backup; the pending order is removed in the same transaction (exactly once).

    A manual emergency stop survives a new run (only an operator releases it)."""
    db, settings = service.db, service.settings
    now = clock.now()
    stamp = now.strftime("%Y%m%d-%H%M%S")
    backup = Path(settings.backup_dir) / f"tulipa-before-newrun-{stamp}.db"
    await db.backup_to(backup)

    old = await service.values()
    clean = validate(values)
    new_values = {**old, **clean}
    risk = await db.fetchone("SELECT * FROM risk_state WHERE id = 1")
    closed = await db.fetchall("SELECT pnl_eur FROM positions WHERE status = 'closed'")
    opened = await db.fetchall("SELECT cost_eur FROM positions WHERE status = 'open'")
    cash = D(risk["cash_eur"]) if risk else D(old["start_capital_eur"])
    # Open positions are valued at cost (book value) – no market data at startup.
    end_equity = cash + sum((D(r["cost_eur"]) for r in opened), ZERO)
    net = sum((D(r["pnl_eur"]) for r in closed), ZERO)
    started = (
        await service._run_started_at()
        or (await service.meta())["run_started_at"]
        or clock.iso(now)
    )
    manual_kill = bool(risk["manual_kill"]) if risk else False
    manual_kill_at = risk["manual_kill_at"] if risk else None
    ts = clock.iso(now)

    async with db.transaction():
        run_id = await db.execute(
            "INSERT INTO archived_runs(started_at, ended_at, start_capital_eur, end_equity_eur, "
            "net_pnl_eur, trades, profile_json, backup_file) VALUES(?, ?, ?, ?, ?, ?, ?, ?)",
            (
                started,
                ts,
                old["start_capital_eur"],
                str(end_equity),
                str(net),
                len(closed),
                json.dumps(old, sort_keys=True),
                backup.name,
            ),
        )
        for table in RESET_TABLES:
            await db.execute(f"DELETE FROM {table}")
        await db.execute("UPDATE tokens SET status = 'expired' WHERE status = 'traded'")
        if manual_kill:
            start = new_values["start_capital_eur"]
            await db.execute(
                "INSERT INTO risk_state(id, cash_eur, peak_equity_eur, trading_day, "
                "day_start_equity_eur, daily_limit_active, manual_kill, manual_kill_at, "
                "system_halt, system_halt_reason, updated_at) "
                "VALUES(1, ?, ?, ?, ?, 0, 1, ?, 0, NULL, ?)",
                (start, start, clock.berlin_today(now).isoformat(), start, manual_kill_at, ts),
            )
        for key, new in new_values.items():
            if old.get(key) == new:
                continue
            await db.execute(
                _UPSERT,
                (key, new, ts),
            )
            await db.execute(
                _CHANGE,
                (ts, key, old.get(key), new, "newrun", f"run {run_id} archived, via {source}"),
            )
        await db.execute(
            "UPDATE profile_meta SET rev = rev + 1, run_started_at = ?, run_profile_json = ?, "
            "confirmed_at = COALESCE(confirmed_at, ?) WHERE id = 1",
            (ts, json.dumps(new_values, sort_keys=True), ts),
        )
        await db.execute("DELETE FROM settings WHERE key = ?", (PENDING_NEWRUN,))
    service._values = new_values
    await service._log(
        "info",
        NEW_RUN_STARTED,
        f"Neuer Testlauf mit {new_values['start_capital_eur']} € Startkapital. "
        f"Alter Lauf archiviert (Nr. {run_id}), Sicherung: {backup.name}",
        f"New test run with €{new_values['start_capital_eur']} start capital. Old run archived "
        f"(no. {run_id}), backup: {backup.name}",
    )
    return {"archived_run": run_id, "backup_file": backup.name, "values": new_values}


async def archived_runs(db: Database, limit: int = 20) -> list[dict[str, Any]]:
    rows = await db.fetchall("SELECT * FROM archived_runs ORDER BY id DESC LIMIT ?", (limit,))
    return [
        {
            "id": r["id"],
            "started_at": r["started_at"],
            "ended_at": r["ended_at"],
            "start_capital_eur": r["start_capital_eur"],
            "end_equity_eur": r["end_equity_eur"],
            "net_pnl_eur": r["net_pnl_eur"],
            "trades": r["trades"],
            "backup_file": r["backup_file"],
        }
        for r in rows
    ]
