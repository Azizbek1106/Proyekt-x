---
name: technical-analysis
description: Calculate any common indicator from OHLCV candles correctly. Use whenever analysis requires EMA, RSI, MACD, ATR, Bollinger, Stochastic, OBV, VWAP, or ADX. Includes formula references and test fixtures.
---

# Technical Analysis Skill

## When to use
Any time you need indicator values, crossovers, divergences, or regime detection from candle data.

## Input contract
`candles: pd.DataFrame` with columns `time, open, high, low, close, volume` (UTC, ascending).

## Canonical implementations
- **EMA(n)** — `close.ewm(span=n, adjust=False).mean()`
- **RSI(14)** — Wilder's smoothing, NOT simple mean
- **MACD** — EMA(12)−EMA(26), signal EMA(9) of MACD, histogram
- **ATR(14)** — Wilder's; `true_range = max(h-l, |h-pc|, |l-pc|)`
- **Bollinger(20,2)** — SMA ± 2×stddev (population, ddof=0 — matches TradingView)
- **Stochastic(14,3,3)** — %K = (close-lowest)/(highest-lowest)×100; %D = SMA(%K,3)
- **OBV** — cumulative ± volume based on close direction
- **VWAP** — reset daily, cumulative (typical_price × volume)/volume
- **ADX(14)** — Wilder's; directional movement + smoothing

## Never do
- Never use future candles (lookahead).
- Never fill NaN with 0 — drop or mask.
- Never assume 24/7 market — pass session boundaries.

## Output contract
Return a DataFrame with the same index + one column per indicator.
All values rounded for display only (never in calculation).

## Test fixtures
`tests/fixtures/indicators.json` — known values from TradingView for BTCUSDT 1h
covering: RSI cross, MACD golden cross, ATR spike, Bollinger squeeze.
