"""MarketContext: everything strategies need, computed once per (symbol, closed candle)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.analysis import candles as cpat
from app.analysis import indicators as ind
from app.analysis import levels as lv
from app.analysis import patterns as cp
from app.analysis import regime as rg
from app.analysis import smc
from app.analysis.structure import Swing, find_swings, trend_structure
from app.domain.types import Candle


@dataclass(slots=True)
class MarketContext:
    symbol: str
    timeframe: str
    df: pd.DataFrame  # LTF candles + indicators (closed candles only)
    htf: pd.DataFrame  # HTF candles + indicators
    swings: list[Swing]
    levels: list[lv.Level]
    zones: list[smc.Zone]
    breaks: list[smc.StructureBreak]
    sweeps: list[smc.Sweep]
    chart_patterns: list[cp.ChartPattern]
    candle_patterns: list[cpat.CandlePattern]
    regime: str
    htf_bias: str
    structure: str
    spread: float = 0.0
    extras: dict[str, object] = field(default_factory=dict)

    @property
    def i(self) -> int:
        return len(self.df) - 1

    @property
    def last(self) -> pd.Series:
        return self.df.iloc[-1]

    @property
    def atr(self) -> float:
        return float(self.df["atr"].iloc[-1])

    @property
    def close(self) -> float:
        return float(self.df["close"].iloc[-1])

    @property
    def time(self) -> pd.Timestamp:
        ts: pd.Timestamp = pd.Timestamp(self.df.index[-1])
        return ts


def build_context(
    symbol: str,
    timeframe: str,
    ltf_candles: Sequence[Candle] | pd.DataFrame,
    htf_candles: Sequence[Candle] | pd.DataFrame,
    spread: float = 0.0,
    precomputed: bool = False,
) -> MarketContext | None:
    """Return None when there is not enough data to analyse safely."""
    df = ltf_candles if isinstance(ltf_candles, pd.DataFrame) else ind.to_frame(ltf_candles)
    htf = htf_candles if isinstance(htf_candles, pd.DataFrame) else ind.to_frame(htf_candles)
    if len(df) < 120:
        return None
    if not precomputed:
        df = ind.compute_all(df)
        htf = ind.compute_all(htf) if len(htf) >= 30 else htf
    if np.isnan(df["atr"].iloc[-1]) or np.isnan(df["ema50"].iloc[-1]):
        return None
    swings = find_swings(df, 3, 3)
    a = float(df["atr"].iloc[-1])
    breaks = smc.structure_breaks(df, swings)
    zones = smc.active_zones(
        smc.fair_value_gaps(df.iloc[-150:].copy(), min_size=0.3 * a) + smc.order_blocks(df, breaks[-6:], a)
    )
    # FVG indices were computed on a slice — shift them back to full-frame indices
    offset = max(0, len(df) - 150)
    for z in zones:
        if z.type == "fvg":
            z.idx += offset
    return MarketContext(
        symbol=symbol,
        timeframe=timeframe,
        df=df,
        htf=htf,
        swings=swings,
        levels=lv.find_levels(df.iloc[-300:], [s for s in swings if s.idx >= len(df) - 300], a),
        zones=zones,
        breaks=breaks,
        sweeps=smc.liquidity_sweeps(df, swings),
        chart_patterns=cp.detect_all(df, swings[-12:], df["atr"]),
        candle_patterns=cpat.recent_patterns(df, 3),
        regime=rg.classify(df),
        htf_bias=rg.htf_bias(htf) if "ema50" in htf else "neutral",
        structure=trend_structure(swings),
        spread=spread,
    )
