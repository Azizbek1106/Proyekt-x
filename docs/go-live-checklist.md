# Go-live checklist (real money)

Read this **every time** before setting `DEMO_MODE=false`. If any box is unchecked, stay in demo.
There is no shortcut. Nothing in this project guarantees profit, and real trading can lose money.

## A. Evidence

- [ ] The robot ran in **demo** for **≥ 4 weeks** (≥ 100 trades) with the exact settings you plan to use.
- [ ] Backtest gate in **Lab** passes on **real** market data — run it while connected to the
      exchange testnet / MT5 demo (with `BROKER=paper` the Lab only sees simulated prices):
      profit factor ≥ 1.2, max drawdown ≤ 20%, ≥ 100 trades. (Necessary, not sufficient — backtests overfit.)
- [ ] History → Stats: demo results are **similar** to the backtest. Large differences = something is wrong.
- [ ] AI Coach shows no critical warnings you haven't understood.
- [ ] You can explain, in your own words, why the robot took its last 10 trades (Journal tab).

## B. Money

- [ ] The deposit is money you can afford to **lose completely**. Not borrowed, not needed for bills.
- [ ] Start small: **$10–$100**. Increase only after months of stable results, never after a loss.
- [ ] Broker supports **micro or cent lots** (≤ 0.01 lot) so small accounts can respect 0.2% risk.
- [ ] Risk per trade ≤ 1% (≤ 0.2% under $50). Max daily loss ≤ 5%. Martingale **off**.

## C. Security

- [ ] 2FA (authenticator app) is **enabled** in Settings, backup codes stored offline.
- [ ] Broker/exchange API key: **trade-only**, **withdrawals disabled**, **IP whitelist** = your server.
- [ ] `SECRET_KEY` is a fresh 64-hex random value; `.env` permissions `600`; `.env` is not in git.
- [ ] `ALLOW_REGISTRATION=false`, only your own account exists (Settings → Admin).
- [ ] The app is served over **HTTPS** if it is reachable from the internet.

## D. Operations

- [ ] Server is reliable (VPS, not a laptop that sleeps). For spot exchanges this matters most:
      stops are emulated and **do not exist while the server is down**.
- [ ] You tested the **kill switch** in demo (button and `KILL_SWITCH` file) and know how to re-arm.
- [ ] You know how to close positions directly in the broker's own app if this server is unreachable.
- [ ] `WARMUP_SECONDS=300` so the robot watches for 5 minutes after every restart.
- [ ] Backups of the database are configured ([deployment.md](deployment.md#backups)).
- [ ] A habit of checking the app at least twice a day (push/Telegram alerts are not built in yet).

## E. The switch

You do this yourself, on the server — the UI cannot and must not do it:

```bash
# 1. stop the robot (mode = off) in the UI
# 2. edit .env by hand:
#      DEMO_MODE=false
#      BROKER=...            (+ your trade-only keys, *_TESTNET=false)
# 3. restart
docker compose -f infra/docker-compose.yml --env-file .env up -d
# 4. log in, enter your 2FA code, check the REAL badge, balance and symbols
# 5. start in "signals" mode for a few days before "auto"
```

## F. Rollback

Any doubt → kill switch → set `DEMO_MODE=true` → restart. Being out of the market costs nothing.
