"""Correlation matrix and correlated-exposure check."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

import numpy as np


def correlation_matrix(
    closes: Mapping[str, Sequence[float]], min_len: int = 50
) -> dict[str, dict[str, float]]:
    """Pearson correlation of log returns over the common (most recent) window."""
    syms = [s for s, c in closes.items() if len(c) >= min_len]
    if not syms:
        return {}
    n = min(len(closes[s]) for s in syms)
    rets = np.vstack([np.diff(np.log(np.asarray(closes[s][-n:], dtype=float))) for s in syms])
    with np.errstate(invalid="ignore", divide="ignore"):
        m = np.corrcoef(rets) if len(syms) > 1 else np.array([[1.0]])
    m = np.nan_to_num(m)
    return {a: {b: round(float(m[i, j]), 3) for j, b in enumerate(syms)} for i, a in enumerate(syms)}


@dataclass(frozen=True, slots=True)
class Exposure:
    symbol: str
    side_sign: int
    risk: Decimal


def correlated_risk(
    new: Exposure,
    open_exposures: Sequence[Exposure],
    corr: Mapping[str, Mapping[str, float]],
    threshold: float = 0.7,
) -> Decimal:
    """Total money at risk that moves together with the new position (including the new one).

    Two positions "move together" if corr × side_a × side_b ≥ threshold, e.g. long EURUSD + long GBPUSD,
    or long EURUSD + short USDJPY (negative correlation, opposite sides)."""
    total = new.risk
    for e in open_exposures:
        c = 1.0 if e.symbol == new.symbol else corr.get(new.symbol, {}).get(e.symbol, 0.0)
        if c * e.side_sign * new.side_sign >= threshold:
            total += e.risk
    return total
