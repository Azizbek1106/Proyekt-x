# CIBER TRADE

_(formerly Super Trading Robot)_

Self-hosted, **demo-first, risk-first** algorithmic trading platform: a FastAPI trading engine with a
risk officer that can veto any order, and a dark glass trading-terminal web app (React + TradingView
Lightweight Charts with 3D candles, watchlist, order book; dark and light themes) in **Uzbek, Russian and English**.

> ⚠️ **No profit is guaranteed.** Trading leveraged products (forex, CFDs, crypto) can lose money fast,
> including more than you expect. This software is a tool for disciplined, risk-limited trading and
> learning — not a money machine. Backtests and demo results do not predict live results.
> Run it in **DEMO** for weeks before you even consider real money.

[O'zbekcha ↓](#ozbekcha)

---

## What's inside

| Area | Highlights |
|---|---|
| **Engine** | Async loop: market data → analysis → risk officer → execution → journal → UI (WebSocket). Warm-up period, heartbeat, graceful shutdown, broker retry/circuit-breaker. |
| **Analysis** | EMA/RSI/MACD/ATR/Bollinger/VWAP/OBV, candle patterns, market structure (BOS/CHoCH), liquidity sweeps, order blocks, FVG, premium/discount, S/R levels, regime detection, multi-timeframe confluence. Every signal comes with a plain-language **"why"** and a score breakdown. |
| **Strategies** | `trend_pullback`, `breakout_retest`, `range_reversion`, `smc_reversal` — each declares the regimes it suits. |
| **Risk** | Mandatory stop-loss, ≤2% risk/trade (hard cap), small-account mode (≤0.2%, micro-lots, TP ≥ 2×SL), daily/weekly loss limits, loss-streak throttle, correlated portfolio risk, spread & margin checks, no averaging-down/martingale, Kelly (¼, informational), risk of ruin. |
| **Equity Guardian** | Pauses the robot at −5% day, cools down at −10% week, halves risk after 3 losses, pauses after 5. |
| **Kill switch** | Hold-to-confirm button, API, or a file on disk. Closes robot positions within seconds, latches across restarts, never touches your manual trades. |
| **Terminal UI** | Watchlist with sparklines, 3D (extruded) candles, 24h high/low/range/volatility/volume, order book with depth bars (clearly marked *simulated* on the paper broker), quick Buy/Sell that opens a pre-filled ticket (SL still required), positions and recent trades panel. |
| **Modes** | `off` (analysis only), `signals` (alerts, you decide), `auto` (robot trades within the limits). |
| **History** | Trade list with filters, CSV export, notes/tags, calendar heat-map, R-multiple histogram, per-symbol/strategy/hour breakdowns, Monte-Carlo, decision journal. |
| **AI Coach** | Rule-based review of *your* trades: payoff asymmetry, holding losers, weak hours/symbols, revenge trading, over-trading… Honest when the sample is too small. |
| **Lab** | Backtester (no look-ahead, costs included) with a go-live gate; "You vs Robot" forecast game. |
| **Security** | Argon2 passwords, JWT + refresh rotation, TOTP 2FA (+ backup codes), 2FA step-up for real-money actions, roles, audit log, rate limits, CSP. Keys only in `.env`, never sent to the browser. |
| **Brokers** | `paper` (built-in simulator, default), Binance / Bybit spot via ccxt (testnet first), MetaTrader 5 (Windows). |

## Quick start (local, no Docker)

Requirements: Python ≥ 3.11, Node ≥ 20.19 (Node ≥ 24 only for the Android build).

```bash
cp .env.example .env            # edit it yourself; defaults = DEMO + paper broker

# backend
cd apps/backend
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev,brokers]"
uvicorn app.main:app --reload    # http://localhost:8000/docs

# frontend (second terminal)
cd apps/frontend
npm ci
npm run dev                      # http://localhost:5173 (proxies /api and /ws to :8000)
```

Register the first account in the UI — **the first user becomes admin**; later sign-ups are read-only
*viewers* until an admin promotes them (Settings → Admin). Then set `ALLOW_REGISTRATION=false`.

Single-process alternative: `npm run build` in `apps/frontend`, then the backend serves the SPA itself on :8000.

## Docker (Postgres + Redis + nginx)

```bash
cp .env.example .env
# in .env set: SECRET_KEY=$(openssl rand -hex 32)  POSTGRES_PASSWORD=$(openssl rand -hex 24)
docker compose -f infra/docker-compose.yml --env-file .env up -d --build
open http://localhost:8080
```

See [docs/deployment.md](docs/deployment.md) for TLS, backups, updates and the command-line kill switch.

## Android app (no computer needed)

The APK is built by GitHub Actions and published under **Releases → android-latest**. Two modes:

- **Run on this phone (DEMO only, no server):** the backend runs inside the app (Pyodide/WebAssembly in a web
  worker) on synthetic prices, while the app is open. Assets: `npm run device-assets` (CI does it).
- **Remote control for your server (24/7):** `sudo bash infra/install.sh` on a small cloud server (free HTTPS
  via `<ip>.sslip.io`), then enter its address in the app.

Step-by-step guide (Uzbek + English): [docs/android.md](docs/android.md).

## Tests & checks

```bash
make check        # or individually:
cd apps/backend  && ruff check . && mypy app && pytest -q
cd apps/frontend && npm run typecheck && npm test && npm run build
```

## Documentation

- [Architecture](docs/architecture.md) — components, data flow, decision pipeline
- [Risk policy](docs/risk-policy.md) — every rule the robot obeys, and why
- [Broker setup](docs/broker-setup.md) — paper, Binance/Bybit testnet, MT5
- [Go-live checklist](docs/go-live-checklist.md) — read **before** `DEMO_MODE=false`
- [Deployment](docs/deployment.md) — Docker, TLS, backups, operations
- [i18n](docs/i18n.md) — adding/translating languages
- [Android app](docs/android.md) — phone-only setup: cloud server + APK
- [CIBER TRADE roadmap](docs/ciber-trade/ROADMAP.md) — 500 tasks with honest status (Uzbek)
- [CIBER TRADE decisions](docs/ciber-trade/DECISIONS.md) — architecture decisions (Uzbek)
- [Native Android app](apps/android/README.md) — Kotlin + Compose foundation, sample data only, no trading

---

## O'zbekcha

**CIBER TRADE** (oldingi nomi Super Trading Robot) — o'z serveringizda ishlaydigan, **avval demo, avval risk** tamoyilidagi
avtomatik savdo platformasi. Backend (FastAPI) bozorni tahlil qiladi, har bir buyruqni **Risk
Officer** tekshiradi, frontend esa qorong'i "shisha" savdo terminali ko'rinishida
(3D shamlar, kuzatuv ro'yxati, buyurtmalar kitobi; qorong'i/yorug' mavzu) grafiklar, signallar va
statistikani ko'rsatadi. Tillar: **o'zbek (lotin), rus, ingliz**.

> ⚠️ **Foyda kafolatlanmaydi.** Forex, CFD va kriptovalyuta savdosi pul yo'qotishga olib kelishi
> mumkin. Bu dastur — intizomli, risk cheklangan savdo va o'rganish uchun vosita, "pul mashinasi"
> emas. Backtest va demo natijalari real natijani bashorat qilmaydi. Real pulga o'tishdan oldin
> kamida bir necha hafta **DEMO** rejimida sinang.

### Asosiy imkoniyatlar

- **Tahlil:** indikatorlar, sham patternlari, bozor strukturasi (BOS/CHoCH), likvidlik, order blok,
  FVG, qo'llab-quvvatlash/qarshilik darajalari, rejim aniqlash. Har bir signal oddiy tilda
  **"nima uchun"** izohi bilan keladi.
- **Rejimlar:** `off` — faqat tahlil; `signals` — signal beradi, qarorni siz qilasiz;
  `auto` — robot cheklovlar ichida o'zi savdo qiladi.
- **Risk:** har bir buyruqda stop-loss majburiy; bitta savdoga ≤2% (standart 1%); kichik hisobda
  (≤ $50) ≤0.2%, mikro-lot va TP ≥ 2×SL; kunlik −5% da robot to'xtaydi (Equity Guardian);
  martingeyl / to'r / o'rtachalashtirish taqiqlangan.
- **Kill switch:** bosib turiladigan tugma — robot pozitsiyalarini bir necha soniyada yopadi,
  qayta ishga tushganda ham saqlanadi, qo'lda ochilgan savdolaringizga tegmaydi.
- **Tarix va AI Coach:** savdolar ro'yxati, CSV eksport, kalendar, gistogramma, Monte-Karlo va
  savdolaringiz bo'yicha halol tavsiyalar.
- **Laboratoriya:** backtest (kelajakka qaramasdan, xarajatlar bilan) va "Siz vs Robot" o'yini.
- **Xavfsizlik:** 2FA (TOTP), real pul amallari uchun qayta 2FA, rollar, audit jurnali.

### Ishga tushirish

```bash
cp .env.example .env     # .env ni O'ZINGIZ tahrirlang — kalitlarni hech kimga bermang
docker compose -f infra/docker-compose.yml --env-file .env up -d --build
# brauzerda: http://localhost:8080
```

Docker'siz ishga tushirish yuqoridagi "Quick start" bo'limida.

### Kompyuter yo'qmi? Android ilova

Ilovada robotni **telefonning o'zida** ishga tushirish mumkin (serversiz, faqat DEMO, ilova ochiq
turganda). 24/7 ishlash uchun robot bulutli serverda turadi, ilova esa uning pulti — hammasini telefondan
sozlash mumkin: [docs/android.md](docs/android.md) — qadamma-qadam qo'llanma.

### Real pulga o'tish

Faqat [go-live checklist](docs/go-live-checklist.md) dagi barcha bandlar bajarilgandan keyin,
`.env` faylida `DEMO_MODE=false` ni **o'zingiz qo'lda** o'zgartirasiz. Birja kalitlari faqat
**savdo** ruxsatiga ega bo'lishi kerak (pul yechish — o'chirilgan, IP cheklovi — yoqilgan).
Kichik summadan ($10+) boshlang.

## License

Private project. All rights reserved by the owner.
