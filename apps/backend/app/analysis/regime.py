"""Market regime classifier: trending_up / trending_down / ranging / volatile.

Formula (on the last closed candle):
  volatile      if ATR percentile rank (100 bars) ≥ 0.9
  trending_up   if ADX ≥ 22 and EMA21 > EMA50 and EMA50 slope (10 bars) > 0
  trending_down if ADX ≥ 22 and EMA21 < EMA50 and EMA50 slope (10 bars) < 0
  ranging       otherwise
"""

from __future__ import annotations

import math

import pandas as pd

REGIMES = ("trending_up", "trending_down", "ranging", "volatile")


def classify(ind: pd.DataFrame, i: int | None = None) -> str:
    i = len(ind) - 1 if i is None else i
    if i < 60:
        return "ranging"
    row = ind.iloc[i]
    rank = row.get("atr_pct_rank", float("nan"))
    if not math.isnan(rank) and rank >= 0.9:
        return "volatile"
    adx = row.get("adx", float("nan"))
    e21, e50 = row["ema21"], row["ema50"]
    slope = e50 - ind["ema50"].iloc[i - 10]
    if not math.isnan(adx) and adx >= 22:
        if e21 > e50 and slope > 0:
            return "trending_up"
        if e21 < e50 and slope < 0:
            return "trending_down"
    return "ranging"


def htf_bias(htf: pd.DataFrame) -> str:
    """Higher-timeframe bias from EMA50/EMA200 and price location: bullish | bearish | neutral."""
    if htf.empty or len(htf) < 60:
        return "neutral"
    row = htf.iloc[-1]
    e50 = row["ema50"]
    e200 = row.get("ema200", float("nan"))
    c = row["close"]
    if math.isnan(e200):
        return "bullish" if c > e50 else "bearish"
    if c > e50 > e200:
        return "bullish"
    if c < e50 < e200:
        return "bearish"
    return "neutral"
