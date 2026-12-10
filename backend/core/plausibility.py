"""Plausibility check of a profile (v1.2.0): does the goal fit the capital and the rules?

Pure functions only – no database, no network. Nothing here blocks: every combination is
allowed and gets an *explanation* (finding). Interfaces ask for an explicit confirmation
only for "severe" findings (``accept_warnings``).

The model (docs/CONFIGURATION.md) works in shares of the *current* equity, because the
risk manager sizes positions in percent of equity (compound interest):

    p = max_position_pct/100          r = max_risk_per_trade_pct/100
    k = 2·(dex_fee + spread/2 + base_slippage)/100     round trip costs (1.30 % today)
    f = min(p, r/(s + k))             position share: cap or risk budget, whichever binds
    G = f·(g − k)   L = f·(s + k)     gain of a hit / loss of a miss (shares of equity)
    a = −ln(1 − L)   b = ln(1 + G)
    m = (C + T)/C                     goal factor;  d = m^(1/N) − 1 daily return needed
    p_be  = a/(a + b)                 break-even hit rate (growth 0)
    n_all = ln(m)/(b·N)               trades per day needed if EVERY trade wins
    p_req(t) = (ln(m)/(t·N) + a)/(a + b)   hit rate needed at t trades per day (> 1: unreachable)
    t_max = max_open_positions · 1440 / shortest time stop of the active strategies

The model is deliberately optimistic (slots never overlap, no volatility slippage, no
price impact, independent hits). If even this model does not reach the goal, the statement
is robust. All constants that are *conventions* (bands, default pace, fee thresholds) live in
the block below, with the reason for each value. Everything is "calculated", not measured.

Single source of truth: cost parameters come from the chain providers, MIN_POSITION_EUR and
MAX_PRICE_IMPACT from the risk manager, strategy parameters from trading/strategies.py (or
the active versions in the database), MIN_DAYS/MIN_TRADES from goals/goal.py.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal
from typing import Any, Literal

from agents.filter import FilterRules
from chains.evm import BaseProvider, EthereumProvider
from chains.provider import ChainCostParams
from chains.solana import SolanaProvider
from goals.goal import MIN_DAYS, MIN_TRADES
from risk.manager import MAX_PRICE_IMPACT, MIN_POSITION_EUR
from trading.strategies import STRATEGIES

Severity = Literal["ok", "info", "warn", "severe"]
SEVERITY_RANK: dict[str, int] = {"ok": 0, "info": 1, "warn": 2, "severe": 3}
SYMBOL: dict[str, str] = {"ok": "✓", "info": "ℹ", "warn": "▲", "severe": "■"}

# ----------------------------------------------------------------------------- conventions
# Default pace: 5 trades per day. A deliberately conservative ASSUMPTION – there are no real
# trading results yet from which a realistic frequency could be derived (D38).
DEFAULT_TRADES_PER_DAY = Decimal(5)
# Bands for the hit rate needed at the assumed pace. Orientation, not a verdict on markets:
# ≤ 40 % is a hit rate many rule-based strategies claim; 55 % is far above the break-even
# rate of the default rules (≈ 25 %) and above what most published memecoin strategies
# report; above 100 % the goal is arithmetically impossible at that pace (D38).
BAND_OK_MAX = Decimal("0.40")
BAND_INFO_MAX = Decimal("0.55")
BAND_WARN_MAX = Decimal("1")
# Paces shown in the goal table (plus the assumption and the rules' maximum).
TABLE_PACES = (Decimal(10), Decimal(20), Decimal(40))
# Fixed network fee per round trip (buy + sell) as a share of the position, compared with the
# stop distance: from one third it eats a noticeable part of every loss (warn), from two
# thirds the fee alone is most of a stop-loss (severe). Conventions (D38).
FEE_WARN_SHARE_OF_STOP = Decimal(1) / Decimal(3)
FEE_SEVERE_SHARE_OF_STOP = 2 * FEE_WARN_SHARE_OF_STOP
# Pool depth needed for one buy (price impact ≤ MAX_PRICE_IMPACT): 100,000 $ is ~12× the
# filter minimum and already rare for new pools; 1,000,000 $ almost never happens for them.
CAPACITY_WARN_USD = Decimal(100_000)
CAPACITY_SEVERE_USD = Decimal(1_000_000)
# Without a current exchange rate, euro amounts are converted 1:1 to dollars (marked in the
# text). Only used for the pool-depth estimate.
FALLBACK_USD_TO_EUR = Decimal(1)
# Findings that only explain the rules (always present, severity info) – they do not stand in
# the way of the calm PLA-OK sentence.
CONTEXT_CODES = frozenset({"PLA-RISK", "PLA-DAILY"})
# Results are rounded to this many decimal places before they leave the module.
PLACES = Decimal("0.0001")

DEFAULT_COSTS: dict[str, ChainCostParams] = {
    "solana": SolanaProvider.cost,
    "ethereum": EthereumProvider.cost,
    "base": BaseProvider.cost,
}


@dataclass(frozen=True)
class StrategyParams:
    name: str
    stop_pct: Decimal
    tp_pct: Decimal
    time_stop_min: int


def default_strategies() -> list[StrategyParams]:
    return [
        StrategyParams(
            s.name,
            Decimal(s.defaults["stop_pct"]),
            Decimal(s.defaults["tp_pct"]),
            int(s.defaults["time_stop_min"]),
        )
        for s in STRATEGIES.values()
    ]


@dataclass(frozen=True)
class Measured:
    """Live results; only used once MIN_DAYS and MIN_TRADES are reached."""

    days: Decimal
    trades: int
    win_rate: Decimal  # 0..1

    @property
    def usable(self) -> bool:
        return self.days >= MIN_DAYS and self.trades >= MIN_TRADES

    @property
    def trades_per_day(self) -> Decimal:
        return Decimal(self.trades) / self.days if self.days > 0 else Decimal(0)


@dataclass
class Context:
    strategies: list[StrategyParams] = field(default_factory=default_strategies)
    costs: dict[str, ChainCostParams] = field(default_factory=lambda: dict(DEFAULT_COSTS))
    fees_usd: dict[str, Decimal] = field(default_factory=dict)  # live, per swap
    usd_to_eur: Decimal | None = None
    measured: Measured | None = None


@dataclass
class Finding:
    code: str
    severity: Severity
    title_de: str
    title_en: str
    text_de: str
    text_en: str
    params: dict[str, Any] = field(default_factory=dict)
    suggestion: dict[str, str] | None = None
    # What a confirmation refers to (D38): the operator's own statement (goal factor and
    # period, chain …), not numbers derived from the rules – so tuning a rule does not ask
    # again for an already accepted ambitious goal.
    identity: str = ""

    @property
    def symbol(self) -> str:
        return SYMBOL[self.severity]

    def title(self, lang: str) -> str:
        return self.title_de if lang == "de" else self.title_en

    def text(self, lang: str) -> str:
        return self.text_de if lang == "de" else self.text_en

    def as_dict(self) -> dict[str, Any]:
        return {
            "code": self.code,
            "severity": self.severity,
            "symbol": self.symbol,
            "title": {"de": self.title_de, "en": self.title_en},
            "text": {"de": self.text_de, "en": self.text_en},
            "params": self.params,
            "suggestion": self.suggestion,
        }


# ------------------------------------------------------------------------------- numbers
def round_trip_cost(c: ChainCostParams) -> Decimal:
    """Share of the position lost per round trip without the fixed network fee (k)."""
    return 2 * (c.dex_fee_pct + c.spread_pct / 2 + c.base_slippage_pct) / 100


@dataclass(frozen=True)
class Edge:
    """Per-trade arithmetic for one strategy under the rules (shares of equity)."""

    strategy: StrategyParams
    k: Decimal
    f: Decimal
    gain: Decimal  # G
    loss: Decimal  # L
    risk_binds: bool  # True: the risk budget, not the position cap, limits the size

    @property
    def a(self) -> float:
        return -math.log(1 - float(self.loss)) if self.loss < 1 else math.inf

    @property
    def b(self) -> float:
        return math.log(1 + float(self.gain)) if self.gain > -1 else -math.inf

    @property
    def break_even(self) -> float:
        a, b = self.a, self.b
        return a / (a + b) if b > 0 else math.inf

    def p_required(self, ln_m: float, trades_per_day: float, days: int) -> float:
        a, b = self.a, self.b
        if b <= 0 or trades_per_day <= 0:
            return math.inf
        return (ln_m / (trades_per_day * days) + a) / (a + b)

    def reward_risk(self) -> Decimal:
        s, g = self.strategy.stop_pct / 100, self.strategy.tp_pct / 100
        return (g - self.k) / (s + self.k)


def edge(values: Mapping[str, str], strategy: StrategyParams, k: Decimal) -> Edge:
    p = Decimal(values["max_position_pct"]) / 100
    r = Decimal(values["max_risk_per_trade_pct"]) / 100
    s, g = strategy.stop_pct / 100, strategy.tp_pct / 100
    by_risk = r / (s + k)
    f = min(p, by_risk)
    return Edge(strategy, k, f, f * (g - k), f * (s + k), by_risk < p)


def goal_band(p_req: Decimal | float) -> Severity:
    """Severity for the hit rate needed at the assumed pace (borders belong to the lower band)."""
    p = Decimal(str(p_req)) if not isinstance(p_req, Decimal) else p_req
    if p <= BAND_OK_MAX:
        return "ok"
    if p <= BAND_INFO_MAX:
        return "info"
    if p <= BAND_WARN_MAX:
        return "warn"
    return "severe"


def max_buy_usd(liquidity_usd: Decimal) -> Decimal:
    """Largest buy the risk manager accepts in a pool: impact x/(L/2 + x) ≤ MAX_PRICE_IMPACT."""
    return MAX_PRICE_IMPACT * (liquidity_usd / 2) / (1 - MAX_PRICE_IMPACT)


def liquidity_needed_usd(buy_usd: Decimal) -> Decimal:
    """Inverse of ``max_buy_usd`` (198 × the buy at 1 % impact)."""
    return buy_usd * 2 * (1 - MAX_PRICE_IMPACT) / MAX_PRICE_IMPACT


def _q(x: float | Decimal) -> Decimal:
    value = Decimal(str(x)) if isinstance(x, float) else x
    return value.quantize(PLACES) if value.is_finite() else value


def _nice_floor(x: Decimal) -> Decimal | None:
    """Round down to 1/2/5 × 10^k (a goal people would actually type)."""
    if x < 1:
        return None
    exp = len(str(int(x))) - 1
    base = Decimal(10) ** exp
    for mant in (Decimal(5), Decimal(2), Decimal(1)):
        if mant * base <= x:
            return mant * base
    return base  # pragma: no cover


# ---------------------------------------------------------------------------- formatting
def eur(value: Decimal, lang: str, places: int = 2) -> str:
    q = Decimal(1).scaleb(-places)
    text = f"{value.quantize(q):,.{places}f}"
    if lang == "de":
        text = text.replace(",", "§").replace(".", ",").replace("§", ".")
        return f"{text} €"
    return f"€{text}"


def usd(value: Decimal, lang: str) -> str:
    text = f"{value.quantize(Decimal(1)):,.0f}"
    if lang == "de":
        return text.replace(",", ".") + " $"
    return f"${text}"


def pct(value: float | Decimal, lang: str, places: int = 1) -> str:
    v = Decimal(str(value)) * 100
    text = f"{v.quantize(Decimal(1).scaleb(-places)):,.{places}f}"
    if lang == "de":
        text = text.replace(",", "§").replace(".", ",").replace("§", ".")
        return f"{text} %"
    return f"{text} %"


def num(value: float | Decimal, lang: str, places: int = 1) -> str:
    v = Decimal(str(value)).quantize(Decimal(1).scaleb(-places))
    text = f"{v:,.{places}f}"
    if lang == "de":
        text = text.replace(",", "§").replace(".", ",").replace("§", ".")
    return text


def _both(build: Callable[[str], str]) -> tuple[str, str]:
    return build("de"), build("en")


# --------------------------------------------------------------------------------- check
def check(
    values: Mapping[str, str],
    ctx: Context | None = None,
    trades_per_day: Decimal = DEFAULT_TRADES_PER_DAY,
) -> list[Finding]:
    """All findings for a candidate profile, most severe first. Never raises for values
    inside the registry's hard limits; deterministic for the same input."""
    ctx = ctx or Context()
    chains = [c for c in values.get("chains", "solana,ethereum,base").split(",") if c]
    costs = [ctx.costs[c] for c in chains if c in ctx.costs] or list(DEFAULT_COSTS.values())
    k = max(round_trip_cost(c) for c in costs)  # identical for all chains today
    strategies = ctx.strategies or default_strategies()
    edges = [edge(values, s, k) for s in strategies]
    # Reference strategy for the goal: the most favourable one (lowest break-even rate) –
    # consistent with the optimistic model.
    ref = min(edges, key=lambda e: e.break_even)
    capital = Decimal(values["start_capital_eur"])
    findings: list[Finding] = []

    findings.extend(_goal(values, ctx, ref, edges, capital, trades_per_day))
    findings.extend(_reward_risk(values, edges))
    findings.extend(_min_position(values, edges, capital))
    findings.extend(_slots(values, edges))
    findings.extend(_daily(values, ref, capital))
    findings.append(_risk(values, ref, capital))
    findings.extend(_fees(values, ctx, chains, edges, capital))
    findings.extend(_capacity(ctx, edges, capital))
    findings.extend(_testdays(values))

    findings.sort(key=lambda f: -SEVERITY_RANK[f.severity])
    if all(
        f.severity == "ok" or (f.severity == "info" and f.code in CONTEXT_CODES) for f in findings
    ):
        findings.insert(
            0,
            Finding(
                "PLA-OK",
                "ok",
                "Passt zusammen",
                "Fits together",
                "Kapital, Ziel und Regeln passen rechnerisch zusammen.",
                "Capital, goal and rules fit together by the numbers.",
            ),
        )
    return findings


