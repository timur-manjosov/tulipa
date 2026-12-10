"""Profile API (v1.2.0): settings, plausibility check, rule changes, new test run.

Same rules as every other endpoint: session cookie required, CSRF token + same origin for
writes (``auth.require_session``), every value validated on the server (``core.profile``).
Money travels as strings. Nothing here can introduce real money, keys or live trading:
the registry only knows paper-trading rules.
"""

from __future__ import annotations

import time
from collections import deque
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from api import auth
from core import plausibility as P
from core.plausibility_context import build_context
from core.profile import (
    PENDING_NEWRUN,
    PRESET_TITLES,
    PRESETS,
    SPECS,
    ProfileError,
    ProfileService,
    archived_runs,
    defaults,
    preset_of,
    severe_signature,
    validate,
)
from core.restart import in_container, schedule_restart

router = APIRouter(prefix="/api")
Auth = Depends(auth.require_session)

# /api/profile/check runs on every keystroke (debounced 300 ms in the dashboard). A small
# per-session budget keeps a stuck browser tab from burning CPU: 30 checks per 10 seconds.
CHECK_BURST = 30
CHECK_WINDOW_S = 10.0
_check_calls: dict[str, deque[float]] = {}
MAX_KEYS = len(SPECS)


def _service(request: Request) -> ProfileService:
    service: ProfileService = request.app.state.profile
    return service


def _live(request: Request) -> Any:
    bot = request.app.state.bot

    def inputs() -> tuple[dict[str, Decimal], Decimal | None]:
        rate = bot.risk.fx.rate
        return dict(bot.risk.fee_cache), rate.usd_to_eur if rate is not None else None

    return inputs


class ValuesBody(BaseModel):
    values: dict[str, str | int | float] = Field(default_factory=dict, max_length=MAX_KEYS)

    @field_validator("values")
    @classmethod
    def known_keys(cls, v: dict[str, Any]) -> dict[str, Any]:
        unknown = [k for k in v if k not in SPECS]
        if unknown:
            raise ValueError("unknown setting")
        for value in v.values():
            if isinstance(value, str) and len(value) > 64:
                raise ValueError("value too long")
        return v


class CheckBody(ValuesBody):
    trades_per_day: str | None = Field(default=None, max_length=12)


class UpdateBody(ValuesBody):
    accept_warnings: bool = False


