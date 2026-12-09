"""Paket D: cockpit endpoints – equity range/downsampling/drawdown and source status."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import auth
from api.main import create_app
from chains.registry import build_sources
from core import clock
from core.config import Settings
from database.db import Database
from goals.equity import MAX_POINTS, downsample
from tests.fakes import FakeProvider
from trading.metrics import max_drawdown_pct

PASSWORD = "correct-horse-battery"


@pytest.fixture
def client(settings: Settings, tmp_path: Path) -> Iterator[TestClient]:
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html></html>")
    settings.frontend_dir = dist
    providers = {c: FakeProvider(c) for c in ("solana", "ethereum", "base")}
    app = create_app(settings, build_sources(), providers, start_agents=False)  # type: ignore[arg-type]
    with TestClient(app, base_url="http://testserver") as c:
        c.portal.call(auth.set_password, app.state.db, PASSWORD)  # type: ignore[union-attr]
        r = c.post("/api/auth/login", json={"password": PASSWORD})
        assert r.status_code == 200
        yield c


def _equity(i: int) -> Decimal:
    """A wavy curve with one deep dip on day 3 (must survive downsampling)."""
    base = Decimal(100) + Decimal(i % 97) / 10
    return Decimal("61.5") if i == 3 * 288 + 17 else base


async def _fill(db: Database, days: int) -> list[Decimal]:
    start = clock.now() - timedelta(days=days)
    values = []
    rows = []
    for i in range(days * 288):  # one row every 5 minutes
        v = _equity(i)
        values.append(v)
        ts = clock.iso(start + timedelta(minutes=5 * i))
        rows.append((ts, str(v), str(v), "0"))
    await db.executemany(
        "INSERT INTO performance(ts, equity_eur, cash_eur, open_value_eur) VALUES(?, ?, ?, ?)",
        rows,
    )
    return values


def test_equity_all_starts_at_day_zero_and_keeps_the_dip(client: TestClient) -> None:
    db = client.app.state.db  # type: ignore[attr-defined]
    values = client.portal.call(_fill, db, 30)
    data = client.get("/api/equity?range=all").json()
    points = data["points"]
    assert len(points) <= MAX_POINTS
    assert data["total_points"] == 30 * 288
    assert points[0]["ts"] == data["first_ts"]  # day 0, not day ~25 as in v1.0.0
    assert min(Decimal(p["equity_eur"]) for p in points) == Decimal("61.5")
    expected = max_drawdown_pct([Decimal(100), *values]).quantize(Decimal("0.01"))
    assert Decimal(data["max_drawdown_pct"]) == expected
    # Overview uses the same full-history drawdown and series.
    overview = client.get("/api/overview").json()
    assert overview["equity_curve"][0]["ts"] == data["first_ts"]
    assert Decimal(overview["metrics"]["max_drawdown_pct"]) >= expected


def test_equity_ranges(client: TestClient) -> None:
    db = client.app.state.db  # type: ignore[attr-defined]
    client.portal.call(_fill, db, 10)
    one = client.get("/api/equity?range=1d").json()
    assert 280 <= one["total_points"] <= 289
    week = client.get("/api/equity?range=7d").json()
    assert week["total_points"] > one["total_points"]
    # Drawdown is always from the full history, independent of the selected range.
    assert one["max_drawdown_pct"] == week["max_drawdown_pct"]
    assert client.get("/api/equity?range=2y").status_code == 422


def test_equity_empty(client: TestClient) -> None:
    data = client.get("/api/equity").json()
    assert data["range"] == "7d" and data["points"] == [] and data["first_ts"] is None


def test_downsample_keeps_first_last_and_extremes() -> None:
    pts = [(f"t{i:05d}", Decimal(i % 50)) for i in range(5000)]
    pts[2500] = ("t02500", Decimal(-7))
    out = downsample(pts, 100)
    assert len(out) <= 100
    assert out[0] == pts[0] and out[-1] == pts[-1]
    assert ("t02500", Decimal(-7)) in out
    assert [p[0] for p in out] == sorted(p[0] for p in out)  # time order
    assert downsample(pts[:10], 100) == pts[:10]


def test_sources_endpoint_plain_language(client: TestClient) -> None:
    bot = client.app.state.bot  # type: ignore[attr-defined]
    goplus = bot.sources.goplus
    goplus.health.consecutive_failures = 3
    goplus.health.last_error_kind = "timeout"
    goplus.health.last_error = "ReadTimeout"
    data = client.get("/api/sources").json()
    by = {s["name"]: s for s in data["sources"]}
    assert set(by) >= {"dexscreener", "geckoterminal", "goplus", "frankfurter", "ecb"}
    g = by["goplus"]
    assert g["state"] == "down" and g["healthy"] is False
    assert g["last_error"]["de"] == "Quelle antwortet zu langsam"
    assert g["state_text"]["en"].startswith("Unreachable")
    assert by["rpc-ethereum"]["chain"] == "ethereum"
    assert by["dexscreener"]["per_minute"] == 120 and by["dexscreener"]["utilization_pct"] == 0
    assert data["paper_only"] is True


def test_pipeline_endpoint_shape(client: TestClient) -> None:
    data = client.get("/api/pipeline").json()
    assert set(data["windows"]) == {"1h", "24h"}
    assert set(data["windows"]["1h"]["funnel"]) == {
        "found",
        "checked",
        "watched",
        "blocked",
        "bought",
    }
    assert data["queue"] == {"waiting": 0, "scheduled": 0, "watching": 0}


# ------------------------------------------------------------- ./tulipa status/watch
async def test_terminal_status_reads_snapshot_and_db(
    db: Database, settings: Settings, fake_clock: object
) -> None:
    from core import terminal
    from tests.system import make_system

    data = await terminal.collect(db)
    assert data["live"] is False and data["paper_only"] is True
    text = terminal.render(data, de=True, color=False)
    assert "Keine Live-Daten" in text and "Nur Paper-Trading" in text

    bot = await make_system(db, settings)
    bot.running_since = clock.now()
    await bot.health_cycle()  # writes the runtime snapshot
    data = await terminal.collect(db)
    assert data["live"] is True and data["runtime"]["light"]["color"] in ("blue", "green")
    text = terminal.render(data, de=False, color=False)
    assert "Light:" in text and "Funnel (last hour)" in text and "Data sources" in text
    assert "\033[" not in text  # no colour codes when not wanted
    # Stale snapshot -> honest "no live data".
    fake_clock.set(clock.now() + timedelta(minutes=5))  # type: ignore[attr-defined]
    assert (await terminal.collect(db))["live"] is False


def test_terminal_render_position_edge_cases() -> None:
    from core import terminal

    data = {
        "generated_at": "2026-12-01T10:00:00+00:00",
        "paper_only": True,
        "live": False,
        "snapshot_age_s": None,
        "runtime": None,
        "cash_eur": "80",
        "invested_eur": "20",
        "closed_trades": 3,
        "test_phase_day": 4,
        "locks": ["emergency_stop"],
        "open_positions": [
            {"symbol": "DOWN", "chain": "solana", "price_move_pct": "-12.5", "time_stop_in_s": -5},
            {"symbol": "UP", "chain": "base", "price_move_pct": "40.0", "time_stop_in_s": 5400},
        ],
        "pipeline": {
            "windows": {
                "1h": {
                    "funnel": {"found": 9, "checked": 5, "watched": 1, "blocked": 0, "bought": 0},
                    "checks_per_hour": 6.0,
                    "wait_to_check_s": {"median": 90.0, "p90": 120.0},
                    "top_rejections": [
                        {"code": "TOO_NEW", "count": 3, "label": {"de": "Zu jung", "en": "Too new"}}
                    ],
                }
            },
            "queue": {"waiting": 2, "scheduled": 4, "watching": 1},
        },
    }
    text = terminal.render(data, de=True, color=False)
    assert "Not-Aus AKTIV" in text
    assert "-12.5 %" in text and "+40.0 %" in text
    assert "Zeit-Stopp in jetzt" in text and "1 h 30 min" in text
    assert "Zu jung: 3" in text and "~1.5 min" in text
