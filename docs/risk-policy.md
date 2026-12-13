# Risk policy

These rules are enforced in code (`apps/backend/app/risk/`), covered by tests, and cannot be relaxed
from the UI beyond the hard ceilings. When a rule blocks an order, the UI shows exactly which check
failed and why — nothing is silently skipped.

> No rule set makes trading safe or profitable. These limits only bound how much you can lose,
> and how fast.

## 1. Every order is checked by the RiskOfficer

| # | Check | Rule |
|---|---|---|
| 1 | `stop_loss` | Mandatory, on the correct side of the entry. Orders without SL are rejected. |
| 2 | `take_profit` | Mandatory for robot orders and for small accounts. |
| 3 | `min_rr` | Reward:risk ≥ `MIN_RR_RATIO` (default 1.5); **≥ 2.0 on small accounts**. |
| 4 | `guardian` | Equity Guardian must be `active` (not paused, cooling down or killed). |
| 5 | `min_real_deposit` | Real mode: equity ≥ `MIN_REAL_DEPOSIT_USD` ($10). |
| 6 | `max_open_positions` | ≤ `MAX_OPEN_POSITIONS` (default 3, hard max 10). |
| 7 | `no_stacking` | No second position in the same symbol — no averaging down / martingale / grid unless `ALLOW_MARTINGALE=true` (off by default, never enabled implicitly). |
| 8 | `spread` | Current spread ≤ `MAX_SPREAD_MULTIPLIER` × typical spread (news spikes, illiquid hours). |
| 9 | `risk_per_trade` | Loss at SL ≤ allowed % of equity (see §2). |
| 10 | `position_size` | Volume computed from risk and SL distance, rounded **down** to the broker's lot step. If even the minimum lot risks too much, the trade is skipped and the UI says how much equity it would need. |
| 11 | `free_margin` | Free margin after the order ≥ `MIN_FREE_MARGIN_PCT` (20%). |
| 12 | `conversion_rate` | P&L currency can be converted to account currency (otherwise the risk can't be measured → reject). |
| 13 | `portfolio_risk` | Total open risk, adjusted for correlation between symbols, ≤ `MAX_PORTFOLIO_RISK_PCT` (3%). |

Manual orders from the Order Ticket go through the same checks (preview → checks → confirm).

## 2. Risk per trade

| Equity | Max risk per trade |
|---|---|
| any | `RISK_PER_TRADE_PCT` (default **1%**), hard ceiling **2%** in code |
| < `SMALL_ACCOUNT_THRESHOLD_USD` ($50) | `SMALL_ACCOUNT_MAX_RISK_PCT` (**0.2%**), micro-lots, TP ≥ 2×SL |
| after 3 losses in a row | × 0.5 until the next winning trade |

Example: $10 account, 0.2% risk = **$0.02** max loss per trade. With most brokers the minimum lot
is too big for that on many symbols — the robot will then **skip** the trade rather than over-risk.
That is intended.

## 3. Equity Guardian

| Trigger | Action |
|---|---|
| Day P&L ≤ −`MAX_DAILY_LOSS_PCT` (5%) of day-start equity | Robot paused until 00:00 UTC |
| Week P&L ≤ −`MAX_WEEKLY_LOSS_PCT` (10%) | 24 h cooldown |
| `LOSS_STREAK_HALVE` (3) losses in a row | Risk halved |
| `LOSS_STREAK_PAUSE` (5) losses in a row | Paused for `LOSS_STREAK_PAUSE_MIN` (60 min) |
| `MAX_TRADES_PER_DAY` (10) reached | No new entries today |

Guardian state persists across restarts.

## 4. Kill switch

- Triggers: hold-to-confirm button (top bar), `POST /api/v1/bot/kill`, or creating the file
  `DATA_DIR/KILL_SWITCH`.
- The file is written **first**, so the latch survives crashes and restarts and works when the DB or
  Redis are down.
- Closes all **robot** positions (each close has a 4 s timeout so one stuck order cannot block the
  rest); your manual positions are left alone. Mode switches to `off`.
- Re-arming requires an explicit action and does **not** restart trading — you choose the mode again.

## 5. Real money

- `DEMO_MODE=false` can only be set by editing `.env` on the server and restarting. The UI cannot change it.
- Real-mode actions (orders, mode changes, risk settings, re-arming the kill switch) need 2FA enabled **and** a 2FA code entered within the last
  `REAL_MODE_2FA_WINDOW_MIN` (15) minutes — the UI asks for it when needed.
- Broker keys must be **trade-only**: withdrawals disabled, IP whitelist on.
- `WARMUP_SECONDS`: after every start the robot only watches (use 300 s for real money).

## 6. Things the robot never does

- Trade without a stop-loss, move a stop-loss further away, or widen risk after a loss.
- Martingale, grids or averaging down (unless you explicitly opt in, which we don't recommend).
- Promise or display "guaranteed" results. Statistics are labelled unreliable below 30 trades.
