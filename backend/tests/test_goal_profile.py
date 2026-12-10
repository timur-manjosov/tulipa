"""Goal generalised to T € in N days (v1.2.0); identical to v1.1.0 for N=30, T=1000."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from core.profile import SPECS
from goals.goal import PERIOD_DAYS, TARGET_EUR, evaluate_goal
from trading.metrics import Metrics

M = Metrics(trades=40, net_pnl_eur=Decimal(3), fees_eur=Decimal(1), slippage_eur=Decimal(1))
# Output of the v1.1.0 code (``git show v1.1.0:backend/goals/goal.py``) for exactly this
# input, recorded once into the fixture.
V110 = json.loads((Path(__file__).parent / "fixtures" / "goal_v1_1_0.json").read_text())


def test_defaults_match_the_profile_registry() -> None:
    assert Decimal(SPECS["goal_net_eur"].default) == TARGET_EUR
    assert int(SPECS["goal_days"].default) == PERIOD_DAYS


def test_standard_goal_identical_to_v110() -> None:
    g = evaluate_goal(Decimal(103), Decimal(100), Decimal(10), M)
    assert {k: g[k] for k in V110} == V110  # every v1.1.0 field, word for word
    assert g["period_net_eur"] == g["monthly_net_eur"] and g["goal_days"] == 30


def test_other_period_projects_over_n_days() -> None:
    g = evaluate_goal(Decimal(103), Decimal(100), Decimal(10), M, Decimal(50), 60)
    assert Decimal(g["period_net_eur"]) == Decimal(18)  # 3 € in 10 days → 18 € in 60 days
    assert Decimal(g["gap_eur"]) == Decimal(32) and g["verdict"] == "below"
    assert g["capital_table"][0]["capital_needed_eur"] == "5000"  # 50 € at 1 %


def test_no_goal_is_calm() -> None:
    g = evaluate_goal(Decimal(103), Decimal(100), Decimal(10), M, Decimal(0))
    assert g["has_goal"] is False and g["verdict"] == "no_goal"
    assert g["capital_table"] == [] and g["required_monthly_return_pct"] is None
    assert g["gap_eur"] is None and Decimal(g["period_net_eur"]) == Decimal(9)
