# CIBER TRADE (formerly Super Trading Robot) — Project Memory

## 🗺 Work plan (read first)
The user's "CIBER TRADE master prompt" (500 tasks = 20 modules × 25) is tracked in
`docs/ciber-trade/ROADMAP.md`; decisions (stack, no-fake-data, provenance, demo/real) in
`docs/ciber-trade/DECISIONS.md`. Work one task at a time, in order. After each task: update its
status and the log table at the bottom, run `python3 docs/ciber-trade/roadmap.py` (refreshes the
summary; `--check` runs in `make check`), run `make check`, commit. Never mark ✅ without code + a
test or a verified run. Reply to the user in Uzbek.

## 🎯 Mission
Build a production-grade, self-hosted algorithmic trading platform with:
- Dark glass trading-terminal UI: translucent layered panels, teal accent, 3D (extruded) candles drawn on canvas,
  light motion (framer-motion)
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
      ui/          # Card, controls, sheets, chart wrappers
      features/    # dashboard, chart, bot, history, settings, analysis
      i18n/        # uz.json, ru.json, en.json
      lib/         # ws client, api client, stores
infra/             # docker-compose.yml, Dockerfiles, nginx
docs/
```

## 🎨 Design System (dark glass terminal)
**Current rule (user, 2026-12-14, ADR-010):** keep screens simple, calm and unobtrusive (few buttons, big
legible numbers, main action in 1–2 taps, light effects only); put the complexity in the backend (it must
work on its own and explain itself briefly). The APK may grow up to 200 MB (CI enforces the budget).
When in doubt, choose the simpler UI.

History: original iOS-27 "liquid glass" → user asked for a calm solid design → user then sent three
concepts ("All-in-One Dark Glassmorphic 3D Terminal", "3D Spatial Candlestick Workspace", "Premium
Multi-Panel 3D Desktop Platform"). The **latest instruction wins**: dark glass terminal, but ergonomic —
minimal decoration, legible numbers, no clutter.
- Background `--bg` #090b10 (dark) / #eef1f5 (light) with `.app-bg`: two faint radial glows + a masked
  36px grid (`Backdrop` in `ui/Shell.tsx`). Panels float above it on the Z axis.
- Surfaces: `surface` (cards: translucent `--surface`, `backdrop-filter: blur(18px)`, hairline border,
  soft shadow) and `surface-raised` (sheets, toasts). `bg-sunken` for inset tiles/inputs.
- Tokens in `styles.css` as CSS variables (`--bg`, `--surface`, `--surface-2`, `--sunken`, `--fg`,
  `--fg-muted`, `--border`, `--hairline`, `--accent`, `--accent-solid`, `--accent-ink`, `--info`,
  `--glow-a`, `--glow-b`, `--chart-*`) for dark and light.
- Colours: accent teal #2dd4bf (dark) / #0d9488 (light); bull #10b981, bear #ef4444, gold/amber #f5b54a
  (volatility, EMA50, warnings). Bull/bear only for market direction and danger.
- Buttons: `btn-3d` utility (top sheen + inset highlight + coloured drop glow via `--btn-glow`) on
  primary / Buy / Sell / danger. `text-glow` only for the live price. No other glows.
- Radius: cards 16px (`rounded-2xl`), buttons/inputs 10–12px, badges 6px.
- Type: Inter / system UI, semibold headings, muted secondary text, `tabular` numbers everywhere.
- Motion: 150–250ms, `--ease-calm` cubic-bezier(0.2,0,0,1); fades, not bounces. Respect reduced motion.
- Charts: transparent background (the glass card shows through), grid rgba(255,255,255,.035), text
  #7d8696 / #5b6472; candles = `Candles3DSeries` (`features/chart/candles3d.ts`, a lightweight-charts
  custom series that extrudes each body with side/top faces; toggle "3D candles"); EMA21 #2dd4bf,
  EMA50 #f5b54a. **No three.js** — 3D is plain canvas.
- Chart page = terminal: watchlist with sparklines (xl) · chart card (price header, 24h stats tiles,
  range gauge, timeframes, layer chips) · order book + quick Buy/Sell + analysis/ticket tabs · bottom
  panel (open positions / recent trades). Phones: one column, order book is a tab.
- Order book comes from `GET /api/v1/market/orderbook`; the paper broker's book is synthetic and the UI
  MUST show the "Simulated" badge when `simulated=true`.
- Layout: desktop nav = text tabs in the header; phones = bottom tab bar.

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
- Frontend: React, TS, Vite, Zustand, TanStack Query, lightweight-charts, framer-motion, tailwindcss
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
APK is built only by `.github/workflows/android.yml` (no Android SDK in dev containers; signed with one
cached key so updates install over old versions). Phone-only server setup: `infra/install.sh` +
`infra/docker-compose.lite.yml` (SQLite, Caddy HTTPS via sslip.io).
On-device mode ("run on this phone", DEMO + paper only): the backend runs in a web worker via Pyodide
(`app/device.py`, `src/lib/device/`, `device://` URLs through `src/lib/transport.ts`); thread-free DB
mode for plain `sqlite:///` URLs (run tests with `TEST_DB_DRIVER=sqlite` too); runtime assets from
`npm run device-assets` (pinned Pyodide 314.0.8 + wheels, gitignored). Details: `docs/architecture.md`.

Commands: `make check` (ruff, mypy, pytest, tsc, vitest, build) · `make dev-backend` · `make dev-frontend` · `make up`.

Deviations from "Tech choices" (deliberate, keep unless the user decides otherwise):
- React **19** (not 18); TypeScript 5.9; Vite 8; Tailwind 4.
- No three / @react-three/fiber: 3D candles are a canvas custom series (`candles3d.ts`), not WebGL.
- Auth is a small custom JWT + refresh-rotation module (no fastapi-users); TOTP via pyotp.
- Indicators are manual pandas/numpy formulas (no pandas-ta); backtester is a custom event loop (no vectorbt).
- Schema is created with `create_all` on startup — **Alembic migrations not set up yet** (next step).
- Pyodide (WebAssembly CPython) is an extra runtime for the on-device demo mode only; the server stack is unchanged.
- The paper account persists across restarts (key-value table `paper_account`); the market simulator is
  rebased onto the saved prices.
- Brokers: paper ✅, Binance/Bybit spot via ccxt (fake-exchange tested, needs testnet verification),
  MT5 (needs Windows verification). OANDA not implemented.

Next candidates: Alembic, Telegram alerts, exchange-native stop orders for spot, OANDA adapter,
Playwright tests in CI, WebAuthn; terminal extras from the concepts not built yet: drawing tools
(trendline/Fibonacci), RSI/MACD sub-panes, volume profile.
