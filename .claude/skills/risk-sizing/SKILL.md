---
name: risk-sizing
description: Compute position size from risk percentage, stop distance, and account equity for any instrument (forex, crypto, indices). Handles pip values, contract sizes, and minimum lot constraints.
---

# Risk Sizing Skill

## Formula (universal)

```text
risk_amount    = equity * risk_pct
stop_distance  = |entry - stop|
value_per_unit = symbol.contract_size * (quote_to_account_rate if needed)
position_units = risk_amount / (stop_distance * value_per_unit)
```

Use `Decimal` throughout. Then **round DOWN** to broker's `volume_step`.
If result < `min_volume` → SKIP trade (do NOT round up — that would exceed the risk limit).

## Special cases
- **Forex** — contract_size = 100,000; pip = 0.0001 (or 0.01 for JPY pairs).
- **XAUUSD** — contract_size = 100 oz.
- **Crypto** — contract_size = 1; use quote currency for P&L.
- **Account currency ≠ quote** — convert using latest ticker.
- **$10 account** — 0.01 lot EURUSD with a 20-pip SL risks $2 (20%!). Such trades must be SKIPPED, not forced.

## Hard caps
- If computed risk > `MAX_RISK_PER_TRADE` → reject.
- If `position_units` > broker max → clamp to max AND log warning.
- If free margin after order < 20% → reject.

## Tests
`tests/risk/test_sizing.py` — cover: EURUSD $10 risk, BTCUSDT $5 risk,
XAUUSD $3 risk, JPY pair, crypto where quote ≠ USD, below-min-lot → skip.
