"""Synthetic market used by the paper broker and for demo backtests.

Features:
- Correlated symbols through shared factors (USD factor for FX/gold, crypto factor for BTC/ETH)
- Markov regime switching: trend_up, trend_down, range (mean-reverting), volatile
- Occasional "news" spread spikes so the spread-anomaly filter can be exercised
- Seeded RNG → reproducible

This is NOT real market data. Strategy results on it say nothing about real profitability.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal

import numpy as np

from app.domain.types import Candle, OrderBook, Tick, tf_seconds
from app.market.specs import DEFAULT_SPECS, SIM_PARAMS

REGIMES = ("trend_up", "trend_down", "range", "volatile")
# per-minute drift in units of sigma, volatility multiplier
REGIME_PARAMS = {
    "trend_up": (0.03, 1.0),
    "trend_down": (-0.03, 1.0),
    "range": (0.0, 0.7),
    "volatile": (0.0, 2.2),
}
MEAN_REGIME_MINUTES = 360


@dataclass
class _SymbolState:
    symbol: str
    price: float
    sigma: float
    group: str
    loading: float
    regime: str = "range"
    regime_left: int = 0
    anchor: float = 0.0
    spread_mult: float = 1.0
    spread_left: int = 0
    # 1m history (closed candles)
    t: list[int] = field(default_factory=list)
    o: list[float] = field(default_factory=list)
    h: list[float] = field(default_factory=list)
    l: list[float] = field(default_factory=list)  # noqa: E741
    c: list[float] = field(default_factory=list)
    v: list[float] = field(default_factory=list)
    # forming candle
    cur_t: int = 0
    cur_o: float = 0.0
    cur_h: float = 0.0
    cur_l: float = 0.0
    cur_v: float = 0.0


class MarketSimulator:
    source = "sim"
    simulated = True

    def __init__(
        self,
        symbols: list[str],
        seed: int = 42,
        history_minutes: int = 30 * 24 * 60,
        speed: float = 1.0,
        start: datetime | None = None,
        max_history: int = 45 * 24 * 60,
    ) -> None:
        self.rng = random.Random(seed)
        self.nprng = np.random.default_rng(seed)
        self.speed = speed
        self.max_history = max_history
        self.states: dict[str, _SymbolState] = {}
        for sym in symbols:
            if sym not in SIM_PARAMS:
                continue
            p0, sigma, group, loading = SIM_PARAMS[sym]
            self.states[sym] = _SymbolState(sym, p0, sigma, group, loading, anchor=p0)
        now = start or datetime.now(UTC)
        now_min = int(now.timestamp()) // 60 * 60
        self.clock = float(now_min)  # simulated epoch seconds
        self._factor_shock: dict[str, float] = {}
        self._agg_cache: dict[tuple[str, int], tuple[int, list[Candle]]] = {}
        self._generate_history(now_min - history_minutes * 60, history_minutes)
        for st in self.states.values():
            self._open_candle(st, now_min)

    # ── regimes ──────────────────────────────────────
    def _maybe_switch_regime(self, st: _SymbolState) -> None:
        if st.regime_left > 0:
            st.regime_left -= 1
            return
        weights = {"trend_up": 0.28, "trend_down": 0.28, "range": 0.32, "volatile": 0.12}
        options = [r for r in REGIMES if r != st.regime]
        st.regime = self.rng.choices(options, weights=[weights[r] for r in options])[0]
        st.regime_left = max(30, int(self.rng.expovariate(1 / MEAN_REGIME_MINUTES)))
        st.anchor = st.price
        if self.rng.random() < 0.004 * 60:  # rare "news" event at regime change
            st.spread_mult, st.spread_left = 5.0, self.rng.randint(3, 10)

    def _draw_factors(self) -> None:
        self._factor_shock = {"usd": self.rng.gauss(0, 1), "crypto": self.rng.gauss(0, 1)}

    def _minute_return(self, st: _SymbolState, fraction: float = 1.0) -> float:
        """Log-return for `fraction` of a minute."""
        drift_k, vol_k = REGIME_PARAMS[st.regime]
        factor = self._factor_shock.get(st.group, 0.0)
        rho = abs(st.loading)
        shock = math.copysign(1, st.loading) * math.sqrt(rho) * factor + math.sqrt(1 - rho) * self.rng.gauss(
            0, 1
        )
        sigma = st.sigma * vol_k
        drift = drift_k * st.sigma
        if st.regime == "range":  # Ornstein-Uhlenbeck pull toward anchor
            drift += -0.02 * math.log(st.price / st.anchor)
        return drift * fraction + sigma * math.sqrt(fraction) * shock

    # ── history ──────────────────────────────────────
    def _generate_history(self, start_epoch: int, minutes: int) -> None:
        for i in range(minutes):
            t = start_epoch + i * 60
            self._draw_factors()
            for st in self.states.values():
                self._maybe_switch_regime(st)
                o = st.price
                r = self._minute_return(st)
                c = o * math.exp(r)
                sig = st.sigma * REGIME_PARAMS[st.regime][1] * o
                h = max(o, c) + abs(self.rng.gauss(0, 0.6)) * sig
                lo = min(o, c) - abs(self.rng.gauss(0, 0.6)) * sig
                vol = self._volume(st, r)
                st.t.append(t)
                st.o.append(o)
                st.h.append(h)
                st.l.append(lo)
                st.c.append(c)
                st.v.append(vol)
                st.price = c
                if st.spread_left > 0:
                    st.spread_left -= 1
                    if st.spread_left == 0:
                        st.spread_mult = 1.0

    def _volume(self, st: _SymbolState, r: float) -> float:
        base = 1000.0 * (1 + abs(r) / (st.sigma + 1e-12))
        mult = 1.8 if st.regime == "volatile" else 1.0
        return round(base * mult * self.rng.lognormvariate(0, 0.35), 2)

    def _open_candle(self, st: _SymbolState, t: int) -> None:
        st.cur_t, st.cur_o, st.cur_h, st.cur_l, st.cur_v = t, st.price, st.price, st.price, 0.0

    def _close_candle(self, st: _SymbolState) -> None:
        st.t.append(st.cur_t)
        st.o.append(st.cur_o)
        st.h.append(st.cur_h)
        st.l.append(st.cur_l)
        st.c.append(st.price)
        st.v.append(round(st.cur_v, 2))
        if len(st.t) > self.max_history:
            cut = len(st.t) - self.max_history
            for arr in (st.t, st.o, st.h, st.l, st.c, st.v):
                del arr[:cut]

    # ── live stepping ────────────────────────────────
    def step(self, real_dt: float) -> list[str]:
        """Advance the simulated clock. Returns symbols whose 1m candle closed."""
        sim_dt = max(real_dt * self.speed, 0.0)
        closed: list[str] = []
        remaining = sim_dt
        while remaining > 1e-9:
            minute_end = (int(self.clock) // 60 + 1) * 60
            chunk = min(remaining, minute_end - self.clock)
            self._draw_factors()
            for st in self.states.values():
                r = self._minute_return(st, fraction=chunk / 60)
                st.price *= math.exp(r)
                st.cur_h = max(st.cur_h, st.price)
                st.cur_l = min(st.cur_l, st.price)
                st.cur_v += self._volume(st, r) * chunk / 60
            self.clock += chunk
            remaining -= chunk
            if self.clock >= minute_end - 1e-9:
                self.clock = float(minute_end)
                for st in self.states.values():
                    self._close_candle(st)
                    self._maybe_switch_regime(st)
                    if st.spread_left > 0:
                        st.spread_left -= 1
                        if st.spread_left == 0:
                            st.spread_mult = 1.0
                    self._open_candle(st, minute_end)
                    closed.append(st.symbol)
        return closed

    def rebase(self, prices: dict[str, float]) -> None:
        """Continue from prices saved before a restart.

        The history is regenerated from the seed on every start, so each symbol's path is scaled to end
        at its saved price: open positions see no jump (the synthetic past just shifts with it).
        """
        for sym, price in prices.items():
            st = self.states.get(sym)
            if st is None or not price > 0 or not st.price > 0:
                continue
            k = price / st.price
            for arr in (st.o, st.h, st.l, st.c):
                arr[:] = [x * k for x in arr]
            st.anchor *= k
            st.cur_o, st.cur_h, st.cur_l = st.cur_o * k, st.cur_h * k, st.cur_l * k
            st.price = price
        self._agg_cache.clear()

    # ── queries ──────────────────────────────────────
    @property
    def now(self) -> datetime:
        return datetime.fromtimestamp(self.clock, UTC)

    # the `Market` interface shared with live prices (app/market/base.py)
    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    def symbols(self) -> list[str]:
        return list(self.states)

    def ready(self, symbol: str) -> bool:
        return symbol in self.states

    def is_fresh(self, symbol: str) -> bool:
        return symbol in self.states

    def fresh(self) -> bool:
        return True

    def order_book(self, symbol: str, depth: int = 15) -> OrderBook | None:
        return None  # the paper broker draws a labelled synthetic book instead

    def prices(self) -> dict[str, float]:
        return {sym: st.price for sym, st in self.states.items()}

    def info(self) -> dict[str, object]:
        return {"source": self.source, "simulated": True, "connected": True, "fresh": True, "error": None}

    def tick(self, symbol: str) -> Tick:
        st = self.states[symbol]
        spec = DEFAULT_SPECS[symbol]
        mid = Decimal(str(float(st.price)))
        half = spec.typical_spread * Decimal(str(float(st.spread_mult))) / 2
        bid = spec.round_price(mid - half)
        ask = spec.round_price(mid + half)
        if ask <= bid:
            ask = bid + spec.tick_size
        return Tick(symbol, self.now, bid, ask)

    def regime(self, symbol: str) -> str:
        return self.states[symbol].regime

    def candles(
        self, symbol: str, timeframe: str, limit: int = 500, include_current: bool = False
    ) -> list[Candle]:
        st = self.states[symbol]
        tf = tf_seconds(timeframe)
        key = (symbol, tf)
        cached = self._agg_cache.get(key)
        stamp = st.t[-1] if st.t else 0
        if cached and cached[0] == stamp:
            closed = cached[1]
        else:
            closed = self._aggregate(st, tf)
            self._agg_cache[key] = (stamp, closed)
        out = list(closed)
        # the last aggregated bucket may still be forming (its 1m pieces are not all closed)
        cur_bucket = st.cur_t // tf * tf
        partial = out.pop() if out and int(out[-1].time.timestamp()) == cur_bucket else None
        if include_current:
            o = partial.open if partial else st.cur_o
            h = max(partial.high if partial else st.cur_h, st.cur_h)
            lo = min(partial.low if partial else st.cur_l, st.cur_l)
            v = (partial.volume if partial else 0.0) + st.cur_v
            out.append(Candle(datetime.fromtimestamp(cur_bucket, UTC), o, h, lo, st.price, round(v, 2)))
        return out[-limit:]

    @staticmethod
    def _aggregate(st: _SymbolState, tf: int) -> list[Candle]:
        if not st.t:
            return []
        t = np.asarray(st.t, dtype=np.int64)
        if tf == 60:
            return [
                Candle(datetime.fromtimestamp(int(t[i]), UTC), st.o[i], st.h[i], st.l[i], st.c[i], st.v[i])
                for i in range(len(t))
            ]
        buckets = t // tf * tf
        o, h, lo, c, v = (np.asarray(a, dtype=float) for a in (st.o, st.h, st.l, st.c, st.v))
        starts = np.flatnonzero(np.r_[True, buckets[1:] != buckets[:-1]])
        ends = np.r_[starts[1:], len(t)]
        hi = np.maximum.reduceat(h, starts)
        low = np.minimum.reduceat(lo, starts)
        vol = np.add.reduceat(v, starts)
        return [
            Candle(
                datetime.fromtimestamp(int(buckets[s]), UTC),
                float(o[s]),
                float(hi[i]),
                float(low[i]),
                float(c[e - 1]),
                round(float(vol[i]), 2),
            )
            for i, (s, e) in enumerate(zip(starts, ends, strict=True))
        ]
