"""Support / resistance detection by clustering swing points, plus a simple volume profile."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.analysis.structure import Swing


@dataclass(slots=True)
class Level:
    price: float
    kind: str  # support | resistance
    touches: int
    first_idx: int
    last_idx: int
    strength: int  # 1..3

    def to_dict(self, index: pd.DatetimeIndex) -> dict[str, object]:
        return {
            "price": self.price,
            "kind": self.kind,
            "touches": self.touches,
            "strength": self.strength,
            "formed_at": int(index[self.first_idx].timestamp()),
            "last_touch": int(index[self.last_idx].timestamp()),
        }


def find_levels(df: pd.DataFrame, swings: list[Swing], atr_value: float, max_levels: int = 8) -> list[Level]:
    """Cluster swing prices within 0.35×ATR. Strength grows with touches (3+ touches = 3)."""
    if not swings or not atr_value or np.isnan(atr_value):
        return []
    tol = 0.35 * atr_value
    pts = sorted(swings, key=lambda s: s.price)
    clusters: list[list[Swing]] = []
    for s in pts:
        if clusters and abs(s.price - np.mean([x.price for x in clusters[-1]])) <= tol:
            clusters[-1].append(s)
        else:
            clusters.append([s])
    last_close = float(df["close"].iloc[-1])
    levels: list[Level] = []
    for cl in clusters:
        price = float(np.mean([x.price for x in cl]))
        touches = len(cl)
        levels.append(
            Level(
                price=price,
                kind="support" if price < last_close else "resistance",
                touches=touches,
                first_idx=min(x.idx for x in cl),
                last_idx=max(x.idx for x in cl),
                strength=min(3, touches),
            )
        )
    # prefer strong and recent levels near price
    levels.sort(key=lambda lv: (-lv.touches, abs(lv.price - last_close)))
    picked = levels[:max_levels]
    return sorted(picked, key=lambda lv: lv.price)


def nearest_level(levels: list[Level], price: float, kind: str) -> Level | None:
    cands = [lv for lv in levels if lv.kind == kind]
    if kind == "resistance":
        cands = [lv for lv in cands if lv.price > price]
        return min(cands, key=lambda lv: lv.price, default=None)
    cands = [lv for lv in cands if lv.price < price]
    return max(cands, key=lambda lv: lv.price, default=None)


def volume_profile(df: pd.DataFrame, bins: int = 24) -> dict[str, object]:
    """Volume by price bucket; POC = price with highest traded volume."""
    if df.empty:
        return {"bins": [], "poc": None}
    tp = ((df["high"] + df["low"] + df["close"]) / 3).to_numpy()
    vol = df["volume"].to_numpy()
    hist, edges = np.histogram(tp, bins=bins, weights=vol)
    centers = (edges[:-1] + edges[1:]) / 2
    poc = float(centers[int(np.argmax(hist))])
    return {
        "bins": [{"price": float(p), "volume": float(v)} for p, v in zip(centers, hist, strict=True)],
        "poc": poc,
    }
