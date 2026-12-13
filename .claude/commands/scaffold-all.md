---
description: Bootstrap the entire project in the correct order
argument-hint: "[phase-number optional]"
---

You are the lead engineer. Execute phases IN ORDER, stopping after each phase so I can review.
If an argument is given (`$ARGUMENTS`), start from that phase number.

Backend paths below (`app/...`) are relative to `apps/backend/`. Frontend lives in `apps/frontend/`.

Before each phase, run `git status` — if dirty, ask me to commit first.

## Phase 0 — Foundation
Create the repo layout from CLAUDE.md, plus:
- `apps/backend/pyproject.toml` with deps: fastapi, uvicorn[standard], pydantic-settings, sqlalchemy[asyncio], asyncpg, alembic, redis, httpx, python-binance, ccxt, pandas, numpy, pandas-ta, python-jose[cryptography], passlib[argon2], pyotp, pytest, pytest-asyncio, mypy, ruff
- `apps/frontend/package.json` with: react, react-dom, typescript, vite, zustand, @tanstack/react-query, lightweight-charts, three, @react-three/fiber, @react-three/drei, framer-motion, tailwindcss, react-i18next, lucide-react, zod
- `.env.example` with all required vars (NEVER .env)
- `infra/docker-compose.yml` (backend, frontend, postgres, redis)
- `README.md` with setup instructions in EN + UZ

## Phase 1 — Backend core
- `app/core/config.py` (pydantic-settings, reads .env)
- `app/core/logging.py` (structured JSON logger)
- `app/core/db.py` (async engine, sessionmaker)
- `app/core/events.py` (Redis pub/sub wrapper)
- `app/core/security.py` (JWT + password hashing + TOTP)
- Health endpoints: `/health`, `/ready`, `/live`

## Phase 2 — Broker abstraction
- `app/brokers/base.py` → `BrokerAdapter` ABC with methods:
  `connect, disconnect, account_info, get_balance, get_candles, get_ticker,
   place_order, modify_order, close_position, get_open_positions, get_history`
- `app/brokers/paper.py` → full in-memory paper broker (used for demo & tests)
- `app/brokers/mt5.py` → MetaTrader5 adapter (Windows guard)
- `app/brokers/binance.py` → python-binance adapter (testnet default)
- `app/brokers/ccxt_adapter.py` → bybit, oanda via ccxt
- `app/brokers/factory.py` → picks adapter from settings.BROKER

## Phase 3 — Analysis engine (pure functions)
- `app/analysis/indicators.py` — EMA, SMA, RSI, MACD, ATR, BB, Stoch, OBV
- `app/analysis/patterns.py` — double top/bottom, H&S, triangles, flags
- `app/analysis/candles.py` — doji, hammer, engulfing, pin, inside
- `app/analysis/levels.py` — S/R detection, volume clusters
- `app/analysis/smc.py` — order blocks, FVGs, liquidity sweeps (SMC skill)
- `app/analysis/regime.py` — trending / ranging / volatile classifier
- `app/analysis/confluence.py` — multi-TF + multi-signal scoring (0–100)
- `app/analysis/explain.py` — returns human-readable reason in uz/ru/en

## Phase 4 — Risk & execution
- `app/risk/sizing.py` — position size from risk%, ATR-based SL
- `app/risk/kelly.py` — Kelly fraction CAP at 0.25 (never full Kelly)
- `app/risk/guardian.py` — daily/weekly loss limits, cooldown, circuit breaker
- `app/risk/portfolio.py` — correlation matrix, exposure caps
- `app/risk/of_ruin.py` — Monte Carlo risk-of-ruin calculator
- `app/execution/engine.py` — orchestrates signal → risk → order
- `app/execution/trailing.py` — ATR trailing, breakeven, partials
- `app/execution/journal.py` — every decision logged

## Phase 5 — API routes
- `/api/v1/auth/*` — register, login, refresh, 2FA
- `/api/v1/market/*` — symbols, candles, ticker
- `/api/v1/analysis/*` — analyze, explain
- `/api/v1/trades/*` — list, stats, export CSV/PDF
- `/api/v1/bot/*` — start, pause, resume, kill-switch, settings
- `/api/v1/admin/*` — users, audit log, feature flags

## Phase 6 — Frontend shell
- Vite + TS + Tailwind + i18n (uz/ru/en) + Zustand + TanStack Query
- Layout: bottom tab bar (Dashboard, Chart, Bot, History, Settings)
- Glass component library: `GlassCard`, `GlassButton`, `GlassModal`, `GlassSlider`
- 3D background: `@react-three/fiber` particle field (lightweight)
- WebSocket client with auto-reconnect (exponential backoff + jitter)

## Phase 7 — Frontend features
- Dashboard: balance, equity, daily P&L, open positions, confidence ring
- Chart: lightweight-charts + custom theme + drawing tools + robot overlays
- Bot: strategy list, risk sliders, kill switch, live status
- History: 3D carousel of trades, filters, equity curve, heatmap calendar
- Analysis: robot signals + user's manual forecast + accuracy comparison
- Settings: language, theme, broker config (masked), 2FA, API keys

## Phase 8 — Workers
- `heartbeat.py` — every 30s writes liveness to Redis
- `reconciler.py` — sync local state with broker every 60s
- `news_filter.py` — pause trading around high-impact news (calendar API)
- `backtest_runner.py` — RQ/Celery job for strategy backtests

## Phase 9 — Tests
- pytest for analysis (fixtures from known patterns)
- pytest for risk (position sizing edge cases)
- pytest for execution with `PaperBroker`
- vitest for UI stores & i18n
- Playwright smoke: login → see chart → place demo order

## Phase 10 — Docs
- `/docs/architecture.md` (Mermaid diagrams)
- `/docs/broker-setup.md` (MT5 + Binance + Bybit, step by step)
- `/docs/risk-policy.md`
- `/docs/i18n.md`
- `/docs/go-live-checklist.md`

After each phase: print a summary, run tests, and WAIT for my confirmation.
