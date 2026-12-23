# CIBER TRADE — 500 vazifalik reja va holat

Bu fayl — loyihaning yagona progress jurnali. Har bir vazifa tugagach shu yerda belgilanadi: qaysi fayl
o'zgardi, qaysi test o'tdi. Qarorlar: [DECISIONS.md](DECISIONS.md).

**Belgilar:**
- ✅ bajarildi — kod bor va avtomatik test yoki tekshirilgan sinov bor;
- 🟡 qisman;
- ⬜ hali yo'q;
- 🔒 sizdan kerak (kalit, akkaunt, qurilma yoki qaror);
- ⏸ keyingi versiyaga.

Bu ro'yxatda ✅ belgisi faqat haqiqatan ishlaydigan va tekshirilgan narsaga qo'yiladi. Loyiha hali **tayyor
emas**: eng katta bo'shliqlar pastda yozilgan.

<!-- SUMMARY:START -->
**Holat:** 279 / 500 bajarildi, 91 qisman, 108 qilinmagan, 17 sizga bog'liq, 5 keyinroq. (✅ bajarildi, 🟡 qisman, ⬜ yo'q, 🔒 sizdan kerak, ⏸ keyinroq)

| # | Modul | ✅ | 🟡 | ⬜ | 🔒 | ⏸ |
|---|---|---|---|---|---|---|
| 1 | Arxitektura va talablar | 15 | 4 | 6 | 0 | 0 |
| 2 | Android asosi (Capacitor; ADR-001) | 11 | 6 | 6 | 1 | 1 |
| 3 | Premium UI/UX | 14 | 2 | 9 | 0 | 0 |
| 4 | Autentifikatsiya va hisoblar | 17 | 3 | 5 | 0 | 0 |
| 5 | Ma'lumotlar bazasi | 14 | 3 | 8 | 0 | 0 |
| 6 | Market data (haqiqiy narxlar) | 9 | 4 | 11 | 1 | 0 |
| 7 | Grafik | 16 | 2 | 6 | 0 | 1 |
| 8 | Indikatorlar | 21 | 3 | 1 | 0 | 0 |
| 9 | AI tahlil dvigateli | 13 | 8 | 3 | 1 | 0 |
| 10 | Strategiyalar | 14 | 5 | 6 | 0 | 0 |
| 11 | Risk boshqaruvi | 21 | 1 | 3 | 0 | 0 |
| 12 | Demo savdo | 16 | 4 | 3 | 2 | 0 |
| 13 | Broker integratsiyalari | 6 | 8 | 7 | 4 | 0 |
| 14 | Real order bajarish | 12 | 9 | 3 | 1 | 0 |
| 15 | Avtonom robot | 20 | 3 | 0 | 1 | 1 |
| 16 | Savdo tarixi va tahlil | 15 | 7 | 3 | 0 | 0 |
| 17 | Qo'lda AI tahlil | 8 | 8 | 8 | 0 | 1 |
| 18 | Bildirishnomalar va tillar | 10 | 5 | 6 | 3 | 1 |
| 19 | Xavfsizlik va testlar | 15 | 1 | 7 | 2 | 0 |
| 20 | Deploy va production | 12 | 5 | 7 | 1 | 0 |
| | **Jami** | **279** | **91** | **108** | **17** | **5** |
<!-- SUMMARY:END -->

## Eng katta bo'shliqlar (halol)

1. **Haqiqiy market data yo'q** (6-modul). Paper rejim va telefondagi demo sintetik narxlarda ishlaydi. Bu
   ADR-004'ga zid va birinchi navbatda tuzatiladi.
2. **Brokerlar:**
   - Binance/Bybit (spot) adapteri soxta birjada sinalgan, testnet'da tekshirilmagan.
   - MT5 adapteri Windows'da tekshirilmagan.
   - Interactive Brokers va Exness yo'q.
3. **Ilova yopiq bo'lsa bildirishnoma yo'q** (push yoki Telegram) — 18-modul.
4. **24/7 server hali ishga tushirilmagan** — sizning Oracle akkauntingiz kerak (20.16).
5. **Yangi dizayn** (AMOLED, ko'k/binafsha, 5 bo'lim) hali qilinmagan — 3-modul.
6. **Order xavfsizligi:** eskirgan ma'lumot va bozor yopiqligi tekshiruvlari yo'q (11.17, 14.10, 14.11).
7. **Kichik hisob:** $10 hisobda 0.1% risk bilan robot deyarli savdo qilmaydi (ADR-007 jadvali). Bu himoya, xato emas.

## Ish tartibi

1. Har safar bitta vazifa, ro'yxat tartibida (bog'liqlik talab qilsa, sababi yoziladi).
2. Kod haqiqiy fayllarga yoziladi va test qilinadi (`make check`). Natija shu faylga yoziladi.
3. Bajarilmagan narsa bajarildi deb belgilanmaydi.
4. Kalit yoki akkaunt kerak bo'lsa, 🔒 bilan belgilanadi. Kalitlar chatga emas, serverdagi `.env`'ga yoziladi.

**▶ Keyingi vazifa: 1.11** — broker imkoniyatlari jadvali.

## Sizdan kerak bo'ladigan narsalar (vaqti kelganda)

| Nima | Qaysi vazifalar uchun | Izoh |
|---|---|---|
| 24/7 server (Oracle Cloud Always Free) | 15.22, 20.16 | Bank kartasi bilan tasdiqlash |
| Binance/Bybit **testnet** kalitlari | 12.14, 13.04, 13.06, 14.24 | Telefonda: Sozlamalar → "Binance testnet kalitlari" (Android Keystore). Serverda: `.env`'ga o'zingiz yozasiz. Chatga hech qachon yubormang |
| OANDA practice (demo) hisobi va tokeni | 6.04 | Forex, oltin, indekslar narxlari uchun; kripto uchun hech narsa kerak emas ([manbalar](market-data-sources.md)) |
| Firebase loyihasi (push) yoki Telegram bot tokeni | 18.05, 18.06 | Ikkalasi ham bepul |
| Windows kompyuter yoki Windows VPS | 13.09, 13.10 | MT5 Python API faqat Windows'da ishlaydi |
| Interactive Brokers akkaunti + IB Gateway | 13.11, 13.12 | IBKR paper hisobi bepul |
| Haqiqiy Android telefonda sinov | 2.17, 19.22 | Siz o'rnatib, natijani aytasiz |
| Real rejimga o'tish | 14.13 | Faqat o'zingiz: `.env`'da `DEMO_MODE=false`, 2FA |

---

## 1. Arxitektura va talablar