def max_severity(findings: Iterable[Finding]) -> Severity:
    worst: Severity = "ok"
    for f in findings:
        if SEVERITY_RANK[f.severity] > SEVERITY_RANK[worst]:
            worst = f.severity
    return worst


def _t_max(values: Mapping[str, str], edges: list[Edge]) -> Decimal:
    shortest = min(e.strategy.time_stop_min for e in edges)
    return Decimal(int(values["max_open_positions"]) * 1440) / Decimal(shortest)


def goal_numbers(
    values: Mapping[str, str], ref: Edge, edges: list[Edge], trades_per_day: Decimal
) -> dict[str, Any]:
    capital = Decimal(values["start_capital_eur"])
    target = Decimal(values["goal_net_eur"])
    days = int(values["goal_days"])
    m = float((capital + target) / capital)
    ln_m = math.log(m)
    t_max = _t_max(values, edges)
    paces = sorted({trades_per_day, *TABLE_PACES, t_max})
    b = ref.b
    return {
        "m": m,
        "ln_m": ln_m,
        "daily": m ** (1 / days) - 1,
        "n_all": ln_m / (b * days) if b > 0 else math.inf,
        "p_be": ref.break_even,
        "t_max": t_max,
        "p_req": ref.p_required(ln_m, float(trades_per_day), days),
        "p_req_tmax": ref.p_required(ln_m, float(t_max), days),
        "table": [(t, ref.p_required(ln_m, float(t), days)) for t in paces],
        "trades_at_50": ln_m / (days * (0.5 * b - 0.5 * ref.a))
        if 0.5 * b > 0.5 * ref.a
        else math.inf,
    }


