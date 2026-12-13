# Super Trading Robot — Project Memory

## 🎯 Mission
Build a production-grade, self-hosted algorithmic trading platform with:
- iOS-27-style "liquid glass" 3D UI (React Three Fiber, framer-motion)
- Real-time charts via TradingView Lightweight Charts
- Demo + Real trading modes (MT5, Binance, Bybit, OANDA via ccxt)
- Multi-language UI: Uzbek (lotin), Russian, English
- Autonomous analysis + execution + risk management
- Transparent trade journal with AI feedback ("AI Coach")

## ⚠️ NON-NEGOTIABLE SAFETY RULES (never break)
1. NEVER promise guaranteed profit in code, UI, or docs.
2. Default state = `DEMO_MODE=true`. Real mode requires 2FA + explicit user action.
3. Every order MUST have a stop-loss. Orders without SL are rejected by RiskOfficer.
4. Risk per trade ≤ 2% of equity (default 1%, for $10 accounts = 0.1%).
5. Max daily loss = 5% of day-start equity → auto-pause ("Equity Guardian").
6. NEVER use martingale, grid, or averaging-down without explicit user consent flag.
7. API keys live only in `.env`; NEVER hardcode, NEVER send to frontend, NEVER log.
8. Broker API keys MUST be trade-only (no withdrawal permission).
9. Min real deposit = $10 → micro-lots only, TP=2×SL minimum.
10. Kill switch must always work, even if the analysis engine hangs.

## 🧠 Core Architectural Principles
- **Backend (Python 3.11+, FastAPI + asyncio)** owns ALL financial logic.
- **Frontend (React 18 + TS + Vite)** is display-only + command sender.
- **Broker layer** is abstracted via `BrokerAdapter` interface (Strategy pattern).
- **Analysis engine** is pure functions — no side effects — easy to unit test.
- **Risk officer** is a gatekeeper: it can veto any trade from any strategy.
- **Event bus** (Redis Pub/Sub) connects: market data → analysis → risk → execution → UI.
- **Every decision is journaled** with structured JSON (why, when, confidence, source).

## 📁 Repository Layout (target)
Backend paths written as `app/...` in commands are relative to `apps/backend/`.

```text
apps/
  backend/
    app/
      core/        # config, logging, db, events, security
      brokers/     # base.py, paper.py, mt5.py, binance.py, ccxt_adapter.py, factory.py
      analysis/    # indicators.py, patterns.py, smc.py, regime.py, confluence.py, strategies/
      risk/        # sizing.py, guardian.py, portfolio.py, kelly.py, of_ruin.py
      execution/   # engine.py, trailing.py, journal.py
      api/         # routers: auth, market, analysis, trades, bot, admin
      workers/     # heartbeat, reconciler, news_filter, backtest runner
    tests/
    scripts/
  frontend/
    src/
      ui/          # glass components, 3D scene, chart wrappers
      features/    # dashboard, chart, bot, history, settings, analysis
      i18n/        # uz.json, ru.json, en.json
      lib/         # ws client, api client, stores
infra/             # docker-compose.yml, Dockerfiles, nginx
docs/
```

## 🎨 Design System (iOS 27 liquid glass)
- Backdrop blur 20–40px, saturation 180%, subtle chromatic aberration
- Border radius 16–24px, soft multi-layer shadows
- Font: SF Pro Display / Inter, tight tracking
- Accent gradient: violet→cyan (dark), white→silver (light)
- Motion: 300–400ms, cubic-bezier(0.25,0.1,0.25,1)
- Charts: background #0a0a0a, grid #1f2937, text #d1d5db, candles #26a69a/#ef5350
- Every card has depth tilt on hover (max 8°), spring physics

## 🧩 Active Claude Code Assets
- Slash commands in `.claude/commands/` — use them for repeatable tasks
- Subagents in `.claude/agents/` — specialized roles
- Skills in `.claude/skills/` — reusable algorithms (TA, risk, SMC)
- Hooks in `.claude/hooks/` — enforced safety

## 🔧 Tech choices (lock these)
- Backend: FastAPI, uvicorn, pydantic v2, SQLAlchemy 2, Alembic, asyncpg, redis, httpx
- Analysis: pandas, numpy, pandas-ta (fallback: manual formulas)
- Broker: MetaTrader5 (Windows), python-binance, ccxt
- Backtest: vectorbt or custom event-driven loop (no lookahead)
- Frontend: React, TS, Vite, Zustand, TanStack Query, lightweight-charts, three, @react-three/fiber, framer-motion, tailwindcss
- Auth: JWT (fastapi-users) + TOTP 2FA + WebAuthn (optional)
- Infra: Docker, Postgres 16, Redis 7, Nginx
- Tests: pytest, httpx.AsyncClient, vitest, Playwright

## 🚀 Definition of Done (per module)
- Unit tests pass (≥70% coverage on risk & execution)
- No secrets in code (`gitleaks` clean)
- Type-checked (`mypy --strict` on core, `tsc --noEmit`)
- Documented in `/docs/`
- Manually tested on DEMO account

## 🧭 How to work with me (the developer)
- Ask before inventing new dependencies.
- Always run `pytest -q` after backend changes.
- Never delete migration files.
- Keep commits small and semantic.
- When unsure about business logic (e.g., "should trailing stop fire before breakeven?"), ASK — don't guess.
- Prefer boring, readable code over clever code.
- If a spec here conflicts with a user instruction, user wins — but warn first.

## 🧪 Current Phase
Phase 1 — **MVP complete, demo only** (backend + frontend + Docker + docs). See `README.md` and `docs/`.
Android app = Capacitor 9 shell in `apps/frontend/android` (UI bundled, user enters server address);
APK is built only by `.github/workflows/android.yml` (no Android SDK in dev containers). Phone-only
server setup: `infra/install.sh` + `infra/docker-compose.lite.yml` (SQLite, Caddy HTTPS via sslip.io).

Commands: `make check` (ruff, mypy, pytest, tsc, vitest, build) · `make dev-backend` · `make dev-frontend` · `make up`.

Deviations from "Tech choices" (deliberate, keep unless the user decides otherwise):
- React **19** (not 18); TypeScript 5.9; Vite 8; Tailwind 4.
- Auth is a small custom JWT + refresh-rotation module (no fastapi-users); TOTP via pyotp.
- Indicators are manual pandas/numpy formulas (no pandas-ta); backtester is a custom event loop (no vectorbt).
- Schema is created with `create_all` on startup — **Alembic migrations not set up yet** (next step).
- Brokers: paper ✅, Binance/Bybit spot via ccxt (fake-exchange tested, needs testnet verification),
  MT5 (needs Windows verification). OANDA not implemented.

Next candidates: Alembic, Telegram alerts, exchange-native stop orders for spot, OANDA adapter,
Playwright tests in CI, WebAuthn.
