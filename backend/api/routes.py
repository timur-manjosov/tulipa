"""HTTP API ("Y NOT API"). Everything except health, public info and login needs a session.

All inputs are validated with Pydantic. Money is returned as strings (Decimal) so the
frontend never sees rounding artefacts.
"""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator

from agents.orchestrator import Orchestrator
from api import auth
from chains.sources import geckoterminal
from core import clock, testphase
from core.errors import CATALOG, LOGIN_LOCKED, NO_PASSWORD
from core.money import ZERO, D
from database.db import Database
from database.pipeline_stats import pipeline_stats
from goals import report
from goals.comparison import compare_chains
from goals.goal import days_since, evaluate_goal
from optimization.optimizer import Optimizer
from risk.orders import OperatorConfirmation
from trading import metrics
from trading.strategies import STRATEGIES

router = APIRouter(prefix="/api")
Auth = Depends(auth.require_session)


def _bot(request: Request) -> Orchestrator:
    bot: Orchestrator = request.app.state.bot
    return bot


def _db(request: Request) -> Database:
    db: Database = request.app.state.db
    return db


def _s(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


# ------------------------------------------------------------------------ models
class LoginBody(BaseModel):
    password: str = Field(min_length=1, max_length=256)


class PasswordBody(BaseModel):
    current: str = Field(min_length=1, max_length=256)
    new: str = Field(min_length=auth.MIN_PASSWORD_LENGTH, max_length=256)


class ConfirmBody(BaseModel):
    confirm: bool

    @field_validator("confirm")
    @classmethod
    def must_confirm(cls, v: bool) -> bool:
        if v is not True:
            raise ValueError("confirmation required")
        return v


class KillSwitchBody(ConfirmBody):
    action: Literal["activate", "release"]


class ActivateBody(BaseModel):
    version: int = Field(ge=1, le=100000)


class SettingsBody(BaseModel):
    language: Literal["de", "en"] | None = None
    coingecko_demo_key: str | None = Field(
        default=None, max_length=100, pattern=r"^[A-Za-z0-9_\-]*$"
    )


# ------------------------------------------------------------------------- public
@router.get("/health")
async def health(request: Request) -> dict[str, Any]:
    db = _db(request)
    await db.fetchone("SELECT 1")
    return {"status": "ok", "time": clock.iso(clock.now())}


@router.get("/public/info")
async def public_info(request: Request) -> dict[str, Any]:
    db = _db(request)
    settings = request.app.state.settings
    return {
        "product": "Y NOT AI TRADING",
        "paper_only": True,
        "start_capital_eur": str(settings.start_capital_eur),
        "test_phase_days": settings.test_phase_days,
        "has_password": await auth.has_password(db),
        "language": await db.get_setting("language", settings.language),
        "https": settings.https,
    }


@router.get("/errors/catalog")
async def error_catalog() -> dict[str, Any]:
    return {code: e.as_dict() for code, e in CATALOG.items()}


# --------------------------------------------------------------------------- auth
@router.post("/auth/login")
async def login(body: LoginBody, request: Request, response: Response) -> dict[str, Any]:
    db = _db(request)
    settings = request.app.state.settings
    ip = auth.client_ip(request)
    if not await auth.has_password(db):
        raise HTTPException(status_code=409, detail=NO_PASSWORD)
    if await auth.login_blocked(db, ip, settings):
        raise HTTPException(status_code=429, detail=LOGIN_LOCKED)
    if not auth.verify_password(await db.get_setting("password_hash"), body.password):
        await auth.record_failure(db, ip)
        await _bot(request).logger.log(
            "warning",
            "LOGGER",
            "Fehlgeschlagener Login-Versuch.",
            "Failed login attempt.",
            details=ip,
        )
        raise HTTPException(status_code=401, detail="wrong password")
    await auth.clear_failures(db, ip)
    session = await auth.create_session(db, settings)
    response.set_cookie(
        auth.COOKIE,
        session.id,
        max_age=settings.session_hours * 3600,
        httponly=True,
        samesite="strict",
        secure=settings.https,
        path="/",
    )
    return {"ok": True, "csrf": session.csrf}


@router.post("/auth/logout")
async def logout(
    request: Request, response: Response, session: auth.Session = Auth
) -> dict[str, bool]:
    await auth.delete_session(_db(request), session.id)
    response.delete_cookie(auth.COOKIE, path="/")
    return {"ok": True}


@router.get("/auth/me")
async def me(session: auth.Session = Auth) -> dict[str, Any]:
    return {"authenticated": True, "csrf": session.csrf}


@router.post("/auth/password")
async def change_password(
    body: PasswordBody, request: Request, response: Response, session: auth.Session = Auth
) -> dict[str, Any]:
    db = _db(request)
    if not auth.verify_password(await db.get_setting("password_hash"), body.current):
        raise HTTPException(status_code=400, detail="current password wrong")
    await auth.set_password(db, body.new)  # logs out all sessions …
    new_session = await auth.create_session(db, request.app.state.settings)  # … except this
    settings = request.app.state.settings
    response.set_cookie(
        auth.COOKIE,
        new_session.id,
        max_age=settings.session_hours * 3600,
        httponly=True,
        samesite="strict",
        secure=settings.https,
        path="/",
    )
    return {"ok": True, "csrf": new_session.csrf}


# ------------------------------------------------------------------ status helpers
def system_light(bot: Orchestrator) -> dict[str, Any]:
    rs = bot.risk.rstate
    if rs.manual_kill:
        return {
            "color": "red",
            "code": "TUL-301",
            "reason": {
                "de": "Gestoppt: Der Not-Aus ist eingeschaltet.",
                "en": "Stopped: the emergency stop is on.",
            },
        }
    if rs.system_halt:
        return {
            "color": "red",
            "code": "TUL-303",
            "reason": {
                "de": "Gestoppt: Sicherheitsstopp wegen einer Unstimmigkeit.",
                "en": "Stopped: safety stop due to an inconsistency.",
            },
        }
    if rs.daily_limit_active:
        return {
            "color": "red",
            "code": "TUL-302",
            "reason": {
                "de": "Gestoppt bis Mitternacht: Tagesverlustgrenze erreicht.",
                "en": "Stopped until midnight: daily loss limit reached.",
            },
        }
    serious = [w for w in bot.warnings.active() if w.as_dict()["severity"] != "info"]
    if bot.risk.data_pause or serious:
        code = serious[0].code if serious else "TUL-304"
        entry = CATALOG[code]
        return {
            "color": "yellow",
            "code": code,
            "reason": {"de": f"Warnung: {entry.title.de}.", "en": f"Warning: {entry.title.en}."},
        }
    if not bot.settings.agents_enabled:
        return {
            "color": "yellow",
            "code": None,
            "reason": {"de": "Agenten sind deaktiviert.", "en": "Agents are disabled."},
        }
    return {
        "color": "green",
        "code": None,
        "reason": {
            "de": "Alles in Ordnung – der Bot arbeitet im Paper-Modus.",
            "en": "All good – the bot is working in paper mode.",
        },
    }


# ----------------------------------------------------------------------- overview
@router.get("/overview", dependencies=[Auth])
async def overview(request: Request) -> dict[str, Any]:
    bot, db = _bot(request), _db(request)
    settings = bot.settings
    view = await bot.risk.equity()
    trades = await metrics.closed_trades(db)
    m = metrics.compute(trades, settings.start_capital_eur)
    curve = await metrics.equity_curve(db, limit=1500)
    m.max_drawdown_pct = max(
        m.max_drawdown_pct,
        metrics.max_drawdown_pct([settings.start_capital_eur, *[v for _, v in curve]]),
    )
    progress = await testphase.progress(db, settings.test_phase_days)
    day_pnl = view.equity_eur - bot.risk.rstate.day_start_equity_eur
    unrealized = view.open_value_eur - view.open_cost_eur
    return {
        "start_capital_eur": str(settings.start_capital_eur),
        "equity_eur": str(view.equity_eur),
        "cash_eur": str(view.cash_eur),
        "open_value_eur": str(view.open_value_eur),
        "total_pnl_eur": str(view.equity_eur - settings.start_capital_eur),
        "realized_pnl_eur": str(m.net_pnl_eur),
        "unrealized_pnl_eur": str(unrealized),
        "day_pnl_eur": str(day_pnl),
        "net_profit_eur": str(view.equity_eur - settings.start_capital_eur),
        "metrics": m.as_dict(),
        "equity_curve": [{"ts": ts, "equity_eur": str(v)} for ts, v in curve],
        "test_phase": progress.as_dict(),
        "system": system_light(bot),
        "open_positions": len(await bot.risk.open_positions()),
    }


@router.get("/pipeline", dependencies=[Auth])
async def pipeline(request: Request) -> dict[str, Any]:
    """Funnel (1 h / 24 h), throughput, wait times, rejection reasons and loop status."""
    bot = _bot(request)
    stats = await pipeline_stats(_db(request))
    stats["loops"] = [status.as_dict() for status in bot.loops.values()]
    return stats


@router.get("/goal", dependencies=[Auth])
async def goal(request: Request) -> dict[str, Any]:
    bot, db = _bot(request), _db(request)
    view = await bot.risk.equity()
    progress = await testphase.progress(db, bot.settings.test_phase_days)
    m = metrics.compute(await metrics.closed_trades(db))
    result = evaluate_goal(
        view.equity_eur,
        bot.settings.start_capital_eur,
        days_since(clock.iso(progress.started_at)),
        m,
    )
    result["net_profit_total_eur"] = str(view.equity_eur - bot.settings.start_capital_eur)
    return result


@router.get("/chains", dependencies=[Auth])
async def chains(request: Request) -> dict[str, Any]:
    bot = _bot(request)
    data = await compare_chains(bot.db, list(bot.providers), bot.risk.fee_cache)
    names = {k: p.display_name for k, p in bot.providers.items()}
    return {"chains": data, "names": names}


@router.get("/positions", dependencies=[Auth])
async def positions(
    request: Request,
    status: Literal["open", "closed"] = "open",
    limit: int = Query(200, ge=1, le=1000),
) -> dict[str, Any]:
    bot = _bot(request)
    order = "opened_at DESC" if status == "open" else "closed_at DESC"
    rows = await bot.db.fetchall(
        f"SELECT * FROM positions WHERE status = ? ORDER BY {order} LIMIT ?", (status, limit)
    )
    out = []
    for r in rows:
        provider = bot.providers.get(r["chain"])
        value = bot.risk.liquidation_value_eur(r) if status == "open" else None
        out.append(
            {
                "id": r["id"],
                "chain": r["chain"],
                "address": r["address"],
                "symbol": r["symbol"],
                "strategy": r["strategy"],
                "strategy_version": r["strategy_version"],
                "opened_at": r["opened_at"],
                "closed_at": r["closed_at"],
                "entry_price_usd": r["entry_price_usd"],
                "last_price_usd": r["last_price_usd"],
                "stop_price_usd": r["stop_price_usd"],
                "tp_price_usd": r["tp_price_usd"],
                "time_stop_at": r["time_stop_at"],
                "qty": r["qty"],
                "cost_eur": r["cost_eur"],
                "value_eur": _s(value),
                "pnl_eur": r["pnl_eur"]
                if status == "closed"
                else _s((value or ZERO) - D(r["cost_eur"])),
                "exit_reason": r["exit_reason"],
                "exit_price_usd": r["exit_price_usd"],
                "planned_loss_eur": r["planned_loss_eur"],
                "reason": {"de": r["entry_reason_de"], "en": r["entry_reason_en"]},
                "url": provider.token_url(r["pair_address"]) if provider else None,
            }
        )
    return {"positions": out}


@router.post("/positions/{position_id}/close", dependencies=[Auth])
async def close_position(position_id: int, body: ConfirmBody, request: Request) -> dict[str, Any]:
    pnl = await _bot(request).close_position_manually(position_id)
    if pnl is None:
        raise HTTPException(status_code=404, detail="position not open")
    return {"ok": True, "pnl_eur": str(pnl)}


@router.get("/agents", dependencies=[Auth])
async def agents(request: Request) -> dict[str, Any]:
    bot, db = _bot(request), _db(request)
    rows = await db.fetchall("SELECT * FROM agents")
    order = ["SCOUT", "FILTER", "ANALYST", "EXECUTOR", "RISK", "LOGGER"]
    agents_out = sorted(
        (
            {
                "name": r["name"],
                "status": r["status"],
                "task": {"de": r["task_de"], "en": r["task_en"]},
                "processed": r["processed"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ),
        key=lambda a: order.index(a["name"]) if a["name"] in order else 99,
    )
    tokens = await db.fetchall("SELECT * FROM tokens ORDER BY updated_at DESC LIMIT 150")
    since = clock.iso(clock.now() - timedelta(hours=24))
    counts = await db.fetchall(
        "SELECT status, COUNT(*) AS n FROM tokens WHERE first_seen >= ? GROUP BY status", (since,)
    )
    decisions = await db.fetchall(
        "SELECT * FROM token_analyses WHERE agent IN ('FILTER', 'RISK') ORDER BY id DESC LIMIT 60"
    )
    return {
        "agents": agents_out,
        "counts_24h": {r["status"]: r["n"] for r in counts},
        "tokens": [
            {
                "chain": t["chain"],
                "address": t["address"],
                "symbol": t["symbol"],
                "status": t["status"],
                "score": t["score"],
                "source": t["source"],
                "reason": {"de": t["reject_reason_de"], "en": t["reject_reason_en"]}
                if t["reject_reason_de"]
                else None,
                "code": t["reject_code"],
                "liquidity_usd": t["liquidity_usd"],
                "price_usd": t["price_usd"],
                "first_seen": t["first_seen"],
                "updated_at": t["updated_at"],
                "url": bot.providers[t["chain"]].token_url(t["pair_address"])
                if t["pair_address"] and t["chain"] in bot.providers
                else None,
            }
            for t in tokens
        ],
        "decisions": [
            {
                "ts": d["ts"],
                "agent": d["agent"],
                "chain": d["chain"],
                "address": d["address"],
                "verdict": d["verdict"],
                "reason": {"de": d["reason_de"], "en": d["reason_en"]},
            }
            for d in decisions
        ],
    }


@router.get("/safety", dependencies=[Auth])
async def safety(request: Request) -> dict[str, Any]:
    bot, db = _bot(request), _db(request)
    view = await bot.risk.equity()
    rs = bot.risk.rstate
    loss = bot.risk.daily_loss_eur(view)
    limit = bot.risk.daily_limit_eur()
    events = await db.fetchall("SELECT * FROM kill_switch_events ORDER BY id DESC LIMIT 30")
    return {
        "day": rs.trading_day,
        "day_start_equity_eur": str(rs.day_start_equity_eur),
        "daily_loss_eur": str(loss),
        "daily_loss_pct": str(
            loss / rs.day_start_equity_eur * 100 if rs.day_start_equity_eur else ZERO
        ),
        "daily_limit_pct": str(bot.settings.daily_loss_limit_pct),
        "daily_limit_eur": str(limit),
        "remaining_budget_eur": str(max(limit - loss, ZERO)),
        "max_risk_per_trade_pct": str(bot.settings.max_risk_per_trade_pct),
        "max_position_pct": str(bot.settings.max_position_pct),
        "manual_kill": rs.manual_kill,
        "manual_kill_at": rs.manual_kill_at,
        "daily_limit_active": rs.daily_limit_active,
        "system_halt": rs.system_halt,
        "system_halt_reason": rs.system_halt_reason,
        "data_pause": bot.risk.data_pause,
        "warnings": [w.as_dict() for w in bot.warnings.active()],
        "sources": [c.health.as_dict() for c in bot.sources.all()],
        "events": [dict(e) for e in events],
        "system": system_light(bot),
    }


@router.post("/safety/killswitch", dependencies=[Auth])
async def killswitch(body: KillSwitchBody, request: Request) -> dict[str, Any]:
    bot = _bot(request)
    if body.action == "activate":
        await bot.risk.activate_manual("dashboard")
    else:
        await bot.risk.release_manual(OperatorConfirmation("dashboard", confirmed=body.confirm))
    return {"ok": True, "manual_kill": bot.risk.rstate.manual_kill}


@router.post("/safety/release-halt", dependencies=[Auth])
async def release_halt(body: ConfirmBody, request: Request) -> dict[str, Any]:
    bot = _bot(request)
    await bot.risk.release_halt(OperatorConfirmation("dashboard", confirmed=body.confirm))
    if not await bot.risk.verify_consistency():
        return {"ok": False, "system_halt": True}
    return {"ok": True, "system_halt": bot.risk.rstate.system_halt}


# ---------------------------------------------------------------------- strategies
@router.get("/strategies", dependencies=[Auth])
async def strategies(request: Request) -> dict[str, Any]:
    bot = _bot(request)
    out = []
    for name, s in STRATEGIES.items():
        out.append(
            {
                "name": name,
                "title": {"de": s.title_de, "en": s.title_en},
                "description": {"de": s.description_de, "en": s.description_en},
                "versions": await bot.strategies.versions(name),
            }
        )
    return {"strategies": out}


@router.post("/strategies/{name}/activate", dependencies=[Auth])
async def activate_strategy(name: str, body: ActivateBody, request: Request) -> dict[str, Any]:
    bot = _bot(request)
    if name not in STRATEGIES:
        raise HTTPException(status_code=404, detail="unknown strategy")
    try:
        await bot.strategies.activate(name, body.version)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    await bot.logger.log(
        "info",
        "LOGGER",
        f"Strategie {name}: Version {body.version} aktiviert.",
        f"Strategy {name}: version {body.version} activated.",
    )
    return {"ok": True}


@router.get("/proposals", dependencies=[Auth])
async def proposals(request: Request) -> dict[str, Any]:
    db = _db(request)
    optimizer: Optimizer = request.app.state.optimizer
    rows = await db.fetchall("SELECT * FROM strategy_proposals ORDER BY id DESC LIMIT 50")
    return {
        "running": optimizer.running,
        "last_run": optimizer.last_run,
        "proposals": [
            {
                "id": r["id"],
                "strategy": r["strategy"],
                "base_version": r["base_version"],
                "params": json.loads(r["params"]),
                "status": r["status"],
                "reason": {"de": r["reason_de"], "en": r["reason_en"]},
                "metrics": json.loads(r["metrics"]),
                "created_at": r["created_at"],
                "decided_at": r["decided_at"],
                "resulting_version": r["resulting_version"],
            }
            for r in rows
        ],
    }


@router.post("/proposals/run", dependencies=[Auth])
async def run_optimizer(request: Request) -> dict[str, Any]:
    optimizer: Optimizer = request.app.state.optimizer
    if optimizer.running:
        return {"ok": True, "started": False}
    request.app.state.spawn(optimizer.run())
    return {"ok": True, "started": True}


@router.post("/proposals/{proposal_id}/{decision}", dependencies=[Auth])
async def decide_proposal(
    proposal_id: int, decision: Literal["approve", "reject"], body: ConfirmBody, request: Request
) -> dict[str, Any]:
    optimizer: Optimizer = request.app.state.optimizer
    bot = _bot(request)
    try:
        if decision == "approve":
            version = await optimizer.approve(proposal_id)
            await bot.logger.log(
                "info",
                "LOGGER",
                f"Vorschlag #{proposal_id} freigegeben (Version {version}).",
                f"Proposal #{proposal_id} approved (version {version}).",
            )
            return {"ok": True, "version": version}
        await optimizer.reject(proposal_id)
        await bot.logger.log(
            "info",
            "LOGGER",
            f"Vorschlag #{proposal_id} abgelehnt.",
            f"Proposal #{proposal_id} rejected.",
        )
        return {"ok": True}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


# -------------------------------------------------------------------------- report
@router.get("/report", dependencies=[Auth])
async def get_report(request: Request, lang: Literal["de", "en"] = "de") -> dict[str, Any]:
    bot, db = _bot(request), _db(request)
    progress = await testphase.progress(db, bot.settings.test_phase_days)
    row = await db.fetchone(
        "SELECT * FROM reports WHERE kind = 'final' AND lang = ? ORDER BY id DESC LIMIT 1", (lang,)
    )
    if row is not None:
        return {
            "final": True,
            "markdown": row["content"],
            "created_at": row["created_at"],
            "test_phase": progress.as_dict(),
        }
    preview = await report.build_report(bot, lang, final=False)
    return {
        "final": False,
        "markdown": preview,
        "created_at": None,
        "test_phase": progress.as_dict(),
    }


@router.get("/report/download", dependencies=[Auth])
async def download_report(request: Request, lang: Literal["de", "en"] = "de") -> Response:
    bot, db = _bot(request), _db(request)
    row = await db.fetchone(
        "SELECT * FROM reports WHERE kind = 'final' AND lang = ? ORDER BY id DESC LIMIT 1", (lang,)
    )
    content = row["content"] if row else await report.build_report(bot, lang, final=False)
    name = "tulipa-30-tage-bericht" if lang == "de" else "tulipa-30-day-report"
    if row is None:
        name += "-zwischenstand" if lang == "de" else "-interim"
    return PlainTextResponse(
        content,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}.md"'},
    )


# ---------------------------------------------------------------------------- logs
@router.get("/logs", dependencies=[Auth])
async def logs(
    request: Request,
    limit: int = Query(200, ge=1, le=1000),
    before: int | None = Query(None, ge=1),
    level: Literal["info", "warning", "error", "trade", "decision"] | None = None,
) -> dict[str, Any]:
    sql = "SELECT * FROM logs WHERE 1 = 1"
    params: list[Any] = []
    if before:
        sql += " AND id < ?"
        params.append(before)
    if level:
        sql += " AND level = ?"
        params.append(level)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(limit)
    rows = await _db(request).fetchall(sql, params)
    return {
        "logs": [
            {
                "id": r["id"],
                "ts": r["ts"],
                "level": r["level"],
                "agent": r["agent"],
                "code": r["code"],
                "message": {"de": r["message_de"], "en": r["message_en"]},
                "details": r["details"],
                "chain": r["chain"],
                "address": r["address"],
            }
            for r in rows
        ]
    }


# ------------------------------------------------------------------------ settings
@router.get("/settings", dependencies=[Auth])
async def get_settings(request: Request) -> dict[str, Any]:
    db = _db(request)
    settings = request.app.state.settings
    key = await db.get_setting("coingecko_demo_key", "")
    return {
        "language": await db.get_setting("language", settings.language),
        "coingecko_demo_key_set": bool(key),
        "coingecko_demo_key_hint": f"…{key[-4:]}" if key else None,
        "domain": settings.domain or None,
        "log_retention_days": settings.log_retention_days,
        "backup_keep": settings.backup_keep,
        "version": request.app.version,
    }


@router.put("/settings", dependencies=[Auth])
async def put_settings(body: SettingsBody, request: Request) -> dict[str, Any]:
    db = _db(request)
    bot = _bot(request)
    if body.language:
        await db.set_setting("language", body.language)
    if body.coingecko_demo_key is not None:
        key = body.coingecko_demo_key.strip()
        if key:
            await db.set_setting("coingecko_demo_key", key)
        else:
            await db.delete_setting("coingecko_demo_key")
        old = bot.sources.geckoterminal
        bot.sources.geckoterminal = geckoterminal.make_client(key or None)
        await old.close()
    return {"ok": True}