def suggest_goal(values: Mapping[str, str], ref: Edge, trades_per_day: Decimal) -> Decimal | None:
    """Largest 'nice' goal whose required hit rate stays in the ok band at this pace."""
    capital = Decimal(values["start_capital_eur"])
    days = int(values["goal_days"])
    a, b = ref.a, ref.b
    ln_m = (float(BAND_OK_MAX) * (a + b) - a) * float(trades_per_day) * days
    target_ln_m = math.log(float((capital + Decimal(values["goal_net_eur"])) / capital))
    if ln_m <= 0 or ln_m >= target_ln_m:
        return None  # nothing sensible, or the goal itself is already fine
    raw = capital * (Decimal(repr(ln_m)).exp() - 1)
    return _nice_floor(raw.quantize(Decimal("0.01"), rounding=ROUND_FLOOR))


def _goal(
    values: Mapping[str, str],
    ctx: Context,
    ref: Edge,
    edges: list[Edge],
    capital: Decimal,
    t: Decimal,
) -> list[Finding]:
    target = Decimal(values["goal_net_eur"])
    if target == 0:
        return []  # no goal set – nothing to judge
    days = int(values["goal_days"])
    g = goal_numbers(values, ref, edges, t)
    severity = goal_band(g["p_req"])
    unreachable_max = g["p_req_tmax"] > 1
    measured = ctx.measured if ctx.measured and ctx.measured.usable else None
    suggestion = suggest_goal(values, ref, t) if severity in ("warn", "severe") else None
    if suggestion is not None and suggestion >= target:
        suggestion = None
    sugg_p = None
    if suggestion is not None:
        sugg_values = {**values, "goal_net_eur": str(suggestion)}
        sugg_p = goal_numbers(sugg_values, ref, edges, t)["p_req"]

    def text(lang: str) -> str:
        de = lang == "de"
        lines = []
        end = capital + target
        lines.append(
            f"Aus {eur(capital, lang)} sollen {eur(end, lang)} werden: das ist "
            f"×{num(g['m'], lang, 2)}."
            if de
            else f"{eur(capital, lang)} should become {eur(end, lang)}: that is "
            f"×{num(g['m'], lang, 2)}."
        )
        lines.append(
            f"Dafür müsstest du {days} Tage lang jeden Tag +{pct(g['daily'], lang)} schaffen."
            if de
            else f"That needs +{pct(g['daily'], lang)} every day for {days} days."
        )
        n_all = g["n_all"]
        lines.append(
            f"Selbst wenn jeder Trade gewinnt, wären ≈ {num(n_all, lang)} Trades pro Tag nötig – "
            f"du nimmst {num(t, lang, 0)} an."
            if de
            else f"Even if every trade wins, ≈ {num(n_all, lang)} trades per day would be needed – "
            f"you assume {num(t, lang, 0)}."
        )
        lines.append(
            f"Bei {num(t, lang, 0)} Trades pro Tag bräuchtest du {_p(g['p_req'], lang)} "
            f"Trefferquote "
            f"(Break-even: {pct(g['p_be'], lang)})."
            if de
            else f"At {num(t, lang, 0)} trades per day you would need a hit rate of "
            f"{_p(g['p_req'], lang)} "
            f"(break-even: {pct(g['p_be'], lang)})."
        )
        lines.append(
            f"Bei {num(g['t_max'], lang, 0)} Trades pro Tag (Maximum der Regeln) wären es "
            f"{_p(g['p_req_tmax'], lang)}."
            if de
            else f"At {num(g['t_max'], lang, 0)} trades per day (the rules' maximum) it would be "
            f"{_p(g['p_req_tmax'], lang)}."
        )
        if unreachable_max:
            lines.append(
                "Auch beim theoretischen Maximum der Regeln nicht erreichbar."
                if de
                else "Not reachable even at the theoretical maximum of the rules."
            )
        if measured is not None:
            mt = measured.trades_per_day
            p_meas = ref.p_required(g["ln_m"], float(mt), days)
            lines.append(
                f"Gemessen bisher: {num(mt, lang)} Trades/Tag, Trefferquote "
                f"{pct(measured.win_rate, lang, 0)} "
                f"– bei diesem Tempo wären {_p(p_meas, lang)} nötig."
                if de
                else f"Measured so far: {num(mt, lang)} trades/day, hit rate "
                f"{pct(measured.win_rate, lang, 0)} "
                f"– at that pace {_p(p_meas, lang)} would be needed."
            )
        if severity in ("warn", "severe"):
            tail = "Du kannst es trotzdem so starten." if de else "You can still start like this."
            if suggestion is not None and sugg_p is not None:
                tail += (
                    f" Realistischer wäre z. B. +{eur(suggestion, lang, 0)} in {days} Tagen "
                    f"(≈ {pct(sugg_p, lang, 0)})."
                    if de
                    else f" More realistic would be e.g. +{eur(suggestion, lang, 0)} in {days} "
                    f"days "
                    f"(≈ {pct(sugg_p, lang, 0)})."
                )
            lines.append(tail)
        return "\n".join(lines)

    titles = {
        "ok": (
            "Dein Ziel ist rechnerisch gut erreichbar",
            "Your goal is well within reach by the numbers",
        ),
        "info": ("Dein Ziel ist ambitioniert", "Your goal is ambitious"),
        "warn": ("Dein Ziel ist sehr unwahrscheinlich", "Your goal is very unlikely"),
        "severe": (
            "Dein Ziel passt nicht zu deinem Kapital",
            "Your goal does not fit your capital",
        ),
    }
    de_text, en_text = _both(text)
    params: dict[str, Any] = {
        "factor": str(_q(g["m"])),
        "daily_return": str(_q(g["daily"])),
        "trades_if_all_win": str(_q(g["n_all"])) if math.isfinite(g["n_all"]) else None,
        "break_even_hit_rate": str(_q(g["p_be"])),
        "assumed_trades_per_day": str(t),
        "required_hit_rate": _qs(g["p_req"]),
        "rules_max_trades_per_day": str(_q(g["t_max"])),
        "required_hit_rate_at_max": _qs(g["p_req_tmax"]),
        "trades_per_day_at_50pct": _qs(g["trades_at_50"]),
        "reference_strategy": ref.strategy.name,
        "table": [{"trades_per_day": str(_q(tt)), "hit_rate": _qs(p)} for tt, p in g["table"]],
    }
    if measured is not None:
        params["measured"] = {
            "trades_per_day": str(_q(measured.trades_per_day)),
            "hit_rate": str(_q(measured.win_rate)),
        }
    return [
        Finding(
            "PLA-GOAL",
            severity,
            titles[severity][0],
            titles[severity][1],
            de_text,
            en_text,
            params,
            {"goal_net_eur": str(suggestion)} if suggestion is not None else None,
            identity=f"{_q(g['m'])}/{days}",
        )
    ]


