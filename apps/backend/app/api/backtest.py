"""Background backtests (run in a worker thread, polled by job id)."""

from __future__ import annotations

import asyncio
import time
import uuid
from decimal import Decimal
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.analysis.strategies import REGISTRY
from app.api.deps import EngineDep, PrincipalDep, api_error, rate_limit
from app.backtest.engine import BacktestConfig, run_backtest
from app.domain.types import TIMEFRAMES

router = APIRouter(prefix="/backtest", tags=["backtest"])
JOBS: dict[str, dict[str, Any]] = {}
MAX_JOBS = 50


class BacktestIn(BaseModel):
    symbol: str = Field(max_length=20)
    timeframe: str = "15m"
    strategies: list[str] | None = None
    start_equity: Decimal = Field(Decimal(1000), gt=0, le=10_000_000)
    risk_pct: Decimal = Field(Decimal(1), gt=0, le=2)
    min_confidence: int = Field(60, ge=40, le=100)
    bars: int = Field(3000, ge=400, le=8000)


@router.post("", status_code=202, dependencies=[rate_limit(6, 60, "backtest")])
async def start(body: BacktestIn, engine: EngineDep, p: PrincipalDep) -> dict[str, str]:
    if body.timeframe not in TIMEFRAMES:
        raise api_error("invalid_timeframe")
    try:
        spec = engine.broker.spec(body.symbol)
    except Exception as e:
        raise api_error("unknown_symbol", 404) from e
    strategies = [s for s in (body.strategies or list(REGISTRY)) if s in REGISTRY]
    if not strategies:
        raise api_error("no_strategies")
    htf = {"1m": "15m", "5m": "1h", "15m": "1h", "1h": "4h", "4h": "1d", "1d": "1d"}[body.timeframe]
    ltf = await engine.broker.get_candles(body.symbol, body.timeframe, body.bars)
    hc = await engine.broker.get_candles(body.symbol, htf, 1000)
    if len(ltf) < 400:
        raise api_error("not_enough_data", 422, candles=len(ltf))
    job_id = uuid.uuid4().hex[:12]
    if len(JOBS) >= MAX_JOBS:
        JOBS.pop(next(iter(JOBS)))
    JOBS[job_id] = {"id": job_id, "status": "running", "progress": 0.0, "started": time.time(), "user": p.id}
    cfg = BacktestConfig(
        body.symbol, body.timeframe, htf, strategies, body.start_equity, body.risk_pct, body.min_confidence
    )

    def progress(x: float) -> None:
        JOBS[job_id]["progress"] = round(x, 3)

    async def runner() -> None:
        try:
            res = await asyncio.to_thread(run_backtest, ltf, hc, spec, cfg, progress)
            JOBS[job_id].update(status="done", result=res.to_dict(), finished=time.time())
        except Exception as e:  # surface, don't crash
            JOBS[job_id].update(status="error", error=str(e)[:300])

    asyncio.create_task(runner())
    return {"id": job_id}


@router.get("/{job_id}")
async def get(job_id: str, p: PrincipalDep) -> dict[str, Any]:
    job = JOBS.get(job_id)
    if job is None or job["user"] != p.id:
        raise api_error("not_found", 404)
    return job
