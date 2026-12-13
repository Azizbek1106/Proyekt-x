"""MetaTrader 5 adapter (Windows only — the MetaTrader5 package needs a running terminal).

- Robot orders carry `magic = MT5_MAGIC` and `comment = client_order_id[:31]`.
- Positions opened manually (other magic) are listed but never touched by the robot.
- Calls are synchronous in the MT5 API → wrapped in asyncio.to_thread.
"""

from __future__ import annotations

import asyncio
import sys
import time
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.brokers.base import BrokerAdapter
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

TF_MAP = {
    "1m": "TIMEFRAME_M1",
    "5m": "TIMEFRAME_M5",
    "15m": "TIMEFRAME_M15",
    "1h": "TIMEFRAME_H1",
    "4h": "TIMEFRAME_H4",
    "1d": "TIMEFRAME_D1",
}


class MT5Broker(BrokerAdapter):
    name = "mt5"

    def __init__(self, login: str, password: str, server: str, symbols: list[str], magic: int) -> None:
        if sys.platform != "win32":
            raise RuntimeError("MetaTrader5 adapter works only on Windows with the MT5 terminal installed")
        import MetaTrader5 as mt5

        self.mt5: Any = mt5
        self.login: int = int(login or 0)
        self.password: str = password
        self.server: str = server
        self.wanted: list[str] = symbols
        self.magic: int = magic
        self._specs: dict[str, SymbolSpec] = {}
        self._known_tickets: set[int] = set()
        self._closed_queue: list[ClosedDeal] = []
        self._book_subscribed: set[str] = set()

    async def _call(self, fn: str, *args: Any, **kw: Any) -> Any:
        return await asyncio.to_thread(getattr(self.mt5, fn), *args, **kw)

    async def connect(self) -> None:
        ok = await self._call("initialize", login=self.login, password=self.password, server=self.server)
        if not ok:
            raise RuntimeError(f"MT5 initialize failed: {self.mt5.last_error()}")
        info = await self._call("account_info")
        # ACCOUNT_TRADE_MODE_DEMO = 0
        self.is_demo = info.trade_mode == 0
        for sym in self.wanted:
            si = await self._call("symbol_info", sym)
            if si is None:
                continue
            await self._call("symbol_select", sym, True)
            ac = AssetClass.METAL if sym.startswith("XA") else AssetClass.FOREX
            self._specs[sym] = SymbolSpec(
                sym,
                ac,
                si.currency_base,
                si.currency_profit,
                D(si.trade_contract_size),
                D(str(si.point)),
                D(str(si.volume_step)),
                D(str(si.volume_min)),
                D(str(si.volume_max)),
                D(str(si.point * 10)),
                D(str(si.spread * si.point)),
                si.digits,
            )

    async def disconnect(self) -> None:
        await self._call("shutdown")

    def symbols(self) -> list[SymbolSpec]:
        return list(self._specs.values())

    async def ping(self) -> float | None:
        t = time.perf_counter()
        info = await self._call("terminal_info")
        return (time.perf_counter() - t) * 1000 if info and info.connected else None

    async def account_info(self) -> AccountInfo:
        a = await self._call("account_info")
        return AccountInfo(
            D(str(a.balance)),
            D(str(a.equity)),
            D(str(a.margin)),
            D(str(a.margin_free)),
            a.currency,
            a.leverage,
            self.name,
            self.is_demo,
        )

    async def get_candles(
        self, symbol: str, timeframe: str, limit: int = 500, include_current: bool = False
    ) -> list[Candle]:
        tf = getattr(self.mt5, TF_MAP[timeframe])
        start = 0 if include_current else 1
        rates = await self._call("copy_rates_from_pos", symbol, tf, start, limit)
        if rates is None:
            return []
        return [
            Candle(
                datetime.fromtimestamp(int(r["time"]), UTC),
                float(r["open"]),
                float(r["high"]),
                float(r["low"]),
                float(r["close"]),
                float(r["tick_volume"]),
            )
            for r in rates
        ]

    async def get_ticker(self, symbol: str) -> Tick:
        t = await self._call("symbol_info_tick", symbol)
        return Tick(symbol, datetime.fromtimestamp(t.time, UTC), D(str(t.bid)), D(str(t.ask)))

    async def get_order_book(self, symbol: str, depth: int = 15) -> OrderBook | None:
        """Depth of Market — many forex brokers do not publish it; then None."""
        if symbol not in self._book_subscribed:
            if not await self._call("market_book_add", symbol):
                return None
            self._book_subscribed.add(symbol)
        rows = await self._call("market_book_get", symbol)
        if not rows:
            return None
        sell = {getattr(self.mt5, "BOOK_TYPE_SELL", 1), getattr(self.mt5, "BOOK_TYPE_SELL_MARKET", 3)}
        buy = {getattr(self.mt5, "BOOK_TYPE_BUY", 2), getattr(self.mt5, "BOOK_TYPE_BUY_MARKET", 4)}

        def level(r: Any) -> tuple[Decimal, Decimal]:
            return D(str(r.price)), D(str(getattr(r, "volume_dbl", 0) or r.volume))

        asks = sorted((level(r) for r in rows if r.type in sell), key=lambda x: x[0])[:depth]
        bids = sorted((level(r) for r in rows if r.type in buy), key=lambda x: x[0], reverse=True)[:depth]
        return OrderBook(symbol, datetime.now(UTC), bids, asks)

    def _check(self, res: Any) -> None:
        if res is None or res.retcode != self.mt5.TRADE_RETCODE_DONE:
            code = getattr(res, "retcode", None)
            raise OrderRejected(
                "broker_rejected", retcode=str(code), comment=str(getattr(res, "comment", ""))
            )

    async def place_order(self, req: OrderRequest) -> Position:
        if req.sl is None:
            raise OrderRejected("no_stop_loss")
        tick = await self.get_ticker(req.symbol)
        req_dict = {
            "action": self.mt5.TRADE_ACTION_DEAL,
            "symbol": req.symbol,
            "volume": float(req.volume),
            "type": self.mt5.ORDER_TYPE_BUY if req.side is Side.BUY else self.mt5.ORDER_TYPE_SELL,
            "price": float(tick.price_for(req.side)),
            "sl": float(req.sl),
            "tp": float(req.tp) if req.tp is not None else 0.0,
            "deviation": 10,
            "magic": self.magic,
            "comment": req.client_order_id[:31],
            "type_time": self.mt5.ORDER_TIME_GTC,
            "type_filling": self.mt5.ORDER_FILLING_IOC,
        }
        res = await self._call("order_send", req_dict)
        self._check(res)
        positions = await self._call("positions_get", ticket=res.order)
        p = positions[0] if positions else None
        pos = (
            self._to_position(p)
            if p
            else Position(
                str(res.order),
                req.symbol,
                req.side,
                req.volume,
                D(str(res.price)),
                req.sl,
                req.tp,
                datetime.now(UTC),
            )
        )
        pos.client_order_id, pos.strategy, pos.origin = req.client_order_id, req.strategy, req.origin
        pos.initial_sl, pos.initial_volume, pos.initial_risk = req.sl, req.volume, req.initial_risk
        self._known_tickets.add(int(pos.id))
        return pos

    def _to_position(self, p: Any) -> Position:
        side = Side.BUY if p.type == self.mt5.POSITION_TYPE_BUY else Side.SELL
        return Position(
            str(p.ticket),
            p.symbol,
            side,
            D(str(p.volume)),
            D(str(p.price_open)),
            D(str(p.sl)) if p.sl else None,
            D(str(p.tp)) if p.tp else None,
            datetime.fromtimestamp(p.time, UTC),
            p.comment,
            "robot" if p.magic == self.magic else "manual",
            "robot" if p.magic == self.magic else "manual",
            D(str(p.volume)),
            unrealized_pnl=D(str(p.profit)),
            current_price=D(str(p.price_current)),
        )

    async def modify_order(self, position_id: str, sl: Decimal | None, tp: Decimal | None) -> Position:
        ps = await self._call("positions_get", ticket=int(position_id))
        if not ps:
            raise OrderRejected("unknown_position", id=position_id)
        p = ps[0]
        if p.magic != self.magic:
            raise OrderRejected("manual_position_protected")
        res = await self._call(
            "order_send",
            {
                "action": self.mt5.TRADE_ACTION_SLTP,
                "position": p.ticket,
                "symbol": p.symbol,
                "sl": float(sl) if sl is not None else p.sl,
                "tp": float(tp) if tp is not None else p.tp,
            },
        )
        self._check(res)
        return self._to_position((await self._call("positions_get", ticket=int(position_id)))[0])

    async def close_position(
        self, position_id: str, volume: Decimal | None = None, reason: str = "manual"
    ) -> ClosedDeal:
        ps = await self._call("positions_get", ticket=int(position_id))
        if not ps:
            raise OrderRejected("unknown_position", id=position_id)
        p = ps[0]
        pos = self._to_position(p)
        vol = float(volume) if volume is not None else p.volume
        tick = await self.get_ticker(p.symbol)
        res = await self._call(
            "order_send",
            {
                "action": self.mt5.TRADE_ACTION_DEAL,
                "position": p.ticket,
                "symbol": p.symbol,
                "volume": vol,
                "type": self.mt5.ORDER_TYPE_SELL if pos.side is Side.BUY else self.mt5.ORDER_TYPE_BUY,
                "price": float(tick.price_for(pos.side, opening=False)),
                "deviation": 10,
                "magic": self.magic,
                "comment": f"close:{reason}"[:31],
                "type_filling": self.mt5.ORDER_FILLING_IOC,
            },
        )
        self._check(res)
        exit_px = D(str(res.price))
        profit = (
            (exit_px - pos.entry_price) * pos.side.sign * D(str(vol)) * self._specs[p.symbol].contract_size
        )
        return ClosedDeal(
            pos.id,
            pos.client_order_id,
            p.symbol,
            pos.side,
            D(str(vol)),
            pos.entry_price,
            exit_px,
            pos.open_time,
            datetime.now(UTC),
            profit,
            Decimal(0),
            reason,
            pos.strategy,
            pos.origin,
            Decimal(0),
            vol < p.volume,
        )

    async def get_open_positions(self) -> list[Position]:
        ps = await self._call("positions_get") or []
        return [self._to_position(p) for p in ps]

    async def get_history(self, since: datetime | None = None) -> list[ClosedDeal]:
        return []  # history is journaled locally from ClosedDeals; MT5 history_deals_get can backfill if needed

    async def drain_closed(self) -> list[ClosedDeal]:
        """Detect robot positions closed by SL/TP on the server."""
        open_now = {int(p.ticket) for p in (await self._call("positions_get") or []) if p.magic == self.magic}
        gone = self._known_tickets - open_now
        deals: list[ClosedDeal] = []
        for ticket in gone:
            hist = await self._call("history_deals_get", position=ticket) or []
            if len(hist) >= 2:
                o, c = hist[0], hist[-1]
                side = Side.BUY if o.type == self.mt5.DEAL_TYPE_BUY else Side.SELL
                reason = {self.mt5.DEAL_REASON_SL: "sl", self.mt5.DEAL_REASON_TP: "tp"}.get(
                    c.reason, "broker"
                )
                deals.append(
                    ClosedDeal(
                        str(ticket),
                        o.comment,
                        o.symbol,
                        side,
                        D(str(o.volume)),
                        D(str(o.price)),
                        D(str(c.price)),
                        datetime.fromtimestamp(o.time, UTC),
                        datetime.fromtimestamp(c.time, UTC),
                        D(str(sum(d.profit + d.commission + d.swap for d in hist))),
                        D(str(sum(d.commission for d in hist))),
                        reason,
                        "robot",
                        "robot",
                        Decimal(0),
                    )
                )
        self._known_tickets -= gone
        return deals
