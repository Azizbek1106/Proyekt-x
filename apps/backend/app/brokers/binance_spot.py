"""Binance spot over the WebSocket API: direct socket, signed requests, protection held by the exchange.

Why not emulate stops in the app: on a phone the AI runs only while the app is open. So every position
gets its stop-loss (and take-profit) as a real order on Binance right after the buy fills — an OCO
(take-profit LIMIT_MAKER above, market STOP_LOSS below) or a single STOP_LOSS when there is no TP. If the
protection cannot be placed, the position is sold at once: no position is ever left without a stop
(safety rule 3).

- Spot only: buy to open, sell to close (`supports_short = False`).
- Keys must be trade-only (no withdrawals). They are used here to sign requests (HMAC-SHA256) and are
  never logged or returned by any endpoint.
- Positions are rebuilt from the exchange after a restart (our ids are on the orders), so nothing is
  lost if the phone app is closed.
- Testnet (`testnet=True`) uses Binance's test exchange with test money.

Formats: github.com/binance/binance-spot-api-docs (web-socket-api.md, filters.md, errors.md).
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import time
import uuid
from datetime import UTC, datetime
from decimal import ROUND_DOWN, Decimal
from typing import Any

from app.brokers.base import BrokerAdapter
from app.domain.types import (
    AccountInfo,
    AssetClass,
    Candle,
    ClosedDeal,
    OrderBook,
    OrderRejected,
    OrderRequest,
    Position,
    Side,
    SymbolSpec,
    Tick,
)
from app.market import sockets
from app.market.binance import (
    TESTNET_WS_API_URL,
    WS_API_URL,
    BinanceApiError,
    Connect,
    WsApi,
    binance_market,
)
from app.market.live import LiveMarket

log = logging.getLogger(__name__)

RECV_WINDOW = 5000
POLL_SEC = 5.0  # how often the exchange is asked whether a stop or target was hit
ACCOUNT_CACHE_SEC = 3.0
ZERO = Decimal(0)
OUR_PREFIXES = ("r-", "m-")  # client order ids made by the engine (robot / manual)


def _str(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, Decimal):
        return format(v.normalize(), "f") if v == v.to_integral() else format(v, "f")
    return str(v)


def sign(params: dict[str, Any], secret: str) -> str:
    """HMAC-SHA256 of the params sorted by name, as `name=value&...` (WebSocket API, SIGNED requests)."""
    payload = "&".join(f"{k}={_str(v)}" for k, v in sorted(params.items()))
    return hmac.new(secret.encode(), payload.encode(), hashlib.sha256).hexdigest()


def _dec(x: Any) -> Decimal:
    return Decimal(str(x)) if x not in (None, "") else ZERO


def _floor(value: Decimal, step: Decimal) -> Decimal:
    return (value / step).quantize(Decimal(1), rounding=ROUND_DOWN) * step


class BinanceClient:
    """Signed WebSocket API calls with clock offset and reconnect."""

    def __init__(self, url: str, api_key: str, secret: str, connect: Connect = sockets.connect) -> None:
        self.url = url
        self._key = api_key
        self._secret = secret
        self._connect = connect
        self._api: WsApi | None = None
        self.offset_ms = 0
        self._lock = asyncio.Lock()

    def __repr__(self) -> str:  # never show the key in logs or tracebacks
        return f"BinanceClient({self.url})"

    async def _ensure(self) -> WsApi:
        async with self._lock:
            if self._api is None or self._api.closed:
                if self._api is not None:
                    await self._api.close()
                self._api = await WsApi.open(self.url, self._connect)
                await self._sync_time(self._api)
            return self._api

    async def _sync_time(self, api: WsApi) -> None:
        t0 = time.time() * 1000
        r = await api.call("time")
        t1 = time.time() * 1000
        self.offset_ms = int(r["serverTime"] - (t0 + t1) / 2)

    def timestamp(self) -> int:
        return int(time.time() * 1000) + self.offset_ms

    async def public(self, method: str, params: dict[str, Any] | None = None) -> Any:
        return await (await self._ensure()).call(method, params)

    async def signed(self, method: str, params: dict[str, Any] | None = None, timeout: float = 10.0) -> Any:
        api = await self._ensure()
        p = {k: _str(v) for k, v in (params or {}).items() if v is not None}
        p["apiKey"] = self._key
        p["timestamp"] = str(self.timestamp())
        p["recvWindow"] = str(RECV_WINDOW)
        p["signature"] = sign(p, self._secret)
        try:
            return await api.call(method, p, timeout)
        except BinanceApiError as e:
            if e.code == -1021:  # clock drift: re-sync once and let the caller retry
                await self._sync_time(api)
            raise

    async def close(self) -> None:
        if self._api is not None:
            await self._api.close()
            self._api = None


def _avg_fill(order: dict[str, Any]) -> tuple[Decimal, Decimal]:
    qty = _dec(order.get("executedQty"))
    quote = _dec(order.get("cummulativeQuoteQty"))
    return qty, (quote / qty if qty > 0 else ZERO)


class BinanceSpotBroker(BrokerAdapter):
    name = "binance"
    supports_short = False
    native_protection = True

    def __init__(
        self,
        api_key: str,
        secret: str,
        testnet: bool,
        symbols: list[str],
        market: LiveMarket | None = None,
        connect: Connect = sockets.connect,
        api_url: str = "",
        poll_sec: float = POLL_SEC,
    ) -> None:
        self.is_demo = testnet
        self.name = "binance-testnet" if testnet else "binance"
        self.wanted = symbols
        self.market = market or binance_market(symbols, testnet=testnet)
        self.client = BinanceClient(
            api_url or (TESTNET_WS_API_URL if testnet else WS_API_URL), api_key, secret, connect
        )
        self._specs: dict[str, SymbolSpec] = {}
        self._min_notional: dict[str, Decimal] = {}
        self.positions: dict[str, Position] = {}
        self._prot: dict[str, tuple[str, str | None, int]] = {}  # pos id → (stop leg id, tp leg id, version)
        self.history: list[ClosedDeal] = []
        self._closed_queue: list[ClosedDeal] = []
        self._poll_sec = poll_sec
        self._last_poll = 0.0
        self._acct: tuple[float, dict[str, Any]] | None = None
        self._lock = asyncio.Lock()

    # ── lifecycle ────────────────────────────────────────────────
    async def connect(self) -> None:
        try:
            await self._connect()
        except BaseException:
            await self.disconnect()  # nothing left running (feed, socket) when the start fails
            raise

    async def _connect(self) -> None:
        for symbol in self.wanted:  # one by one: an unknown symbol fails the whole request
            try:
                info = await self.client.public("exchangeInfo", {"symbol": symbol})
            except BinanceApiError as e:
                log.warning("symbol not available", extra={"symbol": symbol, "code": e.code})
                continue
            for s in info.get("symbols", []):
                spec = self._spec_from(s)
                if spec is not None:
                    self._specs[spec.symbol] = spec
        if not self._specs:
            raise RuntimeError(f"none of {self.wanted} can be traded on {self.name}")
        acct = await self._account(force=True)
        if not acct.get("canTrade", False):
            raise RuntimeError("this API key cannot trade (enable Spot trading for it, keep withdrawals off)")
        await self.market.start()
        await self._recover()

    async def disconnect(self) -> None:
        await self.market.stop()
        await self.client.close()

    def _spec_from(self, s: dict[str, Any]) -> SymbolSpec | None:
        if s.get("status") != "TRADING" or not s.get("isSpotTradingAllowed", True):
            return None
        f = {x["filterType"]: x for x in s.get("filters", [])}
        tick = _dec(f.get("PRICE_FILTER", {}).get("tickSize") or "0.01")
        lot = f.get("LOT_SIZE", {})
        step = _dec(lot.get("stepSize") or "0.00001")
        notional = f.get("NOTIONAL") or f.get("MIN_NOTIONAL") or {}
        self._min_notional[s["symbol"]] = _dec(notional.get("minNotional") or "5")
        tick_n, step_n = tick.normalize(), step.normalize()
        return SymbolSpec(
            s["symbol"],
            AssetClass.CRYPTO,
            s.get("baseAsset", ""),
            s.get("quoteAsset", "USDT"),
            Decimal(1),
            tick_n,
            step_n,
            _dec(lot.get("minQty") or step).normalize(),
            _dec(lot.get("maxQty") or "9000000").normalize(),
            tick_n,
            tick_n * 2,
            max(0, -int(tick_n.as_tuple().exponent)),
            taker_fee_rate=Decimal("0.001"),
        )

    def symbols(self) -> list[SymbolSpec]:
        return list(self._specs.values())

    def spec(self, symbol: str) -> SymbolSpec:
        try:
            return self._specs[symbol]
        except KeyError as e:
            raise OrderRejected("unknown_symbol", symbol=symbol) from e

    async def ping(self) -> float | None:
        t = time.perf_counter()
        try:
            await self.client.public("ping")
        except Exception:
            return None
        return (time.perf_counter() - t) * 1000

    # ── market data (from the direct streams) ────────────────────
    async def get_candles(
        self, symbol: str, timeframe: str, limit: int = 500, include_current: bool = False
    ) -> list[Candle]:
        return (
            self.market.candles(symbol, timeframe, limit, include_current)
            if symbol in self.market.states
            else []
        )

    async def get_ticker(self, symbol: str) -> Tick:
        return self.market.tick(symbol)

    async def get_order_book(self, symbol: str, depth: int = 15) -> OrderBook | None:
        return self.market.order_book(symbol, depth) if symbol in self.market.states else None

    # ── account ──────────────────────────────────────────────────
    async def _account(self, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        if force or self._acct is None or now - self._acct[0] > ACCOUNT_CACHE_SEC:
            self._acct = (now, await self.client.signed("account.status"))
        return self._acct[1]

    async def account_info(self) -> AccountInfo:
        acct = await self._account()
        bal = {b["asset"]: _dec(b.get("free")) + _dec(b.get("locked")) for b in acct.get("balances", [])}
        cash = bal.get("USDT", ZERO)
        held = upnl = ZERO
        for p in self.positions.values():
            self._mark(p)
            px = p.current_price or p.entry_price
            held += px * p.volume
            upnl += p.unrealized_pnl
        equity = cash + held
        return AccountInfo(equity - upnl, equity, ZERO, cash, "USDT", 1, self.name, self.is_demo)

    def _mark(self, p: Position) -> None:
        try:
            bid = self.market.tick(p.symbol).bid
        except Exception:
            return
        p.current_price = bid
        p.unrealized_pnl = (bid - p.entry_price) * p.volume - p.commission

    # ── orders ───────────────────────────────────────────────────
    async def place_order(self, req: OrderRequest) -> Position:
        if req.side is Side.SELL:
            raise OrderRejected("short_not_supported")
        if req.sl is None:
            raise OrderRejected("no_stop_loss")
        spec = self.spec(req.symbol)
        if not self.market.is_fresh(req.symbol):
            raise OrderRejected("stale_price", symbol=req.symbol)
        tick = self.market.tick(req.symbol)
        qty = _floor(req.volume, spec.volume_step)
        if qty < spec.min_volume or qty > spec.max_volume:
            raise OrderRejected("invalid_volume", volume=str(req.volume))
        min_notional = self._min_notional.get(req.symbol, ZERO)
        if qty * tick.ask < min_notional:
            raise OrderRejected("below_min_notional", min=str(min_notional))
        sl = spec.round_price(req.sl)
        tp = spec.round_price(req.tp) if req.tp is not None else None
        if sl >= tick.bid or (tp is not None and tp <= tick.ask):
            raise OrderRejected("invalid_stops", sl=str(sl), price=str(tick.ask))
        async with self._lock:
            order = await self._market_buy(req.client_order_id, req.symbol, qty)
            filled, avg = _avg_fill(order)
            if filled <= 0:
                raise OrderRejected("not_filled", status=str(order.get("status")))
            base_fee = sum(
                (
                    _dec(f.get("commission"))
                    for f in order.get("fills", [])
                    if f.get("commissionAsset") == spec.base
                ),
                ZERO,
            )
            held = _floor(filled - base_fee, spec.volume_step)
            fee_value = sum(
                (
                    _dec(f.get("commission")) * avg
                    for f in order.get("fills", [])
                    if f.get("commissionAsset") == spec.base
                ),
                ZERO,
            )
            fee_value += sum(
                (
                    _dec(f.get("commission"))
                    for f in order.get("fills", [])
                    if f.get("commissionAsset") == spec.quote
                ),
                ZERO,
            )
            pos = Position(
                req.client_order_id,
                req.symbol,
                Side.BUY,
                held,
                avg,
                sl,
                tp,
                datetime.now(UTC),
                req.client_order_id,
                req.strategy,
                req.origin,
                held,
                sl,
                req.initial_risk,
                commission=fee_value,
            )
            try:
                await self._protect(pos, version=1)
            except Exception as e:
                log.error(
                    "protection failed — selling at once", extra={"symbol": req.symbol, "err": str(e)[:200]}
                )
                await self._market_sell(f"{pos.id}-f", pos.symbol, pos.volume)
                raise OrderRejected("protection_failed") from e
            self.positions[pos.id] = pos
            self._acct = None
            return pos

    async def _market_buy(self, coid: str, symbol: str, qty: Decimal) -> dict[str, Any]:
        params = {
            "symbol": symbol,
            "side": "BUY",
            "type": "MARKET",
            "quantity": qty,
            "newClientOrderId": coid,
            "newOrderRespType": "FULL",
        }
        try:
            return dict(await self.client.signed("order.place", params, timeout=15))
        except BinanceApiError as e:
            raise OrderRejected("broker_rejected", binance_code=str(e.code), msg=e.msg[:120]) from e
        except Exception:
            # timeout or dropped socket: the order may still have filled — ask before deciding (never resend)
            st = await self._order_status(symbol, coid)
            if st and _dec(st.get("executedQty")) > 0:
                return st
            raise

    async def _market_sell(self, coid: str, symbol: str, qty: Decimal) -> dict[str, Any]:
        params = {
            "symbol": symbol,
            "side": "SELL",
            "type": "MARKET",
            "quantity": qty,
            "newClientOrderId": coid,
            "newOrderRespType": "FULL",
        }
        return dict(await self.client.signed("order.place", params, timeout=15))

    async def _order_status(self, symbol: str, coid: str) -> dict[str, Any] | None:
        try:
            return dict(
                await self.client.signed("order.status", {"symbol": symbol, "origClientOrderId": coid})
            )
        except BinanceApiError as e:
            if e.code == -2013:  # no such order
                return None
            raise

    async def _protect(self, pos: Position, version: int) -> None:
        """Stop-loss (and take-profit) as exchange orders for the whole position."""
        stop_id, tp_id = f"{pos.id}-s{version}", (f"{pos.id}-t{version}" if pos.tp is not None else None)
        last: Exception | None = None
        for attempt in range(2):
            try:
                if pos.tp is not None:
                    await self.client.signed(
                        "orderList.place.oco",
                        {
                            "symbol": pos.symbol,
                            "side": "SELL",
                            "quantity": pos.volume,
                            "listClientOrderId": f"{pos.id}-o{version}",
                            "aboveType": "LIMIT_MAKER",
                            "abovePrice": pos.tp,
                            "aboveClientOrderId": tp_id,
                            "belowType": "STOP_LOSS",
                            "belowStopPrice": pos.sl,
                            "belowClientOrderId": stop_id,
                        },
                    )
                else:
                    await self.client.signed(
                        "order.place",
                        {
                            "symbol": pos.symbol,
                            "side": "SELL",
                            "type": "STOP_LOSS",
                            "quantity": pos.volume,
                            "stopPrice": pos.sl,
                            "newClientOrderId": stop_id,
                        },
                    )
                self._prot[pos.id] = (stop_id, tp_id, version)
                return
            except Exception as e:
                last = e
                if attempt == 0:
                    await asyncio.sleep(0.5)
        assert last is not None
        raise last

    async def _unprotect(self, pos: Position) -> bool:
        """Cancel the stop/target. False when they are no longer open (filled or gone)."""
        stop_id, tp_id, version = self._prot.get(pos.id, (f"{pos.id}-s1", None, 1))
        try:
            if tp_id is not None:
                await self.client.signed(
                    "orderList.cancel", {"symbol": pos.symbol, "listClientOrderId": f"{pos.id}-o{version}"}
                )
            else:
                await self.client.signed("order.cancel", {"symbol": pos.symbol, "origClientOrderId": stop_id})
        except BinanceApiError as e:
            if e.code in (-2011, -2013):  # unknown / already done
                return False
            raise
        return True

    async def modify_order(self, position_id: str, sl: Decimal | None, tp: Decimal | None) -> Position:
        async with self._lock:
            pos = self._get(position_id)
            spec = self.spec(pos.symbol)
            new_sl = spec.round_price(sl) if sl is not None else pos.sl
            new_tp = spec.round_price(tp) if tp is not None else pos.tp
            if new_sl == pos.sl and new_tp == pos.tp:
                return pos
            if not await self._unprotect(pos):
                deal = await self._find_exit(pos)
                if deal is not None:  # the stop or target was hit meanwhile
                    self._closed_queue.append(deal)
                    raise OrderRejected("position_closed", id=position_id)
            old = (pos.sl, pos.tp)
            pos.sl, pos.tp = new_sl, new_tp
            version = self._prot.get(pos.id, ("", None, 1))[2] + 1
            try:
                await self._protect(pos, version)
            except Exception:
                pos.sl, pos.tp = old  # put the old protection back; if even that fails, sell
                try:
                    await self._protect(pos, version + 1)
                except Exception:
                    await self._close_locked(pos, None, "protection_failed")
                raise OrderRejected("modify_failed", id=position_id) from None
            return pos

    def _get(self, position_id: str) -> Position:
        try:
            return self.positions[position_id]
        except KeyError as e:
            raise OrderRejected("unknown_position", id=position_id) from e

    async def close_position(
        self, position_id: str, volume: Decimal | None = None, reason: str = "manual"
    ) -> ClosedDeal:
        async with self._lock:
            pos = self._get(position_id)
            if not await self._unprotect(pos):
                deal = await self._find_exit(pos)
                if deal is not None:  # the exchange closed it first (stop or target)
                    return deal
            return await self._close_locked(pos, volume, reason)

    async def _close_locked(self, pos: Position, volume: Decimal | None, reason: str) -> ClosedDeal:
        spec = self.spec(pos.symbol)
        vol = pos.volume if volume is None else min(_floor(volume, spec.volume_step), pos.volume)
        if vol < pos.volume and pos.volume - vol < spec.min_volume:
            vol = pos.volume  # never leave an un-sellable remainder
        order = await self._market_sell(f"{pos.id}-x{uuid.uuid4().hex[:4]}", pos.symbol, vol)
        _, avg = _avg_fill(order)
        fee = sum(
            (
                _dec(f.get("commission"))
                for f in order.get("fills", [])
                if f.get("commissionAsset") == spec.quote
            ),
            ZERO,
        )
        deal = self._deal(pos, vol, avg, fee, reason)
        if deal.partial:
            pos.volume -= vol
            version = self._prot.get(pos.id, ("", None, 1))[2] + 1
            try:
                await self._protect(pos, version)
            except Exception:
                rest = await self._close_locked(pos, None, "protection_failed")
                self._closed_queue.append(rest)
        else:
            self._forget(pos)
        self._acct = None
        return deal

    def _deal(
        self, pos: Position, vol: Decimal, exit_px: Decimal, exit_fee: Decimal, reason: str
    ) -> ClosedDeal:
        share = vol / pos.volume if pos.volume > 0 else Decimal(1)
        entry_fee = pos.commission * share
        partial = vol < pos.volume
        if partial:
            pos.commission -= entry_fee
        deal = ClosedDeal(
            pos.id,
            pos.client_order_id,
            pos.symbol,
            pos.side,
            vol,
            pos.entry_price,
            exit_px,
            pos.open_time,
            datetime.now(UTC),
            (exit_px - pos.entry_price) * vol - exit_fee - entry_fee,
            exit_fee + entry_fee,
            reason,
            pos.strategy,
            pos.origin,
            pos.initial_risk * (vol / pos.initial_volume) if pos.initial_volume else ZERO,
            partial,
        )
        self.history.append(deal)
        return deal

    def _forget(self, pos: Position) -> None:
        self.positions.pop(pos.id, None)
        self._prot.pop(pos.id, None)

    async def get_open_positions(self) -> list[Position]:
        for p in self.positions.values():
            self._mark(p)
        return list(self.positions.values())

    async def get_history(self, since: datetime | None = None) -> list[ClosedDeal]:
        return [d for d in self.history if since is None or d.close_time >= since]

    # ── stops and targets hit on the exchange ────────────────────
    async def drain_closed(self) -> list[ClosedDeal]:
        now = time.monotonic()
        if self.positions and now - self._last_poll >= self._poll_sec:
            self._last_poll = now
            async with self._lock:
                await self._poll()
        out, self._closed_queue = self._closed_queue, []
        return out

    async def _poll(self) -> None:
        for symbol in {p.symbol for p in self.positions.values()}:
            rows = await self.client.signed("openOrders.status", {"symbol": symbol})
            open_ids = {o.get("clientOrderId") for o in rows}
            for pos in [p for p in self.positions.values() if p.symbol == symbol]:
                stop_id = self._prot.get(pos.id, ("", None, 0))[0]
                if stop_id not in open_ids:
                    deal = await self._resolve(pos)
                    if deal is not None:
                        self._closed_queue.append(deal)

    async def _resolve(self, pos: Position) -> ClosedDeal | None:
        """The protection is no longer open: closed by a stop/target, or cancelled outside the app."""
        deal = await self._find_exit(pos)
        if deal is not None:
            return deal
        # cancelled outside the app (e.g. in the Binance app): put the stop back, or the coins are gone
        version = self._prot.get(pos.id, ("", None, 1))[2] + 1
        try:
            await self._protect(pos, version)
            return None
        except BinanceApiError:
            self._mark(pos)
            deal = self._deal(pos, pos.volume, pos.current_price or pos.entry_price, ZERO, "external")
            self._forget(pos)
            return deal

    async def _find_exit(self, pos: Position) -> ClosedDeal | None:
        """The deal, if the stop or the target order was filled on the exchange."""
        stop_id, tp_id, _ = self._prot.get(pos.id, (f"{pos.id}-s1", None, 1))
        for leg, reason in ((stop_id, "sl"), (tp_id, "tp")):
            if leg is None:
                continue
            st = await self._order_status(pos.symbol, leg)
            if st and st.get("status") == "FILLED":
                qty, avg = _avg_fill(st)
                fee = avg * qty * self.spec(pos.symbol).taker_fee_rate  # estimate: order status has no fee
                if reason == "sl" and pos.sl != pos.initial_sl:
                    reason = "breakeven" if pos.sl == pos.entry_price else "trailing"
                deal = self._deal(pos, pos.volume, avg, fee, reason)
                self._forget(pos)
                self._acct = None
                return deal
        return None

    # ── restart: positions live on the exchange ──────────────────
    async def _recover(self) -> None:
        for symbol in self._specs:
            rows = await self.client.signed("openOrders.status", {"symbol": symbol})
            stops = [
                o
                for o in rows
                if o.get("side") == "SELL"
                and o.get("type") == "STOP_LOSS"
                and str(o.get("clientOrderId", "")).startswith(OUR_PREFIXES)
            ]
            for o in stops:
                coid, _, leg = str(o["clientOrderId"]).rpartition("-s")
                if not coid or coid in self.positions or not leg.isdigit():
                    continue
                buy = await self._order_status(symbol, coid)
                if not buy:
                    continue
                _, avg = _avg_fill(buy)
                version = int(leg)
                tp_leg = next((x for x in rows if x.get("clientOrderId") == f"{coid}-t{version}"), None)
                qty = _dec(o.get("origQty"))
                pos = Position(
                    coid,
                    symbol,
                    Side.BUY,
                    qty,
                    avg,
                    _dec(o.get("stopPrice")),
                    _dec(tp_leg.get("price")) if tp_leg else None,
                    datetime.fromtimestamp(int(buy.get("time", 0)) / 1000, UTC),
                    coid,
                    "recovered",
                    "manual" if coid.startswith("m-") else "robot",
                    qty,
                    _dec(o.get("stopPrice")),
                )
                self.positions[coid] = pos
                self._prot[coid] = (
                    str(o["clientOrderId"]),
                    tp_leg["clientOrderId"] if tp_leg else None,
                    version,
                )
        if self.positions:
            log.info("positions recovered from the exchange", extra={"n": len(self.positions)})
