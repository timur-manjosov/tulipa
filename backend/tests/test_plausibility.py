"""Plausibility module (v1.2.0): reference table, band edges, constraints, property test.

All numbers here are *calculated* (gerechnet) from the formulas in docs/CONFIGURATION.md – no
market data is involved.
"""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from core import plausibility as P
from core.profile import PRESETS, SPECS, ProfileError, ProfileService, defaults, validate
from risk.manager import MIN_POSITION_EUR

STD = defaults()
TOL = 0.005  # ±0.5 percentage points (prompt tolerance)


def _values(**overrides: object) -> dict[str, str]:
    return {**STD, **validate(overrides)}


def _goal(values: dict[str, str], t: Decimal = P.DEFAULT_TRADES_PER_DAY) -> dict[str, object]:
    ctx = P.Context()
    k = P.round_trip_cost(ctx.costs["solana"])
    edges = [P.edge(values, s, k) for s in ctx.strategies]
    ref = min(edges, key=lambda e: e.break_even)
    out = P.goal_numbers(values, ref, edges, t)
    out["p60"] = ref.p_required(out["ln_m"], 60, int(values["goal_days"]))
    out["ref"] = ref
    return out


def _codes(findings: list[P.Finding]) -> dict[str, P.Finding]:
    return {f.code: f for f in findings}


# --------------------------------------------------------------------- reference numbers
REFERENCE = [
    # capital, goal, m, d, p_req(5), trades/day at 50 %, p_req(60)
    (100, 10, 1.10, 0.0032, 0.323, 1.4, 0.258),
    (100, 20, 1.20, 0.0061, 0.387, 2.7, 0.263),
    (100, 50, 1.50, 0.0136, 0.553, 6.1, 0.277),
    (100, 100, 2.00, 0.0234, 0.767, 10.4, 0.295),
    (100, 1000, 11.0, 0.0832, 2.03, 35.9, 0.400),
    (100, 10000, 101, 0.1663, 3.68, 69.1, 0.537),
    (1000, 100, 1.10, 0.0032, 0.323, 1.4, 0.258),
]


@pytest.mark.parametrize(("capital", "goal", "m", "d", "p5", "t50", "p60"), REFERENCE)
def test_reference_table(
    capital: int, goal: int, m: float, d: float, p5: float, t50: float, p60: float
) -> None:
    g = _goal(_values(start_capital_eur=capital, goal_net_eur=goal))
    assert g["m"] == pytest.approx(m, abs=0.005)
    assert g["daily"] == pytest.approx(d, abs=0.0001)
    assert g["p_req"] == pytest.approx(p5, abs=TOL)
    assert g["trades_at_50"] == pytest.approx(t50, abs=0.05)
    assert g["p60"] == pytest.approx(p60, abs=TOL)


def test_standard_rule_constants() -> None:
    g = _goal(STD)
    ref: P.Edge = g["ref"]  # type: ignore[assignment]
    assert ref.k == Decimal("0.013")
    assert ref.f == Decimal("0.02")  # the 2 % position cap binds, not the risk budget
    assert ref.gain == Decimal("0.00674") and ref.loss == Decimal("0.00226")
    assert g["p_be"] == pytest.approx(0.252, abs=0.001)
    assert g["t_max"] == 60  # 5 slots · 1440 min / 120 min


def test_model_only_depends_on_goal_over_capital() -> None:
    a = _goal(_values(start_capital_eur=100, goal_net_eur=50))
    b = _goal(_values(start_capital_eur="12345.67", goal_net_eur="6172.84"))
    assert a["p_req"] == pytest.approx(b["p_req"], abs=1e-4)


# --------------------------------------------------------------------------- band edges
@pytest.mark.parametrize(
    ("p", "band"),
    [
        ("0", "ok"),
        ("0.40", "ok"),
        ("0.4001", "info"),
        ("0.55", "info"),
        ("0.5501", "warn"),
        ("1", "warn"),
        ("1.0001", "severe"),
    ],
)
def test_goal_bands(p: str, band: str) -> None:
    assert P.goal_band(Decimal(p)) == band


