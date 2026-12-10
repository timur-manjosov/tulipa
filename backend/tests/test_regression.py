"""Pipeline regression in virtual time (bench.pipeline + bench.world, no internet).

Fixed seed, fixed thresholds with ~20 % margin below the values measured for v1.1.0
(docs/PERFORMANCE.md). Virtual time makes the runs deterministic and fast (~8 s each).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from bench import vtime
from bench.pipeline import Result, simulate

pytestmark = pytest.mark.usefixtures("real_sleep")

# v1.0.0 baseline (normal scenario, same simulation): 89.5 security checks per hour.
BASELINE_CHECKS_PER_HOUR = 89.5


def run(scenario: str, tmp_path: Path, hours: float = 0.5) -> Result:
    return vtime.run(lambda: simulate(scenario, 1, hours, tmp_path))


def test_busy_market_gets_at_least_2_5x_the_v1_0_checks(tmp_path: Path) -> None:
    r = run("busy", tmp_path)
    # measured 268/h for this seed and duration (deterministic since D32)
    assert r.security_checks_per_hour >= 2.5 * BASELINE_CHECKS_PER_HOUR
    assert r.first_watch_min is not None and r.first_watch_min <= 2
    assert r.starved == 0
    # rate limits: never above the documented provider limit, no HTTP 429
    for name, use in r.usage.items():
        assert use["per_min_peak"] <= use["provider_limit"], name
        assert use["http_429"] == 0, name
    # no loop stalls (v1.0.0: discovery stood still for up to 374 s)
    assert r.max_loop_gap_s["discovery"] <= 60
    assert r.max_loop_gap_s["monitor"] <= 30


def test_short_exchange_rate_outage_does_not_turn_the_light_yellow(tmp_path: Path) -> None:
    r = run("fx_blip", tmp_path)
    # v1.0.0: 30 min yellow in this scenario; ECB fallback + stored rate keep it green
    assert r.yellow_seconds == 0
    assert r.usage["ecb"]["requests"] >= 1
