---
description: Add a new trading strategy with backtest + tests
argument-hint: "<strategy-name> <one-line-description>"
---

Add a new strategy named `$1` with this description: `$2`.
Backend paths are relative to `apps/backend/`.

Steps:
1. Create `app/analysis/strategies/$1.py` implementing `BaseStrategy`:
   - `def generate(self, candles: pd.DataFrame, context: MarketContext) -> Signal | None`
   - `def explain(self) -> dict` returning `{reason_uz, reason_ru, reason_en}`
2. Register it in `app/analysis/strategies/__init__.py`.
3. Write `tests/strategies/test_$1.py`:
   - known-pattern fixtures
   - expect specific entry/exit
   - expect no signal on random noise
4. Add a backtest script `scripts/backtest_$1.py` using the event-driven loop
   with realistic slippage and commissions.
5. Report: profit factor, win rate, max DD, Sharpe, number of trades.
6. Only enable in UI if profit_factor >= 1.2 AND max_DD <= 20%.
7. Update `/docs/strategies.md`.

If profit_factor < 1.2, mark strategy as `experimental` and warn me.