def _qs(x: float) -> str | None:
    return str(_q(x)) if math.isfinite(x) else None


def _p(x: float, lang: str) -> str:
    if not math.isfinite(x):
        return "∞"
    return pct(x, lang, 0)


def _reward_risk(values: Mapping[str, str], edges: list[Edge]) -> list[Finding]:
    """Rule contradiction: the strategies' targets cannot satisfy min_reward_risk."""
    need = Decimal(values["min_reward_risk"])
    blocked = [e for e in edges if e.reward_risk() < need]
    if not blocked:
        return []
    severity: Severity = "severe" if len(blocked) == len(edges) else "warn"
    best = max(e.reward_risk() for e in edges)

    def text(lang: str) -> str:
        names = ", ".join(e.strategy.name for e in blocked)
        if lang == "de":
            return (
                f"Du verlangst mindestens {num(need, lang, 2)} : 1. Die Kursziele der Strategien "
                f"geben nach Kosten höchstens {num(best, lang, 2)} : 1 her. Betroffen: {names}."
                + (" Damit besteht kein Trade die Prüfung." if severity == "severe" else "")
            )
        return (
            f"You require at least {num(need, lang, 2)} : 1. After costs the strategies' targets "
            f"give at most {num(best, lang, 2)} : 1. Affected: {names}."
            + (" So no trade passes the check." if severity == "severe" else "")
        )

    de, en = _both(text)
    return [
        Finding(
            "PLA-RR",
            severity,
            "Mindest-Chance-Risiko zu hoch für die Strategien",
            "Min reward:risk too high for the strategies",
            de,
            en,
            {"required": str(need), "best_possible": str(_q(best))},
            {"min_reward_risk": str(_nice_rr(best))},
            identity=str(need),
        )
    ]


