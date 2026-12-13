"""Market data (public, read-only — guests can watch charts)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Query

from app.api.deps import EngineDep, api_error
from app.domain.types import TIMEFRAMES

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/symbols")
async def symbols(engine: EngineDep) -> list[dict[str, Any]]:
    return [{**s.to_dict(), "ticker": engine.tickers.get(s.symbol)} for s in engine.broker.symbols()]


@router.get("/candles")
async def candles(
    engine: EngineDep,
    symbol: str = Query(max_length=20),
    tf: str = Query("15m"),
    limit: int = Query(500, ge=10, le=2000),
) -> dict[str, Any]:
    if tf not in TIMEFRAMES:
        raise api_error("invalid_timeframe", tf=tf)
    try:
        engine.broker.spec(symbol)
    except Exception as e:
        raise api_error("unknown_symbol", 404, symbol=symbol) from e
    cs = await engine.broker.get_candles(symbol, tf, limit, include_current=True)
    return {"symbol": symbol, "tf": tf, "candles": [c.to_dict() for c in cs]}


@router.get("/tickers")
async def tickers(engine: EngineDep) -> dict[str, Any]:
    return engine.tickers
