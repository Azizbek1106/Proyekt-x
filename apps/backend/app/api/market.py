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


@router.get("/orderbook")
async def orderbook(
    engine: EngineDep,
    symbol: str = Query(max_length=20),
    depth: int = Query(15, ge=1, le=50),
) -> dict[str, Any]:
    """Market depth. `supported: false` when the broker publishes none; `simulated: true` in paper mode."""
    try:
        engine.broker.spec(symbol)
    except Exception as e:
        raise api_error("unknown_symbol", 404, symbol=symbol) from e
    try:
        book = await engine.broker.get_order_book(symbol, depth)
    except Exception as e:
        raise api_error("broker_unavailable", 503) from e
    if book is None:
        return {"symbol": symbol, "supported": False, "simulated": False, "bids": [], "asks": []}
    return {**book.to_dict(), "supported": True}


@router.get("/source")
async def source(engine: EngineDep) -> dict[str, Any]:
    """Where the prices come from, also for clients that are not signed in.

    The other endpoints here are public, so a client must be able to tell a simulated price from a real one
    (ADR-004). Only these four fields: error texts stay behind the sign-in (`GET /bot/market`).
    """
    info = engine.market_info()
    return {k: info[k] for k in ("source", "simulated", "connected", "fresh")}


@router.get("/tickers")
async def tickers(engine: EngineDep) -> dict[str, Any]:
    return engine.tickers
