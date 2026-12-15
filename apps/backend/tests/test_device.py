"""The on-device runtime (what the Android app runs in WebAssembly), exercised under CPython."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from pathlib import Path

import pytest

from app.core.config import override_settings
from app.device import DeviceServer, device_env, save_device_prefs


@pytest.fixture
async def device(tmp_path: Path) -> AsyncIterator[DeviceServer]:
    saved = dict(os.environ)
    srv = DeviceServer()
    await srv.start(str(tmp_path), env={"WARMUP_SECONDS": "0", "MARKET_DATA": "sim"})  # offline in tests
    try:
        yield srv
    finally:
        await srv.stop()
        os.environ.clear()
        os.environ.update(saved)
        override_settings(None)


def test_device_env_is_demo_only_and_keeps_its_secret(tmp_path: Path) -> None:
    env = device_env(tmp_path)
    assert env["DEMO_MODE"] == "true" and env["BROKER"] == "paper"
    assert env["DATABASE_URL"].startswith("sqlite:///")  # thread-free mode
    assert len(env["SECRET_KEY"]) >= 32
    assert device_env(tmp_path)["SECRET_KEY"] == env["SECRET_KEY"]  # stable across restarts


def test_device_uses_real_prices_unless_the_user_picks_the_simulator(tmp_path: Path) -> None:
    env = device_env(tmp_path)
    assert env["MARKET_DATA"] == "binance" and env["DEVICE_RUNTIME"] == "true"
    save_device_prefs(tmp_path, market_data="sim")
    assert device_env(tmp_path)["MARKET_DATA"] == "sim"
    (tmp_path / "device.json").write_text("{broken")
    assert device_env(tmp_path)["MARKET_DATA"] == "binance"  # a damaged file falls back to the default


async def test_price_source_is_chosen_in_the_app_for_the_next_start(
    device: DeviceServer, tmp_path: Path
) -> None:
    creds = json.dumps({"email": "src@robot.app", "password": "device-password-123"}).encode()
    hdr = {"content-type": "application/json"}
    status, _, body = await device.request("POST", "/api/v1/auth/register", hdr, creds)
    auth = {**hdr, "authorization": f"Bearer {json.loads(body)['access_token']}"}
    status, _, body = await device.request("GET", "/api/v1/bot/market", auth, None)
    info = json.loads(body)
    assert status == 200 and info["source"] == "sim" and info["simulated"] and info["can_change"]
    status, _, body = await device.request("PUT", "/api/v1/bot/market", auth, b'{"source": "binance"}')
    assert status == 200 and json.loads(body) == {"choice": "binance", "restart": True}
    assert json.loads((tmp_path / "device.json").read_text())["market_data"] == "binance"


async def test_refuses_anything_but_demo(tmp_path: Path) -> None:
    saved = dict(os.environ)
    try:
        with pytest.raises(RuntimeError):
            await DeviceServer().start(str(tmp_path), env={"DEMO_MODE": "false"})
    finally:
        os.environ.clear()
        os.environ.update(saved)
        override_settings(None)


async def test_rest_through_asgi(device: DeviceServer) -> None:
    status, _, body = await device.request("GET", "/api/v1/market/symbols", {}, None)
    assert status == 200 and any(s["symbol"] == "EURUSD" for s in json.loads(body))

    creds = json.dumps({"email": "phone@robot.app", "password": "device-password-123"}).encode()
    hdr = {"content-type": "application/json"}
    status, _, body = await device.request("POST", "/api/v1/auth/register", hdr, creds)
    assert status == 201
    token = json.loads(body)["access_token"]

    status, _, body = await device.request(
        "GET", "/api/v1/bot/status?x=1", {"authorization": f"Bearer {token}"}, None
    )
    assert status == 200 and json.loads(body)["demo"] is True

    status, _, _ = await device.request("GET", "/api/v1/bot/status", {}, None)
    assert status == 401


async def test_websocket_bridge(device: DeviceServer) -> None:
    got: list[tuple[str, str]] = []
    conn = device.ws_open("/ws", lambda _c, kind, data: got.append((kind, data)))
    device.ws_send(conn, json.dumps({"type": "guest"}))
    for _ in range(50):
        if any(k == "message" and '"tickers"' in d for k, d in got):
            break
        await asyncio.sleep(0.05)
    topics = [json.loads(d)["topic"] for k, d in got if k == "message"]
    assert topics[:2] == ["hello", "tickers"]
    device.ws_close(conn)
    for _ in range(50):
        if ("close", "1000") in got:
            break
        await asyncio.sleep(0.05)
    assert ("close", "1000") in got


async def test_request_js_returns_text_and_survives_errors(device: DeviceServer) -> None:
    status, headers, body = await device.request_js("GET", "/api/v1/market/symbols", "{}", None)
    assert status == 200 and "EURUSD" in body and isinstance(json.loads(headers), list)
    jsnull = object()  # what JS null looks like in Pyodide: not None, not a str → no body
    status, _, body = await device.request_js("GET", "/api/v1/market/symbols", "{}", jsnull)
    assert status == 200
    status, _, body = await device.request_js("GET", "/api/v1/market/symbols", "not json", None)
    assert status == 500 and json.loads(body)["detail"]["code"] == "internal_error"
