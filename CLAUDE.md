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

## 🎨 Design System
**Current rule (user, 2026-12-14, ADR-010):** keep screens simple, calm and unobtrusive (few buttons, big
legible numbers, main action in 1–2 taps, light effects only); put the complexity in the backend (it must
work on its own and explain itself briefly). The APK may grow up to 200 MB (CI enforces the budget).
When in doubt, choose the simpler UI.

**Look since 2026-12-14 ("CIBER TRADE AI"):** pure black background with a faint blue/violet aurora
(`.app-bg`), dark cards (`surface`, radius 22px), one brand gradient blue #3b82f6 → violet #8b5cf6
(`--grad`; utilities `bg-grad`, `bg-grad-soft`, `text-grad`, `border-grad`), accent #8b93ff. Primary
buttons, the active tab and the AI orb (`.ai-orb`, `AiOrb` in `features/ai/Orb.tsx`) use the gradient;
bull #10b981 / bear #ef4444 only for market direction and danger. Logo = `public/favicon.svg` (rising
line + sparkle); Android icons/splash are rendered from it.
- Navigation (5): Home · Chart · **AI** (raised gradient button in the centre of the phone dock) · History
  · Settings. There is **no separate "Robot" section** (user, 2026-12-14: "the AI is the trader"); `/bot`
  and `/lab` redirect to `/ai`. UI text says "AI", never "robot".
- Home: balance hero, AI trader card with one big button ("allow the AI to trade" → consent sheet),
  AI pick, positions, recent trades.
- Home voice card (user, 2026-12-22): `features/voice/` — gold orb + liquid-glass bar in the scoped theme
  `src/themes/oltin-obsidian.css` (`.oltin-obsidian`; the rest of the app keeps blue/violet). Say or type what to
  open: `command.ts` only maps text to a page, it never trades or changes the AI mode. Speech = the browser's Web
  Speech API (`Permissions-Policy: microphone=(self)`); without it the bar is typing only.
- AI page = **Flight Deck** (`features/ai/`, user spec 2026-12-14): `AiControl` card holds the live
  **autonomy slider** (0 analysis only = mode `off`, 1 with permission = `signals` + one-tap
  `ApproveTrade`, 2 autonomous = `auto`, only after the consent sheet), the **state + 3-agent pipeline**
  (Analysis → Risk → Execution, from `GET /bot/deck` / WS topic `deck`), the **Safe Mode banner** and
  the **emergency stop** (hold button). Settings collapsed inside (`settings.tsx`). Analysis tab:
  council decision with **strategy card** sheet, **live chart**, professional report
  (`app/analysis/report.py`), 15 agent tiles (6 shown), **audit log**, markets. Tabs "My analysis",
  "Backtest". Deck colours are semantic only: green fine, amber attention, red danger, grey idle.
- Backend deck: `app/execution/deck.py` — pure transition table (ADR-011), safe mode policy, audit.
- Chart: candles = `Candles3DSeries` (canvas, no three.js); EMA21 #8b93ff, EMA50 #f5b54a. One toolbar
  row: timeframes + "Ko'rinish" (3 presets in `features/chart/views.ts`: Toza / AI (default) / Pro; single
  layers folded inside the sheet) + full screen. OHLC legend top-left, "Hozirgi" button when scrolled
  back, only the nearest support below / resistance above, thin volume strip, price label in the last
  candle's colour. 24h stat tiles hidden on phones. The paper broker's order book is
  synthetic and the UI MUST show the "Simulated" badge when `simulated=true`.
- Type: Inter / system UI, `tabular` numbers. Motion 150–250ms, respect reduced motion.

## 🧩 Active Claude Code Assets
- Slash commands in `.claude/commands/` — use them for repeatable tasks
- Subagents in `.claude/agents/` — specialized roles
- Skills in `.claude/skills/` — reusable algorithms (TA, risk, SMC)
- Hooks in `.claude/hooks/` — enforced safety

