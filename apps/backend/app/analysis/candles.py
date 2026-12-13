"""Single/multi-candle patterns on closed candles."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True, slots=True)
class CandlePattern:
    name: str  # doji | hammer | shooting_star | bullish_engulfing | bearish_engulfing | pin_bar | inside_bar
    idx: int
    direction: str  # bullish | bearish | neutral


def detect_at(df: pd.DataFrame, i: int) -> list[CandlePattern]:
    """Patterns completing at candle i (uses only candles ≤ i)."""
    if i < 1 or i >= len(df):
        return []
    o, h, lo, c = (float(df[k].iloc[i]) for k in ("open", "high", "low", "close"))
    po, ph, pl, pc = (float(df[k].iloc[i - 1]) for k in ("open", "high", "low", "close"))
    rng = h - lo
    if rng <= 0:
        return []
    body = abs(c - o)
    upper = h - max(o, c)
    lower = min(o, c) - lo
    out: list[CandlePattern] = []

    if body <= 0.1 * rng:
        out.append(CandlePattern("doji", i, "neutral"))
    if lower >= 2 * body and upper <= 0.25 * rng and body > 0.05 * rng:
        out.append(CandlePattern("hammer", i, "bullish"))
    if upper >= 2 * body and lower <= 0.25 * rng and body > 0.05 * rng:
        out.append(CandlePattern("shooting_star", i, "bearish"))
    if lower >= 0.6 * rng:
        out.append(CandlePattern("pin_bar", i, "bullish"))
    elif upper >= 0.6 * rng:
        out.append(CandlePattern("pin_bar", i, "bearish"))
    if pc < po and c > o and c >= po and o <= pc and body > abs(pc - po):
        out.append(CandlePattern("bullish_engulfing", i, "bullish"))
    if pc > po and c < o and c <= po and o >= pc and body > abs(pc - po):
        out.append(CandlePattern("bearish_engulfing", i, "bearish"))
    if h < ph and lo > pl:
        out.append(CandlePattern("inside_bar", i, "neutral"))
    return out


def recent_patterns(df: pd.DataFrame, lookback: int = 3) -> list[CandlePattern]:
    n = len(df)
    out: list[CandlePattern] = []
    for i in range(max(1, n - lookback), n):
        out.extend(detect_at(df, i))
    return out


def has_bullish_confirmation(df: pd.DataFrame, i: int) -> bool:
    return any(p.direction == "bullish" for p in detect_at(df, i)) or (
        float(df["close"].iloc[i]) > float(df["open"].iloc[i])
        and float(df["close"].iloc[i]) > float(df["close"].iloc[i - 1])
    )


def has_bearish_confirmation(df: pd.DataFrame, i: int) -> bool:
    return any(p.direction == "bearish" for p in detect_at(df, i)) or (
        float(df["close"].iloc[i]) < float(df["open"].iloc[i])
        and float(df["close"].iloc[i]) < float(df["close"].iloc[i - 1])
    )
