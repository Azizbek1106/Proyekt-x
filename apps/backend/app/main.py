"""FastAPI application factory."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin, analysis, auth, backtest, bot, market, trades, ws
from app.brokers.factory import create_broker
from app.core.config import REPO_ROOT, Settings, get_settings
from app.core.db import Database
from app.core.events import create_event_bus
from app.core.logging import get_logger, setup_logging
from app.execution.engine import TradingEngine

log = get_logger(__name__)
API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None, start_engine: bool = True) -> FastAPI:
    settings = settings or get_settings()
    settings.assert_production_safe()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        setup_logging(settings.LOG_LEVEL)
        db = Database(settings.database_url)
        await db.create_all()
        bus = await create_event_bus(settings.REDIS_URL)
        broker = create_broker(settings)
        engine = TradingEngine(settings, broker, bus, db)
        app.state.settings, app.state.db, app.state.bus, app.state.engine = settings, db, bus, engine
        app.state.started = time.time()
        if start_engine:
            await engine.start()
        log.info("app started", extra={"broker": broker.name, "demo": settings.DEMO_MODE})
        try:
            yield
        finally:
            await engine.stop()  # graceful: tasks cancelled, guardian persisted, broker disconnected
            await bus.close()
            await db.dispose()

    app = FastAPI(
        title="Super Trading Robot",
        version="0.1.0",
        description="Demo-first, risk-first algorithmic trading platform. "
        "Trading involves risk of loss; nothing here guarantees profit.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )
    app.add_middleware(GZipMiddleware, minimum_size=1024)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if not request.url.path.startswith(("/docs", "/redoc")):
            response.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
                "script-src 'self'; connect-src 'self' ws: wss:; font-src 'self' data:; frame-ancestors 'none'",
            )
        if settings.APP_ENV == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains")
        return response

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error", extra={"path": request.url.path})
        return JSONResponse({"detail": {"code": "internal_error", "params": {}}}, status_code=500)

    @app.get("/live", tags=["health"])
    async def live() -> dict[str, str]:
        return {"status": "alive"}

    @app.get("/ready", tags=["health"])
    async def ready(request: Request) -> JSONResponse:
        engine: TradingEngine = request.app.state.engine
        ok = engine.status != "stopped" or not start_engine
        return JSONResponse({"ready": ok}, status_code=200 if ok else 503)

    @app.get("/health", tags=["health"])
    async def health(request: Request) -> dict[str, Any]:
        engine: TradingEngine = request.app.state.engine
        db: Database = request.app.state.db
        hb_age = time.time() - engine.last_cycle if engine.last_cycle else None
        return {
            "status": "ok" if engine.connected and (hb_age is None or hb_age < 120) else "degraded",
            "demo_mode": settings.DEMO_MODE,
            "broker": {
                "name": engine.broker.name,
                "connected": engine.connected,
                "latency_ms": engine.latency_ms,
            },
            "db": await db.ping(),
            "redis": bool(settings.REDIS_URL),
            "engine": {
                "status": engine.status,
                "heartbeat_age_s": round(hb_age, 1) if hb_age else None,
                "errors": engine.errors,
            },
            "uptime_s": round(time.time() - request.app.state.started, 1),
        }

    for r in (
        auth.router,
        market.router,
        analysis.router,
        trades.router,
        bot.router,
        backtest.router,
        admin.router,
    ):
        app.include_router(r, prefix=API_PREFIX)
    app.include_router(ws.router)

    dist = Path(REPO_ROOT / "apps" / "frontend" / "dist")
    if dist.exists():  # single-process deployment: serve the built SPA
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa(full_path: str) -> FileResponse:
            f = dist / full_path
            if full_path and f.is_file() and dist in f.resolve().parents:
                return FileResponse(f)
            return FileResponse(dist / "index.html")

    return app


app = create_app()
