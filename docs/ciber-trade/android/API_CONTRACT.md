# Server bilan shartnoma

Asos: `apps/backend/app/api`, prefiks `/api/v1`. Kodda: `core/network/Endpoint.kt` (23 yo'l). Yo'llar, usullar va huquqlar
backend kodi bilan solishtirilgan (2026-12-23). JSON namunalari `ServerJsonTest`da.

| Kerak | Yo'l | Huquq |
|---|---|---|
| Kirish, yangilash, chiqish | `POST /auth/login`, `/auth/refresh`, `/auth/logout` | ochiq |
| Ikkinchi qadam | `POST /auth/2fa/verify` | kirgan |
| Profil | `GET`, `PATCH /auth/me` | kirgan |
| Bozorlar, narxlar, shamlar | `GET /market/symbols`, `/market/tickers`, `/market/candles` | ochiq |
| Narx manbasi: nomi, simulyatsiyami, ulanganmi, yangimi | `GET /market/source` | ochiq |
| Narx manbasi, xato matni bilan | `GET /bot/market` | kirgan |
| Tahlil | `GET /analysis/{symbol}` | kirgan |
| Strategiyalar, sinov | `GET /bot/strategies`, `POST /backtest`, `GET /backtest/{job_id}` | kirgan |
| Hisob va pozitsiyalar | `GET /bot/status`, `/trades`, `/journal` | kirgan |
| Risk | `GET /bot/risk`, `POST /bot/preview` (yubormaydi) | kirgan |
| Risk sozlamasi | `PUT /bot/config` | treyder va yangi 2FA |
| Broker ko'rsatmasi | `GET /bot/account-setup` | kirgan |
| Favqulodda to'xtatish | `POST /bot/kill` | treyder |
| Audit | `GET /admin/audit` | ega |

**Hozir ishlatiladi:** `GET /market/source`, `/market/symbols`, `/market/candles` (0.2, ADR-017). GitHub'da ilova shu uchtasini
haqiqiy serverdan o'qib ko'radi (`LiveServerTest`). Qolgan yo'llar kirish bilan birga ulanadi.

**Ataylab yo'q:** `POST /bot/order`, `POST /bot/mode`.

**Javob holatlari:** 401 → sessiya tugagan; tarmoq xatosi → internet yo'q; 5xx va tushunarsiz javob → server xatosi.
Pul va narxlar matn sifatida o'qiladi va `BigDecimal`ga o'tadi.

**Serverda hali yo'q, dizaynda bor:** kirish so'rovi va egasining tasdig'i; har narxda manba vaqti va kechikish belgisi;
tahlil tarixi; yangiliklar va iqtisodiy taqvim; kuzatuv ro'yxatini saqlash; bildirishnoma sozlamalari; qurilmalar ro'yxati.
