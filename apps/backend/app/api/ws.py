"""WebSocket stream: tickers, live candle for the subscribed chart, account, positions, bot, notifications.

Auth: first message must be {"type":"auth","token": "<access token>"} (tokens are not put in URLs,
which end up in logs). Guests (no/invalid token) receive public topics only.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.security import TokenError, decode_token
from app.domain.types import TIMEFRAMES

router = APIRouter()
PUBLIC_TOPICS = {"tickers", "heartbeat"}


@router.websocket("/ws")
async def ws(websocket: WebSocket) -> None:
    app = websocket.app
    settings = app.state.settings
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host", "")
    if origin and origin not in settings.cors_origins and not origin.endswith("//" + host):
        await websocket.close(code=1008)
        return
    await websocket.accept()
    engine = app.state.engine
    authed = False
    sub: dict[str, Any] = {"symbol": None, "tf": "15m"}

    try:
        first = await asyncio.wait_for(websocket.receive_text(), timeout=10)
        msg = json.loads(first)
        if msg.get("type") == "auth" and msg.get("token"):
            with contextlib.suppress(TokenError):
                decode_token(msg["token"], "access")
                authed = True
        if msg.get("type") == "subscribe":
            sub.update(symbol=msg.get("symbol"), tf=msg.get("tf", "15m"))
    except (TimeoutError, ValueError, WebSocketDisconnect):
        pass

    async def send(topic: str, data: Any) -> None:
        await websocket.send_text(json.dumps({"topic": topic, "data": data}, default=str))

    await send("hello", {"authed": authed})
    await send("tickers", engine.tickers)
    if authed:
        await send("bot", engine.status_payload())
        await send("account", engine.account_payload())
        await send("positions", [p.to_dict() for p in engine.positions])
        await send("notifications", list(engine.notifications)[:20])

    async def reader() -> None:
        while True:
            raw = await websocket.receive_text()
            try:
                m = json.loads(raw)
            except ValueError:
                continue
            if m.get("type") == "subscribe":
                tf = m.get("tf", "15m")
                if tf in TIMEFRAMES:
                    sub.update(symbol=m.get("symbol"), tf=tf)
            elif m.get("type") == "ping":
                await send("pong", m.get("ts"))

    async def forward() -> None:
        async with app.state.bus.subscribe() as q:
            while True:
                msg = await q.get()
                if authed or msg["topic"] in PUBLIC_TOPICS:
                    await send(msg["topic"], msg["data"])

    async def candles() -> None:
        while True:
            await asyncio.sleep(0.5)
            sym = sub.get("symbol")
            if not sym:
                continue
            try:
                cs = await engine.broker.get_candles(sym, sub["tf"], 2, include_current=True)
            except Exception:
                continue
            if cs:
                await send(
                    "candle",
                    {
                        "symbol": sym,
                        "tf": sub["tf"],
                        "candle": cs[-1].to_dict(),
                        "prev": cs[-2].to_dict() if len(cs) > 1 else None,
                    },
                )

    tasks = [asyncio.create_task(t()) for t in (reader, forward, candles)]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_EXCEPTION)
    finally:
        for t in tasks:
            t.cancel()
        with contextlib.suppress(Exception):
            await websocket.close()
