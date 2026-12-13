"""Position sizing from risk %, stop distance and instrument specs (all Decimal).

loss_per_lot = stop_distance × contract_size × quote→account rate + round-trip costs
volume       = floor_to_step(risk_amount / loss_per_lot)      (never rounded up)
If volume < min_volume the trade is SKIPPED — forcing the minimum would exceed the risk budget.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.domain.types import AssetClass, SymbolSpec

USD_LIKE = frozenset({"USD", "USDT", "USDC", "BUSD"})
ZERO = Decimal(0)


class RateUnavailable(Exception):
    pass


def quote_to_account_rate(spec: SymbolSpec, mids: Mapping[str, Decimal], account_ccy: str = "USD") -> Decimal:
    """How many account-currency units one unit of the quote currency is worth."""
    if spec.quote in USD_LIKE and account_ccy in USD_LIKE:
        return Decimal(1)
    if spec.base in USD_LIKE and account_ccy in USD_LIKE:
        px = mids.get(spec.symbol)
        if not px:
            raise RateUnavailable(spec.symbol)
        return Decimal(1) / px
    direct = mids.get(f"{spec.quote}USD")
    if direct:
        return direct
    inverse = mids.get(f"USD{spec.quote}")
    if inverse:
        return Decimal(1) / inverse
    raise RateUnavailable(f"{spec.quote}->{account_ccy}")


def round_trip_cost_per_lot(spec: SymbolSpec, price: Decimal, rate: Decimal) -> Decimal:
    if spec.asset_class is AssetClass.CRYPTO:
        return 2 * spec.taker_fee_rate * price * spec.contract_size * rate
    return 2 * spec.commission_per_lot


@dataclass(frozen=True, slots=True)
class SizeResult:
    volume: Decimal
    risk_amount: Decimal  # actual money at risk with the rounded volume (incl. costs)
    budget: Decimal  # money allowed to be at risk
    loss_per_lot: Decimal
    stop_distance: Decimal
    skipped: str | None = None  # reason code when volume == 0
    min_equity_needed: Decimal | None = None

    @property
    def ok(self) -> bool:
        return self.skipped is None and self.volume > 0


def position_size(
    equity: Decimal,
    risk_pct: Decimal,
    entry: Decimal,
    stop: Decimal,
    spec: SymbolSpec,
    rate: Decimal,
) -> SizeResult:
    stop_distance = abs(entry - stop)
    budget = equity * risk_pct / 100
    if stop_distance <= 0:
        return SizeResult(ZERO, ZERO, budget, ZERO, stop_distance, "invalid_stop")
    if budget <= 0:
        return SizeResult(ZERO, ZERO, budget, ZERO, stop_distance, "no_risk_budget")
    loss_per_lot = stop_distance * spec.contract_size * rate + round_trip_cost_per_lot(spec, entry, rate)
    raw = budget / loss_per_lot
    volume = spec.floor_volume(min(raw, spec.max_volume))
    if volume < spec.min_volume:
        need = (spec.min_volume * loss_per_lot * 100 / risk_pct).quantize(Decimal("0.01"))
        return SizeResult(ZERO, ZERO, budget, loss_per_lot, stop_distance, "below_min_volume", need)
    return SizeResult(volume, volume * loss_per_lot, budget, loss_per_lot, stop_distance)


def margin_required(
    volume: Decimal, price: Decimal, spec: SymbolSpec, rate: Decimal, leverage: int
) -> Decimal:
    notional = volume * spec.contract_size * price * rate
    lev = 1 if spec.asset_class is AssetClass.CRYPTO and leverage <= 1 else leverage
    return notional / Decimal(max(1, lev))


def money_at_risk(
    entry: Decimal, sl: Decimal | None, volume: Decimal, side_sign: int, spec: SymbolSpec, rate: Decimal
) -> Decimal:
    """Open risk of a position at its CURRENT stop (0 once the stop is at/through breakeven)."""
    if sl is None:
        return volume * entry * spec.contract_size * rate  # no stop → everything is at risk
    dist = (entry - sl) * side_sign
    return max(ZERO, dist) * volume * spec.contract_size * rate