@pytest.mark.parametrize(
    ("goal", "severity"),
    [(10, "ok"), (20, "ok"), (50, "warn"), (100, "warn"), (1000, "severe"), (10000, "severe")],
)
def test_goal_finding_severity(goal: int, severity: str) -> None:
    found = _codes(P.check(_values(goal_net_eur=goal)))["PLA-GOAL"]
    assert found.severity == severity


def test_goal_info_band_between_40_and_55() -> None:
    found = _codes(P.check(_values(goal_net_eur=30)))["PLA-GOAL"]  # ≈ 44 %
    assert found.severity == "info"


def test_goal_texts_unreachable_and_suggestion() -> None:
    std = _codes(P.check(STD))["PLA-GOAL"]
    assert std.severity == "severe"
    assert "203 %" in std.text_de and "40 %" in std.text_de  # assumption and t_max
    assert "Auch beim theoretischen Maximum" not in std.text_de  # 40 % at t_max is reachable
    assert std.suggestion == {"goal_net_eur": "20"}
    huge = _codes(P.check(_values(goal_net_eur=1_000_000_000)))["PLA-GOAL"]
    assert "Auch beim theoretischen Maximum der Regeln nicht erreichbar." in huge.text_de
    assert "Not reachable even at the theoretical maximum" in huge.text_en
    table = [row["trades_per_day"] for row in std.params["table"]]
    assert table == ["5.0000", "10.0000", "20.0000", "40.0000", "60.0000"]


def test_goal_zero_has_no_goal_finding() -> None:
    codes = _codes(P.check(_values(goal_net_eur=0)))
    assert "PLA-GOAL" not in codes
    assert "PLA-OK" in codes  # the rest of the standard rules fits


def test_measured_values_are_shown_only_when_usable() -> None:
    early = P.Context(measured=P.Measured(days=Decimal(3), trades=40, win_rate=Decimal("0.5")))
    assert "Gemessen" not in _codes(P.check(STD, early))["PLA-GOAL"].text_de
    usable = P.Context(measured=P.Measured(days=Decimal(10), trades=40, win_rate=Decimal("0.5")))
    goal = _codes(P.check(STD, usable))["PLA-GOAL"]
    assert "Gemessen bisher: 4,0 Trades/Tag, Trefferquote 50 %" in goal.text_de
    assert goal.params["measured"]["trades_per_day"] == "4.0000"


# --------------------------------------------------------------------------- constraints
def test_min_position_24_severe_25_not() -> None:
    low = _codes(P.check(_values(start_capital_eur=24)))["PLA-MINPOS"]
    assert low.severity == "severe"
    assert low.suggestion == {"start_capital_eur": "25.00"}
    assert "Ab 25,00 € Startkapital" in low.text_de
    at = _codes(P.check(_values(start_capital_eur=25)))
    assert at["PLA-MINPOS"].severity == "info"  # exactly the minimum: tradable, but tight
    assert "PLA-MINPOS" not in _codes(P.check(_values(start_capital_eur=75)))
    assert 25 * Decimal("0.02") == MIN_POSITION_EUR


def test_slots_overbooked() -> None:
    found = _codes(P.check(_values(max_position_pct=30, max_risk_per_trade_pct=10)))
    assert found["PLA-SLOTS"].severity == "warn"  # 5 × ≈ 30 % > 100 %
    assert "PLA-SLOTS" not in _codes(P.check(STD))


def test_daily_limit() -> None:
    std = _codes(P.check(STD))["PLA-DAILY"]
    assert std.severity == "info"
    assert "≈ 4,4 Fehltreffer" in std.text_de
    tight = _codes(P.check(_values(daily_loss_limit_pct="0.2")))["PLA-DAILY"]
    assert tight.severity == "warn"
    assert "ein einziger Fehltreffer beendet den Tag" in tight.text_de


def test_risk_explains_binding_limit() -> None:
    std = _codes(P.check(STD))["PLA-RISK"]
    assert std.params["binding"] == "position_cap"
    cautious = _codes(P.check({**STD, **PRESETS["vorsichtig"]}))["PLA-RISK"]
    assert cautious.params["binding"] == "risk_budget"


