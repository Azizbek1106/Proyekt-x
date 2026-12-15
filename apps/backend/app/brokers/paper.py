"""In-memory paper broker: virtual money on the market simulator or on live exchange prices (ADR-004).

Realism: fills at bid/ask, small random slippage against the trader, commissions/fees, margin,
SL fills at the worse of stop/current price (gaps), TP fills at the limit price.
"""

from __future__ import annotations

import random
import uuid
from dataclasses import fields
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any, TypeVar, get_args, get_type_hints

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
from app.market.base import Market
from app.market.live import MarketDataUnavailable
from app.market.specs import DEFAULT_SPECS
from app.risk.sizing import margin_required, quote_to_account_rate

ZERO = Decimal(0)
SNAPSHOT_VERSION = 1
HISTORY_KEEP = 500  # closed deals kept in a snapshot (the trade journal in the DB keeps everything)
T = TypeVar("T")


def _dump(obj: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for f in fields(obj):
        v = getattr(obj, f.name)
        if isinstance(v, datetime):
            v = v.isoformat()
        elif isinstance(v, Enum):
            v = v.value
        elif isinstance(v, Decimal):
            v = str(v)
        out[f.name] = v
    return out


def _load(cls: type[T], data: dict[str, Any]) -> T:
    hints = get_type_hints(cls)
    kw: dict[str, Any] = {}
    for f in fields(cls):  # type: ignore[arg-type]
        if f.name not in data:
            continue
        v = data[f.name]
        if v is not None:
            t = next(a for a in get_args(hints[f.name]) or (hints[f.name],) if a is not type(None))
            if t is Decimal:
                v = Decimal(v)
            elif t is datetime:
                v = datetime.fromisoformat(v)
            elif isinstance(t, type) and issubclass(t, Enum):
                v = t(v)
        kw[f.name] = v
    return cls(**kw)


class PaperBroker(BrokerAdapter):
    name = "paper"
    is_demo = True

    def __init__(
        self,
        sim: Market,
        start_balance: Decimal = Decimal(1000),
        leverage: int = 100,
        seed: int = 1,
        max_slippage_ticks: int = 2,
    ) -> None:
        self.sim = sim
        self.balance = start_balance
        self.leverage = leverage
        self.positions: dict[str, Position] = {}
        self.history: list[ClosedDeal] = []
        self._closed_queue: list[ClosedDeal] = []
        self._rng = random.Random(seed)
        self.max_slippage_ticks = max_slippage_ticks
        self._specs = {s: DEFAULT_SPECS[s] for s in sim.symbols() if s in DEFAULT_SPECS}
        self._seen_coids: set[str] = set()

    # ── lifecycle ────────────────────────────────────
    async def connect(self) -> None:
        await self.sim.start()

    async def disconnect(self) -> None:
        await self.sim.stop()

    @property
    def market(self) -> Market:
        return self.sim

    def _quote(self, symbol: str) -> Tick | None:
        """Last known quote; None while a live feed has not delivered this symbol yet."""
        try:
            return self.sim.tick(symbol)
        except MarketDataUnavailable:
            return None

    def _fresh_quote(self, symbol: str) -> Tick:
        """A quote good enough to open a trade on (ADR-005: no orders on stale prices)."""
        tick = self._quote(symbol)
        if tick is None:
            raise OrderRejected("no_price", symbol=symbol)
        if not self.sim.is_fresh(symbol):
            raise OrderRejected("stale_price", symbol=symbol)
        return tick

    def now(self) -> datetime:
        return self.sim.now

    # ── market data ──────────────────────────────────
    def symbols(self) -> list[SymbolSpec]:
        return list(self._specs.values())

    def spec(self, symbol: str) -> SymbolSpec:
        try:
            return self._specs[symbol]
        except KeyError as e:
            raise OrderRejected("unknown_symbol", symbol=symbol) from e

    async def get_candles(
        self, symbol: str, timeframe: str, limit: int = 500, include_current: bool = False
    ) -> list[Candle]:
        self.spec(symbol)
        return self.sim.candles(symbol, timeframe, limit, include_current)

    async def get_ticker(self, symbol: str) -> Tick:
        self.spec(symbol)
        return self.sim.tick(symbol)  # MarketDataUnavailable while a live feed connects

    async def get_order_book(self, symbol: str, depth: int = 15) -> OrderBook | None:
        """Synthetic depth around the simulated bid/ask — flagged `simulated`, never shown as real.

        Sizes are re-drawn once per second (seeded by symbol + second) so the ladder moves like a
        live book without flickering on every poll.
        """
        spec = self.spec(symbol)
        if not self.sim.simulated:
            return self.sim.order_book(symbol, depth)  # real exchange depth
        tick = self.sim.tick(symbol)
        step = max(spec.tick_size, spec.round_price(spec.typical_spread / 2))
        rng = random.Random(f"{symbol}:{int(tick.time.timestamp())}")
        # typical size per level: ~1 lot for FX/metals, ~$25k notional for crypto
        unit = Decimal(25000) / tick.mid if spec.asset_class is AssetClass.CRYPTO else spec.min_volume * 100

        def size(level: int) -> Decimal:
            raw = unit * Decimal(str(round((1 + 0.18 * level) * rng.uniform(0.35, 1.65), 3)))
            return max(spec.min_volume, spec.floor_volume(raw))

        bids = [(spec.round_price(tick.bid - step * i), size(i)) for i in range(depth)]
        asks = [(spec.round_price(tick.ask + step * i), size(i)) for i in range(depth)]
        return OrderBook(symbol, tick.time, bids, asks, simulated=True)

    def mids(self) -> dict[str, Decimal]:
        return {s: t.mid for s in self._specs if (t := self._quote(s)) is not None}

    # ── account ──────────────────────────────────────
    def _rate(self, spec: SymbolSpec) -> Decimal:
        return quote_to_account_rate(spec, self.mids())

    def _mark(self, pos: Position) -> None:
        spec = self._specs[pos.symbol]
        tick = self._quote(pos.symbol)
        if tick is None:
            return  # keep the last mark until the feed delivers this symbol
        px = tick.price_for(pos.side, opening=False)
        pos.current_price = px
        pos.unrealized_pnl = (
            (px - pos.entry_price) * pos.side.sign * pos.volume * spec.contract_size * self._rate(spec)
        )

    async def account_info(self) -> AccountInfo:
        upnl = ZERO
        margin = ZERO
        for pos in self.positions.values():
            self._mark(pos)
            upnl += pos.unrealized_pnl
            spec = self._specs[pos.symbol]
            margin += margin_required(pos.volume, pos.entry_price, spec, self._rate(spec), self.leverage)
        equity = self.balance + upnl
        return AccountInfo(
            self.balance, equity, margin, equity - margin, "USD", self.leverage, self.name, True
        )

    def _fee(self, spec: SymbolSpec, volume: Decimal, price: Decimal) -> Decimal:
        if spec.asset_class is AssetClass.CRYPTO:
            return spec.taker_fee_rate * price * volume * spec.contract_size * self._rate(spec)
        return spec.commission_per_lot * volume

    def _slip(self, spec: SymbolSpec) -> Decimal:
        return spec.tick_size * self._rng.randint(0, self.max_slippage_ticks)

    # ── orders ───────────────────────────────────────
    async def place_order(self, req: OrderRequest) -> Position:
        spec = self.spec(req.symbol)
        if req.client_order_id in self._seen_coids:
            raise OrderRejected("duplicate_client_order_id", coid=req.client_order_id)
        if req.sl is None:
            raise OrderRejected("no_stop_loss")
        if req.volume < spec.min_volume or req.volume > spec.max_volume:
            raise OrderRejected("invalid_volume", volume=str(req.volume))
        tick = self._fresh_quote(req.symbol)
        price = tick.price_for(req.side) + req.side.sign * self._slip(spec)
        if (req.side is Side.BUY and req.sl >= price) or (req.side is Side.SELL and req.sl <= price):
            raise OrderRejected("invalid_stops", sl=str(req.sl), price=str(price))
        acct = await self.account_info()
        need = margin_required(req.volume, price, spec, self._rate(spec), self.leverage)
        if need > acct.free_margin:
            raise OrderRejected("insufficient_margin", need=str(need), free=str(acct.free_margin))
        fee = self._fee(spec, req.volume, price)
        self.balance -= fee
        self._seen_coids.add(req.client_order_id)
        pos = Position(
            id=uuid.uuid4().hex[:12],
            symbol=req.symbol,
            side=req.side,
            volume=req.volume,
            entry_price=price,
            sl=spec.round_price(req.sl),
            tp=spec.round_price(req.tp) if req.tp is not None else None,
            open_time=self.sim.now,
            client_order_id=req.client_order_id,
            strategy=req.strategy,
            origin=req.origin,
            initial_volume=req.volume,
            initial_sl=spec.round_price(req.sl),
            initial_risk=req.initial_risk,
            commission=fee,
        )
        self.positions[pos.id] = pos
        self._mark(pos)
        return pos

    async def modify_order(self, position_id: str, sl: Decimal | None, tp: Decimal | None) -> Position:
        pos = self._get(position_id)
        spec = self._specs[pos.symbol]
        tick = self._quote(pos.symbol)
        if tick is None:
            raise OrderRejected("no_price", symbol=pos.symbol)
        px = tick.price_for(pos.side, opening=False)
        if sl is not None:
            sl = spec.round_price(sl)
            if (pos.side is Side.BUY and sl >= px) or (pos.side is Side.SELL and sl <= px):
                raise OrderRejected("invalid_stops", sl=str(sl), price=str(px))
            pos.sl = sl
        if tp is not None:
            pos.tp = spec.round_price(tp)
        return pos

    def _get(self, position_id: str) -> Position:
        try:
            return self.positions[position_id]
        except KeyError as e:
            raise OrderRejected("unknown_position", id=position_id) from e

    def _close(self, pos: Position, volume: Decimal, exit_price: Decimal, reason: str) -> ClosedDeal:
        spec = self._specs[pos.symbol]
        volume = min(volume, pos.volume)
        gross = (
            (exit_price - pos.entry_price) * pos.side.sign * volume * spec.contract_size * self._rate(spec)
        )
        fee_close = self._fee(spec, volume, exit_price)
        open_fee_share = pos.commission * (volume / pos.volume) if pos.volume > 0 else ZERO
        self.balance += gross - fee_close
        partial = volume < pos.volume
        deal = ClosedDeal(
            position_id=pos.id,
            client_order_id=pos.client_order_id,
            symbol=pos.symbol,
            side=pos.side,
            volume=volume,
            entry_price=pos.entry_price,
            exit_price=exit_price,
            open_time=pos.open_time,
            close_time=self.sim.now,
            profit=gross - fee_close - open_fee_share,
            commission=fee_close + open_fee_share,
            reason=reason,
            strategy=pos.strategy,
            origin=pos.origin,
            initial_risk=pos.initial_risk * (volume / pos.initial_volume) if pos.initial_volume else ZERO,
            partial=partial,
        )
        if partial:
            pos.commission -= open_fee_share
            pos.volume -= volume
        else:
            self.positions.pop(pos.id, None)
        self.history.append(deal)
        return deal

    async def close_position(
        self, position_id: str, volume: Decimal | None = None, reason: str = "manual"
    ) -> ClosedDeal:
        pos = self._get(position_id)
        spec = self._specs[pos.symbol]
        vol = pos.volume if volume is None else spec.floor_volume(volume)
        if vol <= 0:
            raise OrderRejected("invalid_volume", volume=str(volume))
        if vol < pos.volume and pos.volume - vol < spec.min_volume:
            vol = pos.volume  # never leave an un-closable remainder
        tick = self._quote(pos.symbol)  # closing (kill switch too) works on the last known price
        if tick is None:
            raise OrderRejected("no_price", symbol=pos.symbol)
        px = tick.price_for(pos.side, opening=False) - pos.side.sign * self._slip(spec)
        return self._close(pos, vol, px, reason)

    async def get_open_positions(self) -> list[Position]:
        for p in self.positions.values():
            self._mark(p)
        return list(self.positions.values())

    async def get_history(self, since: datetime | None = None) -> list[ClosedDeal]:
        return [d for d in self.history if since is None or d.close_time >= since]

    # ── broker-side protection (called on every price update) ──
    def process_protection(self) -> list[ClosedDeal]:
        deals: list[ClosedDeal] = []
        for pos in list(self.positions.values()):
            tick = self._quote(pos.symbol)
            if tick is None:
                continue
            px = tick.price_for(pos.side, opening=False)
            if pos.sl is not None and (px <= pos.sl if pos.side is Side.BUY else px >= pos.sl):
                exit_px = min(px, pos.sl) if pos.side is Side.BUY else max(px, pos.sl)
                reason = (
                    "sl"
                    if pos.sl == pos.initial_sl
                    else ("breakeven" if pos.sl == pos.entry_price else "trailing")
                )
                deals.append(self._close(pos, pos.volume, exit_px, reason))
            elif pos.tp is not None and (px >= pos.tp if pos.side is Side.BUY else px <= pos.tp):
                deals.append(self._close(pos, pos.volume, pos.tp, "tp"))
        self._closed_queue.extend(deals)
        return deals

    async def drain_closed(self) -> list[ClosedDeal]:
        out, self._closed_queue = self._closed_queue, []
        return out

    def deposit(self, amount: Decimal) -> None:
        self.balance += amount

    # ── persistence: the demo account survives restarts (phone app, server updates) ──
    def snapshot(self) -> dict[str, Any]:
        return {
            "version": SNAPSHOT_VERSION,
            "balance": str(self.balance),
            "positions": [_dump(p) for p in self.positions.values()],
            "history": [_dump(d) for d in self.history[-HISTORY_KEEP:]],
            "pending": [_dump(d) for d in self._closed_queue],  # closed but not journaled yet
            "prices": self.sim.prices(),
        }

    def restore(self, snap: dict[str, Any]) -> None:
        """Load a snapshot (before the engine reconciles). Positions on symbols no longer traded are left
        out, so the journal marks them orphaned. The market continues from the saved prices."""
        if snap.get("version") != SNAPSHOT_VERSION:
            return
        positions = [_load(Position, d) for d in snap.get("positions", [])]
        history = [_load(ClosedDeal, d) for d in snap.get("history", [])]
        pending = [_load(ClosedDeal, d) for d in snap.get("pending", [])]
        self.sim.rebase({sym: float(p) for sym, p in snap.get("prices", {}).items()})
        self.balance = Decimal(snap["balance"])
        self.positions = {p.id: p for p in positions if p.symbol in self._specs}
        self.history = history
        self._closed_queue = pending
        self._seen_coids = {p.client_order_id for p in positions} | {
            d.client_order_id for d in history + pending
        }
