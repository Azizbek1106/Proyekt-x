"""Live market state: real exchange prices for the paper broker instead of the simulator (ADR-004).

DEMO = virtual balance + real prices. This module only holds state and does no I/O: a feed
(`app/market/binance.py`) loads candle history and pushes stream events in, and the paper broker and
the engine read ticks, candles and depth out through the same interface as `MarketSimulator`.

Candles: every timeframe is loaded from the exchange once (so 4h and 1d have deep history), then kept
current from the 1m kline stream: each closed minute is folded into the forming candle of every
higher timeframe. A minute the snapshot already counted is not counted twice (`counted_upto`).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import time
from collections.abc import Callable, Coroutine
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from app.domain.types import TIMEFRAMES, AssetClass, Candle, OrderBook, Tick, tf_seconds
from app.market.specs import DEFAULT_SPECS

log = logging.getLogger(__name__)

STALE_AFTER_SEC = 10.0  # ADR-005: a crypto quote older than this is stale → no new orders
CONNECT_GRACE_SEC = 45.0  # first connection: not "stale" yet, just "connecting"
MAX_BARS = 1500


class MarketDataUnavailable(Exception):
    """No price yet for this symbol (feed still connecting or never reached)."""


@dataclass
class _Series:
    tf: int
    closed: list[Candle] = field(default_factory=list)
    cur: Candle | None = None  # forming candle of this timeframe
    counted_upto: int = 0  # last 1m open time (epoch s) already included in `cur`


@dataclass
class _State:
    symbol: str
    series: dict[int, _Series] = field(default_factory=dict)
    minute: Candle | None = None  # the forming 1m candle from the stream
    price: float = 0.0
    bid: Decimal | None = None
    ask: Decimal | None = None
    bids: list[tuple[Decimal, Decimal]] = field(default_factory=list)
    asks: list[tuple[Decimal, Decimal]] = field(default_factory=list)
    updated: float | None = None  # monotonic time of the last stream update
    source_time: datetime | None = None  # exchange event time of the last update


def _ts(c: Candle) -> int:
    return int(c.time.timestamp())


def _merge(base: Candle, m: Candle, add_volume: bool) -> Candle:
    return Candle(
        base.time,
        base.open,
        max(base.high, m.high),
        min(base.low, m.low),
        m.close,
        round(base.volume + m.volume, 8) if add_volume else base.volume,
    )


Runner = Callable[["LiveMarket"], Coroutine[Any, Any, None]]


class LiveMarket:
    source = "binance"
    simulated = False

    def __init__(
        self,
        symbols: list[str],
        runner: Runner | None = None,
        source: str = "binance",
        clock: Callable[[], float] = time.monotonic,
        timeframes: dict[str, int] | None = None,
    ) -> None:
        self.source = source
        self.timeframes = timeframes or dict(TIMEFRAMES)
        self.states: dict[str, _State] = {
            s: _State(s, {tf: _Series(tf) for tf in self.timeframes.values()})
            for s in symbols
            if s in DEFAULT_SPECS
            and DEFAULT_SPECS[s].asset_class is AssetClass.CRYPTO  # exchange-listed only
        }
        self._runner = runner
        self._task: asyncio.Task[None] | None = None
        self._clock = clock
        self._started = clock()
        self.connected = False
        self.error: str | None = None

    # ── lifecycle (the feed runs as a background task) ─────────────
    async def start(self) -> None:
        self._started = self._clock()
        if self._runner is not None and self._task is None:
            self._task = asyncio.create_task(self._runner(self))

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self._task
            self._task = None
        self.connected = False

    # ── feed input ─────────────────────────────────────────────────
    def symbols(self) -> list[str]:
        return list(self.states)

    def load_history(self, symbol: str, timeframe: str, candles: list[Candle]) -> None:
        """Snapshot from the exchange: all closed candles plus the forming one (last)."""
        st = self.states.get(symbol)
        if st is None or not candles:
            return
        tf = tf_seconds(timeframe)
        s = st.series[tf]
        s.closed = candles[:-1][-MAX_BARS:]
        s.cur = candles[-1]
        minute_now = st.minute.time if st.minute else candles[-1].time
        s.counted_upto = max(_ts(candles[-1]), int(minute_now.timestamp()) // 60 * 60)
        if tf == 60:
            st.minute = candles[-1]
            s.counted_upto = _ts(candles[-1])
        if not st.price:
            st.price = candles[-1].close

    def on_kline(self, symbol: str, minute: Candle, closed: bool, event_ms: int | None = None) -> None:
        """A 1m kline update (values are cumulative for that minute)."""
        st = self.states.get(symbol)
        if st is None:
            return
        if st.minute is not None and _ts(st.minute) < _ts(minute):
            self._close_minute(st, st.minute)  # the close event was missed: the next minute started
        if closed:
            self._close_minute(st, minute)
            st.minute = None
        else:
            st.minute = minute
        st.price = minute.close
        self._touch(st, event_ms)

    def on_depth(
        self,
        symbol: str,
        bids: list[tuple[Decimal, Decimal]],
        asks: list[tuple[Decimal, Decimal]],
        event_ms: int | None = None,
    ) -> None:
        st = self.states.get(symbol)
        if st is None or not bids or not asks:
            return
        st.bids, st.asks = bids, asks
        st.bid, st.ask = bids[0][0], asks[0][0]
        self._touch(st, event_ms)

    def _touch(self, st: _State, event_ms: int | None) -> None:
        st.updated = self._clock()
        st.source_time = datetime.fromtimestamp(event_ms / 1000, UTC) if event_ms else datetime.now(UTC)

    def _close_minute(self, st: _State, m: Candle) -> None:
        t = _ts(m)
        one = st.series.get(60)
        if one is not None:
            if one.cur is not None and _ts(one.cur) == t:
                one.cur = None
            if one.closed and _ts(one.closed[-1]) == t:
                one.closed[-1] = m
            elif not one.closed or _ts(one.closed[-1]) < t:
                if one.cur is not None and _ts(one.cur) < t:
                    one.closed.append(one.cur)
                    one.cur = None
                one.closed.append(m)
                del one.closed[:-MAX_BARS]
            one.counted_upto = max(one.counted_upto, t)
        for tf, s in st.series.items():
            if tf == 60:
                continue
            bucket = t // tf * tf
            if s.cur is None or bucket > _ts(s.cur):
                if s.cur is not None:
                    s.closed.append(s.cur)
                    del s.closed[:-MAX_BARS]
                s.cur = Candle(datetime.fromtimestamp(bucket, UTC), m.open, m.high, m.low, m.close, m.volume)
                s.counted_upto = t
            elif bucket == _ts(s.cur):
                s.cur = _merge(s.cur, m, add_volume=t > s.counted_upto)
                s.counted_upto = max(s.counted_upto, t)

    # ── reads (same shape as MarketSimulator) ──────────────────────
    @property
    def now(self) -> datetime:
        return datetime.now(UTC)

    def ready(self, symbol: str) -> bool:
        st = self.states.get(symbol)
        return st is not None and st.price > 0

    def age(self, symbol: str) -> float | None:
        st = self.states.get(symbol)
        if st is None or st.updated is None:
            return None
        return self._clock() - st.updated

    def is_fresh(self, symbol: str) -> bool:
        age = self.age(symbol)
        return age is not None and age < STALE_AFTER_SEC

    def fresh(self) -> bool:
        """Data good enough to trade on. While the first connection is being made, not yet 'stale'."""
        if not self.states:
            return False
        if all(st.updated is None for st in self.states.values()):
            return self._clock() - self._started < CONNECT_GRACE_SEC
        return all(self.is_fresh(s) for s in self.states)

    def tick(self, symbol: str) -> Tick:
        """Last known quote (it may be stale — callers that trade check `is_fresh`)."""
        st = self.states[symbol]
        if not st.price:
            raise MarketDataUnavailable(symbol)
        spec = DEFAULT_SPECS[symbol]
        if st.bid is not None and st.ask is not None and st.ask > st.bid:
            bid, ask = st.bid, st.ask
        else:  # no depth yet: last trade price on both sides
            bid = spec.round_price(Decimal(str(st.price)))
            ask = bid + spec.tick_size
        return Tick(symbol, st.source_time or self.now, bid, ask)

    def candles(
        self, symbol: str, timeframe: str, limit: int = 500, include_current: bool = False
    ) -> list[Candle]:
        st = self.states[symbol]
        tf = tf_seconds(timeframe)
        s = st.series.get(tf)
        if s is None:
            return []  # timeframe not kept by this market
        out = list(s.closed[-(limit + 2) :])
        m = st.minute
        if tf == 60:
            if s.cur is not None and (m is None or _ts(s.cur) < _ts(m)):
                out.append(s.cur)  # snapshot's forming minute, closed since
                cur = m
            else:
                cur = m or s.cur
            if include_current and cur is not None:
                out.append(cur)
            return out[-limit:]
        cur = s.cur
        if m is not None and cur is not None:
            bucket = _ts(m) // tf * tf
            if bucket > _ts(cur):  # a new bucket started with the forming minute
                out.append(cur)
                cur = Candle(datetime.fromtimestamp(bucket, UTC), m.open, m.high, m.low, m.close, m.volume)
            elif bucket == _ts(cur):
                cur = _merge(cur, m, add_volume=_ts(m) > s.counted_upto)
        if include_current and cur is not None:
            out.append(cur)
        return out[-limit:]

    def order_book(self, symbol: str, depth: int = 15) -> OrderBook | None:
        st = self.states[symbol]
        if not st.bids or not st.asks:
            return None
        return OrderBook(symbol, st.source_time or self.now, st.bids[:depth], st.asks[:depth])

    def prices(self) -> dict[str, float]:
        return {s: st.price for s, st in self.states.items() if st.price}

    def step(self, real_dt: float) -> list[str]:
        return []  # real time: nothing to advance

    def rebase(self, prices: dict[str, float]) -> None:
        return None  # real prices are never rewritten

    def info(self) -> dict[str, object]:
        ages = {s: self.age(s) for s in self.states}
        return {
            "source": self.source,
            "simulated": False,
            "connected": self.connected,
            "fresh": self.fresh(),
            "error": self.error,
            "age_sec": {s: (round(a, 1) if a is not None else None) for s, a in ages.items()},
        }
