"""Profile API (mandatory test 10 and the API parts of 3/4/5/6)."""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import auth, profile_routes
from api.main import create_app
from chains.registry import build_sources
from core.config import Settings
from core.profile import PENDING_NEWRUN
from tests.fakes import FakeProvider

PASSWORD = "correct-horse-battery"


@pytest.fixture
def client(settings: Settings, tmp_path: Path) -> Iterator[TestClient]:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>Y NOT AI TRADING</html>")
    settings.frontend_dir = dist
    providers = {c: FakeProvider(c) for c in ("solana", "ethereum", "base")}
    app = create_app(settings, build_sources(), providers, start_agents=False)  # type: ignore[arg-type]
    profile_routes._check_calls.clear()
    with TestClient(app, base_url="http://testserver") as c:
        c.portal.call(auth.set_password, app.state.db, PASSWORD)  # type: ignore[union-attr]
        yield c


def _login(client: TestClient) -> dict[str, str]:
    r = client.post("/api/auth/login", json={"password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"x-csrf-token": str(r.json()["csrf"])}


def test_profile_endpoints_need_login(client: TestClient) -> None:
    assert client.get("/api/profile").status_code == 401
    assert client.post("/api/profile/check", json={"values": {}}).status_code == 401
    assert client.put("/api/profile", json={"values": {}}).status_code == 401
    r = client.post("/api/profile/newrun", json={"values": {}, "confirm": True})
    assert r.status_code == 401


def test_writes_need_csrf(client: TestClient) -> None:
    _login(client)
    assert client.put("/api/profile", json={"values": {}}).status_code == 403
    assert client.post("/api/profile/check", json={"values": {}}).status_code == 403
    r = client.post("/api/profile/newrun", json={"values": {}, "confirm": True})
    assert r.status_code == 403
    bad = {"x-csrf-token": "nope"}
    assert client.put("/api/profile", json={"values": {}}, headers=bad).status_code == 403


def test_get_profile_format_and_no_secrets(client: TestClient) -> None:
    _login(client)
    r = client.get("/api/profile")
    assert r.status_code == 200
    data = r.json()
    assert data["paper_only"] is True
    assert data["values"]["start_capital_eur"] == "100"  # money as strings
    assert all(isinstance(v, str) for v in data["values"].values())
    assert {s["key"] for s in data["specs"]} == set(data["values"])
    assert set(data["presets"]) == {"vorsichtig", "standard", "mutig"}
    assert data["presets"]["standard"]["consequences"]["position_eur"] == "2.0000"
    assert data["assessment"]["preset"] == "standard"
    assert data["assessment"]["assumptions"]["trades_per_day"] == "5"
    assert data["assessment"]["fees_checked"] is False
    assert data["meta"]["confirmed"] is False
    text = json.dumps(data).lower()
    for secret in ("password", "argon", "csrf", "tulipa_session", "coingecko_demo_key", "$argon"):
        assert secret not in text


def test_check_is_stateless_and_validates(client: TestClient) -> None:
    h = _login(client)
    r = client.post("/api/profile/check", json={"values": {"start_capital_eur": "24"}}, headers=h)
    assert r.status_code == 200
    codes = {f["code"]: f["severity"] for f in r.json()["findings"]}
    assert codes["PLA-MINPOS"] == "severe"
    assert r.json()["needs_confirmation"] is True
    assert client.get("/api/profile").json()["values"]["start_capital_eur"] == "100"
    bad = client.post("/api/profile/check", json={"values": {"max_position_pct": "0"}}, headers=h)
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "TUL-705"
    unknown = client.post("/api/profile/check", json={"values": {"live_mode": "1"}}, headers=h)
    assert unknown.status_code == 422
    tpd = client.post("/api/profile/check", json={"values": {}, "trades_per_day": "20"}, headers=h)
    assert tpd.json()["assumptions"]["trades_per_day"] == "20"
    zero = client.post("/api/profile/check", json={"values": {}, "trades_per_day": "0"}, headers=h)
    assert zero.status_code == 400


def test_check_is_throttled(client: TestClient) -> None:
    h = _login(client)
    codes = [
        client.post("/api/profile/check", json={"values": {}}, headers=h).status_code
        for _ in range(profile_routes.CHECK_BURST + 1)
    ]
    assert codes[:-1] == [200] * profile_routes.CHECK_BURST
    assert codes[-1] == 429


def test_put_live_value_history_and_confirmation(client: TestClient) -> None:
    h = _login(client)
    r = client.put("/api/profile", json={"values": {"max_open_positions": 3}}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["changed"] == {"max_open_positions": {"old": "5", "new": "3"}}
    assert r.json()["restart_required"] is False
    app = client.app
    assert app.state.settings.max_open_positions == 3  # type: ignore[attr-defined]
    profile = client.get("/api/profile").json()
    assert profile["meta"]["confirmed"] is True
    assert profile["history"][0]["source"] == "dashboard"
    # Saving without changes only confirms.
    assert client.put("/api/profile", json={"values": {}}, headers=h).json()["changed"] == {}


def test_put_start_capital_refused(client: TestClient) -> None:
    h = _login(client)
    r = client.put("/api/profile", json={"values": {"start_capital_eur": "500"}}, headers=h)
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "TUL-704"
    assert client.get("/api/profile").json()["values"]["start_capital_eur"] == "100"


def test_put_severe_needs_accept_warnings(client: TestClient) -> None:
    h = _login(client)
    body = {"values": {"min_reward_risk": "5"}}
    r = client.put("/api/profile", json=body, headers=h)
    assert r.status_code == 409
    assert r.json()["detail"]["code"] == "CONFIRM"
    assert any(f["code"] == "PLA-RR" for f in r.json()["detail"]["findings"])
    r = client.put("/api/profile", json={**body, "accept_warnings": True}, headers=h)
    assert r.status_code == 200
    assert client.get("/api/profile").json()["values"]["min_reward_risk"] == "5"


def test_put_chains_restart_outside_container(client: TestClient) -> None:
    h = _login(client)
    r = client.put("/api/profile", json={"values": {"chains": "solana"}}, headers=h)
    assert r.status_code == 200
    data = r.json()
    assert data["restart_required"] is True
    assert data["restart_scheduled"] is False  # tests do not run in the container
    assert data["restart_hint"] == "TUL-703"


def test_newrun_needs_confirm_and_orders(client: TestClient) -> None:
    h = _login(client)
    no = client.post("/api/profile/newrun", json={"values": {}, "confirm": False}, headers=h)
    assert no.status_code == 422
    severe = client.post(
        "/api/profile/newrun",
        json={"values": {"start_capital_eur": "10"}, "confirm": True},
        headers=h,
    )
    assert severe.status_code == 409
    r = client.post(
        "/api/profile/newrun",
        json={"values": {"start_capital_eur": "500", "goal_net_eur": "50"}, "confirm": True},
        headers=h,
    )
    assert r.status_code == 200, r.text
    assert r.json()["values"]["start_capital_eur"] == "500"
    assert r.json()["restart_hint"] == "TUL-703"
    db = client.app.state.db  # type: ignore[attr-defined]
    order = client.portal.call(db.get_setting, PENDING_NEWRUN)  # type: ignore[union-attr]
    assert json.loads(order)["values"]["goal_net_eur"] == "50"
    assert client.get("/api/profile").json()["pending_newrun"] is True


def test_public_info_reads_capital_from_profile(client: TestClient) -> None:
    h = _login(client)
    assert client.get("/api/public/info").json()["start_capital_eur"] == "100"
    client.put("/api/profile", json={"values": {}}, headers=h)
    assert client.get("/api/overview").json()["start_capital_eur"] == "100"