def test_capacity_numbers_and_bands() -> None:
    assert P.max_buy_usd(Decimal(8000)) == pytest.approx(Decimal("40.40"), abs=Decimal("0.01"))
    assert P.liquidity_needed_usd(Decimal(2300)) == pytest.approx(
        Decimal(455_400), rel=Decimal("0.001")
    )
    assert "PLA-CAPACITY" not in _codes(P.check(STD))
    # 2 % of 30,000 € = 600 € ≈ 600 $ → ≈ 119,000 $ pool: warn
    warn = _codes(P.check(_values(start_capital_eur=30_000)))["PLA-CAPACITY"]
    assert warn.severity == "warn"
    assert "1 € ≈ 1 $" in warn.text_de  # no exchange rate given → marked
    severe = _codes(P.check(_values(start_capital_eur=300_000)))["PLA-CAPACITY"]
    assert severe.severity == "severe"


def test_fees_without_live_data_give_no_finding() -> None:
    assert "PLA-FEES" not in _codes(P.check(STD))
    no_rate = P.Context(fees_usd={"ethereum": Decimal(3)})
    assert "PLA-FEES" not in _codes(P.check(STD, no_rate))


def test_fees_with_live_data() -> None:
    def ctx(fee: str) -> P.Context:
        return P.Context(fees_usd={"ethereum": Decimal(fee)}, usd_to_eur=Decimal(1))

    # 2 € position, round trip share = 2·fee/2 €; tightest stop 9 % → warn ≥ 3 %, severe ≥ 6 %
    assert "PLA-FEES" not in _codes(P.check(STD, ctx("0.02")))  # 2 %
    warn = _codes(P.check(STD, ctx("0.04")))["PLA-FEES"]  # 4 %
    assert warn.severity == "warn" and warn.params["chain"] == "ethereum"
    severe = _codes(P.check(STD, ctx("2")))["PLA-FEES"]  # 200 %
    assert severe.severity == "severe"
    assert severe.params["blocks_reward_risk"] is True
    assert severe.suggestion == {"chains": "solana,base"}
    assert "diese Chain abwählen" in severe.text_de
    # A disabled chain is not judged.
    assert "PLA-FEES" not in _codes(P.check(_values(chains="solana"), ctx("2")))


def test_reward_risk_contradiction() -> None:
    assert "PLA-RR" not in _codes(P.check(STD))
    found = _codes(P.check(_values(min_reward_risk=5)))["PLA-RR"]
    assert found.severity == "severe"  # no strategy target reaches 5 : 1 after costs
    assert found.suggestion == {"min_reward_risk": "2.9"}


def test_test_days() -> None:
    short = [f for f in P.check(_values(test_phase_days=3)) if f.code == "PLA-TESTDAYS"]
    assert [f.severity for f in short] == ["info", "info"]  # < 7 days and goal 30 > 3
    assert not [f for f in P.check(STD) if f.code == "PLA-TESTDAYS"]


def test_ok_sentence_for_a_fitting_profile() -> None:
    findings = P.check(_values(goal_net_eur=10))
    assert findings[0].code == "PLA-OK"
    assert P.max_severity(findings) == "info"


def test_finding_serialisation_is_bilingual() -> None:
    for f in P.check(STD):
        d = f.as_dict()
        assert d["title"]["de"] and d["title"]["en"] and d["text"]["de"] and d["text"]["en"]
        assert d["symbol"] in "✓ℹ▲■"


# ------------------------------------------------------------------------------- presets
def test_presets_in_euro_at_100() -> None:
    """D37: the final preset values and their euro consequences at 100 € (gerechnet)."""
    expect = {
        # preset: (position €, loss at stop €, misses per day, max severity without goal)
        "vorsichtig": (Decimal("0.88"), Decimal("0.10"), Decimal("5.0"), "info"),
        "standard": (Decimal("2.00"), Decimal("0.23"), Decimal("4.4"), "info"),
        "mutig": (Decimal("4.42"), Decimal("0.50"), Decimal("6.0"), "info"),
    }
    for name, (position, loss, misses, worst) in expect.items():
        values = {**STD, **PRESETS[name], "goal_net_eur": "0"}
        found = _codes(P.check(values))
        risk = found["PLA-RISK"].params
        assert Decimal(risk["position_eur"]).quantize(Decimal("0.01")) == position, name
        assert Decimal(risk["loss_at_stop_eur"]).quantize(Decimal("0.01")) == loss, name
        daily = Decimal(found["PLA-DAILY"].params["misses_until_stop"])
        assert daily.quantize(Decimal("0.1")) == misses, name
        assert P.max_severity(found.values()) == worst, name


