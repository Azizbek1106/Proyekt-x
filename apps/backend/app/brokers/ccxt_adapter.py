"""Binance / Bybit spot adapter via ccxt (testnet/sandbox by default).

Spot has no native position object, so:
- positions are tracked locally (client_order_id = robot tag),
- SL/TP are emulated by the engine via `process_protection()` on each price update,
- shorting is not supported on spot (`supports_short = False`).
API keys MUST be trade-only. Withdrawal permission is never required and must stay disabled.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.brokers.base import BrokerAdapter
from app.brokers.resilience import CircuitBreaker, guarded
from app.core.logging import get_logger
from app.domain.types import (
    AccountInfo,
    AssetClass,
    Candle,
    ClosedDeal,
    D,
    OrderBook,
    OrderRejected,
    OrderRequest,
    Position,
    Side,
    SymbolSpec,
    Tick,
)

log = get_logger(__name__)


def _unified(symbol: str) -> str:
    for q in ("USDT", "USDC", "BUSD", "USD", "BTC", "ETH"):
        if symbol.endswith(q) and len(symbol) > len(q):
            return f"{symbol[: -len(q)]}/{q}"
    return symbol


class CcxtSpotBroker(BrokerAdapter):
    supports_short = False
    native_protection = False

    def __init__(
        self,
        exchange_id: str,
        api_key: str,
        secret: str,
        testnet: bool,
        symbols: list[str],
        exchange: Any | None = None,  # injected in tests
    ) -> None:
        self.name = exchange_id
        self.is_demo = testnet
        self._transient: tuple[type[BaseException], ...] = ()
        if exchange is None:
            import ccxt.async_support as ccxt  # optional dependency

            klass = getattr(ccxt, exchange_id)
            exchange = klass({"apiKey": api_key, "secret": secret, "enableRateLimit": True, "timeout": 10000})
            if testnet:
                exchange.set_sandbox_mode(True)
            self._transient = (ccxt.NetworkError,)
        self.ex = exchange
        self.wanted = symbols
        self._specs: dict[str, SymbolSpec] = {}
        self.positions: dict[str, Position] = {}
        self.history: list[ClosedDeal] = []
        self._closed_queue: list[ClosedDeal] = []
        self.breaker = CircuitBreaker()
        self._last_ticks: dict[str, Tick] = {}

    async def _call(self, fn: Callable[[], Awaitable[Any]], *, timeout: float = 10, retries: int = 0) -> Any:
        return await guarded(self.breaker, fn, timeout=timeout, retries=retries, transient=self._transient)

    async def _fill(
        self, order: dict[str, Any], symbol: str, side: Side
    ) -> tuple[Decimal, Decimal | None, Decimal]:
        """Fill price, filled amount and fee of a market order.

        Some exchanges (e.g. Bybit) acknowledge a market order with only its id, so the fill is fetched;
        if that fails too, the last known quote is used (never 0, which would corrupt P&L and risk).
        """
        oid = order.get("id")
        if not (order.get("average") or order.get("price")) and oid:
            try:
                fetched = await self._call(lambda: self.ex.fetch_order(oid, _unified(symbol)), retries=2)
                order = {**order, **{k: v for k, v in (fetched or {}).items() if v is not None}}
            except Exception as e:
                log.warning("fetch_order failed; using last quote", extra={"symbol": symbol, "err": str(e)})
        px = order.get("average") or order.get("price")
        if not px:
            t = self._last_ticks.get(symbol) or await self.get_ticker(symbol)
            px = t.ask if side is Side.BUY else t.bid
        filled = order.get("filled")
        fee = (order.get("fee") or {}).get("cost") or 0
        return D(str(px)), (D(str(filled)) if filled else None), D(str(fee))

    async def connect(self) -> None:
        markets = await self._call(self.ex.load_markets, timeout=20, retries=3)
        for sym in self.wanted:
            m = markets.get(_unified(sym))
            if not m:
                continue
            prec = m.get("precision", {})
            lim = m.get("limits", {})
            tick = D(str(prec.get("price") or "0.01"))
            step = D(str(prec.get("amount") or "0.00001"))
            self._specs[sym] = SymbolSpec(
                sym,
                AssetClass.CRYPTO,
                m["base"],
                m["quote"],
                Decimal(1),
                tick,
                step,
                D(str((lim.get("amount") or {}).get("min") or step)),
                D(str((lim.get("amount") or {}).get("max") or 1_000_000)),
                tick,
                tick * 2,
                max(0, -tick.as_tuple().exponent),  # type: ignore[operator]
                taker_fee_rate=D(str(m.get("taker") or "0.001")),
            )
        if not self._specs:
            raise RuntimeError(f"none of {self.wanted} available on {self.name}")

    async def disconnect(self) -> None:
        await self.ex.close()

    def symbols(self) -> list[SymbolSpec]:
        return list(self._specs.values())

    async def ping(self) -> float | None:
        t = time.perf_counter()
        try:
            await self._call(self.ex.fetch_time, timeout=5)
        except Exception:
            return None
        return (time.perf_counter() - t) * 1000

    async def account_info(self) -> AccountInfo:
        bal: dict[str, Any] = await self._call(self.ex.fetch_balance, timeout=10, retries=2)
        usdt = D(str((bal.get("total") or {}).get("USDT", 0) or 0))
        upnl = Decimal(0)
        held = Decimal(0)
        for p in self.positions.values():
            t = self._last_ticks.get(p.symbol)
            if t:
                p.current_price = t.bid
                p.unrealized_pnl = (t.bid - p.entry_price) * p.volume
                held += t.bid * p.volume
                upnl += p.unrealized_pnl
        equity = usdt + held
        return AccountInfo(usdt, equity, Decimal(0), usdt, "USDT", 1, self.name, self.is_demo)

    async def get_candles(
        self, symbol: str, timeframe: str, limit: int = 500, include_current: bool = False
    ) -> list[Candle]:
        rows = await self._call(
            lambda: self.ex.fetch_ohlcv(_unified(symbol), timeframe, limit=min(limit + 1, 1000)),
            timeout=10,
            retries=2,
        )
        candles = [Candle(datetime.fromtimestamp(r[0] / 1000, UTC), *map(float, r[1:6])) for r in rows]
        return candles if include_current else candles[:-1]

    async def get_ticker(self, symbol: str) -> Tick:
        t = await self._call(lambda: self.ex.fetch_ticker(_unified(symbol)), timeout=5, retries=2)
        tick = Tick(symbol, datetime.now(UTC), D(str(t["bid"] or t["last"])), D(str(t["ask"] or t["last"])))
        self._last_ticks[symbol] = tick
        return tick

    async def get_order_book(self, symbol: str, depth: int = 15) -> OrderBook | None:
        # 20 is accepted by every supported exchange (Binance only allows fixed limits)
        ob = await self._call(lambda: self.ex.fetch_order_book(_unified(symbol), 20), timeout=5, retries=1)

        def levels(rows: list[list[Any]]) -> list[tuple[Decimal, Decimal]]:
            return [(D(str(r[0])), D(str(r[1]))) for r in rows[:depth]]

        bids, asks = levels(ob.get("bids") or []), levels(ob.get("asks") or [])
        if not bids and not asks:
            return None
        ts = ob.get("timestamp")
        when = datetime.fromtimestamp(ts / 1000, UTC) if ts else datetime.now(UTC)
        return OrderBook(symbol, when, bids, asks)

    async def place_order(self, req: OrderRequest) -> Position:
        if req.side is Side.SELL:
            raise OrderRejected("short_not_supported")
        if req.sl is None:
            raise OrderRejected("no_stop_loss")
        # NOTE: never auto-retried — a timeout may have filled. The reconciler resolves ambiguity.
        order = await self._call(
            lambda: self.ex.create_order(
                _unified(req.symbol),
                "market",
                "buy",
                float(req.volume),
                None,
                {"clientOrderId": req.client_order_id},
            ),
            timeout=15,
        )
        price, filled_amt, fee = await self._fill(order, req.symbol, Side.BUY)
        filled = filled_amt or req.volume
        pos = Position(
            uuid.uuid4().hex[:12],
            req.symbol,
            Side.BUY,
            filled,
            price,
            req.sl,
            req.tp,
            datetime.now(UTC),
            req.client_order_id,
            req.strategy,
            req.origin,
            filled,
            req.sl,
            req.initial_risk,
            commission=fee,
        )
        self.positions[pos.id] = pos
        return pos

    async def modify_order(self, position_id: str, sl: Decimal | None, tp: Decimal | None) -> Position:
        pos = self.positions[position_id]
        if sl is not None:
            pos.sl = sl
        if tp is not None:
            pos.tp = tp
        return pos

    async def close_position(
        self, position_id: str, volume: Decimal | None = None, reason: str = "manual"
    ) -> ClosedDeal:
        pos = self.positions[position_id]
        vol = pos.volume if volume is None else min(volume, pos.volume)
        order = await self._call(
            lambda: self.ex.create_order(
                _unified(pos.symbol),
                "market",
                "sell",
                float(vol),
                None,
                {"clientOrderId": f"{pos.client_order_id[:24]}x{uuid.uuid4().hex[:6]}"},
            ),
            timeout=15,
        )
        exit_px, _, fee = await self._fill(order, pos.symbol, Side.SELL)
        partial = vol < pos.volume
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
            (exit_px - pos.entry_price) * vol - fee,
            fee,
            reason,
            pos.strategy,
            pos.origin,
            pos.initial_risk * (vol / pos.initial_volume),
            partial,
        )
        if partial:
            pos.volume -= vol
        else:
            self.positions.pop(pos.id, None)
        self.history.append(deal)
        return deal

    async def get_open_positions(self) -> list[Position]:
        return list(self.positions.values())

    async def get_history(self, since: datetime | None = None) -> list[ClosedDeal]:
        return [d for d in self.history if since is None or d.close_time >= since]

    async def process_protection(self) -> list[ClosedDeal]:
        """Emulated OCO: close when the bid crosses SL or TP."""
        deals: list[ClosedDeal] = []
        for pos in list(self.positions.values()):
            tick = await self.get_ticker(pos.symbol)
            if pos.sl is not None and tick.bid <= pos.sl:
                deals.append(await self.close_position(pos.id, reason="sl"))
            elif pos.tp is not None and tick.bid >= pos.tp:
                deals.append(await self.close_position(pos.id, reason="tp"))
        self._closed_queue.extend(deals)
        return deals

    async def drain_closed(self) -> list[ClosedDeal]:
        out, self._closed_queue = self._closed_queue, []
        return out
