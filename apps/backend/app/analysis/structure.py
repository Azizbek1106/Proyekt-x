"""Swing points and market structure (HH/HL/LH/LL).

A swing at index i is only *known* at index i + right (confirmation) — callers must
never use a swing before `confirmed_at` (no lookahead).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd

SwingKind = Literal["high", "low"]


@dataclass(frozen=True, slots=True)
class Swing:
    idx: int
    price: float
    kind: SwingKind
    confirmed_at: int


def find_swings(df: pd.DataFrame, left: int = 3, right: int = 3) -> list[Swing]:
    """Fractal swings. Only swings with confirmed_at < len(df) are returned."""
    h = df["high"].to_numpy()
    lo = df["low"].to_numpy()
    n = len(df)
    out: list[Swing] = []
    for i in range(left, n - right):
        win_h = h[i - left : i + right + 1]
        win_l = lo[i - left : i + right + 1]
        if h[i] == win_h.max() and np.argmax(win_h) == left:
            out.append(Swing(i, float(h[i]), "high", i + right))
        if lo[i] == win_l.min() and np.argmin(win_l) == left:
            out.append(Swing(i, float(lo[i]), "low", i + right))
    return out


def trend_structure(swings: list[Swing]) -> Literal["up", "down", "range"]:
    """Up = last two highs AND lows rising; down = both falling; otherwise range."""
    highs = [s for s in swings if s.kind == "high"][-2:]
    lows = [s for s in swings if s.kind == "low"][-2:]
    if len(highs) < 2 or len(lows) < 2:
        return "range"
    hh = highs[1].price > highs[0].price
    hl = lows[1].price > lows[0].price
    if hh and hl:
        return "up"
    if not hh and not hl:
        return "down"
    return "range"


def last_swing(swings: list[Swing], kind: SwingKind, before: int | None = None) -> Swing | None:
    for s in reversed(swings):
        if s.kind == kind and (before is None or s.confirmed_at <= before):
            return s
    return None
