"""Login, sessions, CSRF and brute-force protection.

* Password hashed with argon2id (argon2-cffi), stored in the database.
* Session cookie: HttpOnly, SameSite=Strict, Secure when served via HTTPS.
* CSRF: every state-changing request needs the per-session ``X-CSRF-Token`` header, and
  a present ``Origin`` header must match the host.
* Brute force: max ``login_max_failures`` wrong passwords per IP per window -> HTTP 429.
"""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import timedelta

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import HTTPException, Request, WebSocket

from core import clock
from core.config import Settings
from database.db import Database

COOKIE = "tulipa_session"
MIN_PASSWORD_LENGTH = 10
_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    validate_password(password)
    return _hasher.hash(password)


def validate_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"password must have at least {MIN_PASSWORD_LENGTH} characters")
    if len(password) > 256:
        raise ValueError("password too long")


def verify_password(stored_hash: str | None, password: str) -> bool:
    if not stored_hash:
        return False
    try:
        return _hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False


async def set_password(db: Database, password: str) -> None:
    """Set a new password and log out every session."""
    await db.set_setting("password_hash", hash_password(password))
    await db.execute("DELETE FROM sessions")


async def has_password(db: Database) -> bool:
    return bool(await db.get_setting("password_hash"))


@dataclass(frozen=True)
class Session:
    id: str
    csrf: str


def client_ip(request: Request | WebSocket) -> str:
    # Uvicorn's proxy-headers handling (only Caddy can reach the app) sets client.host.
    return request.client.host if request.client else "unknown"


async def login_blocked(db: Database, ip: str, settings: Settings) -> bool:
    since = clock.iso(clock.now() - timedelta(minutes=settings.login_window_minutes))
    row = await db.fetchone(
        "SELECT COUNT(*) FROM login_attempts WHERE ip = ? AND ts >= ?", (ip, since)
    )
    return row is not None and int(row[0]) >= settings.login_max_failures


async def record_failure(db: Database, ip: str) -> None:
    await db.execute(
        "INSERT INTO login_attempts(ip, ts) VALUES(?, ?)", (ip, clock.iso(clock.now()))
    )


async def clear_failures(db: Database, ip: str) -> None:
    await db.execute("DELETE FROM login_attempts WHERE ip = ?", (ip,))


async def create_session(db: Database, settings: Settings) -> Session:
    session = Session(secrets.token_urlsafe(32), secrets.token_urlsafe(24))
    now = clock.now()
    await db.execute(
        "INSERT INTO sessions(id, csrf, created_at, expires_at) VALUES(?, ?, ?, ?)",
        (
            session.id,
            session.csrf,
            clock.iso(now),
            clock.iso(now + timedelta(hours=settings.session_hours)),
        ),
    )
    return session


async def get_session(db: Database, token: str | None) -> Session | None:
    if not token or len(token) > 100:
        return None
    row = await db.fetchone(
        "SELECT * FROM sessions WHERE id = ? AND expires_at > ?", (token, clock.iso(clock.now()))
    )
    return Session(row["id"], row["csrf"]) if row else None


async def delete_session(db: Database, token: str | None) -> None:
    if token:
        await db.execute("DELETE FROM sessions WHERE id = ?", (token,))


def _origin_ok(request: Request | WebSocket) -> bool:
    origin = request.headers.get("origin")
    if not origin:
        return True  # same-origin GETs / non-browser clients; CSRF token still required
    host = request.headers.get("host", "")
    return origin.split("://", 1)[-1] == host


async def require_session(request: Request) -> Session:
    db: Database = request.app.state.db
    session = await get_session(db, request.cookies.get(COOKIE))
    if session is None:
        raise HTTPException(status_code=401, detail="login required")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        token = request.headers.get("x-csrf-token", "")
        if not _origin_ok(request) or not secrets.compare_digest(token, session.csrf):
            raise HTTPException(status_code=403, detail="CSRF check failed")
    return session


async def websocket_session(websocket: WebSocket) -> Session | None:
    if not _origin_ok(websocket):
        return None
    db: Database = websocket.app.state.db
    return await get_session(db, websocket.cookies.get(COOKIE))
