"""In-process stand-in for the Binance spot WebSocket API (formats from binance-spot-api-docs).

It checks every SIGNED request's HMAC signature with the test secret, keeps balances, orders and OCO
lists, fills MARKET orders at the current price and lets a test trigger a stop or a target.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import time
from decimal import Decimal
from typing import Any

from app.brokers.binance_spot import sign

KEY, SECRET = "test-api-key", "test-secret-key"
D = Decimal


class FakeBinanceWs:
    def __init__(self, price: str = "100000", usdt: str = "1000", can_trade: bool = True) -> None:
        self.price = {"BTCUSDT": D(price)}
        self.balances = {"USDT": D(usdt), "BTC": D(0)}
        self.locked = {"USDT": D(0), "BTC": D(0)}
        self.orders: dict[str, dict[str, Any]] = {}
        self.lists: dict[str, list[str]] = {}
        self.can_trade = can_trade
        self.fail_oco = 0  # how many OCO placements to reject
        self.calls: list[str] = []
        self._ids = itertools.count(1)

    async def connect(self, url: str) -> FakeSocket:
        return FakeSocket(self)

    # ── helpers for tests ──────────────────────────────────────────
    def open_orders(self) -> list[dict[str, Any]]:
        return [o for o in self.orders.values() if o["status"] == "NEW"]

    def hit_stop(self, symbol: str = "BTCUSDT") -> None:
        for o in self.open_orders():
            if o["symbol"] == symbol and o["type"] == "STOP_LOSS":
                self._fill(o, D(o["stopPrice"]))
                for other in self.lists.get(o.get("listClientOrderId", ""), []):
                    if self.orders[other]["status"] == "NEW":
                        self._cancel(self.orders[other])

    # ── request handling ───────────────────────────────────────────
    def handle(self, req: dict[str, Any]) -> dict[str, Any]:
        method, p = req["method"], dict(req.get("params") or {})
        self.calls.append(method)
        if "signature" in p:
            sig = p.pop("signature")
            assert p["apiKey"] == KEY and sig == sign(p, SECRET), "bad signature"
        fn = getattr(self, "m_" + method.replace(".", "_"), None)
        if fn is None:  # e.g. klines for the price feed: not part of this fake
            return {
                "id": req["id"],
                "status": 400,
                "error": {"code": -1100, "msg": f"unknown method {method}"},
            }
        try:
            result = fn(p)
        except ApiError as e:
            return {"id": req["id"], "status": 400, "error": {"code": e.code, "msg": e.msg}}
        return {"id": req["id"], "status": 200, "result": result}

    def m_time(self, p: dict[str, Any]) -> dict[str, Any]:
        return {"serverTime": int(time.time() * 1000) + 1500}  # exchange clock 1.5 s ahead

    def m_ping(self, p: dict[str, Any]) -> dict[str, Any]:
        return {}

    def m_exchangeInfo(self, p: dict[str, Any]) -> dict[str, Any]:  # noqa: N802
        if p.get("symbol") != "BTCUSDT":
            raise ApiError(-1121, "Invalid symbol.")
        return {
            "symbols": [
                {
                    "symbol": "BTCUSDT",
                    "status": "TRADING",
                    "baseAsset": "BTC",
                    "quoteAsset": "USDT",
                    "isSpotTradingAllowed": True,
                    "filters": [
                        {
                            "filterType": "PRICE_FILTER",
                            "minPrice": "0.01",
                            "maxPrice": "1000000.00",
                            "tickSize": "0.01000000",
                        },
                        {
                            "filterType": "LOT_SIZE",
                            "minQty": "0.00001000",
                            "maxQty": "9000.00000000",
                            "stepSize": "0.00001000",
                        },
                        {"filterType": "NOTIONAL", "minNotional": "5.00000000", "applyMinToMarket": True},
                    ],
                }
            ]
        }

    def m_account_status(self, p: dict[str, Any]) -> dict[str, Any]:
        return {
            "canTrade": self.can_trade,
            "canWithdraw": False,
            "balances": [
                {"asset": a, "free": str(self.balances[a]), "locked": str(self.locked[a])}
                for a in self.balances
            ],
        }

    def m_order_place(self, p: dict[str, Any]) -> dict[str, Any]:
        o = self._new(
            p["symbol"],
            p["side"],
            p["type"],
            D(p["quantity"]),
            p.get("newClientOrderId"),
            stop=p.get("stopPrice"),
        )
        if p["type"] == "MARKET":
            self._fill(o, self.price[p["symbol"]], from_free=True)
        else:
            self._lock(o)
        return dict(o)

    def m_orderList_place_oco(self, p: dict[str, Any]) -> dict[str, Any]:  # noqa: N802
        if self.fail_oco > 0:
            self.fail_oco -= 1
            raise ApiError(-2010, "Account has insufficient balance for requested action.")
        qty, sym = D(p["quantity"]), p["symbol"]
        if self.balances["BTC"] < qty:
            raise ApiError(-2010, "Account has insufficient balance for requested action.")
        lid = p["listClientOrderId"]
        above = self._new(
            sym, "SELL", p["aboveType"], qty, p["aboveClientOrderId"], price=p.get("abovePrice")
        )
        below = self._new(
            sym, "SELL", p["belowType"], qty, p["belowClientOrderId"], stop=p.get("belowStopPrice")
        )
        for o in (above, below):
            o["listClientOrderId"] = lid
        self.lists[lid] = [above["clientOrderId"], below["clientOrderId"]]
        self.balances["BTC"] -= qty
        self.locked["BTC"] += qty
        return {"listClientOrderId": lid, "orders": [above, below]}

    def m_orderList_cancel(self, p: dict[str, Any]) -> dict[str, Any]:  # noqa: N802
        legs = self.lists.get(p["listClientOrderId"], [])
        live = [self.orders[x] for x in legs if self.orders[x]["status"] == "NEW"]
        if not live:
            raise ApiError(-2011, "Unknown order list sent.")
        for o in live:
            self._cancel(o)
        return {"listClientOrderId": p["listClientOrderId"]}

    def m_order_cancel(self, p: dict[str, Any]) -> dict[str, Any]:
        o = self.orders.get(p["origClientOrderId"])
        if o is None or o["status"] != "NEW":
            raise ApiError(-2011, "Unknown order sent.")
        self._cancel(o)
        return dict(o)

    def m_order_status(self, p: dict[str, Any]) -> dict[str, Any]:
        o = self.orders.get(p["origClientOrderId"])
        if o is None:
            raise ApiError(-2013, "Order does not exist.")
        return dict(o)

    def m_openOrders_status(self, p: dict[str, Any]) -> list[dict[str, Any]]:  # noqa: N802
        return [dict(o) for o in self.open_orders() if o["symbol"] == p["symbol"]]

    # ── internals ──────────────────────────────────────────────────
    def _new(
        self,
        symbol: str,
        side: str,
        type_: str,
        qty: Decimal,
        coid: str | None,
        *,
        stop: Any = None,
        price: Any = None,
    ) -> dict[str, Any]:
        coid = coid or f"auto{next(self._ids)}"
        o = {
            "symbol": symbol,
            "orderId": next(self._ids),
            "clientOrderId": coid,
            "side": side,
            "type": type_,
            "origQty": str(qty),
            "executedQty": "0",
            "cummulativeQuoteQty": "0",
            "status": "NEW",
            "stopPrice": str(stop or "0"),
            "price": str(price or "0"),
            "time": int(time.time() * 1000),
            "fills": [],
        }
        self.orders[coid] = o
        return o

    def _lock(self, o: dict[str, Any]) -> None:
        if o["side"] == "SELL":
            qty = D(o["origQty"])
            if self.balances["BTC"] < qty:
                del self.orders[o["clientOrderId"]]
                raise ApiError(-2010, "Account has insufficient balance for requested action.")
            self.balances["BTC"] -= qty
            self.locked["BTC"] += qty

    def _cancel(self, o: dict[str, Any]) -> None:
        o["status"] = "CANCELED"
        if o["side"] == "SELL" and not any(
            self.orders[x]["status"] == "NEW" for x in self.lists.get(o.get("listClientOrderId", ""), [])
        ):
            self.locked["BTC"] -= D(o["origQty"])
            self.balances["BTC"] += D(o["origQty"])

    def _fill(self, o: dict[str, Any], px: Decimal, from_free: bool = False) -> None:
        qty = D(o["origQty"])
        quote = qty * px
        if o["side"] == "BUY":
            if self.balances["USDT"] < quote:
                raise ApiError(-2010, "Account has insufficient balance for requested action.")
            fee = qty * D("0.001")
            self.balances["USDT"] -= quote
            self.balances["BTC"] += qty - fee
            o["fills"] = [
                {"price": str(px), "qty": str(qty), "commission": str(fee), "commissionAsset": "BTC"}
            ]
        else:
            fee = quote * D("0.001")
            if from_free:
                if self.balances["BTC"] < qty:
                    raise ApiError(-2010, "Account has insufficient balance for requested action.")
                self.balances["BTC"] -= qty
            else:
                self.locked["BTC"] -= qty
            self.balances["USDT"] += quote - fee
            o["fills"] = [
                {"price": str(px), "qty": str(qty), "commission": str(fee), "commissionAsset": "USDT"}
            ]
        o.update(status="FILLED", executedQty=str(qty), cummulativeQuoteQty=str(quote))


class ApiError(Exception):
    def __init__(self, code: int, msg: str) -> None:
        self.code, self.msg = code, msg


class SilentSocket:
    """A price stream that never says anything (until closed)."""

    def __init__(self) -> None:
        self._closed = asyncio.Event()

    async def send(self, text: str) -> None:
        return None

    async def recv(self) -> str:
        await self._closed.wait()
        raise ConnectionError("closed")

    async def close(self) -> None:
        self._closed.set()


class FakeSocket:
    def __init__(self, ex: FakeBinanceWs) -> None:
        self.ex = ex
        self.inbox: asyncio.Queue[str] = asyncio.Queue()

    async def send(self, text: str) -> None:
        self.inbox.put_nowait(json.dumps(self.ex.handle(json.loads(text)), default=str))

    async def recv(self) -> str:
        return await self.inbox.get()

    async def close(self) -> None:
        return None