- ✅ **1.01** Mavjud loyihani tekshirish va farqlar tahlili — shu fayl
- ✅ **1.02** Stek qarori: Python backend + React/Capacitor Android saqlanadi — ADR-001
- ✅ **1.03** Nom CIBER TRADE (ilova, sarlavhalar, 2FA issuer; applicationId saqlanadi) — ADR-002
- ✅ **1.04** Platforma doirasi: faqat Android — ADR-003
- ✅ **1.05** Xavfsizlik qoidalari va ularning koddagi joyi — ADR-007
- ✅ **1.06** "Soxta ma'lumot yo'q" siyosati — ADR-004 (amalga oshirish: 6-, 12-modullar)
- ✅ **1.07** Narx provenance sxemasi (manba, vaqt, kechikish, holat) — ADR-005
- ✅ **1.08** Demo va Real ajratish qoidalari — ADR-006
- ✅ **1.09** LLM qarori: ixtiyoriy, savdo LLM'siz ishlaydi — ADR-009
- ✅ **1.10** Bepul market data manbalari jadvali: kripto, forex, oltin, indekslar, aksiyalar — [market-data-sources.md](market-data-sources.md)
- ⬜ **1.11** Broker imkoniyatlari jadvali: IBKR, Bybit, Binance, MT5, Exness (bozor, demo, min order, komissiya, order turlari)
- ⬜ **1.12** Bepul hosting, DB, Redis, monitoring jadvali: limitlar, uxlash, narx
- 🟡 **1.13** Fail-safe talablari: server uxlasa, ma'lumot eskirsa, broker uzilsa — Safe Mode (ADR-011): ma'lumot eskirsa / broker uzilsa / 3 xato ketma-ket; server uxlashi hali yo'q
- 🟡 **1.14** Order hayot sikli spetsifikatsiyasi (execution ID, timeout, noma'lum holat) — kodda qisman, hujjat yo'q
- ✅ **1.15** Risk limitlari va standart qiymatlar — `core/config.py`, CLAUDE.md
- 🟡 **1.16** Robot Stop va Kill switch siyosati hujjati — kodda bor (`mode=off`, `close_on_kill`)
- ⬜ **1.17** Bildirishnoma siyosati: qaysi hodisalar, takrorlanmaslik
- ⬜ **1.18** Navigatsiya spetsifikatsiyasi: 5 bo'lim + alohida Settings
- ✅ **1.19** Tillar: o'zbek, rus, ingliz
- 🟡 **1.20** Test strategiyasi hujjati — testlar bor, hujjat yo'q
- ✅ **1.21** Definition of Done — CLAUDE.md
- ✅ **1.22** Progress yuritish qoidasi — shu fayl
- ✅ **1.23** Sizdan kerak bo'ladigan narsalar ro'yxati — yuqorida
- ⬜ **1.24** Maqsadli arxitektura diagrammasi (market data adapterlari bilan)
- ⬜ **1.25** Bosqichlar va relizlar rejasi (v0.2, v0.3, …)

## 2. Android asosi (Capacitor; ADR-001)

- ✅ **2.01** Capacitor 9 Android loyihasi — `apps/frontend/android`
- ✅ **2.02** APK'ni GitHub Actions'da yig'ish — `.github/workflows/android.yml`
- 🟡 **2.03** Har buildda bitta imzo kaliti (yangilanish eskisining ustiga o'rnatiladi) — qilindi, telefonda tekshirilmagan
- ✅ **2.04** "android-latest" relizini avtomatik nashr qilish
- ✅ **2.05** Ikonkalar va splash
- ✅ **2.06** Status bar va tema — `lib/native.ts`
- ✅ **2.07** Android "orqaga" tugmasi — `lib/native.ts`
- ✅ **2.08** Serverga ulanish ekrani (manzil tekshiruvi, http ogohlantirishi)
- ✅ **2.09** Telefonda ishga tushirish (Pyodide, demo) — Chromium'da E2E sinovdan o'tgan
- 🟡 **2.10** Aloqa yo'q holati — banner bor, to'liq sinov yo'q
- ⬜ **2.11** Minimal Android/WebView versiyasi va moslik ro'yxati
- 🟡 **2.12** Release build — versionCode bor; release imzo yo'q (debug imzo)
- ✅ **2.13** APK hajmi ≤ 200 MB (ADR-010; hozir 27 MB) — CI tekshiruvi, build 5'da o'tdi
- ⬜ **2.14** Telefonda birinchi ishga tushishni tezlashtirish (brauzerda ~12 s)
- 🟡 **2.15** Ilova yopilganda robot to'xtashini foydalanuvchiga ko'rsatish — hujjatda bor, ilovada qisman
- ⬜ **2.16** Bildirishnomadan kerakli sahifani ochish (deep link)
- 🔒 **2.17** Haqiqiy telefonda sinov (Android 10–15)
- 🟡 **2.18** Ilova xatolarini serverga yuborish — `/errors` endpoint bor
- ⬜ **2.19** Android 13+ bildirishnoma ruxsati
- ✅ **2.20** Login ma'lumotlari Google backup'ga tushmaydi
- 🟡 **2.21** Turli ekran o'lchamlari — telefon tekshirilgan, planshet tekshirilmagan
- ⬜ **2.22** Yangi versiya chiqqanini ilovada ko'rsatish
- ⬜ **2.23** Muhim tugmalarda tebranish (haptic) javobi
- ✅ **2.24** Android qo'llanmasi — `docs/android.md`
- ⏸ **2.25** Flutter'ga o'tish — faqat siz tanlasangiz (ADR-001)

## 3. Premium UI/UX

Qoida (ADR-010): ekranlar oddiy, tinch va xalaqit bermaydigan; murakkablik backendda.

- ⬜ **3.01** Yangi dizayn tokenlari: AMOLED qora fon, ko'k/binafsha aksent
- ✅ **3.02** Pastki navigatsiya: Home, Chart, AI, History, Settings — Robot AI ichiga qo'shildi (siz so'radingiz, 2026-12-14)
- ✅ **3.03** Settings — alohida sahifa; o'zgardi: endi pastki menyuda (Robot bo'limi olib tashlangach)
- ✅ **3.04** Laboratoriyani AI bo'limiga ko'chirish — AI sahifasida "Sinov" (backtest) tabi
- ✅ **3.05** Home: balans va bugungi sof P&L — `BalanceHero`
- ✅ **3.06** Home: AI holati va Start/Stop 1–2 harakatda — bitta katta tugma + rozilik oynasi
- ✅ **3.07** DEMO/REAL belgisi har ekranda
- ⬜ **3.08** Home: kichik jonli grafik
- ✅ **3.09** Home: oxirgi savdolar — ochiq pozitsiyalar va yopilgan savdolar
- ✅ **3.10** Home: eng muhim AI imkoniyati — "AI tanlovi" kartasi
- ⬜ **3.11** Home'dagi ortiqcha statistikani kamaytirish
- 🟡 **3.12** Yengil glass effektlari — bor, yangi palitraga moslash kerak
- ✅ **3.13** Yengil 3D elementlar — 3D shamlar (canvas)
- ✅ **3.14** Animatsiyalar 150–250 ms, "reduced motion" hurmat qilinadi
- ✅ **3.15** Tipografika, tabular raqamlar
- ✅ **3.16** Skeleton, bo'sh va xato holatlari
- ⬜ **3.17** Kirish, ulanish va ishga tushish ekranlari yangi uslubda
- ⬜ **3.18** CIBER TRADE logotipi va ilova ikonkasi
- 🟡 **3.19** Kontrast va katta shrift (accessibility) tekshiruvi
- ✅ **3.20** Umumiy komponentlar: Card, Button, Sheet, Segmented
- ⬜ **3.21** Takroriy funksiya va tugmalar auditi
- ⬜ **3.22** Kichik ekran (360×640) sinovi
- ✅ **3.23** Sahifa o'tishida bo'sh ekran xatosi tuzatildi — `ui/Shell.tsx`
- ⬜ **3.24** Dizayn hujjatini yangilash (CLAUDE.md, `agents/ui-designer.md`)
- ⬜ **3.25** Skrinshot regressiya testlari (Playwright)