def _nice_rr(best: Decimal) -> Decimal:
    return max(Decimal(1), best.quantize(Decimal("0.1"), rounding=ROUND_FLOOR))


def _min_position(values: Mapping[str, str], edges: list[Edge], capital: Decimal) -> list[Finding]:
    f_max = max(e.f for e in edges)
    position = capital * f_max
    minimum_capital = (MIN_POSITION_EUR / f_max).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
    if position >= 3 * MIN_POSITION_EUR:
        return []
    severity: Severity = "severe" if position < MIN_POSITION_EUR else "info"

    def text(lang: str) -> str:
        de = lang == "de"
        if severity == "severe":
            return (
                f"Eine Position wäre höchstens {eur(position, lang)} groß – die Mindestgröße ist "
                f"{eur(MIN_POSITION_EUR, lang)}. Der Bot kann damit nie einen Trade eröffnen. "
                f"Ab {eur(minimum_capital, lang)} Startkapital geht es bei diesen Regeln."
                if de
                else f"A position would be at most {eur(position, lang)} – the minimum is "
                f"{eur(MIN_POSITION_EUR, lang)}. The bot can never open a trade like this. "
                f"From {eur(minimum_capital, lang)} start capital it works with these rules."
            )
        return (
            f"Eine Position ist höchstens {eur(position, lang)} groß, knapp über der Mindestgröße "
            f"von {eur(MIN_POSITION_EUR, lang)}. Nach Verlusten kann sie darunter fallen."
            if de
            else f"A position is at most {eur(position, lang)}, just above the minimum of "
            f"{eur(MIN_POSITION_EUR, lang)}. After losses it can drop below."
        )

    de, en = _both(text)
    return [
        Finding(
            "PLA-MINPOS",
            severity,
            "Positionen zu klein zum Handeln" if severity == "severe" else "Positionen sehr klein",
            "Positions too small to trade" if severity == "severe" else "Positions very small",
            de,
            en,
            {
                "position_eur": str(_q(position)),
                "min_position_eur": str(MIN_POSITION_EUR),
                "min_capital_eur": str(minimum_capital),
            },
            {"start_capital_eur": str(minimum_capital)} if severity == "severe" else None,
        )
    ]


