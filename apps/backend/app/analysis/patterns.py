"""Chart patterns built on confirmed swings. Every pattern carries its invalidation level."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.analysis.structure import Swing


@dataclass(slots=True)
class ChartPattern:
    name: str  # double_top | double_bottom | head_shoulders | inv_head_shoulders | triangle | bull_flag | bear_flag
    direction: str  # bullish | bearish | neutral
    start_idx: int
    end_idx: int
    key_level: float  # neckline / breakout level
    invalidation: float
    points: list[tuple[int, float]] = field(default_factory=list)
    confirmed: bool = False  # neckline broken by a close

    def to_dict(self, index: pd.DatetimeIndex) -> dict[str, object]:
        return {
            "name": self.name,
            "direction": self.direction,
            "start": int(index[self.start_idx].timestamp()),
            "end": int(index[self.end_idx].timestamp()),
            "key_level": self.key_level,
            "invalidation": self.invalidation,
            "confirmed": self.confirmed,
            "points": [{"time": int(index[i].timestamp()), "price": p} for i, p in self.points],
        }


def _close_after(df: pd.DataFrame, start: int) -> np.ndarray:
    return df["close"].to_numpy()[start:]


def detect_double(df: pd.DataFrame, swings: list[Swing], atr_value: float) -> list[ChartPattern]:
    out: list[ChartPattern] = []
    tol = 0.5 * atr_value
    highs = [s for s in swings if s.kind == "high"]
    lows = [s for s in swings if s.kind == "low"]
    if len(highs) >= 2:
        a, b = highs[-2], highs[-1]
        trough = [s for s in lows if a.idx < s.idx < b.idx]
        if abs(a.price - b.price) <= tol and trough and b.idx - a.idx >= 5:
            neck = min(s.price for s in trough)
            confirmed = bool((_close_after(df, b.confirmed_at) < neck).any())
            out.append(
                ChartPattern(
                    "double_top",
                    "bearish",
                    a.idx,
                    b.idx,
                    neck,
                    max(a.price, b.price),
                    [(a.idx, a.price), (trough[0].idx, neck), (b.idx, b.price)],
                    confirmed,
                )
            )
    if len(lows) >= 2:
        a, b = lows[-2], lows[-1]
        peak = [s for s in highs if a.idx < s.idx < b.idx]
        if abs(a.price - b.price) <= tol and peak and b.idx - a.idx >= 5:
            neck = max(s.price for s in peak)
            confirmed = bool((_close_after(df, b.confirmed_at) > neck).any())
            out.append(
                ChartPattern(
                    "double_bottom",
                    "bullish",
                    a.idx,
                    b.idx,
                    neck,
                    min(a.price, b.price),
                    [(a.idx, a.price), (peak[0].idx, neck), (b.idx, b.price)],
                    confirmed,
                )
            )
    return out


def detect_head_shoulders(df: pd.DataFrame, swings: list[Swing], atr_value: float) -> list[ChartPattern]:
    out: list[ChartPattern] = []
    tol = 0.8 * atr_value
    highs = [s for s in swings if s.kind == "high"]
    lows = [s for s in swings if s.kind == "low"]
    if len(highs) >= 3:
        ls, hd, rs = highs[-3:]
        if (
            hd.price > ls.price + 0.5 * atr_value
            and hd.price > rs.price + 0.5 * atr_value
            and abs(ls.price - rs.price) <= tol
        ):
            troughs = [s for s in lows if ls.idx < s.idx < rs.idx]
            if len(troughs) >= 1:
                neck = float(np.mean([t.price for t in troughs[:2]]))
                confirmed = bool((_close_after(df, rs.confirmed_at) < neck).any())
                out.append(
                    ChartPattern(
                        "head_shoulders",
                        "bearish",
                        ls.idx,
                        rs.idx,
                        neck,
                        hd.price,
                        [(ls.idx, ls.price), (hd.idx, hd.price), (rs.idx, rs.price)],
                        confirmed,
                    )
                )
    if len(lows) >= 3:
        ls, hd, rs = lows[-3:]
        if (
            hd.price < ls.price - 0.5 * atr_value
            and hd.price < rs.price - 0.5 * atr_value
            and abs(ls.price - rs.price) <= tol
        ):
            peaks = [s for s in highs if ls.idx < s.idx < rs.idx]
            if len(peaks) >= 1:
                neck = float(np.mean([p.price for p in peaks[:2]]))
                confirmed = bool((_close_after(df, rs.confirmed_at) > neck).any())
                out.append(
                    ChartPattern(
                        "inv_head_shoulders",
                        "bullish",
                        ls.idx,
                        rs.idx,
                        neck,
                        hd.price,
                        [(ls.idx, ls.price), (hd.idx, hd.price), (rs.idx, rs.price)],
                        confirmed,
                    )
                )
    return out


def detect_triangle(df: pd.DataFrame, swings: list[Swing], atr_value: float) -> list[ChartPattern]:
    highs = [s for s in swings if s.kind == "high"][-3:]
    lows = [s for s in swings if s.kind == "low"][-3:]
    if len(highs) < 3 or len(lows) < 3:
        return []
    hx = np.array([s.idx for s in highs], dtype=float)
    hy = np.array([s.price for s in highs])
    lx = np.array([s.idx for s in lows], dtype=float)
    ly = np.array([s.price for s in lows])
    hs = np.polyfit(hx, hy, 1)[0]
    ls = np.polyfit(lx, ly, 1)[0]
    flat = 0.02 * atr_value
    if not (hs < flat and ls > -flat and (hs < -flat or ls > flat)):
        return []
    name, direction = "triangle", "neutral"
    if abs(hs) <= flat and ls > flat:
        direction = "bullish"  # ascending
    elif abs(ls) <= flat and hs < -flat:
        direction = "bearish"  # descending
    start = int(min(hx[0], lx[0]))
    end = int(max(hx[-1], lx[-1]))
    key = float(hy[-1]) if direction != "bearish" else float(ly[-1])
    inval = float(ly[-1]) if direction != "bearish" else float(hy[-1])
    pts = sorted(
        [(int(x), float(y)) for x, y in zip(hx, hy, strict=True)]
        + [(int(x), float(y)) for x, y in zip(lx, ly, strict=True)]
    )
    return [ChartPattern(name, direction, start, end, key, inval, pts)]


def detect_flag(df: pd.DataFrame, atr_series: pd.Series, lookback: int = 20) -> list[ChartPattern]:
    """Strong impulse (≥3×ATR in ≤6 bars) followed by a tight counter-drift consolidation."""
    n = len(df)
    if n < lookback + 10:
        return []
    close = df["close"].to_numpy()
    a = float(atr_series.iloc[-1])
    if not a or np.isnan(a):
        return []
    for pole_len in range(3, 7):
        for cons_len in range(4, 11):
            pole_end = n - 1 - cons_len
            pole_start = pole_end - pole_len
            if pole_start < 0:
                continue
            move = close[pole_end] - close[pole_start]
            cons = df.iloc[pole_end + 1 :]
            cons_range = float(cons["high"].max() - cons["low"].min())
            drift = close[-1] - close[pole_end]
            if abs(move) >= 3 * a and cons_range <= 0.5 * abs(move) and np.sign(drift) != np.sign(move):
                bull = move > 0
                key = float(cons["high"].max()) if bull else float(cons["low"].min())
                inval = float(cons["low"].min()) if bull else float(cons["high"].max())
                return [
                    ChartPattern(
                        "bull_flag" if bull else "bear_flag",
                        "bullish" if bull else "bearish",
                        pole_start,
                        n - 1,
                        key,
                        inval,
                        [(pole_start, float(close[pole_start])), (pole_end, float(close[pole_end]))],
                    )
                ]
    return []


def detect_all(df: pd.DataFrame, swings: list[Swing], atr_series: pd.Series) -> list[ChartPattern]:
    a = float(atr_series.iloc[-1]) if len(atr_series) else float("nan")
    if not a or np.isnan(a):
        return []
    return (
        detect_double(df, swings, a)
        + detect_head_shoulders(df, swings, a)
        + detect_triangle(df, swings, a)
        + detect_flag(df, atr_series)
    )
