"""A v1.0.0 database migrates without data loss and the app starts on it.

``fixtures/v1_0_0.sql`` was produced by running the v1.0.0 code itself (two open paper
positions via the risk manager + executor, test phase started), dumped as SQL text.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import auth
from api.main import create_app
from chains.registry import build_sources
from core.config import Settings
from database.db import Database
from database.migrations import MIGRATIONS
from tests.fakes import FakeProvider

FIXTURE = Path(__file__).parent / "fixtures" / "v1_0_0.sql"
PASSWORD = "correct-horse-battery"


def _load_v1(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(FIXTURE.read_text())
    con.execute("PRAGMA user_version=1")
    con.commit()
    con.close()


def _snapshot(path: Path) -> dict[str, list[tuple[object, ...]]]:
    con = sqlite3.connect(path)
    out = {
        "positions": con.execute("SELECT * FROM positions ORDER BY id").fetchall(),
        "trades": con.execute("SELECT * FROM trades ORDER BY id").fetchall(),
        "fees": con.execute("SELECT * FROM fees ORDER BY id").fetchall(),
        "risk_state": con.execute("SELECT * FROM risk_state").fetchall(),
        "test_phase": con.execute("SELECT * FROM test_phase").fetchall(),
        "settings": con.execute("SELECT * FROM settings ORDER BY key").fetchall(),
    }
    con.close()
    return out


async def test_v1_database_migrates_without_data_loss(settings: Settings) -> None:
    _load_v1(settings.db_path)
    before = _snapshot(settings.db_path)
    assert len(before["positions"]) == 2 and before["test_phase"]

    db = Database(settings.db_path)
    await db.connect()
    assert await db.schema_version() == len(MIGRATIONS)
    await db.close()

    after = _snapshot(settings.db_path)
    # new columns are appended at the end – every old value is unchanged
    for table, rows in before.items():
        assert [row[: len(rows[0])] for row in after[table]] == rows, table
    con = sqlite3.connect(settings.db_path)
    cols = {r[1] for r in con.execute("PRAGMA table_info(tokens)")}
    con.close()
    assert {"retry_at", "retry_count"} <= cols


@pytest.fixture
def client(settings: Settings, tmp_path: Path) -> Iterator[TestClient]:
    _load_v1(settings.db_path)
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("<html>Y NOT AI TRADING</html>")
    settings.frontend_dir = dist
    providers = {c: FakeProvider(c) for c in ("solana", "ethereum", "base")}
    app = create_app(settings, build_sources(), providers, start_agents=False)  # type: ignore[arg-type]
    with TestClient(app, base_url="http://testserver") as c:
        c.portal.call(auth.set_password, app.state.db, PASSWORD)  # type: ignore[union-attr]
        yield c


def test_app_starts_on_a_v1_database_with_capital_positions_and_test_phase(
    client: TestClient, settings: Settings
) -> None:
    con = sqlite3.connect(settings.db_path)
    cash = con.execute("SELECT cash_eur FROM risk_state").fetchone()[0]
    started = con.execute("SELECT started_at FROM test_phase").fetchone()[0]
    con.close()
    assert client.get("/api/health").json()["status"] == "ok"
    assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 200
    overview = client.get("/api/overview").json()
    assert overview["cash_eur"] == cash
    assert overview["test_phase"]["started_at"] == started
    positions = client.get("/api/positions?status=open").json()["positions"]
    assert sorted(p["address"] for p in positions) == ["TokenA", "TokenB"]
    for path in ("/api/pipeline", "/api/sources", "/api/equity?range=all"):
        assert client.get(path).status_code == 200, path
