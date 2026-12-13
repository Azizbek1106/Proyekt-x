"""Open-position management — pure function, shared by live engine and backtester.

Order of operations on each price update (robot positions only):
 1. Partial close: at +PARTIAL_CLOSE_AT_R × R close PARTIAL_CLOSE_FRACTION (once).
 2. Breakeven:     at +BREAKEVEN_AT_R × R move SL to entry (once).
 3. Trailing:      after 50% of the way to TP, trail SL at 1×ATR behind price, moving in ≥ step×ATR increments.
The stop only ever tightens — it is never moved against the position.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.domain.types import Position, SymbolSpec

TRAIL_DISTANCE_ATR = Decimal("1.0")


@dataclass(frozen=True, slots=True)
class ManageConfig:
    breakeven_at_r: Decimal = Decimal("1.0")
    partial_at_r: Decimal = Decimal("1.0")
    partial_fraction: Decimal = Decimal("0.5")
    trail_step_atr: Decimal = Decimal("0.5")
    enable_breakeven: bool = True
    enable_partial: bool = True
    enable_trailing: bool = True


@dataclass(frozen=True, slots=True)
class ModifySL:
    new_sl: Decimal
    reason: str  # breakeven | trailing


@dataclass(frozen=True, slots=True)
class PartialClose:
    volume: Decimal
    reason: str = "partial"


Action = ModifySL | PartialClose


def manage(pos: Position, price: Decimal, atr: Decimal, spec: SymbolSpec, cfg: ManageConfig) -> list[Action]:
    """`price` is the price the position would close at (bid for long, ask for short)."""
    r = pos.r_distance()
    if r <= 0 or pos.sl is None:
        return []
    sign = pos.side.sign
    progress = (price - pos.entry_price) * sign / r
    actions: list[Action] = []
    current_sl = pos.sl

    if cfg.enable_partial and not pos.partial_done and progress >= cfg.partial_at_r:
        vol = spec.floor_volume(pos.volume * cfg.partial_fraction)
        if vol >= spec.min_volume and pos.volume - vol >= spec.min_volume:
            actions.append(PartialClose(vol))

    if cfg.enable_breakeven and not pos.breakeven_done and progress >= cfg.breakeven_at_r:
        be = spec.round_price(pos.entry_price)
        if (be - current_sl) * sign > 0:
            actions.append(ModifySL(be, "breakeven"))
            current_sl = be

    if cfg.enable_trailing and pos.tp is not None and atr > 0:
        to_tp = (pos.tp - pos.entry_price) * sign
        if to_tp > 0 and (price - pos.entry_price) * sign >= to_tp / 2:
            candidate = spec.round_price(price - sign * TRAIL_DISTANCE_ATR * atr)
            improves = (candidate - current_sl) * sign >= cfg.trail_step_atr * atr
            still_valid = (price - candidate) * sign > 0
            if improves and still_valid:
                actions.append(ModifySL(candidate, "trailing"))
    return actions
