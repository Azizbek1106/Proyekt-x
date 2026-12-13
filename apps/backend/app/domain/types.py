"""Core domain types shared by brokers, analysis, risk and execution.

Money and prices are `Decimal` everywhere outside the (float-based, pandas) analysis engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Any

TIMEFRAMES: dict[str, int] = {"1m": 60, "5m": 300, "15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}


def tf_seconds(tf: str) -> int:
    try:
        return TIMEFRAMES[tf]
    except KeyError as e:
        raise ValueError(f"unsupported timeframe {tf!r}; use one of {list(TIMEFRAMES)}") from e


def D(x: Any) -> Decimal:  # noqa: N802 — short helper is intentional
    """Convert to Decimal safely (floats go through str to avoid binary artefacts)."""
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        return Decimal(str(float(x)))
    return Decimal(x)


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"

    @property
    def sign(self) -> int:
        return 1 if self is Side.BUY else -1

    @property
    def opposite(self) -> Side:
        return Side.SELL if self is Side.BUY else Side.BUY


class AssetClass(StrEnum):
    FOREX = "forex"
    METAL = "metal"
    CRYPTO = "crypto"
    INDEX = "index"


@dataclass(frozen=True, slots=True)
class Candle:
    time: datetime  # candle OPEN time, UTC
    open: float
    high: float
    low: float
    close: float
    volume: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "time": int(self.time.timestamp()),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
        }


@dataclass(frozen=True, slots=True)
class SymbolSpec:
    symbol: str
    asset_class: AssetClass
    base: str
    quote: str
    contract_size: Decimal
    tick_size: Decimal
    volume_step: Decimal
    min_volume: Decimal
    max_volume: Decimal
    pip_size: Decimal
    typical_spread: Decimal  # in price units
    digits: int
    commission_per_lot: Decimal = Decimal(0)  # per side, account ccy (forex/metal)
    taker_fee_rate: Decimal = Decimal(0)  # fraction of notional (crypto)

    def round_price(self, price: Decimal) -> Decimal:
        return (price / self.tick_size).quantize(Decimal(1), rounding=ROUND_HALF_UP) * self.tick_size

    def floor_volume(self, volume: Decimal) -> Decimal:
        """Round DOWN to the volume step — rounding up would exceed the risk budget."""
        steps = (volume / self.volume_step).quantize(Decimal(1), rounding=ROUND_DOWN)
        return steps * self.volume_step

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "asset_class": self.asset_class.value,
            "base": self.base,
            "quote": self.quote,
            "contract_size": str(self.contract_size),
            "tick_size": str(self.tick_size),
            "volume_step": str(self.volume_step),
            "min_volume": str(self.min_volume),
            "max_volume": str(self.max_volume),
            "pip_size": str(self.pip_size),
            "digits": self.digits,
        }


@dataclass(frozen=True, slots=True)
class Tick:
    symbol: str
    time: datetime
    bid: Decimal
    ask: Decimal

    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / 2

    @property
    def spread(self) -> Decimal:
        return self.ask - self.bid

    def price_for(self, side: Side, opening: bool = True) -> Decimal:
        """Buy opens at ask / closes at bid; sell opens at bid / closes at ask."""
        if opening:
            return self.ask if side is Side.BUY else self.bid
        return self.bid if side is Side.BUY else self.ask


@dataclass(slots=True)
class OrderBook:
    """Market depth snapshot. Levels are (price, volume), best price first."""

    symbol: str
    time: datetime
    bids: list[tuple[Decimal, Decimal]]
    asks: list[tuple[Decimal, Decimal]]
    simulated: bool = False  # True when the broker has no real depth and the book is synthetic

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "time": int(self.time.timestamp()),
            "simulated": self.simulated,
            "bids": [[str(p), str(v)] for p, v in self.bids],
            "asks": [[str(p), str(v)] for p, v in self.asks],
        }


@dataclass(slots=True)
class AccountInfo:
    balance: Decimal
    equity: Decimal
    margin_used: Decimal
    free_margin: Decimal
    currency: str = "USD"
    leverage: int = 100
    broker: str = "paper"
    is_demo: bool = True

    def to_dict(self) -> dict[str, Any]:
        return {
            "balance": str(self.balance),
            "equity": str(self.equity),
            "margin_used": str(self.margin_used),
            "free_margin": str(self.free_margin),
            "currency": self.currency,
            "leverage": self.leverage,
            "broker": self.broker,
            "is_demo": self.is_demo,
        }


@dataclass(frozen=True, slots=True)
class Reason:
    """A machine-readable explanation fragment, rendered to uz/ru/en by analysis.explain."""

    key: str
    params: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {"key": self.key, "params": self.params}


@dataclass(slots=True)
class Signal:
    symbol: str
    timeframe: str
    side: Side
    entry: float
    sl: float
    tp: float
    confidence: int  # 0..100
    strategy: str
    candle_time: datetime  # time of the last candle the signal was computed from
    reasons: list[Reason] = field(default_factory=list)
    score_breakdown: dict[str, int] = field(default_factory=dict)

    @property
    def rr(self) -> float:
        risk = abs(self.entry - self.sl)
        return abs(self.tp - self.entry) / risk if risk > 0 else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "side": self.side.value,
            "entry": self.entry,
            "sl": self.sl,
            "tp": self.tp,
            "rr": round(self.rr, 2),
            "confidence": self.confidence,
            "strategy": self.strategy,
            "candle_time": int(self.candle_time.timestamp()),
            "reasons": [r.to_dict() for r in self.reasons],
            "score_breakdown": self.score_breakdown,
        }


@dataclass(slots=True)
class OrderRequest:
    symbol: str
    side: Side
    volume: Decimal
    sl: Decimal  # mandatory — RiskOfficer rejects anything else
    tp: Decimal | None
    client_order_id: str
    strategy: str = "manual"
    origin: str = "robot"  # robot | manual
    confidence: int | None = None
    initial_risk: Decimal = Decimal(0)  # account-ccy amount at risk at SL
    reason: dict[str, Any] | None = None


@dataclass(slots=True)
class Position:
    id: str
    symbol: str
    side: Side
    volume: Decimal
    entry_price: Decimal
    sl: Decimal | None
    tp: Decimal | None
    open_time: datetime
    client_order_id: str = ""
    strategy: str = "manual"
    origin: str = "robot"
    initial_volume: Decimal = Decimal(0)
    initial_sl: Decimal | None = None
    initial_risk: Decimal = Decimal(0)
    breakeven_done: bool = False
    partial_done: bool = False
    commission: Decimal = Decimal(0)
    unrealized_pnl: Decimal = Decimal(0)
    current_price: Decimal | None = None

    def r_distance(self) -> Decimal:
        ref = self.initial_sl if self.initial_sl is not None else self.sl
        return abs(self.entry_price - ref) if ref is not None else Decimal(0)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "symbol": self.symbol,
            "side": self.side.value,
            "volume": str(self.volume),
            "entry_price": str(self.entry_price),
            "sl": str(self.sl) if self.sl is not None else None,
            "tp": str(self.tp) if self.tp is not None else None,
            "open_time": int(self.open_time.timestamp()),
            "strategy": self.strategy,
            "origin": self.origin,
            "breakeven_done": self.breakeven_done,
            "partial_done": self.partial_done,
            "unrealized_pnl": str(self.unrealized_pnl.quantize(Decimal("0.01"))),
            "current_price": str(self.current_price) if self.current_price is not None else None,
            "initial_risk": str(self.initial_risk.quantize(Decimal("0.01"))),
        }


@dataclass(slots=True)
class ClosedDeal:
    """Emitted by a broker when (part of) a position is closed."""

    position_id: str
    client_order_id: str
    symbol: str
    side: Side
    volume: Decimal
    entry_price: Decimal
    exit_price: Decimal
    open_time: datetime
    close_time: datetime
    profit: Decimal  # net of commission
    commission: Decimal
    reason: str  # sl | tp | manual | kill_switch | partial | trailing | signal
    strategy: str
    origin: str
    initial_risk: Decimal
    partial: bool = False


class OrderRejected(Exception):
    """Broker or risk rejected an order. `code` is stable and translatable."""

    def __init__(self, code: str, message: str = "", **params: Any) -> None:
        super().__init__(message or code)
        self.code = code
        self.params = params
