"""Default instrument specifications (paper broker and sizing fallbacks)."""

from __future__ import annotations

from decimal import Decimal

from app.domain.types import AssetClass, SymbolSpec

_D = Decimal

DEFAULT_SPECS: dict[str, SymbolSpec] = {
    "EURUSD": SymbolSpec(
        "EURUSD",
        AssetClass.FOREX,
        "EUR",
        "USD",
        _D(100000),
        _D("0.00001"),
        _D("0.01"),
        _D("0.01"),
        _D(100),
        _D("0.0001"),
        _D("0.00008"),
        5,
        commission_per_lot=_D("3.5"),
    ),
    "GBPUSD": SymbolSpec(
        "GBPUSD",
        AssetClass.FOREX,
        "GBP",
        "USD",
        _D(100000),
        _D("0.00001"),
        _D("0.01"),
        _D("0.01"),
        _D(100),
        _D("0.0001"),
        _D("0.00012"),
        5,
        commission_per_lot=_D("3.5"),
    ),
    "USDJPY": SymbolSpec(
        "USDJPY",
        AssetClass.FOREX,
        "USD",
        "JPY",
        _D(100000),
        _D("0.001"),
        _D("0.01"),
        _D("0.01"),
        _D(100),
        _D("0.01"),
        _D("0.010"),
        3,
        commission_per_lot=_D("3.5"),
    ),
    "XAUUSD": SymbolSpec(
        "XAUUSD",
        AssetClass.METAL,
        "XAU",
        "USD",
        _D(100),
        _D("0.01"),
        _D("0.01"),
        _D("0.01"),
        _D(50),
        _D("0.1"),
        _D("0.25"),
        2,
        commission_per_lot=_D("3.5"),
    ),
    "BTCUSDT": SymbolSpec(
        "BTCUSDT",
        AssetClass.CRYPTO,
        "BTC",
        "USDT",
        _D(1),
        _D("0.01"),
        _D("0.00001"),
        _D("0.00001"),
        _D(50),
        _D(1),
        _D("1.00"),
        2,
        taker_fee_rate=_D("0.0004"),
    ),
    "ETHUSDT": SymbolSpec(
        "ETHUSDT",
        AssetClass.CRYPTO,
        "ETH",
        "USDT",
        _D(1),
        _D("0.01"),
        _D("0.0001"),
        _D("0.0001"),
        _D(500),
        _D("0.1"),
        _D("0.06"),
        2,
        taker_fee_rate=_D("0.0004"),
    ),
    # Binance spot filters (tick / lot step). Live mode refreshes them from exchangeInfo when it can.
    "BNBUSDT": SymbolSpec(
        "BNBUSDT",
        AssetClass.CRYPTO,
        "BNB",
        "USDT",
        _D(1),
        _D("0.01"),
        _D("0.001"),
        _D("0.001"),
        _D(9000),
        _D("0.1"),
        _D("0.02"),
        2,
        taker_fee_rate=_D("0.0004"),
    ),
    "SOLUSDT": SymbolSpec(
        "SOLUSDT",
        AssetClass.CRYPTO,
        "SOL",
        "USDT",
        _D(1),
        _D("0.01"),
        _D("0.001"),
        _D("0.001"),
        _D(9000),
        _D("0.01"),
        _D("0.02"),
        2,
        taker_fee_rate=_D("0.0004"),
    ),
    "XRPUSDT": SymbolSpec(
        "XRPUSDT",
        AssetClass.CRYPTO,
        "XRP",
        "USDT",
        _D(1),
        _D("0.0001"),
        _D("0.1"),
        _D("0.1"),
        _D(900000),
        _D("0.0001"),
        _D("0.0002"),
        4,
        taker_fee_rate=_D("0.0004"),
    ),
}

# Simulation parameters: start price, per-minute volatility (fraction), factor group, factor loading
SIM_PARAMS: dict[str, tuple[float, float, str, float]] = {
    "EURUSD": (1.0850, 0.00011, "usd", -0.8),
    "GBPUSD": (1.2700, 0.00013, "usd", -0.75),
    "USDJPY": (151.50, 0.00012, "usd", 0.7),
    "XAUUSD": (2650.0, 0.00028, "usd", -0.4),
    "BTCUSDT": (95000.0, 0.0011, "crypto", 0.9),
    "ETHUSDT": (3400.0, 0.0015, "crypto", 0.85),
    "BNBUSDT": (650.0, 0.0013, "crypto", 0.8),
    "SOLUSDT": (180.0, 0.0019, "crypto", 0.85),
    "XRPUSDT": (2.2, 0.0018, "crypto", 0.8),
}

USD_LIKE = {"USD", "USDT", "USDC", "BUSD"}


def spec_for(symbol: str) -> SymbolSpec:
    try:
        return DEFAULT_SPECS[symbol.upper()]
    except KeyError as e:
        raise ValueError(f"unknown symbol {symbol}") from e
