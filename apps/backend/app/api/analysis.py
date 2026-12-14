"""Analysis, opportunity scanner and manual forecasts ("You vs Robot")."""

from __future__ import annotations

import time
from decimal import Decimal
from typing import Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.api.deps import EngineDep, PrincipalDep, SessionDep, api_error, rate_limit
from app.core.db import Forecast
from app.domain.types import TIMEFRAMES, D
from app.services.forecasts import forecast_dict, forecast_stats

router = APIRouter(tags=["analysis"])
_cache: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}


@router.get("/analysis/scan")
async def scan(engine: EngineDep, p: PrincipalDep) -> list[dict[str, Any]]:
    """Latest analysis per symbol, best opportunities first."""
    out = []
    for sym, a in engine.analysis.items():
        best = a["signals"][0] if a["signals"] else None
        council = a.get("council")
        out.append(
            {
                "symbol": sym,
                "time": a["time"],
                "price": a["price"],
                "regime": a["regime"],
                "regime_label": a["regime_label"],
                "htf_bias": a["htf_bias"],
                "signal": best,
                "council": {k: council[k] for k in ("stance", "score", "confidence", "agreement", "vetoed")}
                if council
                else None,
            }
        )
    return sorted(
        out,
        key=lambda x: (
            -(x["signal"]["confidence"] if x["signal"] else -1),
            -(x["council"]["confidence"] if x["council"] else 0),
        ),
    )


@router.get("/analysis/{symbol}", dependencies=[rate_limit(60, 60, "analysis")])
async def analysis(engine: EngineDep, p: PrincipalDep, symbol: str, tf: str = Query(None)) -> dict[str, Any]:
    tf = tf or engine.s.TRADING_TIMEFRAME
    if tf not in TIMEFRAMES:
        raise api_error("invalid_timeframe", tf=tf)
    try:
        engine.broker.spec(symbol)
    except Exception as e:
        raise api_error("unknown_symbol", 404, symbol=symbol) from e
    key = (symbol, tf)
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < 5:
        return hit[1]
    htf = {"1m": "15m", "5m": "1h", "15m": "1h", "1h": "4h", "4h": "1d", "1d": "1d"}[tf]
    payload = await engine.analyze_symbol(symbol, tf, htf)
    if payload is None:
        raise api_error("not_enough_data", 422)
    _cache[key] = (time.monotonic(), payload)
    return payload


class ForecastIn(BaseModel):
    symbol: str = Field(max_length=20)
    timeframe: str = "15m"
    direction: Literal["buy", "sell"]
    entry: Decimal | None = None
    target: Decimal
    stop: Decimal
    horizon_candles: int = Field(24, ge=2, le=500)
    note: str | None = Field(default=None, max_length=1000)


@router.post("/forecasts", status_code=201)
async def create_forecast(
    body: ForecastIn, engine: EngineDep, p: PrincipalDep, session: SessionDep
) -> dict[str, Any]:
    if body.timeframe not in TIMEFRAMES:
        raise api_error("invalid_timeframe")
    try:
        tick = await engine.broker.get_ticker(body.symbol)
    except Exception as e:
        raise api_error("unknown_symbol", 404) from e
    entry = body.entry or tick.mid
    buy = body.direction == "buy"
    if (buy and not (body.stop < entry < body.target)) or (not buy and not (body.target < entry < body.stop)):
        raise api_error("invalid_forecast_levels")
    a = engine.analysis.get(body.symbol)
    robot_dir, robot_conf = None, None
    if a:
        if a["signals"]:
            robot_dir, robot_conf = a["signals"][0]["side"], a["signals"][0]["confidence"]
        elif a["htf_bias"] in ("bullish", "bearish"):
            robot_dir = "buy" if a["htf_bias"] == "bullish" else "sell"
    f = Forecast(
        user_id=p.id,
        symbol=body.symbol,
        timeframe=body.timeframe,
        direction=body.direction,
        entry=D(entry),
        target=body.target,
        stop=body.stop,
        horizon_candles=body.horizon_candles,
        note=body.note,
        robot_direction=robot_dir,
        robot_confidence=robot_conf,
        created_at=engine.broker.now(),
    )
    session.add(f)
    await session.commit()
    return forecast_dict(f)


@router.get("/forecasts")
async def list_forecasts(
    p: PrincipalDep, session: SessionDep, limit: int = Query(100, le=500)
) -> dict[str, Any]:
    rows = (
        (
            await session.execute(
                select(Forecast)
                .where(Forecast.user_id == p.id)
                .order_by(Forecast.created_at.desc())
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return {"items": [forecast_dict(f) for f in rows], "stats": forecast_stats(rows)}