def _slots(values: Mapping[str, str], edges: list[Edge]) -> list[Finding]:
    f_max = max(e.f for e in edges)
    n = int(values["max_open_positions"])
    used = n * f_max
    if used <= 1:
        return []

    def text(lang: str) -> str:
        fits = int(1 / f_max) if f_max > 0 else 0
        return (
            f"{n} Positionen × {pct(f_max, lang)} = {pct(used, lang, 0)} des Kapitals. Es passen "
            f"höchstens {fits} Positionen gleichzeitig hinein."
            if lang == "de"
            else f"{n} positions × {pct(f_max, lang)} = {pct(used, lang, 0)} of capital. At most "
            f"{fits} positions fit at the same time."
        )

    de, en = _both(text)
    return [
        Finding(
            "PLA-SLOTS",
            "warn",
            "Nicht alle Plätze können belegt werden",
            "Not all slots can be used",
            de,
            en,
            {"slots": n, "position_share": str(_q(f_max)), "total_share": str(_q(used))},
        )
    ]


def _daily(values: Mapping[str, str], ref: Edge, capital: Decimal) -> list[Finding]:
    daily = Decimal(values["daily_loss_limit_pct"]) / 100
    loss = ref.loss
    if daily < loss:

        def text_w(lang: str) -> str:
            return (
                f"Die Tagesgrenze ({eur(capital * daily, lang)}) ist kleiner als ein einzelner "
                f"Verlust (≈ {eur(capital * loss, lang)}): ein einziger Fehltreffer beendet den "
                f"Tag."
                if lang == "de"
                else f"The daily limit ({eur(capital * daily, lang)}) is smaller than one loss "
                f"(≈ {eur(capital * loss, lang)}): a single miss ends the day."
            )

        de, en = _both(text_w)
        return [
            Finding(
                "PLA-DAILY",
                "warn",
                "Ein Fehltreffer beendet den Tag",
                "One miss ends the day",
                de,
                en,
                {"daily_limit_eur": str(_q(capital * daily)), "loss_eur": str(_q(capital * loss))},
            )
        ]
    misses = daily / loss if loss > 0 else Decimal(0)

    def text(lang: str) -> str:
        return (
            f"Bei −{eur(capital * daily, lang)} am Tag stoppt der Bot – das sind ≈ "
            f"{num(misses, lang)} Fehltreffer à ≈ {eur(capital * loss, lang)}."
            if lang == "de"
            else f"At −{eur(capital * daily, lang)} in a day the bot stops – that is ≈ "
            f"{num(misses, lang)} misses of ≈ {eur(capital * loss, lang)} each."
        )

    de, en = _both(text)
    return [
        Finding(
            "PLA-DAILY",
            "info",
            "Tagesgrenze",
            "Daily limit",
            de,
            en,
            {"misses_until_stop": str(_q(misses)), "daily_limit_eur": str(_q(capital * daily))},
        )
    ]


def _risk(values: Mapping[str, str], ref: Edge, capital: Decimal) -> Finding:
    p = Decimal(values["max_position_pct"]) / 100
    r = Decimal(values["max_risk_per_trade_pct"]) / 100

    def text(lang: str) -> str:
        de = lang == "de"
        position, loss, budget = capital * ref.f, capital * ref.loss, capital * r
        if ref.risk_binds:
            return (
                f"Das Risikobudget greift: Eine Position ist ≈ {eur(position, lang)} groß, damit "
                f"am "
                f"Stop-Loss höchstens {eur(budget, lang)} verloren gehen (Deckel wäre "
                f"{eur(capital * p, lang)})."
                if de
                else f"The risk budget binds: a position is ≈ {eur(position, lang)}, so at most "
                f"{eur(budget, lang)} is lost at the stop-loss (the cap would be "
                f"{eur(capital * p, lang)})."
            )
        return (
            f"Der Positionsdeckel greift: höchstens {eur(position, lang)} pro Position, am "
            f"Stop-Loss "
            f"gehen ≈ {eur(loss, lang)} verloren (erlaubt wären {eur(budget, lang)})."
            if de
            else f"The position cap binds: at most {eur(position, lang)} per position, about "
            f"{eur(loss, lang)} is lost at the stop-loss ({eur(budget, lang)} would be allowed)."
        )

    de, en = _both(text)
    return Finding(
        "PLA-RISK",
        "info",
        "Welche Grenze greift",
        "Which limit binds",
        de,
        en,
        {
            "binding": "risk_budget" if ref.risk_binds else "position_cap",
            "position_eur": str(_q(capital * ref.f)),
            "loss_at_stop_eur": str(_q(capital * ref.loss)),
            "risk_budget_eur": str(_q(capital * r)),
        },
    )


