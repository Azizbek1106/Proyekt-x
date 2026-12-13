"""Smart Money Concepts: BOS / CHoCH, fair value gaps, order blocks, liquidity sweeps, premium/discount.

All detections use only confirmed swings and closed candles.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from app.analysis.structure import Swing


@dataclass(slots=True)
class StructureBreak:
    kind: str  # bos | choch
    direction: str  # bullish | bearish
    idx: int  # candle that closed beyond the level
    level: float
    swing_idx: int


@dataclass(slots=True)
class Zone:
    type: str  # fvg | order_block
    direction: str  # bullish | bearish
    top: float
    bottom: float
    idx: int
    strength: int  # 1..3
    status: str  # fresh | tested | mitigated
    touches: int = 0

    def to_dict(self, index: pd.DatetimeIndex) -> dict[str, object]:
        return {
            "type": self.type,
            "direction": self.direction,
            "top": self.top,
            "bottom": self.bottom,
            "time": int(index[self.idx].timestamp()),
            "strength": self.strength,
            "status": self.status,
            "touches": self.touches,
        }


@dataclass(slots=True)
class Sweep:
    direction: str  # bullish (swept lows) | bearish (swept highs)
    idx: int
    level: float
    extreme: float


def structure_breaks(df: pd.DataFrame, swings: list[Swing]) -> list[StructureBreak]:
    """Walk forward; a close beyond the last confirmed opposite swing = break.
    First break against the prevailing direction = CHoCH, otherwise BOS."""
    close = df["close"].to_numpy()
    out: list[StructureBreak] = []
    trend: str | None = None
    broken: set[int] = set()
    by_confirm = sorted(swings, key=lambda s: s.confirmed_at)
    ptr = 0
    hi: Swing | None = None
    lo: Swing | None = None
    for i in range(len(df)):
        while ptr < len(by_confirm) and by_confirm[ptr].confirmed_at <= i - 1:
            s = by_confirm[ptr]
            if s.kind == "high" and (hi is None or s.idx >= hi.idx):
                hi = s
            elif s.kind == "low" and (lo is None or s.idx >= lo.idx):
                lo = s
            ptr += 1
        if hi and hi.idx not in broken and close[i] > hi.price:
            kind = "choch" if trend == "bearish" else "bos"
            out.append(StructureBreak(kind, "bullish", i, hi.price, hi.idx))
            broken.add(hi.idx)
            trend = "bullish"
        elif lo and lo.idx not in broken and close[i] < lo.price:
            kind = "choch" if trend == "bullish" else "bos"
            out.append(StructureBreak(kind, "bearish", i, lo.price, lo.idx))
            broken.add(lo.idx)
            trend = "bearish"
    return out


def fair_value_gaps(df: pd.DataFrame, min_size: float = 0.0) -> list[Zone]:
    """3-candle imbalance: bullish if high[i-2] < low[i]; bearish if low[i-2] > high[i].
    Status: mitigated if a later close went through the gap; tested if a wick entered it."""
    h = df["high"].to_numpy()
    lo = df["low"].to_numpy()
    c = df["close"].to_numpy()
    out: list[Zone] = []
    for i in range(2, len(df)):
        if h[i - 2] < lo[i] and lo[i] - h[i - 2] > min_size:
            z = Zone("fvg", "bullish", float(lo[i]), float(h[i - 2]), i - 1, 1, "fresh")
        elif lo[i - 2] > h[i] and lo[i - 2] - h[i] > min_size:
            z = Zone("fvg", "bearish", float(lo[i - 2]), float(h[i]), i - 1, 1, "fresh")
        else:
            continue
        _update_status(z, h[i + 1 :], lo[i + 1 :], c[i + 1 :])
        out.append(z)
    return out


def _update_status(z: Zone, highs, lows, closes) -> None:  # type: ignore[no-untyped-def]
    for hh, ll, cc in zip(highs, lows, closes, strict=True):
        if z.direction == "bullish":
            if cc < z.bottom:
                z.status = "mitigated"
                return
            if ll <= z.top:
                z.touches += 1
                z.status = "tested"
        else:
            if cc > z.top:
                z.status = "mitigated"
                return
            if hh >= z.bottom:
                z.touches += 1
                z.status = "tested"


def order_blocks(df: pd.DataFrame, breaks: list[StructureBreak], atr_value: float) -> list[Zone]:
    """Last opposite candle before the impulsive leg that produced a BOS/CHoCH."""
    o = df["open"].to_numpy()
    c = df["close"].to_numpy()
    h = df["high"].to_numpy()
    lo = df["low"].to_numpy()
    out: list[Zone] = []
    for br in breaks:
        start = max(br.swing_idx, br.idx - 15)
        rng = range(br.idx, start - 1, -1)
        ob_idx = None
        for j in rng:
            if br.direction == "bullish" and c[j] < o[j]:
                ob_idx = j
                break
            if br.direction == "bearish" and c[j] > o[j]:
                ob_idx = j
                break
        if ob_idx is None:
            continue
        impulse = abs(c[br.idx] - c[ob_idx])
        strength = 3 if impulse > 3 * atr_value else 2 if impulse > 1.5 * atr_value else 1
        if br.kind == "choch":
            strength = min(3, strength + 1)
        z = Zone("order_block", br.direction, float(h[ob_idx]), float(lo[ob_idx]), ob_idx, strength, "fresh")
        _update_status(z, h[br.idx + 1 :], lo[br.idx + 1 :], c[br.idx + 1 :])
        out.append(z)
    return out


def liquidity_sweeps(df: pd.DataFrame, swings: list[Swing], lookback: int = 30) -> list[Sweep]:
    """Wick beyond a confirmed swing that closes back inside."""
    h = df["high"].to_numpy()
    lo = df["low"].to_numpy()
    c = df["close"].to_numpy()
    n = len(df)
    out: list[Sweep] = []
    for i in range(max(1, n - lookback), n):
        known = [s for s in swings if s.confirmed_at < i]
        for s in known[-6:]:
            if s.kind == "low" and lo[i] < s.price < c[i]:
                out.append(Sweep("bullish", i, s.price, float(lo[i])))
                break
            if s.kind == "high" and h[i] > s.price > c[i]:
                out.append(Sweep("bearish", i, s.price, float(h[i])))
                break
    return out


def premium_discount(swings: list[Swing], price: float) -> dict[str, float | str] | None:
    hi = next((s for s in reversed(swings) if s.kind == "high"), None)
    lo = next((s for s in reversed(swings) if s.kind == "low"), None)
    if not hi or not lo or hi.price <= lo.price:
        return None
    eq = (hi.price + lo.price) / 2
    return {
        "high": hi.price,
        "low": lo.price,
        "equilibrium": eq,
        "zone": "premium" if price > eq else "discount",
    }


def active_zones(zones: list[Zone], limit: int = 8) -> list[Zone]:
    alive = [z for z in zones if z.status != "mitigated"]
    return sorted(alive, key=lambda z: z.idx)[-limit:]
