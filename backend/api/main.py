"""FastAPI app: API + WebSocket + the built React dashboard, all in one process."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Coroutine
from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from agents.orchestrator import Orchestrator
from api import auth
from api.profile_routes import router as profile_router
from api.routes import router, system_light
from chains.provider import ChainDataProvider, Sources
from chains.registry import build_providers, build_sources
from core import clock, testphase
from core.config import Settings, get_settings
from core.errors import PROFILE_INVALID_STORED, RESTART_NEEDED
from core.events import bus
from core.plausibility_context import attach as attach_plausibility
from core.profile import SPECS, ProfileService
from core.version import VERSION
from database.db import Database
from goals import report
from optimization.optimizer import Optimizer

log = logging.getLogger("tulipa")

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    # Everything is self-hosted (fonts included) – no third-party requests from the browser.
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; font-src 'self'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'self'"
    ),
}


def create_app(
    settings: Settings | None = None,
    sources: Sources | None = None,
    providers: dict[str, ChainDataProvider] | None = None,
    start_agents: bool = True,
) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = Database(settings.db_path)
        await db.connect()
        # v1.2.0: profile before anything reads Settings – load or seed it once, apply a
        # pending new test run (before the risk manager loads its state), copy the values
        # onto Settings. Invalid stored values fall back to defaults (TUL-701), no crash.
        profile = ProfileService(db, settings)
        prepared = await profile.prepare()
        if prepared["new_run"]:
            log.info("new test run applied: %s", prepared["new_run"]["backup_file"])
        demo_key = await db.get_setting("coingecko_demo_key")
        srcs = sources or build_sources(demo_key)
        provs = providers or build_providers(settings, srcs)
        bot = Orchestrator(settings, db, bus, srcs, provs)
        bot.profile = profile
        attach_plausibility(
            profile,
            lambda: (
                dict(bot.risk.fee_cache),
                bot.risk.fx.rate.usd_to_eur if bot.risk.fx.rate else None,
            ),
        )
        if profile.invalid_keys:
            bot.warnings.raise_(PROFILE_INVALID_STORED, "profile", ", ".join(profile.invalid_keys))

        def on_profile_change(changed: dict[str, tuple[str, str]], source: str) -> None:
            bus.publish(
                "profile",
                {
                    "source": source,
                    "changed": {k: {"old": o, "new": n} for k, (o, n) in changed.items()},
                },
            )
            if any(SPECS[k].apply_mode == "restart" for k in changed):
                bot.warnings.raise_(RESTART_NEEDED, "profile")

        profile.listeners.append(on_profile_change)
        optimizer = Optimizer(db, provs)
        tasks: set[asyncio.Task[Any]] = set()

        def spawn(coro: Coroutine[Any, Any, Any]) -> None:
            task = asyncio.create_task(coro)
            tasks.add(task)
            task.add_done_callback(tasks.discard)

        last_opt: dict[str, Any] = {"at": None}

        async def daily_jobs() -> None:
            await report.generate_final_if_due(bot)
            now = clock.now()
            if last_opt["at"] is None or now - last_opt["at"] > timedelta(hours=24):
                if last_opt["at"] is not None:  # not right at startup
                    spawn(optimizer.run())
                last_opt["at"] = now

        bot.hooks.append(daily_jobs)
        await testphase.ensure_started(db)
        await bot.startup()
        if not await auth.has_password(db):
            bot.warnings.raise_("TUL-602", "password")
        app.state.settings = settings
        app.state.db = db
        app.state.bot = bot
        app.state.optimizer = optimizer
        app.state.profile = profile
        app.state.spawn = spawn
        if start_agents:
            bot.start()
        try:
            yield
        finally:
            await bot.stop()
            for task in list(tasks):
                task.cancel()
            await srcs.close()
            await db.close()

    app = FastAPI(
        title="Y NOT API",
        version=VERSION,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.include_router(router)
    app.include_router(profile_router)

    @app.middleware("http")
    async def security_headers(request: Request, call_next: Any) -> Response:
        response: Response = await call_next(request)
        for key, value in SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Short, non-technical message; no stack traces.
        return JSONResponse({"detail": "invalid input"}, status_code=422)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error on %s", request.url.path)
        return JSONResponse({"detail": "TUL-901"}, status_code=500)

    @app.websocket("/api/ws")
    async def websocket(ws: WebSocket) -> None:
        session = await auth.websocket_session(ws)
        if session is None:
            await ws.close(code=4401)
            return
        await ws.accept()
        bot: Orchestrator = ws.app.state.bot
        queue = bus.subscribe()
        try:
            await ws.send_json(
                {
                    "type": "hello",
                    "data": {
                        "system": system_light(bot),
                        "warnings": [w.as_dict() for w in bot.warnings.visible()],
                    },
                }
            )
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=25)
                except TimeoutError:
                    event = {"type": "ping", "data": {"ts": clock.iso(clock.now())}}
                    # Re-check the session so a logout/password change ends the stream.
                    if await auth.get_session(ws.app.state.db, session.id) is None:
                        await ws.close(code=4401)
                        return
                await ws.send_json(event)
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            bus.unsubscribe(queue)

    _mount_frontend(app, settings.frontend_dir)
    return app


def _mount_frontend(app: FastAPI, directory: Path) -> None:
    """Serve the built SPA. Unknown non-API paths return index.html (client routing)."""
    root = directory.resolve()

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def spa(path: str) -> Response:
        if path.startswith("api/"):
            raise StarletteHTTPException(status_code=404)
        candidate = (root / path).resolve()
        if path and candidate.is_file() and root in candidate.parents:
            headers = {}
            if "/assets/" in f"/{path}":
                headers["Cache-Control"] = "public, max-age=31536000, immutable"
            return FileResponse(candidate, headers=headers)
        index = root / "index.html"
        if index.is_file():
            return FileResponse(index, headers={"Cache-Control": "no-cache"})
        return JSONResponse({"detail": "frontend not built"}, status_code=404)


def run() -> None:  # pragma: no cover - used by the container
    import uvicorn

    with contextlib.suppress(KeyboardInterrupt):
        uvicorn.run(
            "api.main:create_app",
            factory=True,
            host="0.0.0.0",
            port=8000,
            proxy_headers=True,
            forwarded_allow_ips="*",
            log_level="info",
        )