def fee_share(fee_usd: Decimal, usd_to_eur: Decimal, position_eur: Decimal) -> Decimal:
    """Fixed network fee of a round trip (buy + sell) as a share of the position."""
    return 2 * fee_usd * usd_to_eur / position_eur if position_eur > 0 else Decimal("Infinity")


def fee_limit(edge_: Edge, min_rr: Decimal) -> Decimal:
    """Largest fee share of ONE swap at which the reward:risk rule can still be met. The risk
    manager pays the buy fee on top and counts the sell fee in gain and loss:
    (g − k − φ) ≥ R·(s + k + φ)  ⇔  φ ≤ (g − k − R·(s + k)) / (1 + R)."""
    s, g = edge_.strategy.stop_pct / 100, edge_.strategy.tp_pct / 100
    return (g - edge_.k - min_rr * (s + edge_.k)) / (1 + min_rr)


def _fees(
    values: Mapping[str, str],
    ctx: Context,
    chains: list[str],
    edges: list[Edge],
    capital: Decimal,
) -> list[Finding]:
    if not ctx.fees_usd or ctx.usd_to_eur is None:
        return []  # no live fees: nothing is invented (checked after the first start)
    out: list[Finding] = []
    best = max(edges, key=lambda e: fee_limit(e, Decimal(values["min_reward_risk"])))
    limit = fee_limit(best, Decimal(values["min_reward_risk"]))
    stop = min(e.strategy.stop_pct for e in edges) / 100
    position = capital * max(e.f for e in edges)
    for chain in chains:
        fee = ctx.fees_usd.get(chain)
        if fee is None:
            continue
        share = fee_share(fee, ctx.usd_to_eur, position)
        blocks_rr = share / 2 > limit
        if share >= stop * FEE_SEVERE_SHARE_OF_STOP or blocks_rr:
            severity: Severity = "severe"
        elif share >= stop * FEE_WARN_SHARE_OF_STOP:
            severity = "warn"
        else:
            continue
        name = chain.capitalize()

        def text(
            lang: str,
            name: str = name,
            share: Decimal = share,
            fee: Decimal = fee,
            severity: Severity = severity,
            blocks_rr: bool = blocks_rr,
        ) -> str:
            de = lang == "de"
            fee_eur = fee * (ctx.usd_to_eur or FALLBACK_USD_TO_EUR)
            base = (
                f"{name}: Kauf und Verkauf kosten zusammen ≈ {eur(2 * fee_eur, lang)} "
                f"Netzwerkgebühr "
                f"– {pct(share, lang)} einer Position von {eur(position, lang)}."
                if de
                else f"{name}: buy and sell cost ≈ {eur(2 * fee_eur, lang)} network fee together "
                f"– {pct(share, lang)} of a {eur(position, lang)} position."
            )
            if blocks_rr:
                base += (
                    " Damit besteht kein Trade die Gewinn-/Risiko-Prüfung."
                    if de
                    else " So no trade passes the reward/risk check."
                )
            if severity == "severe":
                base += (
                    " Tipp: diese Chain abwählen oder mit mehr Kapital starten."
                    if de
                    else " Tip: switch this chain off or start with more capital."
                )
            return base

        de, en = _both(text)
        out.append(
            Finding(
                "PLA-FEES",
                severity,
                f"Gebühren auf {name} zu hoch"
                if severity == "severe"
                else f"Hohe Gebühren auf {name}",
                f"Fees on {name} too high" if severity == "severe" else f"High fees on {name}",
                de,
                en,
                {
                    "chain": chain,
                    "fee_usd_per_swap": str(fee),
                    "round_trip_share": str(_q(share)),
                    "warn_share": str(_q(stop * FEE_WARN_SHARE_OF_STOP)),
                    "severe_share": str(_q(stop * FEE_SEVERE_SHARE_OF_STOP)),
                    "blocks_reward_risk": blocks_rr,
                },
                {"chains": ",".join(c for c in chains if c != chain)}
                if severity == "severe" and len(chains) > 1
                else None,
                identity=chain,
            )
        )
    return out


