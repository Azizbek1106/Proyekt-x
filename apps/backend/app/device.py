"""On-device runtime: the robot running inside the Android app (Python in WebAssembly via Pyodide).

There is no network server on the phone. The app's web worker calls `DeviceServer.request` for REST and
`ws_open` / `ws_send` / `ws_close` for the live stream; both drive the regular FastAPI app through ASGI
in-process, so every rule (risk officer, guardian, kill switch, journal) is the same code as on a server.

Safety: the device runtime is demo-only. `start()` forces `DEMO_MODE=true` and refuses to run with
anything but the paper broker or Binance **testnet** (test money on Binance's test exchange, orders over
its WebSocket API, stops held by the exchange). Prices are real (Binance over a direct WebSocket) unless
the user picks the offline simulator. Real money stays a server-only, manual decision
(docs/go-live-checklist.md).

Exchange keys: the app keeps them in the phone's secure storage (Android Keystore) and passes them in
`env` at start. They are moved into the settings object and removed from the process environment; they
are never written to disk, logged or returned by any endpoint.
"""

from __future__ import annotations

import asyncio
import contextlib
import itertools
import json
import logging
import os
import secrets
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

log = logging.getLogger(__name__)
Emit = Callable[[int, str, str], None]  # (connection id, "message" | "close", payload)


def install_thread_shims() -> None:
    """WebAssembly Python has no threads: run 'background thread' work inline on the event loop."""

    async def to_thread(func: Callable[..., Any], /, *args: Any, **kw: Any) -> Any:
        return func(*args, **kw)

    async def run_sync(func: Callable[..., Any], *args: Any, **_: Any) -> Any:
        return func(*args)

    asyncio.to_thread = to_thread
    import anyio.to_thread

    anyio.to_thread.run_sync = run_sync  # type: ignore[assignment]


PREFS_FILE = "device.json"  # choices made in the app that apply at the next start (e.g. price source)


