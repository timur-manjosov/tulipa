"""API endpoints incl. login requirement, CSRF, brute-force protection and WebSocket."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from api import auth
from api.main import create_app
from chains.registry import build_sources
from core.config import Settings
from tests.fakes import FakeProvider

PASSWORD = "correct-horse-battery"


@pytest.fixture
def client(settings: Settings, tmp_path: Path) -> Iterator[TestClient]:
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<html>Y NOT AI TRADING</html>")
    (dist / "assets" / "app.js").write_text("console.log(1)")
    settings.frontend_dir = dist
    providers = {c: FakeProvider(c) for c in ("solana", "ethereum", "base")}
    app = create_app(settings, build_sources(), providers, start_agents=False)  # type: ignore[arg-type]
    with TestClient(app, base_url="http://testserver") as c:
        c.portal.call(auth.set_password, app.state.db, PASSWORD)  # type: ignore[union-attr]
        yield c


def _login(client: TestClient) -> str:
    r = client.post("/api/auth/login", json={"password": PASSWORD})
    assert r.status_code == 200, r.text
    return str(r.json()["csrf"])


def test_health_and_public_info_need_no_login(client: TestClient) -> None:
    assert client.get("/api/health").json()["status"] == "ok"
    info = client.get("/api/public/info").json()
    assert info["product"] == "Y NOT AI TRADING" and info["paper_only"] is True
    assert info["has_password"] is True
    assert "TUL-301" in client.get("/api/errors/catalog").json()


PROTECTED = [
    "/api/overview",
    "/api/goal",
    "/api/chains",
    "/api/positions",
    "/api/agents",
    "/api/safety",
    "/api/strategies",
    "/api/proposals",
    "/api/report",
    "/api/logs",
    "/api/pipeline",
    "/api/equity",
    "/api/sources",
    "/api/settings",
    "/api/auth/me",
    "/api/report/download",
]


@pytest.mark.parametrize("path", PROTECTED)
def test_everything_else_requires_login(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 401


def test_all_pages_work_after_login(client: TestClient) -> None:
    _login(client)
    for path in PROTECTED:
        r = client.get(path)
        assert r.status_code == 200, (path, r.text)
    overview = client.get("/api/overview").json()
    assert overview["start_capital_eur"] == "100"
    assert overview["metrics"]["win_rate_pct"] is None  # no fake values
    assert overview["system"]["color"] in ("green", "yellow")
    goal = client.get("/api/goal").json()
    assert goal["verdict"] == "insufficient_data"
    assert float(goal["required_monthly_return_pct"]) == 1000


def test_wrong_password_and_brute_force_lock(client: TestClient) -> None:
    for _ in range(5):
        assert client.post("/api/auth/login", json={"password": "nope"}).status_code == 401
    r = client.post("/api/auth/login", json={"password": PASSWORD})
    assert r.status_code == 429 and r.json()["detail"] == "TUL-601"


def test_session_cookie_flags(client: TestClient) -> None:
    r = client.post("/api/auth/login", json={"password": PASSWORD})
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    assert "secure" not in cookie  # no domain configured -> plain HTTP


def test_csrf_required_for_changes(client: TestClient) -> None:
    csrf = _login(client)
    body = {"action": "activate", "confirm": True}
    assert client.post("/api/safety/killswitch", json=body).status_code == 403
    bad_origin = client.post(
        "/api/safety/killswitch",
        json=body,
        headers={"X-CSRF-Token": csrf, "Origin": "http://evil.example"},
    )
    assert bad_origin.status_code == 403
    ok = client.post("/api/safety/killswitch", json=body, headers={"X-CSRF-Token": csrf})
    assert ok.status_code == 200 and ok.json()["manual_kill"] is True


def test_kill_switch_cannot_be_bypassed_without_login(client: TestClient) -> None:
    csrf = _login(client)
    client.post(
        "/api/safety/killswitch",
        json={"action": "activate", "confirm": True},
        headers={"X-CSRF-Token": csrf},
    )
    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf})
    # Logged out: every attempt to release fails …
    for path, body in (
        ("/api/safety/killswitch", {"action": "release", "confirm": True}),
        ("/api/safety/release-halt", {"confirm": True}),
    ):
        assert client.post(path, json=body, headers={"X-CSRF-Token": csrf}).status_code == 401
    # … and the stop is still active.
    csrf = _login(client)
    assert client.get("/api/safety").json()["manual_kill"] is True
    # Release needs explicit confirmation.
    r = client.post(
        "/api/safety/killswitch",
        json={"action": "release", "confirm": False},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 422
    r = client.post(
        "/api/safety/killswitch",
        json={"action": "release", "confirm": True},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.json()["manual_kill"] is False


def test_password_change_invalidates_old_sessions(client: TestClient) -> None:
    csrf = _login(client)
    r = client.post(
        "/api/auth/password",
        json={"current": PASSWORD, "new": "short"},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 422
    r = client.post(
        "/api/auth/password",
        json={"current": PASSWORD, "new": "another-long-pw"},
        headers={"X-CSRF-Token": csrf},
    )
    assert r.status_code == 200
    assert client.get("/api/auth/me").status_code == 200  # this browser stays logged in
    client.cookies.clear()
    assert client.post("/api/auth/login", json={"password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"password": "another-long-pw"}).status_code == 200


def test_input_validation(client: TestClient) -> None:
    csrf = _login(client)
    h = {"X-CSRF-Token": csrf}
    assert client.put("/api/settings", json={"language": "fr"}, headers=h).status_code == 422
    bad_key = client.put("/api/settings", json={"coingecko_demo_key": "x;rm -rf"}, headers=h)
    assert bad_key.status_code == 422
    assert client.put("/api/settings", json={"language": "en"}, headers=h).status_code == 200
    assert client.get("/api/settings").json()["language"] == "en"
    assert client.get("/api/positions?status=weird").status_code == 422
    assert client.get("/api/logs?limit=99999").status_code == 422


def test_websocket_requires_login(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/api/ws") as ws:
        ws.receive_json()
    _login(client)
    with client.websocket_connect("/api/ws") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "hello" and "system" in hello["data"]


def test_security_headers_and_spa(client: TestClient) -> None:
    r = client.get("/some/client/route")
    assert r.status_code == 200 and "Y NOT AI TRADING" in r.text
    assert r.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/../../etc/passwd").status_code in (200, 404)  # never outside dist
    assert "root:" not in client.get("/..%2F..%2Fetc%2Fpasswd").text
    assert client.get("/api/unknown").status_code == 404


def test_report_preview_and_download(client: TestClient) -> None:
    _login(client)
    r = client.get("/api/report?lang=de").json()
    assert r["final"] is False and "Zwischenstand" in r["markdown"]
    assert "Keine Finanzberatung" in r["markdown"]
    d = client.get("/api/report/download?lang=en")
    assert d.status_code == 200 and "attachment" in d.headers["content-disposition"]
    assert "Not financial advice" in d.text
