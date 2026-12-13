"""Monte Carlo risk of ruin: resample historical R-multiples with fixed-fractional risk."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class RuinResult:
    probability: float  # P(drawdown ever reaches ruin_dd)
    median_final_equity: float  # multiple of starting equity
    p5_final_equity: float
    p95_final_equity: float
    median_max_drawdown: float
    paths: int
    trades_per_path: int

    def to_dict(self) -> dict[str, float | int]:
        return {k: getattr(self, k) for k in self.__slots__}


def risk_of_ruin(
    r_multiples: Sequence[float],
    risk_pct: float,
    trades: int = 300,
    paths: int = 2000,
    ruin_dd: float = 0.5,
    seed: int = 7,
) -> RuinResult | None:
    rs = np.asarray([float(r) for r in r_multiples], dtype=float)
    if rs.size < 5:
        return None
    rng = np.random.default_rng(seed)
    draws = rng.choice(rs, size=(paths, trades), replace=True)
    growth = 1 + draws * (risk_pct / 100.0)
    growth = np.clip(growth, 0.0, None)
    equity = np.cumprod(growth, axis=1)
    peak = np.maximum.accumulate(np.concatenate([np.ones((paths, 1)), equity], axis=1), axis=1)[:, 1:]
    dd = 1 - equity / peak
    max_dd = dd.max(axis=1)
    final = equity[:, -1]
    return RuinResult(
        probability=float((max_dd >= ruin_dd).mean()),
        median_final_equity=float(np.median(final)),
        p5_final_equity=float(np.percentile(final, 5)),
        p95_final_equity=float(np.percentile(final, 95)),
        median_max_drawdown=float(np.median(max_dd)),
        paths=paths,
        trades_per_path=trades,
    )