def device_prefs(data_dir: Path) -> dict[str, Any]:
    try:
        data = json.loads((data_dir / PREFS_FILE).read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_device_prefs(data_dir: Path, **changes: Any) -> dict[str, Any]:
    prefs = {**device_prefs(data_dir), **changes}
    (data_dir / PREFS_FILE).write_text(json.dumps(prefs))
    return prefs


class DeviceModeRefused(RuntimeError):
    """Asked for something the phone must not run (real money, or keys missing)."""


SECRET_ENV = ("BINANCE_API_KEY", "BINANCE_API_SECRET")
BROKER_ENV = ("BROKER", "BINANCE_TESTNET", *SECRET_ENV)


def broker_error(e: BaseException, secrets_: list[str]) -> dict[str, str]:
    """A stable code for the app and a short message that never contains the keys."""
    from app.market.binance import BinanceApiError
    from app.market.sockets import SocketClosed

    msg = str(e)[:160]
    for s in secrets_:
        if s:
            msg = msg.replace(s, "***")
    if isinstance(e, DeviceModeRefused):
        code = "not_allowed"
    elif isinstance(e, BinanceApiError):
        code = "keys_rejected" if e.code in (-2014, -2015, -1022, -2008) else "exchange_error"
    elif isinstance(e, (SocketClosed, OSError)):  # includes timeouts
        code = "unreachable"
    elif "cannot trade" in msg:
        code = "cannot_trade"
    else:
        code = "failed"
    return {"code": code, "msg": msg}


def device_mode_allowed(s: Any) -> bool:
    """Demo money only: the paper broker, or Binance testnet over the WebSocket API."""
    if not s.DEMO_MODE:
        return False
    if s.BROKER == "paper":
        return True
    return bool(
        s.BROKER == "binance"
        and s.BINANCE_TESTNET
        and s.BINANCE_ADAPTER == "ws"
        and s.BINANCE_API_KEY
        and s.BINANCE_API_SECRET
    )


def device_env(data_dir: Path) -> dict[str, str]:
    """Settings for the phone. The secret key is created once and kept in the app's private storage."""
    data_dir.mkdir(parents=True, exist_ok=True)
    key_file = data_dir / "secret.key"
    if not key_file.exists():
        key_file.write_text(secrets.token_urlsafe(48))
    market = device_prefs(data_dir).get("market_data")
    return {
        "APP_ENV": "development",
        "DEMO_MODE": "true",
        "BROKER": "paper",
        "DEVICE_RUNTIME": "true",
        # ADR-004: demo = virtual money + real prices (Binance over a direct WebSocket from the phone)
        "MARKET_DATA": market if market in ("sim", "binance") else "binance",
        "DATA_DIR": str(data_dir),
        "DATABASE_URL": f"sqlite:///{data_dir / 'robot.db'}",  # thread-free mode (see core/db.py)
        "SECRET_KEY": key_file.read_text().strip(),
        "REDIS_URL": "",
        "WARMUP_SECONDS": "5",
        "LOG_LEVEL": "WARNING",
    }


class DeviceServer:
    def __init__(self) -> None:
        self.app: Any = None
        self._lifespan: Any = None
        self._ws: dict[int, asyncio.Queue[dict[str, Any]]] = {}
        self._ids = itertools.count(1)
        self.broker_error: dict[str, str] | None = None  # why the exchange was not used at the last start

    async def start(self, data_dir: str = "/data", env: dict[str, str] | None = None) -> None:
        """Start the backend. If the exchange cannot be used, start the demo account and say why."""
        env = dict(env or {})
        self.broker_error = None
        try:
            await self._start(data_dir, env)
        except Exception as e:
            if env.get("BROKER", "paper") == "paper":
                raise
            self.broker_error = broker_error(e, [env.get(n, "") for n in SECRET_ENV])
            log.warning(
                "exchange not available — demo account instead", extra={"code": self.broker_error["code"]}
            )
            await self.stop()
            await self._start(data_dir, {k: v for k, v in env.items() if k not in BROKER_ENV})

    async def _start(self, data_dir: str, env: dict[str, str]) -> None:
        if sys.platform == "emscripten":
            install_thread_shims()
        os.environ.update(device_env(Path(data_dir)))
        os.environ.update(env)
        from app.core.config import Settings, override_settings

        try:
            settings = Settings(_env_file=None)  # type: ignore[call-arg]  # environment only, no .env on a phone
        finally:
            for name in SECRET_ENV:  # keys live in the settings object only, not in the environment
                os.environ.pop(name, None)
        if not device_mode_allowed(settings):
            raise DeviceModeRefused(
                "on the phone: DEMO mode with the paper broker, or Binance testnet (WebSocket API) only"
            )
        override_settings(settings)

        from app.main import create_app

        self.app = create_app(settings)
        lifespan = self.app.router.lifespan_context(self.app)
        await lifespan.__aenter__()
        self._lifespan = lifespan

    async def stop(self) -> None:
        if self._lifespan is not None:
            await self._lifespan.__aexit__(None, None, None)
            self._lifespan = None

    # ── REST ──────────────────────────────────────────────
    async def request(
        self, method: str, url: str, headers: dict[str, str], body: bytes | None
    ) -> tuple[int, list[tuple[str, str]], bytes]:
        parts = urlsplit(url)
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method.upper(),
            "scheme": "http",
            "path": parts.path or "/",
            "raw_path": (parts.path or "/").encode(),
            "query_string": parts.query.encode(),
            "root_path": "",
            "headers": [(b"host", b"device")]
            + [(k.lower().encode(), v.encode()) for k, v in headers.items() if k.lower() != "host"],
            "client": ("127.0.0.1", 0),
            "server": ("device", 80),
        }
        sent = False

        async def receive() -> dict[str, Any]:
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": body or b"", "more_body": False}
            await asyncio.Event().wait()  # nothing more to read; the app finishes on its own
            return {"type": "http.disconnect"}

        status = 500
        out_headers: list[tuple[str, str]] = []
        chunks: list[bytes] = []

        async def send(message: dict[str, Any]) -> None:
            nonlocal status, out_headers
            if message["type"] == "http.response.start":
                status = message["status"]
                out_headers = [(k.decode(), v.decode()) for k, v in message.get("headers", [])]
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))

        await self.app(scope, receive, send)
        return status, out_headers, b"".join(chunks)

    async def request_js(
        self, method: str, url: str, headers_json: str, body: object
    ) -> tuple[int, str, str]:
        """Text-only variant for the JS bridge: every API response here is JSON or CSV text.

        JS `null` arrives as Pyodide's `jsnull`, not None, so anything but a str means "no body".
        """
        try:
            headers = json.loads(headers_json) if headers_json else {}
            data = body.encode() if isinstance(body, str) else None
            status, hdrs, raw = await self.request(method, url, headers, data)
            return status, json.dumps(hdrs), raw.decode("utf-8", errors="replace")
        except Exception:
            log.exception("device request failed", extra={"path": url})
            return 500, "[]", json.dumps({"detail": {"code": "internal_error", "params": {}}})

    # ── WebSocket ─────────────────────────────────────────
    def ws_open(self, path: str, emit: Emit) -> int:
        conn = next(self._ids)
        inbox: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        inbox.put_nowait({"type": "websocket.connect"})
        self._ws[conn] = inbox
        scope = {
            "type": "websocket",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "scheme": "ws",
            "path": path,
            "raw_path": path.encode(),
            "query_string": b"",
            "root_path": "",
            "headers": [(b"host", b"device")],
            "client": ("127.0.0.1", 0),
            "server": ("device", 80),
            "subprotocols": [],
        }

        async def receive() -> dict[str, Any]:
            return await inbox.get()

        async def send(message: dict[str, Any]) -> None:
            if message["type"] == "websocket.send":
                emit(conn, "message", message.get("text") or "")
            elif message["type"] == "websocket.close":
                emit(conn, "close", str(message.get("code", 1000)))

        async def run() -> None:
            try:
                await self.app(scope, receive, send)
            except Exception:  # the app logs its own errors; the client just sees a close
                pass
            finally:
                self._ws.pop(conn, None)
                with contextlib.suppress(Exception):
                    emit(conn, "close", "1000")

        asyncio.ensure_future(run())
        return conn

    def ws_send(self, conn: int, text: str) -> None:
        inbox = self._ws.get(conn)
        if inbox is not None:
            inbox.put_nowait({"type": "websocket.receive", "text": text})

    def ws_close(self, conn: int) -> None:
        inbox = self._ws.get(conn)
        if inbox is not None:
            inbox.put_nowait({"type": "websocket.disconnect", "code": 1000})


server = DeviceServer()
