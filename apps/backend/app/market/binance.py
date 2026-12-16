"""Binance spot market data over direct WebSockets — no API key, no cloud in between (ADR-004/005, 011).

- Live: market-data-only stream host, combined stream of `<sym>@kline_1m` (every 2 s) and
  `<sym>@depth10@1000ms` (top 10 bid/ask levels every second) per symbol.
- History: the WebSocket API `klines` method (weight 2 per call), one call per symbol and timeframe.

Formats follow the official docs: github.com/binance/binance-spot-api-docs (web-socket-streams.md,
web-socket-api.md). Every connection is re-made after a silence, an error or Binance's 24 h limit.
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import json
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.domain.types import TIMEFRAMES, Candle
from app.market import sockets
from app.market.live import LiveMarket
from app.market.sockets import Socket, SocketClosed

log = logging.getLogger(__name__)

STREAM_URL = "wss://data-stream.binance.vision"  # market data only
WS_API_URL = "wss://ws-api.binance.com:443/ws-api/v3"
TESTNET_STREAM_URL = "wss://stream.testnet.binance.vision"
TESTNET_WS_API_URL = "wss://ws-api.testnet.binance.vision/ws-api/v3"
HISTORY_LIMIT = 1000
SILENCE_SEC = 30.0  # klines arrive every 2 s; this long without a message → reconnect
MAX_BACKOFF_SEC = 60.0

Connect = Callable[[str], Awaitable[Socket]]


class BinanceApiError(Exception):
    def __init__(self, status: int, code: int | None, msg: str) -> None:
        super().__init__(f"{status} {code}: {msg}")
        self.status, self.code, self.msg = status, code, msg


# ── message formats ─────────────────────────────────────────────────
def stream_url(base: str, symbols: list[str]) -> str:
    names: list[str] = []
    for s in symbols:
        low = s.lower()
        names += [f"{low}@kline_1m", f"{low}@depth10@1000ms"]
    return f"{base.rstrip('/')}/stream?streams={'/'.join(names)}"


def parse_kline_row(row: list[Any]) -> Candle:
    """[open time ms, open, high, low, close, volume, close time, ...] → Candle."""
    return Candle(
        datetime.fromtimestamp(int(row[0]) / 1000, UTC),
        float(row[1]),
        float(row[2]),
        float(row[3]),
        float(row[4]),
        float(row[5]),
    )


def parse_kline_event(data: dict[str, Any]) -> tuple[str, Candle, bool, int | None]:
    k = data["k"]
    candle = Candle(
        datetime.fromtimestamp(int(k["t"]) / 1000, UTC),
        float(k["o"]),
        float(k["h"]),
        float(k["l"]),
        float(k["c"]),
        float(k["v"]),
    )
    return str(data.get("s") or k["s"]).upper(), candle, bool(k["x"]), data.get("E")


def parse_levels(rows: list[list[str]]) -> list[tuple[Decimal, Decimal]]:
    return [(Decimal(p), Decimal(q)) for p, q, *_ in rows if Decimal(q) > 0]


def handle_stream_message(market: LiveMarket, text: str) -> None:
    msg = json.loads(text)
    stream = str(msg.get("stream", ""))
    data = msg.get("data")
    if not isinstance(data, dict):
        return
    if "@kline_" in stream:
        symbol, candle, closed, event_ms = parse_kline_event(data)
        market.on_kline(symbol, candle, closed, event_ms)
    elif "@depth" in stream:
        symbol = stream.split("@", 1)[0].upper()
        market.on_depth(symbol, parse_levels(data.get("bids", [])), parse_levels(data.get("asks", [])))


# ── WebSocket API (request / response matched by id) ────────────────
class WsApi:
    def __init__(self, sock: Socket) -> None:
        self._sock = sock
        self._ids = itertools.count(1)
        self._pending: dict[int, asyncio.Future[dict[str, Any]]] = {}
        self._reader: asyncio.Task[None] | None = None
        self._closed: Exception | None = None

    @classmethod
    async def open(cls, url: str, connect: Connect = sockets.connect) -> WsApi:
        api = cls(await connect(url))
        api._reader = asyncio.create_task(api._read())
        return api

    async def _read(self) -> None:
        try:
            while True:
                msg = json.loads(await self._sock.recv())
                rid = msg.get("id") if isinstance(msg, dict) else None
                fut = self._pending.pop(rid, None) if isinstance(rid, int) else None
                if fut is not None and not fut.done():
                    fut.set_result(msg)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            self._closed = e if isinstance(e, SocketClosed) else SocketClosed(str(e))
            for fut in self._pending.values():
                if not fut.done():
                    fut.set_exception(self._closed)
            self._pending.clear()

    async def call(self, method: str, params: dict[str, Any] | None = None, timeout: float = 10.0) -> Any:
        if self._closed is not None:
            raise self._closed
        rid = next(self._ids)
        fut: asyncio.Future[dict[str, Any]] = asyncio.get_running_loop().create_future()
        self._pending[rid] = fut
        req: dict[str, Any] = {"id": rid, "method": method}
        if params:
            req["params"] = params
        try:
            await self._sock.send(json.dumps(req))
            msg = await asyncio.wait_for(fut, timeout)
        finally:
            self._pending.pop(rid, None)
        if msg.get("status") != 200:
            err = msg.get("error") or {}
            raise BinanceApiError(int(msg.get("status") or 0), err.get("code"), str(err.get("msg", "")))
        return msg.get("result")

    @property
    def closed(self) -> bool:
        return self._closed is not None or (self._reader is not None and self._reader.done())

    async def close(self) -> None:
        if self._reader is not None:
            self._reader.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._reader
        with contextlib.suppress(Exception):
            await self._sock.close()


# ── the feed ────────────────────────────────────────────────────────
async def load_history(market: LiveMarket, api: WsApi, limit: int = HISTORY_LIMIT) -> None:
    """All timeframes of all symbols; 1m first so the higher timeframes know the forming minute."""
    tfs = sorted(market.timeframes, key=lambda tf: TIMEFRAMES.get(tf, 0))

    async def one(symbol: str, tf: str) -> None:
        rows = await api.call("klines", {"symbol": symbol, "interval": tf, "limit": limit})
        market.load_history(symbol, tf, [parse_kline_row(r) for r in rows])

    symbols = market.symbols()
    await asyncio.gather(*(one(s, tfs[0]) for s in symbols))
    await asyncio.gather(*(one(s, tf) for s in symbols for tf in tfs[1:]))


async def run_feed(
    market: LiveMarket,
    stream_base: str = STREAM_URL,
    api_url: str = WS_API_URL,
    connect: Connect = sockets.connect,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    max_sessions: int | None = None,
) -> None:
    """Keep the market live forever: (re)load history, then stream; back off on failure."""
    backoff = 1.0
    for session in itertools.count(1):
        started = time.monotonic()
        try:
            await _session(market, stream_base, api_url, connect)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            market.error = f"{type(e).__name__}: {e}"[:200]
            log.warning("binance feed interrupted", extra={"err": market.error})
        finally:
            market.connected = False
        if max_sessions is not None and session >= max_sessions:
            return
        if time.monotonic() - started > 120:
            backoff = 1.0  # it worked for a while: reconnect quickly
        await sleep(backoff)
        backoff = min(backoff * 2, MAX_BACKOFF_SEC)


async def _session(market: LiveMarket, stream_base: str, api_url: str, connect: Connect) -> None:
    api = await WsApi.open(api_url, connect)
    try:
        await load_history(market, api)
    finally:
        await api.close()
    stream = await connect(stream_url(stream_base, market.symbols()))
    try:
        market.connected, market.error = True, None
        while True:
            text = await asyncio.wait_for(stream.recv(), SILENCE_SEC)
            handle_stream_message(market, text)
    finally:
        with contextlib.suppress(Exception):
            await stream.close()


def binance_market(
    symbols: list[str], testnet: bool = False, stream_url: str = "", api_url: str = ""
) -> LiveMarket:
    stream_base = stream_url or (TESTNET_STREAM_URL if testnet else STREAM_URL)
    api_url = api_url or (TESTNET_WS_API_URL if testnet else WS_API_URL)

    async def runner(m: LiveMarket) -> None:
        await run_feed(m, stream_base, api_url)

    return LiveMarket(symbols, runner, source="binance-testnet" if testnet else "binance")
