"""Kelly criterion — informational and as an optional upper bound. Never full Kelly.

full_kelly = W − (1 − W) / R       (W = win rate, R = avg win / avg loss)
used       = min(max(full_kelly, 0) × 0.25, cap)   (quarter-Kelly, hard-capped)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.core.config import HARD_MAX_KELLY_FRACTION


@dataclass(frozen=True, slots=True)
class KellyResult:
    win_rate: Decimal
    payoff: Decimal
    full_kelly: Decimal
    fraction: Decimal  # what we'd allow (quarter-Kelly, capped)
    sample_size: int
    reliable: bool  # ≥ 30 trades


def kelly(r_multiples: Sequence[Decimal], multiplier: Decimal = Decimal("0.25")) -> KellyResult:
    wins = [r for r in r_multiples if r > 0]
    losses = [-r for r in r_multiples if r < 0]
    n = len(r_multiples)
    if not wins or not losses:
        return KellyResult(Decimal(0), Decimal(0), Decimal(0), Decimal(0), n, False)
    w = Decimal(len(wins)) / Decimal(n)
    payoff = (sum(wins, Decimal(0)) / len(wins)) / (sum(losses, Decimal(0)) / len(losses))
    full = w - (1 - w) / payoff
    frac = min(max(full, Decimal(0)) * multiplier, HARD_MAX_KELLY_FRACTION)
    return KellyResult(w, payoff, full, frac, n, n >= 30)
