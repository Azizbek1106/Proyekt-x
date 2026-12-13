# Broker setup

Choose the broker with `BROKER=` in `.env` and restart. Keys live **only** in `.env` on your server.
They are never sent to the browser, never logged and never needed by anyone helping you.

| `BROKER` | Markets | Status |
|---|---|---|
| `paper` (default) | Built-in simulator: EURUSD, GBPUSD, USDJPY, XAUUSD, BTCUSDT, ETHUSDT | ✅ Fully tested — use it to learn the app |
| `binance` / `bybit` | Spot via [ccxt](https://github.com/ccxt/ccxt) | ⚠️ Tested against a fake exchange, not yet against a live testnet — **verify on testnet yourself** |
| `mt5` | Any MetaTrader 5 broker (forex, metals, indices) | ⚠️ Windows only; **verify on a demo account yourself** |
| OANDA | — | Planned, not implemented |

## Paper (default)

Nothing to configure. `PAPER_START_BALANCE`, `PAPER_LEVERAGE` and `SIM_SPEED` control the account
and how fast simulated time passes. Prices are a random-walk simulation with regimes, spreads and
slippage — good for testing mechanics, **not** evidence that a strategy works on real markets.

## Binance / Bybit (spot)

1. Create a **testnet** account and API key first:
   Binance Spot Testnet (`testnet.binance.vision`) or Bybit Testnet (`testnet.bybit.com`).
2. Key permissions: **Read + Spot trade only**. Withdrawals **disabled**. Restrict to your server's IP.
3. In `.env`:
   ```ini
   BROKER=binance            # or bybit
   BINANCE_API_KEY=...       # you type these yourself
   BINANCE_API_SECRET=...
   BINANCE_TESTNET=true
   SYMBOLS=BTCUSDT,ETHUSDT
   ```
4. `pip install -e ".[brokers]"` (the Docker image already includes ccxt), restart, and check
   `GET /health` → `broker.connected: true`.

Important limitations of spot:

- **No shorting.** Sell signals are ignored for opening positions.
- **Stop-loss and take-profit are emulated by the engine** (it watches the price and closes the
  position). If the server is down, **no stop is active on the exchange**. Keep the server reliable,
  keep sizes tiny, and watch the heartbeat indicator.
- **Open spot positions are tracked in memory.** After a restart the robot no longer knows them: they
  are marked *orphaned* in History and you get a critical notification. Close or manage them on the
  exchange yourself — the robot will not.
- `DEMO_MODE=true` refuses to start unless `*_TESTNET=true`.

## MetaTrader 5

1. The `MetaTrader5` Python package only works on **Windows** with the MT5 terminal installed and
   logged in. Run the backend natively on that Windows machine (not in Docker).
2. Open a **demo** account with your broker first.
3. In `.env`:
   ```ini
   BROKER=mt5
   MT5_LOGIN=12345678
   MT5_PASSWORD=...          # you type it yourself
   MT5_SERVER=YourBroker-Demo
   SYMBOLS=EURUSD,GBPUSD,XAUUSD
   ```
4. `pip install -e ".[mt5,brokers]"`, start the terminal, start the backend.

Notes:

- Robot orders carry magic number `MT5_MAGIC`; positions you open by hand in the terminal are listed
  but never modified or closed by the robot (the kill switch included).
- SL/TP are sent with the order and live on the broker's server.
- Symbol names differ between brokers (`EURUSD`, `EURUSD.m`, `EURUSDm`…). Use your broker's exact names.
- For a $10 real account, choose a broker with **cent or micro accounts** (0.01 lot or smaller), or
  the robot will skip most trades because the minimum lot would exceed your risk limit.

## Before switching any broker to real money

Read [go-live-checklist.md](go-live-checklist.md). Every item, every time.