# ----------------------------------------------------------------------- property test
def _random_value(rng: random.Random, key: str) -> str:
    spec = SPECS[key]
    if spec.kind == "set":
        chosen = [c for c in spec.choices if rng.random() < 0.6] or [spec.choices[0]]
        return ",".join(chosen)
    lo = spec.hard_min if spec.hard_min is not None else Decimal(0)
    hi = spec.hard_max if spec.hard_max is not None else Decimal(1000)
    step = Decimal(1).scaleb(-spec.decimals)
    mode = rng.random()
    if mode < 0.15:
        value = lo + (step if spec.min_exclusive else 0)
    elif mode < 0.3:
        value = hi
    else:
        # log-uniform: covers 1 € as well as 100 million €
        low = max(float(lo), float(step))
        value = Decimal(str(low * (float(hi) / low) ** rng.random())).quantize(step)
        value = min(max(value, lo + (step if spec.min_exclusive else 0)), hi)
    return str(value)


def test_property_random_profiles_never_throw_and_are_deterministic() -> None:
    rng = random.Random(1202)
    for _ in range(600):
        raw = {key: _random_value(rng, key) for key in SPECS}
        values = validate(raw)  # inside the hard limits by construction
        t = Decimal(rng.choice(["0.5", "1", "5", "17", "500"]))
        live = rng.random() < 0.5
        ctx = P.Context(
            fees_usd={"ethereum": Decimal("4.2"), "base": Decimal("0.02")} if live else {},
            usd_to_eur=Decimal("0.92") if live else None,
        )
        first = P.check(values, ctx, t)
        second = P.check(values, ctx, t)
        assert [f.as_dict() for f in first] == [f.as_dict() for f in second]
        assert first, values
        for f in first:
            assert f.severity in P.SEVERITY_RANK
            assert f.text_de and f.text_en
        ranks = [P.SEVERITY_RANK[f.severity] for f in first if f.code != "PLA-OK"]
        assert ranks == sorted(ranks, reverse=True)


# ------------------------------------------------------- confirmation via ProfileService
async def test_service_requires_confirmation_only_for_new_severe_findings(db, settings) -> None:  # type: ignore[no-untyped-def]
    from core.plausibility_context import attach

    service = ProfileService(db, settings)
    await service.prepare()
    attach(service)
    # The standard goal is already severe (203 %) – an unrelated change needs no confirmation.
    result = await service.update({"daily_loss_limit_pct": "1.5"}, "cli")
    assert result.changed
    # A new severe finding (positions too small to trade) asks for confirmation …
    with pytest.raises(ProfileError) as err:
        await service.update({"max_position_pct": "0.1", "max_risk_per_trade_pct": "0.01"}, "cli")
    assert err.value.code == "CONFIRM"
    assert (await service.values())["max_position_pct"] == STD["max_position_pct"]
    # … and is saved once it is accepted. Nothing is ever forbidden.
    ok = await service.update(
        {"max_position_pct": "0.1", "max_risk_per_trade_pct": "0.01"}, "cli", accept_warnings=True
    )
    assert ok.changed and any(f.code == "PLA-MINPOS" for f in ok.findings)


async def test_context_reads_live_fees_from_the_runtime_snapshot(db) -> None:  # type: ignore[no-untyped-def]
    """``./tulipa config check`` runs in its own process: it uses the fees the bot stored."""
    import json

    from chains.sources.fx import FxRate
    from core import clock
    from core.plausibility_context import build_context, run_check

    empty = await build_context(db)
    assert empty.fees_usd == {} and empty.usd_to_eur is None and empty.measured is None
    await db.set_setting("runtime_status", json.dumps({"fees_usd": {"ethereum": "2", "x": "nan"}}))
    await db.set_setting("fx_last", FxRate(Decimal("0.9"), "2026-12-09", clock.now()).to_json())
    ctx = await build_context(db)
    assert ctx.fees_usd == {"ethereum": Decimal(2)} and ctx.usd_to_eur == Decimal("0.9")
    found = _codes(await run_check(db, STD))
    assert found["PLA-FEES"].severity == "severe"
    assert [s.name for s in ctx.strategies] == [s.name for s in P.default_strategies()]
