"""Direct WebSocket connections (port + two adapters).

`Socket` is all the feeds need. On a server it is the `websockets` library; on the phone (Python in
WebAssembly, no raw sockets) it is the browser's own `WebSocket` object reached through Pyodide.
Pings are answered by the library / the browser itself.
"""

from __future__ import annotations

import asyncio
import sys
from typing import Any, Protocol


class Socket(Protocol):
    async def send(self, text: str) -> None: ...

    async def recv(self) -> str: ...

    async def close(self) -> None: ...


class SocketClosed(ConnectionError):
    pass


async def connect(url: str, timeout: float = 15.0) -> Socket:
    if sys.platform == "emscripten":
        return await _JsSocket.open(url, timeout)
    return await _LibSocket.open(url, timeout)


class _LibSocket:
    def __init__(self, ws: Any) -> None:
        self._ws = ws

    @classmethod
    async def open(cls, url: str, timeout: float) -> _LibSocket:
        from websockets.asyncio.client import connect as ws_connect

        ws = await ws_connect(url, open_timeout=timeout, max_size=2**23, compression=None)
        return cls(ws)

    async def send(self, text: str) -> None:
        await self._ws.send(text)

    async def recv(self) -> str:
        from websockets.exceptions import ConnectionClosed

        try:
            msg = await self._ws.recv()
        except ConnectionClosed as e:
            raise SocketClosed(str(e)) from e
        return msg if isinstance(msg, str) else msg.decode()

    async def close(self) -> None:
        await self._ws.close()


class _JsSocket:  # pragma: no cover — runs only inside Pyodide (checked in the app)
    def __init__(self) -> None:
        self._inbox: asyncio.Queue[str | None] = asyncio.Queue()
        self._ws: Any = None
        self._proxies: list[tuple[str, Any]] = []

    @classmethod
    async def open(cls, url: str, timeout: float) -> _JsSocket:
        from js import WebSocket
        from pyodide.ffi import create_proxy

        self = cls()
        loop = asyncio.get_event_loop()
        opened: asyncio.Future[None] = loop.create_future()

        def on_open(_e: Any) -> None:
            if not opened.done():
                opened.set_result(None)

        def on_message(e: Any) -> None:
            self._inbox.put_nowait(str(e.data))

        def on_close(e: Any) -> None:
            self._inbox.put_nowait(None)
            if not opened.done():
                opened.set_exception(SocketClosed(f"closed before open ({getattr(e, 'code', '?')})"))

        self._ws = WebSocket.new(url)
        for name, fn in (("open", on_open), ("message", on_message), ("close", on_close)):
            proxy = create_proxy(fn)
            self._proxies.append((name, proxy))
            self._ws.addEventListener(name, proxy)
        try:
            await asyncio.wait_for(opened, timeout)
        except BaseException:
            await self.close()
            raise
        return self

    async def send(self, text: str) -> None:
        self._ws.send(text)

    async def recv(self) -> str:
        msg = await self._inbox.get()
        if msg is None:
            self._inbox.put_nowait(None)  # every later recv() sees the close too
            raise SocketClosed("closed")
        return msg

    async def close(self) -> None:
        if self._ws is not None:
            ws, self._ws = self._ws, None
            for name, proxy in self._proxies:  # detach first: a late event must not hit a destroyed proxy
                ws.removeEventListener(name, proxy)
                proxy.destroy()
            self._proxies.clear()
            ws.close()
