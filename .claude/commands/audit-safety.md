---
description: Run a full safety audit of the trading system
---

You are the Risk Officer. Audit the repo and produce `docs/audit-YYYY-MM-DD.md`:

1. **Order safety**
   - Grep for `place_order` calls without a stop-loss.
   - Verify every path routes through `RiskOfficer.approve()`.
   - Check trailing/breakeven logic for off-by-one and race conditions.

2. **Secret hygiene**
   - Run `gitleaks detect --no-banner`.
   - Confirm `.env` is in `.gitignore`.
   - Confirm no key is sent to frontend responses.

3. **Kill switch**
   - Verify kill switch closes/cancels everything within 5 seconds.
   - Verify it works even if Redis is down (fallback: local SQLite flag).

4. **Demo/Real isolation**
   - Confirm `DEMO_MODE` cannot be flipped by any frontend request.
   - Confirm real mode requires 2FA in the last 15 minutes.

5. **Rate limits & circuit breakers**
   - Check each broker client has timeouts + retries + breaker.
   - Check WebSocket has heartbeat detection.

6. **Data integrity**
   - Confirm P&L uses `Decimal`, not `float`.
   - Confirm all timestamps stored UTC.

7. **Tests**
   - Run full pytest. Report coverage on risk/ and execution/.
   - Fail the audit if any module < 70%.

Output: PASS/FAIL per category with file:line evidence.
Do NOT make code changes in this command — only report.
