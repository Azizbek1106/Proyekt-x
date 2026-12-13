---
description: Interactive checklist before switching from DEMO to REAL
---

Run this interactive checklist. Do NOT auto-approve anything. Ask me each question
ONE AT A TIME and WAIT for my typed answer. Block the switch if any answer fails.

1. "Has the bot run on demo for at least 14 consecutive days?" (yes/no)
2. "Is demo win rate ≥ 45% and profit factor ≥ 1.3?" (yes/no)
3. "Is max drawdown on demo ≤ 15%?" (yes/no)
4. "Have you set risk per trade ≤ 1% and daily loss cap ≤ 5%?" (yes/no)
5. "Is the API key trade-only (withdrawal disabled)?" (yes/no)
6. "Is 2FA enabled on your account and broker?" (yes/no)
7. "Have you read `/docs/risk-policy.md` and accept full risk?" (type: I ACCEPT)
8. "Do you want to start with the minimum real deposit ($10–$50)?" (yes/no)

If all pass:
- `DEMO_MODE=false` must be set in `.env` by me MANUALLY — never edit `.env` yourself.
- Print the exact steps I must run.
- Print a summary of active risk limits.
- Recommend: first real week = smallest lot, only 1 symbol, only 1 strategy.

If any fail: refuse and explain why.
