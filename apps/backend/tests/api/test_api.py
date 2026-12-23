from __future__ import annotations

from typing import Any

import pyotp

from app.api.deps import limiter


async def register(client: Any, email: str, pw: str = "supersecret1") -> dict[str, Any]:
    r = await client.post("/api/v1/auth/register", json={"email": email, "password": pw})
    assert r.status_code == 201, r.text
    return r.json()


def auth(tok: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {tok}"}


async def test_health_and_public_market(app_client) -> None:  # type: ignore[no-untyped-def]
    _, client = app_client
    h = (await client.get("/health")).json()
    assert h["demo_mode"] is True and h["db"] is True
    assert (await client.get("/live")).status_code == 200
    syms = (await client.get("/api/v1/market/symbols")).json()
    assert {s["symbol"] for s in syms} == {"EURUSD", "GBPUSD", "USDJPY", "BTCUSDT"}
    c = (
        await client.get("/api/v1/market/candles", params={"symbol": "EURUSD", "tf": "1h", "limit": 50})
    ).json()
    assert len(c["candles"]) == 50
    assert (
        await client.get("/api/v1/market/candles", params={"symbol": "EURUSD", "tf": "7m"})
    ).status_code == 400
    ob = (await client.get("/api/v1/market/orderbook", params={"symbol": "EURUSD", "depth": 5})).json()
    assert ob["supported"] is True and ob["simulated"] is True
    assert len(ob["bids"]) == len(ob["asks"]) == 5 and float(ob["bids"][0][0]) < float(ob["asks"][0][0])
    assert (await client.get("/api/v1/market/orderbook", params={"symbol": "NOPE"})).status_code == 404
    # The phone app labels every price by this answer, before anybody has signed in
    src = await client.get("/api/v1/market/source")
    assert src.status_code == 200
    assert src.json() == {"source": "sim", "simulated": True, "connected": True, "fresh": True}
    r = await client.get("/health")
    assert r.headers["x-frame-options"] == "DENY" and "content-security-policy" in r.headers


async def test_roles_and_protected_routes(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    _, client = app_client
    admin = await register(client, "owner@example.com")
    assert admin["user"]["role"] == "admin"
    viewer = await register(client, "guest@example.com")
    assert viewer["user"]["role"] == "viewer"
    assert (await client.get("/api/v1/bot/status")).status_code == 401
    assert (await client.get("/api/v1/bot/status", headers=auth(viewer["access_token"]))).status_code == 200
    body = {"symbol": "EURUSD", "side": "buy", "sl": "1.0", "tp": "1.5", "confirm": True}
    r = await client.post("/api/v1/bot/order", json=body, headers=auth(viewer["access_token"]))
    assert r.status_code == 403
    assert (
        await client.post("/api/v1/bot/kill", json={}, headers=auth(viewer["access_token"]))
    ).status_code == 403
    assert (await client.get("/api/v1/admin/users", headers=auth(viewer["access_token"]))).status_code == 403
    users = (await client.get("/api/v1/admin/users", headers=auth(admin["access_token"]))).json()
    assert len(users) == 2
    assert "password_hash" not in users[0]


async def test_order_flow_preview_confirm_and_stats(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    app, client = app_client
    tok = (await register(client, "trader@example.com"))["access_token"]
    t = app.state.engine.broker.sim.tick("EURUSD")
    from decimal import Decimal

    body = {
        "symbol": "EURUSD",
        "side": "buy",
        "sl": str(t.ask - Decimal("0.002")),
        "tp": str(t.ask + Decimal("0.005")),
    }
    prev = (await client.post("/api/v1/bot/preview", json=body, headers=auth(tok))).json()
    assert prev["approved"] is True and float(prev["risk_amount"]) <= 10
    r = await client.post("/api/v1/bot/order", json=body, headers=auth(tok))
    assert r.status_code == 400 and r.json()["detail"]["code"] == "confirmation_required"
    r = await client.post("/api/v1/bot/order", json={**body, "confirm": True}, headers=auth(tok))
    assert r.status_code == 200, r.text
    pid = r.json()["position"]["id"]
    bad = {**body, "sl": str(t.ask + Decimal("0.001")), "confirm": True}
    r = await client.post("/api/v1/bot/order", json=bad, headers=auth(tok))
    assert r.status_code == 422 and r.json()["detail"]["code"] == "risk_rejected"
    r = await client.post(f"/api/v1/bot/positions/{pid}/close", headers=auth(tok))
    assert r.status_code == 200
    trades = (await client.get("/api/v1/trades", headers=auth(tok))).json()
    assert trades["total"] == 1 and trades["items"][0]["status"] == "closed"
    tid = trades["items"][0]["id"]
    r = await client.patch(
        f"/api/v1/trades/{tid}", json={"notes": "=cmd()", "tags": ["breakout", "news"]}, headers=auth(tok)
    )
    assert r.json()["tags"] == ["breakout", "news"]
    stats = (await client.get("/api/v1/trades/stats", headers=auth(tok))).json()
    assert stats["summary"]["trades"] == 1
    csv_text = (await client.get("/api/v1/trades/export.csv", headers=auth(tok))).text
    assert "'=cmd()" in csv_text  # formula injection neutralised


async def test_kill_switch_endpoint(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    _, client = app_client
    tok = (await register(client, "k@example.com"))["access_token"]
    r = (await client.post("/api/v1/bot/kill", json={"reason": "test"}, headers=auth(tok))).json()
    assert r["status"]["status"] == "killed"
    r = await client.post("/api/v1/bot/mode", json={"mode": "auto"}, headers=auth(tok))
    assert r.status_code == 409
    await client.post("/api/v1/bot/rearm", headers=auth(tok))
    r = await client.post("/api/v1/bot/mode", json={"mode": "auto"}, headers=auth(tok))
    assert r.status_code == 200 and r.json()["mode"] == "auto"


async def test_login_rate_limit_and_lockout(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    _, client = app_client
    await register(client, "rl@example.com")
    codes = []
    for _ in range(6):
        r = await client.post(
            "/api/v1/auth/login", json={"email": "rl@example.com", "password": "wrong-pass"}
        )
        codes.append(r.status_code)
    assert codes[:5] == [401] * 5 and codes[5] == 429


async def test_2fa_flow_and_refresh_rotation(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    _, client = app_client
    reg = await register(client, "mfa@example.com")
    tok = reg["access_token"]
    setup = (await client.post("/api/v1/auth/2fa/setup", headers=auth(tok))).json()
    code = pyotp.TOTP(setup["secret"]).now()
    en = (await client.post("/api/v1/auth/2fa/enable", json={"code": code}, headers=auth(tok))).json()
    assert len(en["backup_codes"]) == 8
    r = await client.post("/api/v1/auth/login", json={"email": "mfa@example.com", "password": "supersecret1"})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "totp_required"
    r = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "mfa@example.com",
            "password": "supersecret1",
            "totp_code": pyotp.TOTP(setup["secret"]).now(),
        },
    )
    assert r.status_code == 200
    me = (await client.get("/api/v1/auth/me", headers=auth(r.json()["access_token"]))).json()
    assert me["totp_enabled"] and me["mfa_at"]
    # refresh rotation + reuse detection
    rt = r.json()["refresh_token"]
    r2 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert r2.status_code == 200
    r3 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert r3.status_code == 401
    r4 = await client.post("/api/v1/auth/refresh", json={"refresh_token": r2.json()["refresh_token"]})
    assert r4.status_code == 401  # whole family revoked after reuse


async def test_forecast_and_analysis(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    app, client = app_client
    tok = (await register(client, "f@example.com"))["access_token"]
    a = await client.get("/api/v1/analysis/EURUSD", headers=auth(tok))
    assert a.status_code == 200 and "signals" in a.json()
    council = a.json()["council"]
    assert council["stance"] in ("buy", "sell", "wait") and len(council["votes"]) >= 14
    assert all(v["reason"]["uz"] for v in council["votes"])
    eng = app.state.engine
    eng.analysis["EURUSD"] = a.json()  # the robot's last analysis feeds the scanner
    scan = (await client.get("/api/v1/analysis/scan", headers=auth(tok))).json()
    row = next(r for r in scan if r["symbol"] == "EURUSD")
    assert row["council"]["stance"] == council["stance"] and "votes" not in row["council"]
    mid = float(app.state.engine.broker.sim.tick("EURUSD").mid)
    r = await client.post(
        "/api/v1/forecasts",
        headers=auth(tok),
        json={"symbol": "EURUSD", "direction": "buy", "target": mid + 0.003, "stop": mid - 0.002},
    )
    assert r.status_code == 201, r.text
    bad = await client.post(
        "/api/v1/forecasts",
        headers=auth(tok),
        json={"symbol": "EURUSD", "direction": "buy", "target": mid - 0.003, "stop": mid - 0.002},
    )
    assert bad.status_code == 400
    lst = (await client.get("/api/v1/forecasts", headers=auth(tok))).json()
    assert lst["stats"]["total"] == 1


async def test_backtest_job(app_client) -> None:  # type: ignore[no-untyped-def]
    import asyncio

    limiter.hits.clear()
    _, client = app_client
    tok = (await register(client, "bt@example.com"))["access_token"]
    r = await client.post("/api/v1/backtest", headers=auth(tok), json={"symbol": "BTCUSDT", "bars": 600})
    assert r.status_code == 202
    jid = r.json()["id"]
    for _ in range(120):
        job = (await client.get(f"/api/v1/backtest/{jid}", headers=auth(tok))).json()
        if job["status"] != "running":
            break
        await asyncio.sleep(0.25)
    assert job["status"] == "done", job
    assert "metrics" in job["result"]


async def test_android_app_origin_is_allowed(app_client) -> None:  # type: ignore[no-untyped-def]
    _, client = app_client
    pre = {"Origin": "https://localhost", "Access-Control-Request-Method": "POST"}
    r = await client.options("/api/v1/auth/login", headers=pre)
    assert r.headers.get("access-control-allow-origin") == "https://localhost"
    r = await client.options("/api/v1/auth/login", headers={**pre, "Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in r.headers


async def test_account_setup_reports_demo_and_missing_real_steps(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    _, client = app_client
    tok = (await register(client, "acct@example.com"))["access_token"]
    r = await client.get("/api/v1/bot/account-setup", headers=auth(tok))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["demo_mode"] is True and d["broker"] == "paper" and d["broker_demo"] is True
    assert d["real_ready"] is False
    steps = {s["id"]: s["done"] for s in d["steps"]}
    assert list(steps) == ["server", "broker", "keys", "connected", "twofa", "real"]
    assert steps["broker"] is False and steps["keys"] is False and steps["real"] is False
    # never leaks any key material
    assert "KEY" not in r.text and "SECRET" not in r.text and "PASSWORD" not in r.text
    assert (await client.get("/api/v1/bot/account-setup")).status_code == 401


async def test_flight_deck_endpoints(app_client) -> None:  # type: ignore[no-untyped-def]
    limiter.hits.clear()
    _, client = app_client
    tok = (await register(client, "deck@example.com"))["access_token"]
    r = await client.get("/api/v1/bot/deck", headers=auth(tok))
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["state"] in ("standby", "scanning", "monitoring", "boot")
    assert [a["id"] for a in d["agents"]] == ["analysis", "risk", "execution"]
    assert isinstance(d["audit"], list)
    r = await client.post("/api/v1/bot/safe-mode/resume", headers=auth(tok))
    assert r.status_code == 409
    r = await client.get("/api/v1/bot/market", headers=auth(tok))
    assert r.status_code == 200 and r.json()["source"] == "sim" and r.json()["can_change"] is False
    r = await client.put("/api/v1/bot/market", headers=auth(tok), json={"source": "binance"})
    assert r.status_code == 409  # on a server the price source is MARKET_DATA in .env