## 🎼 Orchestration rule (user, 2026-12-18)
The main session is the **orchestrator** and runs on **Opus** (`"model": "opus"` in
`.claude/settings.json`; user, 2026-12-18): it plans, decides, reviews, runs `make check`, commits and
talks to the user. It delegates the legwork to two subagents:
- **`qidiruvchi`** (searcher, model `haiku`, read-only) — use first for any lookup that needs more than
  2–3 searches: "where is X", "who calls Y", "how does Z work". Returns `file:line` findings + a short summary.
- **`ijrochi`** (executor, model `sonnet`) — use for a clearly specified change: give it the exact files,
  the expected behaviour and how to verify (which tests). It edits and tests but never commits/pushes and
  never adds dependencies.
Flow: search (`qidiruvchi`, independent searches in parallel) → plan (orchestrator) → execute (`ijrochi`;
independent tasks in parallel, tasks touching the same files sequentially) → review the diff + `make check`
(orchestrator) → commit. Domain agents (`risk-officer`, `quant-analyst`, `broker-integrator`, `ui-designer`,
`security-auditor`) still own their areas: a change under `app/risk/` or `app/execution/` goes to
`risk-officer`, not `ijrochi`. Business-logic and safety decisions are never delegated — the orchestrator
asks the user. Trivial edits (one file, a few lines) the orchestrator may do itself.
Step-by-step procedure: skill `orkestratsiya` (`.claude/skills/orkestratsiya/SKILL.md`).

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
Prices: `MARKET_DATA=sim|binance` (`app/market/`): `binance` = real Binance spot prices over a direct
WebSocket (no key; `live.py` state, `binance.py` feed, `sockets.py` port with a `websockets` adapter and a
browser-WebSocket adapter for Pyodide). Stale > 10 s → no new orders + Safe Mode. Server default is still
`sim` (tests, offline); the phone defaults to `binance` (Settings → "Narxlar manbai" switches it).
On-device mode ("run on this phone", DEMO + paper only): the backend runs in a web worker via Pyodide
(`app/device.py`, `src/lib/device/`, `device://` URLs through `src/lib/transport.ts`); thread-free DB
mode for plain `sqlite:///` URLs (run tests with `TEST_DB_DRIVER=sqlite` too); runtime assets from
`npm run device-assets` (pinned Pyodide 314.0.8 + wheels, gitignored). Details: `docs/architecture.md`.

Native Android app (new, 2026-12-23, ADR-012 to ADR-017): `apps/android`, Kotlin + Compose, package `com.ciber.trade`,
beside the Capacitor app. v0.2: labelled sample data, or prices and candles read from the user's own server (ADR-017); no way to trade. Read `apps/android/README.md` and
`docs/ciber-trade/android/`. Rules: no order path in the app; money and prices in `BigDecimal`; every price goes through
`QuoteState`; sample data always labelled; every text in `values`, `values-uz`, `values-ru`; colours and sizes only from
`CiberTheme`; button voice never speaks a verdict, price or trade; a status in `FEATURE_MATRIX.md` needs its evidence.
Check: `cd apps/android && ./gradlew test :app:lintDebug :app:assembleDebug` (needs the Android SDK, else GitHub Actions).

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
- Market data: Binance via direct WebSockets is hand-written (no python-binance / ccxt for streams).
- Brokers: paper ✅; Binance spot over the WebSocket API (`binance_spot.py`, hand-written, no ccxt):
  stop-loss/take-profit held on the exchange (OCO / STOP_LOSS) right after the buy, sold at once if that
  fails; fake-exchange tested, needs testnet verification. Bybit spot via ccxt (stops watched by the app).
  MT5 (needs Windows verification). OANDA not implemented.
- Phone exchange keys (user-approved deviation from rule 7, ADR-006): Binance **testnet** keys only, kept
  in the Android Keystore (`capacitor-secure-storage-plugin`, `src/lib/vault.ts`), passed to the on-device
  backend at start, never logged/returned. The phone refuses real money (`device_mode_allowed`).

Next candidates: Alembic, Telegram alerts, Binance testnet run with real test keys, OANDA adapter,
Playwright tests in CI, WebAuthn; terminal extras from the concepts not built yet: drawing tools
(trendline/Fibonacci), RSI/MACD sub-panes, volume profile.