## 4. Autentifikatsiya va hisoblar

- ✅ **4.01** Ro'yxatdan o'tish va kirish (argon2)
- ✅ **4.02** JWT + refresh token rotatsiyasi
- ✅ **4.03** TOTP 2FA + zaxira kodlar
- ✅ **4.04** Real amallar uchun qayta 2FA (step-up)
- ✅ **4.05** Rate limiting (login, register, 2FA)
- ✅ **4.06** Ko'p xato urinishda hisobni vaqtincha bloklash
- ✅ **4.07** Rollar: admin / trader / viewer
- ✅ **4.08** Audit log
- ✅ **4.09** Barcha qurilmalardan chiqish
- ✅ **4.10** Parolni almashtirish
- ✅ **4.11** Ro'yxatdan o'tishni yopish (`robotctl lock`)
- ✅ **4.12** Telefon rejimida avtomatik lokal hisob
- ✅ **4.13** API kalitlar ilovaga hech qachon yuborilmaydi (server: `.env`; telefon: kalit telefonda kiritiladi va Keystore'da qoladi, hech qaysi endpoint qaytarmaydi)
- ⬜ **4.14** Serverda kalitlarni diskda shifrlash
- 🟡 **4.15** Demo (testnet) va Real kalitlarini alohida saqlash — telefonda testnet kalitlari alohida joyda (Android Keystore), real kalit telefonda saqlanmaydi; serverda hali yo'q
- ⬜ **4.16** Bir foydalanuvchiga bir nechta broker hisobi
- 🟡 **4.17** Faol seanslar ro'yxati va boshqaruvi — "hammasidan chiqish" bor, ro'yxat yo'q
- ⬜ **4.18** Ilovada PIN yoki biometrik qulf
- ⬜ **4.19** Parolni tiklash (admin yoki email orqali)
- ✅ **4.20** Profil tili va sozlamalari
- ✅ **4.21** Xato xabarlari tarjimasi
- ✅ **4.22** Auth testlari — `tests/api/test_api.py`
- ✅ **4.23** Admin: foydalanuvchilar va rollar
- 🟡 **4.24** Ma'lumotlarni eksport (CSV bor) va hisobni o'chirish (yo'q)
- ⬜ **4.25** Yangi qurilmadan kirish haqida xabar

## 5. Ma'lumotlar bazasi

- ✅ **5.01** SQLAlchemy 2 modellari
- ✅ **5.02** PostgreSQL (Docker)
- ✅ **5.03** SQLite (lite server va telefon)
- ✅ **5.04** Thread-free DB rejimi (Pyodide) — testlar ikki rejimda
- ⬜ **5.05** Alembic migratsiyalari
- ✅ **5.06** Savdolarda demo/real belgisi — `Trade.mode`
- 🟡 **5.07** Indekslar — bor, katta hajmda o'lchanmagan
- ✅ **5.08** Onlayn backup — `robotctl backup`
- ⬜ **5.09** Backup'dan tiklash tartibi va testi
- ✅ **5.10** Key-value saqlash (config, guardian, paper hisob)
- ✅ **5.11** Paper hisob qayta ishga tushganda saqlanadi — testlar bor
- ⬜ **5.12** Ma'lumot saqlash muddati (retention)
- ⬜ **5.13** Bepul boshqariladigan Postgres bilan moslik (tadqiqot 1.12)
- 🟡 **5.14** DB uzilganda xatti-harakat — health ko'rsatadi, sinov yo'q
- ✅ **5.15** Qarorlar jurnali
- ✅ **5.16** Audit jadvali
- ✅ **5.17** Prognozlar (forecasts) jadvali
- ⬜ **5.18** Market data keshi (shamlar)
- ⬜ **5.19** Broker hisoblari jadvali
- ⬜ **5.20** Order urinishlari jadvali (execution log)
- ✅ **5.21** DB testlari (aiosqlite va thread-free)
- ✅ **5.22** Telefonda IndexedDB sinxronlash (15 s + fonga o'tganda)
- ✅ **5.23** CSV eksport
- ⬜ **5.24** DB sxemasi hujjati
- 🟡 **5.25** Ishga tushishda ma'lumot yaxlitligi — reconcile bor

## 6. Market data (haqiqiy narxlar)

- 🟡 **6.01** Market data adapter interfeysi (narx + provenance, ADR-005) — `app/market/base.py` (`Market`), manba/vaqt/yangilik holati bor; `latency_ms` hali yo'q
- ✅ **6.02** Kripto: Binance ochiq WebSocket (kalitsiz) — `app/market/binance.py`; soxta server bilan sinov (`tests/market/test_binance_feed.py`)
- ⬜ **6.03** Kripto: Bybit ochiq API (zaxira manba)
- 🔒 **6.04** Forex va oltin: OANDA practice oqimi (demo hisob va token kerak); zaxira — MT5 demo yoki IBKR paper
- ⬜ **6.05** Indekslar: OANDA practice CFD; manba bo'lmasa "mavjud emas" deb ko'rsatiladi
- ⬜ **6.06** Aksiyalar: Alpaca IEX (bepul akkaunt); IEX bozorning bir qismi ekani belgilanadi
- ⬜ **6.07** Har narxda: manba, vaqt, kechikish, instrument, bozor holati
- ⬜ **6.08** Bozor holati: ochiq/yopiq, dam olish kunlari, sessiyalar
- ✅ **6.09** Eskirgan ma'lumot detektori — kripto 10 s (ADR-005), Safe Mode'ga ulangan; testlar bor
- ✅ **6.10** Ekranda "kechikkan" va "mavjud emas" belgilari — AI kartasidagi narx qatori, Sozlamalar → Narxlar manbai
- ⬜ **6.11** Bepul limitlarni hisobga olish (rate limit)
- ✅ **6.12** WebSocket uzilsa qayta ulanish (backoff 1→60 s) — test + qo'lda sinov (server o'chirildi/yoqildi, Safe Mode o'zi tiklandi)
- ✅ **6.13** Tarixiy shamlarni yuklash — WebSocket API `klines`, har vaqt oralig'i uchun 1000 ta
- ✅ **6.14** Shamlarni yig'ish 1m → 5m…1d — jonli oqimda ham (hajm ikki marta sanalmaydi, test bor)
- ⬜ **6.15** Simulyatorni faqat testlarga cheklash
- ✅ **6.16** Telefon rejimida haqiqiy narxlar — brauzerning WebSocket'i (Pyodide); Pages nusxasida soxta serverga yo'naltirib sinaldi
- 🟡 **6.17** Instrument spetsifikatsiyalari — statik `specs.py`, brokerdan olinmaydi
- 🟡 **6.18** Spread va komissiya ma'lumotlari
- ✅ **6.19** Order book — jonli rejimda Binance'ning haqiqiy 10 darajasi; simulyatorda sintetik va belgili
- ⬜ **6.20** Bir nechta manba: ustuvorlik va zaxira
- ⬜ **6.21** Vaqt sinxronizatsiyasi (manba va server)
- ⬜ **6.22** Yozib olingan ma'lumotlar bilan testlar
- ✅ **6.23** Sozlamalar → "Narxlar manbai" kartasi (telefonda tanlanadi, serverda `.env`)
- 🟡 **6.24** Manba holati monitoringi — ulanish, yangilik, xato `GET /bot/market`; tarix/grafik yo'q
- ⬜ **6.25** Hujjat: manbalar, limitlar, kechikishlar

## 7. Grafik

- ✅ **7.01** lightweight-charts (Apache-2.0) — TradingView kodi ko'chirilmagan
- ✅ **7.02** Candlestick
- ✅ **7.03** 3D shamlar (canvas custom series)
- ⬜ **7.04** Line chart rejimi
- ✅ **7.05** Zoom va pan (sensorli)
- ✅ **7.06** Timeframelar 1m–1d
- ✅ **7.07** Volume
- ✅ **7.08** EMA21/EMA50 va Bollinger overlay
- ✅ **7.09** Support/Resistance darajalari
- ⬜ **7.10** Trendline chizish
- ✅ **7.11** Kirish markerlari
- ✅ **7.12** SL/TP chiziqlari
- ✅ **7.13** AI signal markerlari
- ✅ **7.14** Jonli narx
- ✅ **7.15** SMC: FVG, BOS, CHoCH
- ⬜ **7.16** RSI/MACD pastki panellari
- ⬜ **7.17** Grafikda SL/TP'ni sudrab belgilash
- ✅ **7.18** Crosshair va OHLC ko'rsatkichi — chap yuqorida O/H/L/C va o'zgarish (barmoq ostidagi sham, aks holda oxirgisi)
- ✅ **7.19** Telefon ekraniga moslashuv
- 🟡 **7.20** Tezlik — 600 sham silliq ishlaydi, o'lchov yo'q
- ⬜ **7.21** Grafikda manba va kechikish belgisi
- 🟡 **7.22** Grafik sozlamalarini eslab qolish
- ⬜ **7.23** Fibonacci
- ✅ **7.24** Grafik testlari — `indicators.test.ts`, `terminal.test.ts`
- ⏸ **7.25** Grafikni rasm qilib ulashish

## 8. Indikatorlar

- ✅ **8.01** SMA
- ✅ **8.02** EMA
- ✅ **8.03** RSI
- ✅ **8.04** MACD
- ✅ **8.05** ATR
- ✅ **8.06** Bollinger Bands
- ✅ **8.07** Stochastic
- ✅ **8.08** ADX
- ✅ **8.09** VWAP
- ✅ **8.10** Volume va OBV
- ✅ **8.11** Indikator testlari — `tests/analysis/test_indicators.py`
- ✅ **8.12** Frontend indikatorlari testlari
- ⬜ **8.13** Bir-birini takrorlaydigan indikatorlarni guruhlash (bir oila bitta ovoz)
- ✅ **8.14** Bir nechta timeframe bo'yicha hisoblash
- ✅ **8.15** Volatillik rejimi — `regime.py`
- ✅ **8.16** Trend kuchi (ADX)
- ✅ **8.17** Momentum
- 🟡 **8.18** Volume tahlili (nisbiy hajm)
- ✅ **8.19** Bozor strukturasi (HH/HL, BOS) — `structure.py`
- ✅ **8.20** Support/Resistance — `levels.py`
- ✅ **8.21** Sham patternlari — `patterns.py`
- ✅ **8.22** SMC: order block, FVG, likvidlik — `smc.py`
- 🟡 **8.23** Kelajakka qaramaslik (lookahead) testi — backtestda bor, indikatorlar uchun alohida yo'q
- 🟡 **8.24** Hisoblash tezligi — o'lchanmagan
- ✅ **8.25** Indikator formulalari hujjati — `.claude/skills/technical-analysis`

## 9. AI tahlil dvigateli

- ✅ **9.01** Bir nechta timeframe tahlili
- ✅ **9.02** Rejim aniqlash: trend / range / volatile
- ✅ **9.03** Confluence baholash
- ✅ **9.04** BUY / SELL / WAIT qarori
- ✅ **9.05** Entry, SL, TP hisoblash
- ✅ **9.06** Risk/Reward baholash
- 🟡 **9.07** Ishonchlilik va uning qanday baholangani — ball bor, tarkibi ekranda to'liq emas
- ✅ **9.08** Qaror sabablari 3 tilda — `explain.py`
- 🟡 **9.09** Ishlatilgan indikatorlar ro'yxati
- ⬜ **9.10** Ma'lumot manbasi va tahlil vaqtini ko'rsatish
- 🟡 **9.11** Xavflar va bekor bo'lish shartlari
- 🟡 **9.12** Ma'lumot yetarli bo'lmasa WAIT — qisman
- ✅ **9.13** Barcha instrumentlar skaneri
- ⬜ **9.14** Yangiliklar filtri
- 🟡 **9.15** Spread va komissiyani qarorda hisobga olish
- ⬜ **9.16** Signal sifati statistikasi (tarixiy)
- 🔒 **9.17** LLM izohi (ixtiyoriy, kalit kerak) — ADR-009
- ✅ **9.18** LLM'siz to'liq ishlash
- ✅ **9.19** AI API endpointlari
- 🟡 **9.20** AI bo'limi ekrani
- ✅ **9.21** Tahlil testlari
- ✅ **9.22** Deterministik natija (sof funksiyalar)
- 🟡 **9.23** Tahlil tezligi va keshi
- ✅ **9.24** Korrelyatsiya filtri — `risk/portfolio.py`
- 🟡 **9.25** AI hujjati

## 10. Strategiyalar

- ✅ **10.01** Strategiya interfeysi
- ✅ **10.02** Trend pullback
- ✅ **10.03** Breakout retest
- ✅ **10.04** Range reversion
- ✅ **10.05** SMC reversal
- 🟡 **10.06** Bozor rejimiga qarab strategiya tanlash
- ✅ **10.07** Strategiyalarni yoqish va o'chirish
- 🟡 **10.08** Strategiya parametrlari
- ✅ **10.09** Backtest dvigateli (lookahead'siz)
- ✅ **10.10** Backtestda slippage va komissiya
- ✅ **10.11** Backtest API va ekrani
- ⬜ **10.12** Walk-forward / out-of-sample sinov
- ⬜ **10.13** Haqiqiy tarixiy ma'lumotda backtest (6-modulga bog'liq)
- 🟡 **10.14** Strategiya samaradorligi hisobotlari
- ✅ **10.15** Martingale va grid taqiqlangan
- ⬜ **10.16** Yangi strategiya avval test va demo bosqichidan o'tishi
- ⬜ **10.17** Strategiya versiyalari
- ✅ **10.18** Risk of ruin — `risk/of_ruin.py`
- ✅ **10.19** Cheklangan Kelly — `risk/kelly.py`
- ✅ **10.20** Strategiya testlari
- 🟡 **10.21** Backtest va real natijalarni alohida ko'rsatish
- ⬜ **10.22** Parametrlarni haddan tashqari moslashtirishdan himoya (overfitting)
- 🟡 **10.23** Strategiya hujjati
- ⬜ **10.24** Forex sessiya filtrlari
- ✅ **10.25** Strategiya tanlash ekrani

## 11. Risk boshqaruvi

- ✅ **11.01** Risk Officer: har qanday savdoga veto
- ✅ **11.02** Majburiy stop-loss
- ✅ **11.03** Bitim riski ≤ 2% (standart 1%); $50 dan kichik hisobda 0.1% (siz tasdiqladingiz, ADR-007) — `test_small_account_*`
- ✅ **11.04** Minimal R:R (real kichik hisobda TP ≥ 2×SL)
- ✅ **11.05** Kunlik zarar 5% → avtomatik pauza
- ✅ **11.06** Haftalik zarar limiti
- ⬜ **11.07** Umumiy maksimal drawdown limiti
- ✅ **11.08** Maksimal ochiq risk (portfel)
- ✅ **11.09** Maksimal ochiq pozitsiyalar
- ✅ **11.10** Ketma-ket zararlardan himoya
- ✅ **11.11** Spread filtri
- ✅ **11.12** Margin tekshiruvi
- ✅ **11.13** Pozitsiya hajmi (pip qiymati, kontrakt)
- ✅ **11.14** Korrelyatsiya
- ✅ **11.15** Kill switch (fayl, DB/Redis'siz ishlaydi)
- ✅ **11.16** Kill switch: pozitsiyalarni yopish yoki qoldirish sozlamasi
- ⬜ **11.17** Eskirgan ma'lumotda order yo'q
- 🟡 **11.18** Broker uzilsa savdo to'xtaydi — circuit breaker bor, to'liq sinov yo'q
- ✅ **11.19** Trailing stop, breakeven, qisman yopish
- ✅ **11.20** Minimal real depozit $10
- ⬜ **11.21** "What-if" risk simulyatori
- ✅ **11.22** Risk sozlamalari ekrani
- ✅ **11.23** Qattiq chegara (≤2%) sozlamadan oshirib bo'lmaydi
- ✅ **11.24** Risk testlari (risk va execution qamrovi ≥70%)
- ✅ **11.25** Risk hujjati

## 12. Demo savdo

- ✅ **12.01** Paper broker: fill, slippage, komissiya, margin
- ✅ **12.02** Virtual balans
- ✅ **12.03** Paper hisob qayta ishga tushganda saqlanadi
- ✅ **12.04** Paper broker haqiqiy narxlarda — eskirgan narxda order ochilmaydi (`stale_price`), alohida virtual hisob
- ✅ **12.05** Sintetik narxlarni ekranda "SIMULYATSIYA" deb belgilash; haqiqiysi "HAQIQIY NARX"
- ✅ **12.06** Demo natijalari alohida saqlanadi (`Trade.mode`)
- 🟡 **12.07** Demo balansni qayta boshlash — telefonda bor, serverda yo'q
- ⬜ **12.08** Demo boshlang'ich balansini tanlash ($10–$10 000)
- ✅ **12.09** Telefonda demo (Pyodide)
- ✅ **12.10** Telefondagi demo haqiqiy narxlarda (standart; simulyator — tanlov bilan)
- ✅ **12.11** Demo va Real chalkashmaydi (DEMO belgisi)
- ✅ **12.12** Demo order testlari
- ✅ **12.13** Takroriy order testi (paper)
- 🔒 **12.14** Birja testnet'ida demo (Binance/Bybit) — Binance telefondan ham (WebSocket API, stop birjada); soxta birjada sinalgan, haqiqiy testnet kalitlari bilan sinov kerak
- 🔒 **12.15** MT5 demo hisob — Windows kerak
- ⬜ **12.16** Exness demo (MT5 orqali)
- ✅ **12.17** Demo savdo hisobotlari
- ✅ **12.18** Demo natija real foyda sifatida ko'rsatilmaydi
- 🟡 **12.19** Demo uchun spread va komissiya modeli — statik
- ⬜ **12.20** Bozor yopiq bo'lsa demo order ochilmaydi
- ✅ **12.21** Demo'dan Real'ga o'tish tekshiruv ro'yxati — `docs/go-live-checklist.md`
- 🟡 **12.22** "Kamida 2 hafta demo" talabini ko'rsatish
- ✅ **12.23** Paper engine end-to-end testlari
- 🟡 **12.24** Telefon rejimi E2E (Playwright) — qo'lda bajarilgan, CI'da yo'q
- ✅ **12.25** Demo hujjati

## 13. Broker integratsiyalari

- ✅ **13.01** `BrokerAdapter` interfeysi
- 🟡 **13.02** Interfeysni kengaytirish: ochiq orderlar, bekor qilish, ulanish holati, instrumentlar
- 🟡 **13.03** Binance spot — WebSocket API adapteri (`binance_spot.py`, telefonda ham ishlaydi) va eski ccxt adapteri; soxta birjada sinalgan
- 🔒 **13.04** Binance testnet sinovi
- 🟡 **13.05** Bybit spot (ccxt) — soxta birjada sinalgan
- 🔒 **13.06** Bybit testnet sinovi
- ⬜ **13.07** Bybit/Binance futures (SL/TP birjaning o'zida)
- 🟡 **13.08** MetaTrader 5 adapteri — yozilgan, Windows'da sinalmagan
- 🔒 **13.09** MT5'ni Windows'da sinash
- ⬜ **13.10** Exness (MT5 orqali; alohida ochiq API yo'q — 1.11'da tasdiqlanadi)
- ⬜ **13.11** Interactive Brokers adapteri
- 🔒 **13.12** IBKR paper hisobida sinov
- ⬜ **13.13** Har broker uchun: min order, komissiya, order turlari (1.11 asosida)
- ⬜ **13.14** Broker imkoniyat bayroqlari (qaysi bozor, qaysi order turi)
- ✅ **13.15** Circuit breaker va qayta urinish siyosati — `brokers/resilience.py`
- ✅ **13.16** Ishga tushishda reconcile
- 🟡 **13.17** Davriy reconcile
- ⬜ **13.18** Kalitda pul yechish ruxsati borligini API orqali tekshirish va rad etish
- 🟡 **13.19** Broker uzilishini aniqlash va xabar berish
- 🟡 **13.20** Broker vaqti farqi (clock skew)
- ✅ **13.21** Birja rate limiti (`enableRateLimit`)
- ✅ **13.22** Broker testlari (soxta birja) — `tests/brokers/test_ccxt_adapter.py`
- ⬜ **13.23** Broker tanlash ekrani (Sozlamalar)
- ✅ **13.24** Broker ulanish holati ekranda
- 🟡 **13.25** Har broker uchun sozlash hujjati

## 14. Real order bajarish

- ✅ **14.01** Unique execution ID (`client_order_id`)
- ✅ **14.02** Bitta signal = bitta order (takror yo'q)
- ✅ **14.03** Timeout bo'lsa ko'r-ko'rona qayta yubormaslik
- 🟡 **14.04** Holat noma'lum bo'lsa brokerdagi orderlarni tekshirish
- 🟡 **14.05** Yuborilgandan keyin haqiqiy statusni tekshirish
- 🟡 **14.06** Qisman bajarilish (partial fill)
- 🟡 **14.07** Slippage hisobi va limiti
- ✅ **14.08** Komissiya hisobi
- ✅ **14.09** Minimal order va lot qadami
- ⬜ **14.10** Order oldidan yagona tekshiruv: ma'lumot yoshi, broker ulanishi, bozor ochiqligi
- ⬜ **14.11** Bozor yopiq bo'lsa order yo'q
- 🟡 **14.12** Birja tomonida SL (spot uchun OCO yoki futures) — Binance spot: OCO yoki STOP_LOSS darhol qo'yiladi, qo'yilmasa pozitsiya sotiladi; Bybit hali ilova ichida
- ✅ **14.13** Real rejim: 2FA + `.env`'ni qo'lda o'zgartirish
- ✅ **14.14** Real orderlar audit logda
- 🟡 **14.15** Har bir urinish jurnali
- 🟡 **14.16** Orderni o'zgartirish va bekor qilish
- ✅ **14.17** Pozitsiyani qo'lda yopish
- ✅ **14.18** Kill switch pozitsiyalarni yopadi (sozlamaga ko'ra)
- ✅ **14.19** Bajarilish kechikishini o'lchash
- ✅ **14.20** Real va demo hisobi ekranda ajratilgan
- ✅ **14.21** Real kichik hisob ($10) qoidalari
- 🟡 **14.22** Execution testlari (timeout, takror)
- ⬜ **14.23** Aloqa uzilib tiklanish testi
- 🔒 **14.24** Testnet'da to'liq sinov
- 🟡 **14.25** Execution hujjati

## 15. Avtonom robot

- ✅ **15.01** Engine sikli
- ✅ **15.02** Start/Stop: off / faqat signallar / avto-savdo
- ✅ **15.03** Emergency Kill Switch
- ✅ **15.04** Avtomatik tahlil
- ✅ **15.05** Avtomatik kirish
- ✅ **15.06** Avtomatik chiqish (SL, TP, trailing)
- ✅ **15.07** Ochiq pozitsiyalarni kuzatish
- ✅ **15.08** Risk monitoringi
- ✅ **15.09** Isinish davri (warmup)
- ✅ **15.10** Stop yangi orderlarni darhol bloklaydi
- 🟡 **15.11** Stop'da ochiq pozitsiyalar siyosati — kill uchun bor, oddiy Stop uchun sozlama yo'q
- 🟡 **15.12** Heartbeat va watchdog — heartbeat bor
- ✅ **15.13** Engine qotib qolsa ham kill switch ishlaydi
- ✅ **15.14** Backend yo'q bo'lsa "ishlayapti" deb ko'rsatilmaydi
- ✅ **15.15** Qayta ishga tushganda tiklanish
- ✅ **15.16** Robot holati WebSocket orqali
- ✅ **15.17** Robot sozlamalari ekrani
- 🟡 **15.18** Robot ishlash vaqti statistikasi
- ⏸ **15.19** Bir nechta broker hisobini parallel boshqarish
- ✅ **15.20** Robot jurnali ekranda
- ✅ **15.21** Robot testlari
- 🔒 **15.22** 24/7 serverda (Oracle) sinov
- ✅ **15.23** Telefon rejimida robot (ilova ochiq paytda)
- ✅ **15.24** Ilova yopilsa robot to'xtashi haqida ogohlantirish
- ✅ **15.25** Robot hujjati

## 16. Savdo tarixi va tahlil

- ✅ **16.01** Savdolar tarixi
- ✅ **16.02** Umumiy va sof P&L
- 🟡 **16.03** Kunlik, haftalik, oylik P&L
- ✅ **16.04** Win rate
- ✅ **16.05** O'rtacha foyda va zarar
- ✅ **16.06** Maksimal drawdown
- ✅ **16.07** Komissiyalar
- ✅ **16.08** Yakunlangan savdolar soni
- ✅ **16.09** Equity curve
- 🟡 **16.10** Filtr: sana — statistikada davr bor, savdolar ro'yxatida yo'q
- ✅ **16.11** Filtr: aktiv
- 🟡 **16.12** Filtr: strategiya — strategiya bo'yicha jadval bor, filtr yo'q
- ⬜ **16.13** Filtr: broker
- ⬜ **16.14** Filtr: Demo / Real
- ✅ **16.15** CSV eksport
- ✅ **16.16** Savdo tafsilotlari oynasi
- 🟡 **16.17** Hisob-kitobni broker tarixi bilan solishtirish
- ✅ **16.18** Profit factor va expectancy
- 🟡 **16.19** Strategiya bo'yicha natijalar
- ✅ **16.20** Analytics testlari
- ✅ **16.21** Bo'sh holatlar
- 🟡 **16.22** Katta tarixda tezlik (sahifalash)
- ✅ **16.23** Hisobot tarjimalari
- ⬜ **16.24** Trade replay
- 🟡 **16.25** Analytics hujjati

## 17. Qo'lda AI tahlil

- ✅ **17.01** Foydalanuvchi g'oyasi: BUY/SELL, entry, SL, TP
- 🟡 **17.02** G'oyani Risk Officer orqali oldindan tekshirish — order oynasida bor (`/preview`), g'oya formasida yo'q
- 🟡 **17.03** AI javobi: ma'qul / rad / o'zgartirish / WAIT
- 🟡 **17.04** SL/TP bo'yicha o'zgartirish taklifi
- ⬜ **17.05** G'oyani grafikda belgilash (sudrab)
- ✅ **17.06** Natijani keyinchalik haqiqiy bozor bilan solishtirish — `services/forecasts.py`
- ✅ **17.07** Aniqlik statistikasi: siz va robot
- ⬜ **17.08** G'oyadan bir tugma bilan demo order ochish
- ✅ **17.09** G'oyalar tarixi
- ✅ **17.10** Tarjimalar
- 🟡 **17.11** G'oya uchun pozitsiya hajmi hisobi — order oynasida bor, g'oya formasida yo'q
- 🟡 **17.12** Xarajatlarni (spread, komissiya) ko'rsatish
- ⬜ **17.13** G'oyaning bekor bo'lish sharti
- 🟡 **17.14** AI izohi 3 tilda
- ✅ **17.15** G'oya muddati (gorizont)
- 🟡 **17.16** Bir nechta timeframe bo'yicha tekshiruv
- ⬜ **17.17** Natija chiqqanda bildirishnoma
- 🟡 **17.18** Qo'lda tahlil testlari
- ✅ **17.19** Telefon rejimida ishlaydi
- ⏸ **17.20** G'oyani ulashish
- ⬜ **17.21** Bo'limni AI tabiga ko'chirish (3.04 bilan)
- ⬜ **17.22** Natijani haqiqiy narxlarda baholash (6-modulga bog'liq)
- ⬜ **17.23** Taqqoslash grafigi
- ✅ **17.24** Shaxsiy tavsiyalar (AI Coach) — `services/coach.py`
- ⬜ **17.25** Qo'lda tahlil hujjati

## 18. Bildirishnomalar va tillar

- ✅ **18.01** Ilova ichidagi bildirishnomalar
- 🟡 **18.02** Muhim hodisalar to'liq ro'yxati (signal, fill, SL, TP, stop, uzilish, risk, kunlik limit, server)
- ⬜ **18.03** Takroriy xabarlarni bostirish
- ⬜ **18.04** Android lokal bildirishnomalari
- 🔒 **18.05** Push bildirishnomalar (FCM) — ilova yopiq bo'lsa ham; Firebase loyihasi kerak
- 🔒 **18.06** Telegram bot (bepul muqobil) — bot tokeni kerak
- ⬜ **18.07** Bildirishnoma sozlamalari
- ✅ **18.08** Ovozlar
- ✅ **18.09** O'zbek, rus, ingliz tarjimalari
- ✅ **18.10** Tarjima kalitlari pariteti testi
- ✅ **18.11** Server xabar kodlari → tarjima
- ✅ **18.12** Sana va son formatlari
- ✅ **18.13** Bildirishnoma matnlari tarjimasi
- ✅ **18.14** Tilni avtomatik tanlash
- ⬜ **18.15** Risk limiti yaqinlashganda ogohlantirish (80%)
- 🟡 **18.16** Server muammosi haqida xabar
- 🟡 **18.17** Broker uzildi xabari
- ✅ **18.18** Bildirishnomalar tarixi
- 🟡 **18.19** O'qilgan / o'qilmagan
- ⬜ **18.20** Push'da maxfiy ma'lumot yo'qligi
- ⏸ **18.21** Tinch soatlar
- 🟡 **18.22** Bildirishnoma testlari
- 🔒 **18.23** Tarjima sifatini ona tili egasi tekshirishi
- ✅ **18.24** Yangi matnlar uchun tarjima jarayoni (paritet testi majbur qiladi)
- ⬜ **18.25** Bildirishnoma hujjati

## 19. Xavfsizlik va testlar

- ✅ **19.01** HTTPS (Caddy, Let's Encrypt)
- ✅ **19.02** Secretlar faqat `.env`'da, gitignore va hook himoyasi
- ✅ **19.03** Kalitlar logga yozilmaydi
- ✅ **19.04** Pul yechish ruxsatisiz kalitlar talabi (hujjat)
- ✅ **19.05** CORS va WebSocket origin tekshiruvi
- ✅ **19.06** Rate limiting
- ✅ **19.07** Audit
- ⬜ **19.08** Bog'liqliklar auditi (pip-audit, npm audit) CI'da
- ⬜ **19.09** gitleaks CI'da
- 🟡 **19.10** Xavfsizlik HTTP sarlavhalari
- ✅ **19.11** Kirish ma'lumotlari validatsiyasi (pydantic)
- ✅ **19.12** SQL injection himoyasi (ORM)
- ⬜ **19.13** Tahdid modeli hujjati
- ✅ **19.14** Backend unit testlari (103 ta, ikki DB rejimida)
- ✅ **19.15** Frontend testlari (37 ta)
- ✅ **19.16** API integratsiya testlari
- ✅ **19.17** Thread-free rejim testlari (CI'da)
- ⬜ **19.18** E2E (Playwright) CI'da
- ✅ **19.19** Takroriy order testlari
- ⬜ **19.20** Aloqa uzilib tiklanish testlari
- 🔒 **19.21** Broker sandbox testlari
- 🔒 **19.22** Android qurilma testlari
- ⬜ **19.23** Yuklama va tezlik testi
- ✅ **19.24** Risk va execution qamrovi ≥70% (CI'da majburiy)
- ⬜ **19.25** Xavfsizlik tekshiruvi (security review)

## 20. Deploy va production

- ✅ **20.01** Docker compose: Postgres + Redis + nginx
- ✅ **20.02** Lite compose: SQLite + Caddy
- ✅ **20.03** `install.sh` — bitta buyruq bilan o'rnatish
- 🟡 **20.04** Oracle Always Free qo'llanmasi — asosiy qadamlar bor, rasmli to'liq qo'llanma yo'q
- ✅ **20.05** Oracle iptables tuzatishi — `infra/install.sh`
- ✅ **20.06** `robotctl`: status, logs, kill, backup, update
- ✅ **20.07** Health va ready endpointlari
- ⬜ **20.08** Bepul monitoring (uptime tekshiruvi)
- ✅ **20.09** Strukturali (JSON) loglar
- ⬜ **20.10** Bepul log xizmati
- ⬜ **20.11** Avtomatik backup (jadval bo'yicha)
- ✅ **20.12** Yangilash jarayoni (`robotctl update`)
- 🟡 **20.13** Server uxlasa yoki uzilsa xavfsiz holat
- ⬜ **20.14** Bepul tariflar limitlari jadvali (1.12)
- 🟡 **20.15** Bepul va eng arzon xavfsiz variant taqqoslovi
- 🔒 **20.16** Haqiqiy serverda 24/7 sinov
- ✅ **20.17** Go-live checklist
- ✅ **20.18** CI: lint, type, testlar
- ✅ **20.19** CI: APK
- ⬜ **20.20** Relizlar versiyasi va o'zgarishlar ro'yxati (changelog)
- 🟡 **20.21** Orqaga qaytarish (rollback) tartibi
- ✅ **20.22** Domen (sslip.io yoki o'z domeningiz)
- 🟡 **20.23** Production sozlamalarini ishga tushishda tekshirish
- ⬜ **20.24** Backup'larni shifrlash
- ⬜ **20.25** Production tayyorligi bo'yicha yakuniy tekshiruv

---

## Bajarilgan ishlar jurnali

| Sana | Vazifa | O'zgargan fayllar | Tekshiruv |
|---|---|---|---|
| 2026-12-14 | 1.01–1.09, 1.15, 1.19, 1.21–1.23 | `docs/ciber-trade/ROADMAP.md`, `DECISIONS.md`, `roadmap.py` (20×25 tekshiruvi, `make check`'da) | `roadmap.py --check` ✓; statuslar kodga qarab tekshirildi |
| 2026-12-14 | 1.03 nom CIBER TRADE | `index.html`, `capacitor.config.json`, `manifest.webmanifest`, Android `strings.xml`, i18n uz/ru/en, Login/Connect/DeviceGate/Settings sahifalari, backend `main.py` (API sarlavhasi), `security.py` (2FA issuer), infra izohlari, README | `make check`: ruff ✓, mypy ✓, pytest 103/103 (ikki DB rejimida), tsc ✓, vitest 37/37, build ✓ |
| 2026-12-14 | 11.03 kichik hisob riski 0.1% | `core/config.py`, `.env.example`, `tests/risk/test_officer.py`, `docs/risk-policy.md`, ADR-007 | ruff ✓, mypy ✓, risk testlari 33/33; $10/$100/$1000 hisoblar `RiskOfficer` bilan sinaldi |
| 2026-12-14 | ADR-010 oddiy ilova, aqlli backend; 2.13 APK ≤ 200 MB | `DECISIONS.md`, `.github/workflows/android.yml`, CLAUDE.md | Android build 5: "APK size budget" qadami ✓ (27 MB) |
| 2026-12-14 | 1.10 bepul market data manbalari | `docs/ciber-trade/market-data-sources.md` | Rasmiy hujjatlar va sahifalar bilan solishtirildi (havolalar faylda) |
| 2026-12-14 | Yangi dizayn (qora + ko'k→binafsha), logo, Android ikonka/splash; 3.02–3.06, 3.09, 3.10 | `index.css`, `Shell.tsx`, `DashboardPage.tsx`, `features/ai/*`, `public/favicon.svg`, `android/app/src/main/res` | `make check` ✓; telefon o'lchamida skrinshotlar |
| 2026-12-14 | Demo/real hisob yo'riqnomasi | `GET /bot/account-setup`, `AccountCard.tsx` | pytest (api) ✓, skrinshot |
| 2026-12-14 | Professional treyder tahlili (top-down, struktura, darajalar, ssenariylar, reja) | `app/analysis/report.py`, `explain.py`, `analyzer.py` | `tests/analysis/test_report.py` 6/6 |
| 2026-12-14 | Robot AI'ga qo'shildi: ruxsat rejimlari, bitimni tasdiqlash | `features/ai/control.tsx`, `AiPage.tsx`, `settings.tsx`, `App.tsx` (`/bot`, `/lab` → `/ai`) | `make check` ✓ (133 pytest, 37 vitest) |
| 2026-12-14 | Flight Deck: holatlar mashinasi, 3 agent, Safe Mode, audit, avtonomiya slayderi, favqulodda to'xtatish; 1.13 qisman | `app/execution/deck.py`, `engine.py`, `api/bot.py`, `features/ai/deck.tsx`, ADR-011 | `test_deck.py` 10/10, `test_engine.py` +3, `make check` ✓; brauzerda slayder + rozilik oqimi sinovi |
| 2026-12-14 | Bepul veb-ilova (GitHub Pages), AI brauzerda (faqat DEMO) | `.github/workflows/pages.yml`, `vite.config.ts`, `lib/server.ts` | Pages nusxasida sinov: ishga tushish ~11 s, `/Proyekt-x/ai` havolasi ochildi |
| 2026-12-15 | Haqiqiy narxlar: 6.02, 6.09, 6.10, 6.12–6.14, 6.16, 6.19, 6.23, 12.04, 12.05, 12.10 (+6.01, 6.24 qisman) | `app/market/{live,binance,sockets,base}.py`, `paper.py`, `engine.py`, `device.py`, `api/bot.py`, `MarketCard.tsx`, `lib/market.ts` | `make check` ✓ (147 pytest, 37 vitest); lokal soxta Binance bilan: server, uzilish → Safe Mode → o'zi tiklanish; Pages nusxasida telefon rejimi ulandi |
| 2026-12-15 | Binance spot savdo WebSocket API orqali (stop/target birjada OCO), telefonda testnet + kalitlar Android Keystore'da; 4.15, 13.03, 14.12 qisman | `app/brokers/binance_spot.py`, `factory.py`, `engine.py`, `device.py`, `api/bot.py`, `lib/vault.ts`, `ExchangeKeysCard.tsx`, `lib/device/*` | `test_binance_spot.py` 18/18 (soxta birja, hujjatdagi imzo namunasi), `test_device.py` +8, `vault.test.ts` 3/3 |
| 2026-12-16 | Grafik soddalashtirildi (sizning so'rovingiz): 9 ta tugma o'rniga 3 ta ko'rinish (Toza / AI / Pro), butun ekran, "Hozirgi" tugmasi, faqat eng yaqin tayanch/qarshilik, ingichka hajm, narx yorlig'i sham rangida; 7.18 | `features/chart/{ChartPage,TradingChart,views}.tsx`, `deck.tsx`, i18n | `chartViews.test.ts` 3/3, vitest 43/43, build ✓; telefon va kompyuter o'lchamida skrinshotlar (ko'rinish oynasi, butun ekran, orqaga surib "Hozirgi") |
| 2026-12-23 | Yangi native Android ilova poydevori (ADR-012 – ADR-016), tugma ovozi, dizayn Figma'da. Eski ilova o'zgarmadi | `apps/android/**`, `.github/workflows/android-native.yml`, `docs/ciber-trade/android/*` | 78 ta JVM testi o'tdi, barcha modullar Compose kompilyatori bilan tekshirildi; Gradle yig'ishi, Robolectric testlari va telefon hali tekshirilmagan |
| 2026-12-23 | Native Android 0.2: o'z serveriga ulanish, narx va shamlar, faqat o'qish (ADR-017); ochiq `GET /market/source` | `apps/android/core/{domain,network,data}`, `feature/settings/Server*`, `app/api/market.py`, `android-native.yml` | GitHub'da: butun `CI`, `build` va `server-contract` ✓ (ilova haqiqiy serverni o'qidi); telefon va haqiqiy https server hali sinalmagan |