def _capacity(ctx: Context, edges: list[Edge], capital: Decimal) -> list[Finding]:
    rate = ctx.usd_to_eur or FALLBACK_USD_TO_EUR
    position_eur = capital * max(e.f for e in edges)
    buy_usd = position_eur / rate
    needed = liquidity_needed_usd(buy_usd)
    if needed < CAPACITY_WARN_USD:
        return []
    severity: Severity = "severe" if needed >= CAPACITY_SEVERE_USD else "warn"
    filter_min = FilterRules().min_liquidity_usd
    approx = ctx.usd_to_eur is None

    def text(lang: str) -> str:
        de = lang == "de"
        line = (
            f"Eine Position von {eur(position_eur, lang)} (≈ {usd(buy_usd, lang)}) braucht einen "
            f"Pool "
            f"mit mindestens ≈ {usd(needed, lang)} Liquidität, sonst bewegt der Kauf den Preis um "
            f"mehr "
            f"als 1 %. Ein Pool mit {usd(filter_min, lang)} (Filter-Minimum) trägt nur ≈ "
            f"{usd(max_buy_usd(filter_min), lang)} pro Kauf."
            if de
            else f"A {eur(position_eur, lang)} position (≈ {usd(buy_usd, lang)}) needs a pool with "
            f"at least ≈ {usd(needed, lang)} liquidity, otherwise the buy moves the price by more "
            f"than 1 %. A {usd(filter_min, lang)} pool (filter minimum) only carries ≈ "
            f"{usd(max_buy_usd(filter_min), lang)} per buy."
        )
        if severity == "severe":
            line += (
                " Kaum ein neuer Pool ist so tief." if de else " Hardly any new pool is that deep."
            )
        if approx:
            line += (
                " (Ohne aktuellen Wechselkurs mit 1 € ≈ 1 $ gerechnet.)"
                if de
                else " (Without a current exchange rate, calculated with €1 ≈ $1.)"
            )
        return line

    de, en = _both(text)
    return [
        Finding(
            "PLA-CAPACITY",
            severity,
            "Positionen zu groß für neue Pools",
            "Positions too big for new pools",
            de,
            en,
            {
                "position_usd": str(_q(buy_usd)),
                "liquidity_needed_usd": str(_q(needed)),
                "filter_min_liquidity_usd": str(filter_min),
            },
        )
    ]


def _testdays(values: Mapping[str, str]) -> list[Finding]:
    out: list[Finding] = []
    test_days = int(values["test_phase_days"])
    goal_days = int(values["goal_days"])
    if test_days < MIN_DAYS:
        out.append(
            Finding(
                "PLA-TESTDAYS",
                "info",
                "Testdauer sehr kurz",
                "Very short test",
                f"{test_days} Tage sind zu kurz für eine belastbare Auswertung – Tulipa wertet "
                f"Ergebnisse erst ab {MIN_DAYS} Tagen und {MIN_TRADES} Trades aus.",
                f"{test_days} days are too short for a meaningful evaluation – Tulipa only judges "
                f"results after {MIN_DAYS} days and {MIN_TRADES} trades.",
                {"test_days": test_days, "min_days": MIN_DAYS},
            )
        )
    if Decimal(values.get("goal_net_eur", "0")) > 0 and goal_days > test_days:
        out.append(
            Finding(
                "PLA-TESTDAYS",
                "info",
                "Ziel-Zeitraum länger als der Test",
                "Goal period longer than the test",
                f"Das Ziel gilt für {goal_days} Tage, der Testbericht kommt schon nach {test_days} "
                f"Tagen. Der Bericht rechnet das Ergebnis auf {goal_days} Tage hoch.",
                f"The goal covers {goal_days} days, the test report comes after {test_days} days. "
                f"The report projects the result to {goal_days} days.",
                {"test_days": test_days, "goal_days": goal_days},
            )
        )
    return out


def consequences(values: Mapping[str, str], ctx: Context | None = None) -> dict[str, str]:
    """Euro consequences of a profile (shown next to presets in the wizard and dashboard)."""
    ctx = ctx or Context()
    chains = [c for c in values.get("chains", "solana,ethereum,base").split(",") if c]
    costs = [ctx.costs[c] for c in chains if c in ctx.costs] or list(DEFAULT_COSTS.values())
    k = max(round_trip_cost(c) for c in costs)
    edges = [edge(values, s, k) for s in (ctx.strategies or default_strategies())]
    ref = min(edges, key=lambda e: e.break_even)
    capital = Decimal(values["start_capital_eur"])
    daily = capital * Decimal(values["daily_loss_limit_pct"]) / 100
    f_max = max(e.f for e in edges)
    return {
        "position_eur": str(_q(capital * f_max)),
        "loss_at_stop_eur": str(_q(capital * max(e.loss for e in edges))),
        "daily_stop_eur": str(_q(daily)),
        "misses_until_daily_stop": str(_q(daily / (capital * ref.loss))) if ref.loss else "0",
        "max_open_positions": values["max_open_positions"],
        "capital_in_use_pct": str(_q(f_max * int(values["max_open_positions"]) * 100)),
        "min_capital_eur": str(
            (MIN_POSITION_EUR / f_max).quantize(Decimal("0.01"), rounding=ROUND_CEILING)
        ),
    }
