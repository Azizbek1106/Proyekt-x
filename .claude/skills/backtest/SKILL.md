---
name: backtest
description: Event-driven backtesting engine with realistic slippage, commissions, and no lookahead. Use to validate strategies before enabling on demo or real.
---

# Backtesting Skill

## Engine design (event-driven, not vectorized)
Loop over candles one by one. On each candle:
1. Update indicators with data up to and including THIS candle.
2. Check open positions for SL/TP hits (use high/low; if both hit in one candle, assume SL first).
3. Ask strategy for a signal using ONLY data up to this candle's close.
4. Risk officer sizes it.
5. Broker simulator fills it at the NEXT candle's open with slippage model.
6. Journal the decision.

## Slippage model
`fill_price = open_of_next_candle ± slippage` (always against the trader)
Randomized within [0, max_slippage] using seeded RNG for reproducibility.

## Fees
- Forex: configurable commission per lot + spread.
- Crypto: taker fee 0.04% (configurable).

## Anti-lookahead
Assert in code: `assert signal.candle_time <= current_candle.time`.
Every strategy test must fail if it peeks at future.

## Outputs
`BacktestResult` with: trades[], equity_curve[], max_dd, sharpe, sortino,
profit_factor, win_rate, avg_trade_duration, monte_carlo_ruin_prob.

## Gate to enable
- profit_factor ≥ 1.2
- max_dd ≤ 20%
- ≥ 100 trades
- positive on 2 different date ranges (walk-forward, out-of-sample)