class NewRunBody(ValuesBody):
    confirm: bool
    accept_warnings: bool = False

    @field_validator("confirm")
    @classmethod
    def must_confirm(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("confirmation required")
        return v


def _error(exc: ProfileError, status: int = 400, **extra: Any) -> JSONResponse:
    return JSONResponse({"detail": {**exc.as_dict(), **extra}}, status_code=status)


def _trades_per_day(raw: str | None) -> Decimal:
    if raw is None or raw == "":
        return P.DEFAULT_TRADES_PER_DAY
    try:
        value = Decimal(raw.replace(",", "."))
    except InvalidOperation:
        value = Decimal(-1)
    if not value.is_finite() or value <= 0 or value > 10_000:
        raise ProfileError(
            "TUL-705",
            "trades_per_day",
            "Trades pro Tag: eine Zahl größer als 0.",
            "Trades per day: a number greater than 0.",
        )
    return value


def _throttle(request: Request) -> None:
    key = request.cookies.get(auth.COOKIE, "") or (request.client.host if request.client else "")
    now = time.monotonic()
    calls = _check_calls.setdefault(key, deque())
    while calls and now - calls[0] > CHECK_WINDOW_S:
        calls.popleft()
    if len(calls) >= CHECK_BURST:
        raise HTTPException(status_code=429, detail="too many checks")
    calls.append(now)
    if len(_check_calls) > 1000:  # forget idle sessions
        for k in [k for k, v in _check_calls.items() if not v or now - v[-1] > CHECK_WINDOW_S]:
            _check_calls.pop(k, None)


async def _assessment(
    request: Request, values: dict[str, str], trades_per_day: Decimal
) -> dict[str, Any]:
    service = _service(request)
    ctx = await build_context(service.db, _live(request))
    findings = P.check(values, ctx, trades_per_day)
    current = await service.values()
    seen = P.check(current, ctx, trades_per_day)
    return {
        "values": values,
        "preset": preset_of(values),
        "findings": [f.as_dict() for f in findings],
        "max_severity": P.max_severity(findings),
        "needs_confirmation": bool(severe_signature(findings) - severe_signature(seen)),
        "consequences": P.consequences(values, ctx),
        "fees_checked": bool(ctx.fees_usd and ctx.usd_to_eur),
        "assumptions": {"trades_per_day": str(trades_per_day)},
        "measured": None
        if ctx.measured is None or not ctx.measured.usable
        else {
            "trades_per_day": str(ctx.measured.trades_per_day.quantize(Decimal("0.1"))),
            "hit_rate": str(ctx.measured.win_rate.quantize(Decimal("0.001"))),
        },
    }


@router.get("/profile", dependencies=[Auth])
async def get_profile(request: Request) -> dict[str, Any]:
    service = _service(request)
    values = await service.values()
    meta = await service.meta()
    preset_info = {}
    for name, rules in PRESETS.items():
        preview = {**values, **rules}
        preset_info[name] = {
            "values": rules,
            "title": PRESET_TITLES[name].as_dict(),
            "consequences": P.consequences(preview),
        }
    return {
        "values": values,
        "defaults": defaults(),
        "specs": [spec.as_dict() for spec in SPECS.values()],
        "presets": preset_info,
        "meta": {
            "rev": meta["rev"],
            "confirmed": bool(meta["confirmed_at"]),
            "confirmed_at": meta["confirmed_at"],
            "run_started_at": meta["run_started_at"],
            "run_profile": meta["run_profile"],
        },
        "pending_newrun": bool(await service.db.get_setting(PENDING_NEWRUN)),
        "history": await service.history(limit=50),
        "archived_runs": await archived_runs(service.db),
        "assessment": await _assessment(request, values, P.DEFAULT_TRADES_PER_DAY),
        "paper_only": True,
    }


@router.post("/profile/check", dependencies=[Auth], response_model=None)
async def check_profile(body: CheckBody, request: Request) -> dict[str, Any] | JSONResponse:
    """Stateless: assess candidate values (start capital included) without saving."""
    _throttle(request)
    try:
        clean = validate(body.values)
        tpd = _trades_per_day(body.trades_per_day)
    except ProfileError as exc:
        return _error(exc)
    values = {**(await _service(request).values()), **clean}
    return await _assessment(request, values, tpd)


@router.put("/profile", dependencies=[Auth], response_model=None)
async def put_profile(body: UpdateBody, request: Request) -> dict[str, Any] | JSONResponse:
    """Change rules. Live keys apply at once, chains after an orderly restart; the start
    capital only with a new test run. Saving without changes confirms the profile."""
    service = _service(request)
    try:
        result = await service.update(
            body.values, "dashboard", accept_warnings=body.accept_warnings
        )
    except ProfileError as exc:
        if exc.code == "CONFIRM":
            check = await _assessment(
                request,
                {**(await service.values()), **validate(body.values)},
                P.DEFAULT_TRADES_PER_DAY,
            )
            return _error(exc, 409, findings=check["findings"])
        return _error(exc)
    restart = False
    if result.restart_required:
        restart = schedule_restart()
    return {
        **result.as_dict(),
        "findings": [f.as_dict() for f in result.findings],
        "restart_scheduled": restart,
        "restart_hint": None if restart or not result.restart_required else "TUL-703",
        "values": await service.values(),
        "rev": (await service.meta())["rev"],
    }


@router.post("/profile/newrun", dependencies=[Auth], response_model=None)
async def new_run(body: NewRunBody, request: Request) -> dict[str, Any] | JSONResponse:
    """Order a new test run (archive + reset + new profile) and restart in order."""
    service = _service(request)
    try:
        clean = validate(body.values)
    except ProfileError as exc:
        return _error(exc)
    candidate = {**(await service.values()), **clean}
    check = await _assessment(request, candidate, P.DEFAULT_TRADES_PER_DAY)
    if check["needs_confirmation"] and not body.accept_warnings:
        confirm = ProfileError(
            "CONFIRM",
            "accept_warnings",
            "Die Einordnung meldet einen schweren Hinweis (■). Bitte ausdrücklich bestätigen.",
            "The check reports a severe note (■). Please confirm explicitly.",
        )
        return _error(confirm, 409, findings=check["findings"])
    values = await service.request_newrun(candidate, "dashboard")
    restart = schedule_restart()
    return {
        "ok": True,
        "values": values,
        "restart_scheduled": restart,
        "restart_hint": None if restart else "TUL-703",
        "in_container": in_container(),
    }
