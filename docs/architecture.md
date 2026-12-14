# Architecture

The backend owns **all** financial logic. The frontend only displays state and sends commands; every
command is re-validated server-side.

## Components

```mermaid
flowchart LR
  subgraph Browser
    UI[React SPA<br/>glass terminal]
  end
  subgraph Edge
    NG[nginx<br/>static + reverse proxy]
  end
  subgraph Backend["Backend (one process)"]
    API[FastAPI REST /api/v1]
    WS[WebSocket /ws]
    ENG[TradingEngine loop]
    AN[Analysis<br/>pure functions]
    RO[RiskOfficer + Equity Guardian]
    EX[Execution<br/>trailing / breakeven / partials]
    J[Journal + audit]
    KS[(KILL_SWITCH file)]
  end
  BR[Broker adapter<br/>paper · ccxt · MT5]
  DB[(Postgres / SQLite)]
  R[(Redis pub/sub)]

  UI -- HTTPS --> NG --> API
  UI -- WSS --> NG --> WS
  API --> ENG
  ENG --> AN --> RO --> EX --> BR
  ENG --> J --> DB
  ENG -- events --> R --> WS
  ENG <--> KS
  BR -- ticks / candles / fills --> ENG
```

| Module | Path | Responsibility |
|---|---|---|
| core | `apps/backend/app/core` | settings (env only), structured logging, DB models, event bus, security (JWT, argon2, TOTP, Fernet) |
| brokers | `app/brokers` | `BrokerAdapter` interface; `paper` (simulator + paper account), `ccxt_adapter` (Binance/Bybit spot), `mt5`; retry + circuit breaker; optional `get_order_book` (paper returns a synthetic book flagged `simulated`) |
| market | `app/market` | price simulator for demo, instrument specs (tick size, contract size, typical spread) |
| analysis | `app/analysis` | indicators, candles, structure, SMC, levels, regime, confluence scoring, human explanations, strategies |
| risk | `app/risk` | `officer` (veto checks), `sizing`, `guardian`, `portfolio` (correlated risk), `kelly`, `of_ruin` |
| execution | `app/execution` | `engine` (the loop), `trailing`, `journal`, `killswitch` |
| backtest | `app/backtest` | event-driven backtester reusing the same analysis + risk code |
| services | `app/services` | stats, AI coach, forecasts game, key-value store |
| api | `app/api` | REST routers + WebSocket hub |

## Engine cycle (every `ENGINE_INTERVAL_SEC`)

```mermaid
sequenceDiagram
  participant E as Engine
  participant B as Broker
  participant G as Guardian
  participant A as Analysis
  participant R as RiskOfficer
  participant J as Journal
  E->>E: kill file present? → engage kill switch
  E->>B: account, positions, ticks
  E->>J: record closes (SL/TP/manual) → stats, guardian streaks
  E->>G: roll day/week, check loss limits
  E->>E: manage open robot positions (breakeven, partial, ATR trail)
  loop each symbol on a new closed candle
    E->>A: analyze(LTF + HTF candles)
    A-->>E: regime, levels, zones, signals (+ "why")
    alt mode = auto and not warming up
      E->>R: evaluate(proposal)
      R-->>E: approved? + every check with its result
      E->>J: risk_decision (approved or vetoed)
      E->>B: place order with SL/TP (only if approved)
    end
  end
  E-->>UI: publish tickers / account / positions / analysis / bot / notifications
```

## Decision pipeline

1. **Signal** — a strategy proposes entry/SL/TP with a confidence score. Signals below
   `MIN_CONFIDENCE` are shown but never traded.
2. **RiskOfficer** — runs ~13 independent checks (stop-loss, take-profit, R:R, guardian state,
   minimum real deposit, max positions, no stacking, spread, risk per trade, position size,
   free margin, conversion rate, correlated portfolio risk). **Any** failure vetoes the order;
   the full check list is journaled and shown in the UI.
3. **Execution** — the order goes to the broker with SL/TP attached. Manual orders use the same
   path (preview → checks → confirm).
4. **Management** — breakeven at `BREAKEVEN_AT_R`, partial close at `PARTIAL_CLOSE_AT_R`, ATR trailing.
5. **Journal** — every decision (signal, veto, order, close, mode change, kill switch) is stored as
   structured JSON; the History → Journal tab shows it.

## Real-time protocol (`/ws`)

1. Client connects and sends `{"type":"auth","token":"<access JWT>"}` as the first message
   (tokens are never put in URLs).
2. Server replies `hello`, then streams topics: `tickers`, `account`, `positions`, `bot`,
   `analysis`, `candle`, `notification(s)`, `veto`, `trade`, `heartbeat`.
3. Client may send `{"type":"subscribe","symbol":"EURUSD","tf":"15m"}` for live candles and
   `{"type":"ping","ts":…}` (answered with `pong`, used for the RTT indicator).
4. Origin is checked against `CORS_ORIGINS` / same host. The client reconnects with jittered
   exponential backoff and falls back to REST polling while disconnected.

## Scaling notes

- Run **one** backend process per trading account. Two engines would double every order.
  `--workers 1` and `replicas: 1` are deliberate.
- Redis pub/sub decouples event publishing from WebSocket fan-out (groundwork for separate API
  processes later). Today the API and the engine share one process, so do not add workers.
- The kill switch is a file in `DATA_DIR`, so it works even when the DB or Redis are down and
  survives restarts.

## On-device mode (Android app, DEMO only)

The APK can run the robot itself, without a server: "Run on this phone" on the connect screen.

```
 UI thread (React)                         Web worker
   lib/api.ts, lib/ws.ts                     Pyodide (CPython → WebAssembly)
   └─ lib/transport.ts ── device:// ──▶      └─ app/device.py: DeviceServer
        lib/device/client.ts  postMessage        ├─ raw ASGI calls into create_app()
                                                 ├─ WebSocket bridge (ws_open/send/close)
                                                 └─ SQLite on IDBFS (/data → IndexedDB)
```

- Same backend code, same Risk Officer / Equity Guardian / kill switch. `app/device.py` refuses to start
  unless `DEMO_MODE=true` and `BROKER=paper`; the secret key is generated on the phone (`/data/secret.key`).
- Pyodide has no threads: `asyncio.to_thread` / `anyio.to_thread.run_sync` run inline, and a plain
  `sqlite:///` URL selects the thread-free DB mode (sync SQLAlchemy behind an `AsyncSession`-like facade,
  `core/db.py`). CI runs the suite in that mode too (`TEST_DB_DRIVER=sqlite`).
- `/data` is synced to IndexedDB every 15 s and when the app goes to the background.
- The paper account (balance, positions, recent deals, last prices) is saved in the key-value table every
  10 s and on stop, and restored on start; the regenerated synthetic market is rebased onto the saved
  prices, so open positions continue without a jump. This also keeps the demo account across server restarts.
- The app signs in to its own robot with a random local password (`str.device.account` in localStorage);
  the 2FA/password/logout UI is hidden in this mode.
- The runtime is not in git: `npm run device-assets` downloads the pinned Pyodide release (sha256-checked),
  keeps only the packages the backend needs (~29 MB), adds pinned PyPI wheels and bundles `apps/backend/app`.
- Limits: runs only while the app is open (Android stops background WebViews); first start ≈10–40 s.
