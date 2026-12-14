"""Event-driven backtester (no lookahead).

Per closed candle i:
  1. Open position: check SL/TP inside candle i (if both touched → SL first, conservative; gaps fill at the open).
  2. Manage the position at candle close (partial / breakeven / trailing) — same code as live.
  3. Time stop after max_hold_bars if < 0.5R in profit.
  4. If flat: build context from candles ≤ i and HTF candles fully closed by the end of candle i;
     strategy → confluence → sizing (same sizing + guardian as live) → fill at the NEXT candle's open
     ± spread/2 ± seeded random slippage, minus commission/fees.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any

import numpy as np
import pandas as pd

from app.analysis import indicators as ind
from app.analysis.agents import convene
from app.analysis.analyzer import generate_signals
from app.analysis.context import build_context
from app.analysis.strategies import REGISTRY
from app.domain.types import AssetClass, Candle, D, Position, SymbolSpec, tf_seconds
from app.execution.trailing import ManageConfig, ModifySL, PartialClose, manage
from app.risk.guardian import EquityGuardian, GuardLimits
from app.risk.of_ruin import risk_of_ruin
from app.risk.sizing import USD_LIKE, position_size

ZERO = Decimal(0)


@dataclass(slots=True)
class BacktestConfig:
    symbol: str
    timeframe: str = "15m"
    htf: str = "1h"
    strategies: list[str] = field(
        default_factory=lambda: [k for k, s in REGISTRY.items() if not s.experimental]
    )
    start_equity: Decimal = Decimal(1000)
    risk_pct: Decimal = Decimal(1)
    min_confidence: int = 60
    min_rr: Decimal = Decimal("1.5")
    max_slippage_ticks: int = 2
    seed: int = 1
    window: int = 300
    max_hold_bars: int = 96
    manage: ManageConfig = field(default_factory=ManageConfig)
    max_daily_loss_pct: Decimal = Decimal(5)
    max_weekly_loss_pct: Decimal = Decimal(10)
    use_council: bool = True  # same gate as the live robot: the agent council must agree


@dataclass(slots=True)
class BTTrade:
    side: str
    strategy: str
    confidence: int
    entry_time: datetime
    exit_time: datetime
    entry: Decimal
    exit: Decimal
    volume: Decimal
    profit: Decimal
    risk: Decimal
    reason: str

    @property
    def r(self) -> float:
        return float(self.profit / self.risk) if self.risk > 0 else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "side": self.side,
            "strategy": self.strategy,
            "confidence": self.confidence,
            "entry_time": int(self.entry_time.timestamp()),
            "exit_time": int(self.exit_time.timestamp()),
            "entry": str(self.entry),
            "exit": str(self.exit),
            "volume": str(self.volume),
            "profit": str(self.profit.quantize(Decimal("0.01"))),
            "r": round(self.r, 2),
            "reason": self.reason,
        }


@dataclass(slots=True)
class BacktestResult:
    config: dict[str, Any]
    trades: list[BTTrade]
    equity_curve: list[dict[str, float]]
    metrics: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "config": self.config,
            "metrics": self.metrics,
            "equity_curve": self.equity_curve,
            "trades": [t.to_dict() for t in self.trades[-500:]],
        }


def _rate(spec: SymbolSpec, price: Decimal) -> Decimal:
    if spec.quote in USD_LIKE:
        return Decimal(1)
    if spec.base in USD_LIKE:
        return Decimal(1) / price
    return Decimal(1)


def _fee(spec: SymbolSpec, volume: Decimal, price: Decimal, rate: Decimal) -> Decimal:
    if spec.asset_class is AssetClass.CRYPTO:
        return spec.taker_fee_rate * price * volume * spec.contract_size * rate
    return spec.commission_per_lot * volume


def run_backtest(
    ltf: Sequence[Candle],
    htf: Sequence[Candle],
    spec: SymbolSpec,
    cfg: BacktestConfig,
    progress: Callable[[float], None] | None = None,
) -> BacktestResult:
    rng = random.Random(cfg.seed)
    strategies = [REGISTRY[s] for s in cfg.strategies if s in REGISTRY]
    df = ind.compute_all(ind.to_frame(ltf))
    hdf = ind.compute_all(ind.to_frame(htf)) if len(htf) >= 30 else ind.to_frame(htf)
    ltf_sec, htf_sec = tf_seconds(cfg.timeframe), tf_seconds(cfg.htf)
    htf_close_ts = np.array([int(t.timestamp()) + htf_sec for t in hdf.index], dtype=np.int64)
    times = [t.to_pydatetime() for t in df.index]
    o, h, lo, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    half_spread = spec.typical_spread / 2
    guardian = EquityGuardian(
        GuardLimits(cfg.max_daily_loss_pct, cfg.max_weekly_loss_pct, max_trades_per_day=50)
    )

    balance = cfg.start_equity
    pos: Position | None = None
    pos_meta: dict[str, Any] = {}
    partial_profit = ZERO
    trades: list[BTTrade] = []
    curve: list[dict[str, float]] = []
    start = max(cfg.window, 250)
    n = len(df)

    def close(i: int, px: Decimal, reason: str, volume: Decimal | None = None) -> None:
        nonlocal balance, pos, partial_profit
        assert pos is not None
        vol = pos.volume if volume is None else volume
        rate = _rate(spec, px)
        gross = (px - pos.entry_price) * pos.side.sign * vol * spec.contract_size * rate
        fee_close = _fee(spec, vol, px, rate)
        open_fee = pos.commission * (vol / pos.volume)
        pnl = gross - fee_close - open_fee
        balance += gross - fee_close
        if volume is not None and volume < pos.volume:
            pos.commission -= open_fee
            pos.volume -= vol
            partial_profit += pnl
            return
        total = pnl + partial_profit
        trades.append(
            BTTrade(
                pos.side.value,
                pos.strategy,
                pos_meta["confidence"],
                pos.open_time,
                times[i],
                pos.entry_price,
                px,
                pos.initial_volume,
                total,
                pos.initial_risk,
                reason,
            )
        )
        guardian.record_result(times[i], total)
        pos, partial_profit = None, ZERO

    for i in range(start, n - 1):
        t = times[i]
        # 1. protective exits inside candle i
        if pos is not None and pos.open_time <= t and pos.sl is not None:
            sign = pos.side.sign
            bid_lo, bid_hi = D(lo[i]) - half_spread, D(h[i]) - half_spread
            ask_lo, ask_hi = D(lo[i]) + half_spread, D(h[i]) + half_spread
            open_px = D(o[i]) - half_spread * sign
            worst = bid_lo if sign > 0 else ask_hi
            best = bid_hi if sign > 0 else ask_lo
            if (worst - pos.sl) * sign <= 0:
                gap = (open_px - pos.sl) * sign < 0
                reason = (
                    "sl"
                    if pos.sl == pos.initial_sl
                    else "trailing"
                    if pos.sl != pos.entry_price
                    else "breakeven"
                )
                close(i, open_px if gap else pos.sl, reason)
            elif pos.tp is not None and (best - pos.tp) * sign >= 0:
                close(i, pos.tp, "tp")
        # 2-3. manage at close
        if pos is not None:
            px = D(c[i]) - half_spread * pos.side.sign
            for act in manage(pos, px, D(float(df["atr"].iloc[i])), spec, cfg.manage):
                if isinstance(act, PartialClose):
                    close(i, px, "partial", act.volume)
                    if pos is not None:
                        pos.partial_done = True
                elif isinstance(act, ModifySL) and pos is not None:
                    pos.sl = act.new_sl
                    if act.reason == "breakeven":
                        pos.breakeven_done = True
            if pos is not None:
                bars = (t - pos.open_time).total_seconds() / ltf_sec
                r = pos.r_distance()
                prog = (px - pos.entry_price) * pos.side.sign / r if r > 0 else ZERO
                if bars >= cfg.max_hold_bars and prog < Decimal("0.5"):
                    close(i, px, "time")
        # equity mark
        eq = balance
        if pos is not None:
            px = D(c[i]) - half_spread * pos.side.sign
            eq += (px - pos.entry_price) * pos.side.sign * pos.volume * spec.contract_size * _rate(spec, px)
        guardian.update_equity(t, eq)
        if i % max(1, (n - start) // 400) == 0:
            curve.append({"time": int(t.timestamp()), "equity": float(eq)})
        # 4. entries
        if pos is None and guardian.can_trade(t)[0]:
            bar_close_ts = int(t.timestamp()) + ltf_sec
            h_end = int(np.searchsorted(htf_close_ts, bar_close_ts, side="right"))
            ctx = build_context(
                spec.symbol,
                cfg.timeframe,
                df.iloc[i - cfg.window + 1 : i + 1],
                hdf.iloc[max(0, h_end - 250) : h_end],
                float(spec.typical_spread),
                precomputed=True,
            )
            if ctx is not None:
                sigs = [s for s in generate_signals(ctx, strategies) if s.confidence >= cfg.min_confidence]
                if sigs and cfg.use_council:
                    council = convene(ctx)
                    sigs = [s for s in sigs if council.agrees(s.side.value)]
                if sigs:
                    sig = sigs[0]
                    assert sig.candle_time <= t, "lookahead detected"
                    side = sig.side
                    slip = spec.tick_size * rng.randint(0, cfg.max_slippage_ticks)
                    entry = spec.round_price(D(o[i + 1]) + side.sign * (half_spread + slip))
                    sl, tp = spec.round_price(D(sig.sl)), spec.round_price(D(sig.tp))
                    valid = (entry - sl) * side.sign > 0 and (tp - entry) * side.sign > 0
                    rr = (tp - entry) * side.sign / ((entry - sl) * side.sign) if valid else ZERO
                    if valid and rr >= cfg.min_rr:
                        rate = _rate(spec, entry)
                        size = position_size(
                            eq, cfg.risk_pct * guardian.risk_multiplier, entry, sl, spec, rate
                        )
                        if size.ok:
                            fee = _fee(spec, size.volume, entry, rate)
                            balance -= fee
                            pos = Position(
                                "bt",
                                spec.symbol,
                                side,
                                size.volume,
                                entry,
                                sl,
                                tp,
                                times[i + 1],
                                strategy=sig.strategy,
                                initial_volume=size.volume,
                                initial_sl=sl,
                                initial_risk=size.risk_amount,
                                commission=fee,
                            )
                            pos_meta = {"confidence": sig.confidence}
                            guardian.record_open()
        if progress and i % 100 == 0:
            progress((i - start) / max(1, n - 1 - start))

    if pos is not None:
        close(n - 1, D(c[-1]) - half_spread * pos.side.sign, "end")
    curve.append({"time": int(times[-1].timestamp()), "equity": float(balance)})
    if progress:
        progress(1.0)
    return BacktestResult(
        config={
            "symbol": cfg.symbol,
            "timeframe": cfg.timeframe,
            "htf": cfg.htf,
            "strategies": cfg.strategies,
            "start_equity": str(cfg.start_equity),
            "risk_pct": str(cfg.risk_pct),
            "min_confidence": cfg.min_confidence,
            "use_council": cfg.use_council,
            "bars": n - start,
            "from": int(times[start].timestamp()) if n > start else None,
            "to": int(times[-1].timestamp()),
        },
        trades=trades,
        equity_curve=curve,
        metrics=compute_metrics(trades, curve, cfg.start_equity, cfg.risk_pct),
    )


def compute_metrics(
    trades: list[BTTrade], curve: list[dict[str, float]], start_equity: Decimal, risk_pct: Decimal
) -> dict[str, Any]:
    n = len(trades)
    profits = [t.profit for t in trades]
    gw = sum((p for p in profits if p > 0), ZERO)
    gl = -sum((p for p in profits if p < 0), ZERO)
    eq = np.array([pt["equity"] for pt in curve], dtype=float) if curve else np.array([float(start_equity)])
    peak = np.maximum.accumulate(eq)
    max_dd = float(((peak - eq) / peak).max() * 100) if len(eq) else 0.0
    rs = np.array([t.r for t in trades], dtype=float)
    sharpe = sortino = None
    if n >= 5 and rs.std(ddof=1) > 0:
        sharpe = round(float(rs.mean() / rs.std(ddof=1) * math.sqrt(n)), 2)
        downside = rs[rs < 0]
        if len(downside) > 1 and downside.std(ddof=1) > 0:
            sortino = round(float(rs.mean() / downside.std(ddof=1) * math.sqrt(n)), 2)
    pf = float(gw / gl) if gl > 0 else (float("inf") if gw > 0 else 0.0)
    half = n // 2
    first, second = trades[:half], trades[half:]
    wf = {
        "first_half_profit": str(sum((t.profit for t in first), ZERO).quantize(Decimal("0.01"))),
        "second_half_profit": str(sum((t.profit for t in second), ZERO).quantize(Decimal("0.01"))),
    }
    wf_positive = n >= 4 and all(Decimal(v) > 0 for v in wf.values())
    ruin = risk_of_ruin(rs.tolist(), float(risk_pct)) if n >= 10 else None
    durations = [(t.exit_time - t.entry_time).total_seconds() / 60 for t in trades]
    pf_out = None if pf == float("inf") else round(pf, 2)
    gate = {
        "profit_factor_ok": pf >= 1.2,
        "max_dd_ok": max_dd <= 20,
        "min_trades_ok": n >= 100,
        "walk_forward_ok": wf_positive,
    }
    return {
        "trades": n,
        "win_rate": round(sum(1 for p in profits if p > 0) / n * 100, 1) if n else None,
        "net_profit": str(sum(profits, ZERO).quantize(Decimal("0.01"))),
        "return_pct": round(float(sum(profits, ZERO) / start_equity * 100), 2),
        "profit_factor": pf_out,
        "max_drawdown_pct": round(max_dd, 2),
        "sharpe": sharpe,
        "sortino": sortino,
        "expectancy_r": round(float(rs.mean()), 3) if n else None,
        "avg_trade_minutes": round(sum(durations) / n, 1) if n else None,
        "exit_reasons": {
            r: sum(1 for t in trades if t.reason == r) for r in sorted({t.reason for t in trades})
        },
        "walk_forward": wf,
        "monte_carlo": ruin.to_dict() if ruin else None,
        "gate": gate,
        "eligible_for_live": all(gate.values()),
        "disclaimer": "Past performance does not guarantee future results.",
    }


def frame_from_candles(candles: Sequence[Candle]) -> pd.DataFrame:
    return ind.to_frame(candles)
