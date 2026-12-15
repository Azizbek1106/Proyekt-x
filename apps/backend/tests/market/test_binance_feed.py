"""Binance feed over real WebSockets against a local fake that speaks the documented formats.

The fake follows github.com/binance/binance-spot-api-docs: WebSocket API `klines` responses and
combined-stream `kline` / `depth<levels>` events. No real exchange is contacted.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator
from decimal import Decimal as D
from typing import Any

import pytest
from websockets.asyncio.server import ServerConnection, serve

from app.domain.types import TIMEFRAMES
from app.market.binance import BinanceApiError, WsApi, run_feed, stream_url
from app.market.live import LiveMarket
from app.market.sockets import connect

NOW_MS = int(time.time()) // 60 * 60 * 1000


def rows(interval: str, limit: int) -> list[list[Any]]:
    tf_ms = TIMEFRAMES[interval] * 1000
    last = NOW_MS // tf_ms * tf_ms
    out = []
    for i in range(min(limit, 60)):
        t = last - (59 - i) * tf_ms
        p = 100 + i
        out.append(
            [t, str(p), str(p + 1), str(p - 1), str(p + 0.5), "2.5", t + tf_ms - 1, "0", 9, "0", "0", "0"]
        )
    return out


class FakeBinance:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.streams: list[str] = []

    async def handler(self, ws: ServerConnection) -> None:
        path = ws.request.path if ws.request else ""
        if path.startswith("/ws-api/v3"):
            async for raw in ws:
                req = json.loads(raw)
                self.calls.append(req)
                p = req.get("params", {})
                if p.get("symbol") == "BAD":
                    await ws.send(
                        json.dumps(
                            {
                                "id": req["id"],
                                "status": 400,
                                "error": {"code": -1121, "msg": "Invalid symbol."},
                            }
                        )
                    )
                    continue
                await ws.send(
                    json.dumps({"id": req["id"], "status": 200, "result": rows(p["interval"], p["limit"])})
                )
        elif path.startswith("/stream"):
            self.streams.append(path)
            t = NOW_MS
            kline = {
                "e": "kline",
                "E": t + 1500,
                "s": "BTCUSDT",
                "k": {
                    "t": t,
                    "T": t + 59999,
                    "s": "BTCUSDT",
                    "i": "1m",
                    "o": "200",
                    "h": "205",
                    "l": "199",
                    "c": "204",
                    "v": "1.5",
                    "x": False,
                },
            }
            await ws.send(json.dumps({"stream": "btcusdt@kline_1m", "data": kline}))
            depth = {
                "lastUpdateId": 1,
                "bids": [["203.90", "1.2"], ["203.80", "0"]],
                "asks": [["204.10", "0.7"]],
            }
            await ws.send(json.dumps({"stream": "btcusdt@depth10@1000ms", "data": depth}))
            await ws.wait_closed()


@pytest.fixture
async def fake() -> AsyncIterator[tuple[FakeBinance, str]]:
    fb = FakeBinance()
    async with serve(fb.handler, "127.0.0.1", 0) as server:
        port = next(iter(server.sockets)).getsockname()[1]
        yield fb, f"ws://127.0.0.1:{port}"


def test_stream_url_combines_kline_and_depth_per_symbol() -> None:
    url = stream_url("wss://data-stream.binance.vision", ["BTCUSDT", "ETHUSDT"])
    assert url == (
        "wss://data-stream.binance.vision/stream?streams="
        "btcusdt@kline_1m/btcusdt@depth10@1000ms/ethusdt@kline_1m/ethusdt@depth10@1000ms"
    )


async def test_ws_api_matches_responses_and_maps_errors(fake: tuple[FakeBinance, str]) -> None:
    _, base = fake
    api = await WsApi.open(f"{base}/ws-api/v3", connect)
    try:
        ok, bad = await asyncio.gather(
            api.call("klines", {"symbol": "BTCUSDT", "interval": "1h", "limit": 5}),
            api.call("klines", {"symbol": "BAD", "interval": "1h", "limit": 5}),
            return_exceptions=True,
        )
    finally:
        await api.close()
    assert isinstance(ok, list) and len(ok) == 5
    assert isinstance(bad, BinanceApiError) and bad.code == -1121 and bad.status == 400


async def test_feed_loads_history_then_streams_live_prices(fake: tuple[FakeBinance, str]) -> None:
    fb, base = fake
    m = LiveMarket(["BTCUSDT"])
    task = asyncio.create_task(run_feed(m, base, f"{base}/ws-api/v3", connect))
    try:
        for _ in range(200):
            if m.connected and m.order_book("BTCUSDT") is not None:
                break
            await asyncio.sleep(0.02)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    # history: every timeframe, 1m first
    asked = [(c["params"]["symbol"], c["params"]["interval"]) for c in fb.calls]
    assert asked[0] == ("BTCUSDT", "1m") and {i for _, i in asked} == set(TIMEFRAMES)
    assert all(c["method"] == "klines" and c["params"]["limit"] == 1000 for c in fb.calls)
    assert len(m.candles("BTCUSDT", "4h", 500)) >= 50
    # live: the stream updated the forming minute and the real top of book (zero-size levels dropped)
    assert fb.streams == ["/stream?streams=btcusdt@kline_1m/btcusdt@depth10@1000ms"]
    cur = m.candles("BTCUSDT", "1m", 5, include_current=True)[-1]
    assert (cur.open, cur.high, cur.close) == (200, 205, 204)
    t = m.tick("BTCUSDT")
    assert (t.bid, t.ask) == (D("203.90"), D("204.10"))
    book = m.order_book("BTCUSDT")
    assert book is not None and len(book.bids) == 1
    assert m.fresh() and m.info()["source"] == "binance"


async def test_feed_reports_unreachable_exchange_and_retries() -> None:
    m = LiveMarket(["BTCUSDT"])
    waits: list[float] = []

    async def no_sleep(s: float) -> None:
        waits.append(s)

    await run_feed(
        m, "ws://127.0.0.1:9", "ws://127.0.0.1:9/ws-api/v3", connect, sleep=no_sleep, max_sessions=3
    )
    assert not m.connected and m.error
    assert waits == [1.0, 2.0]  # exponential back-off between attempts
