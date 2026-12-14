# Bepul market data manbalari (vazifa 1.10)

Tekshirilgan sana: 2026-12-14. Narx va limitlar o'zgarib turadi. Har bir adapter ishga tushganda limitni
o'zi o'lchaydi (6.11), shuning uchun bu jadval boshlang'ich nuqta, kafolat emas.

## Qisqa xulosa

1. **Kripto — kalitsiz va real vaqtda.** Binance'ning faqat ma'lumot beradigan ochiq manzillari va Bybit
   ochiq API'si. Birinchi bo'lib shu ulanadi (6.02, 6.03).
2. **Forex, oltin va indekslar uchun yaxshi bepul va kalitsiz manba yo'q.** Eng to'g'ri yo'l — broker demo
   hisobining narx oqimi:
   - **OANDA practice** (bepul demo hisob va token);
   - yoki MT5 demo (faqat Windows);
   - yoki IBKR paper (forex ma'lumoti bepul).
3. **Bepul kalitli API'lar** (Twelve Data, Alpha Vantage, Massive) avtonom robot uchun juda tor:
   - Twelve Data: daqiqasiga 8 so'rov, kuniga 800.
   - Alpha Vantage: kuniga 25 so'rov.
   - Massive: daqiqasiga 5 so'rov, faqat kun yakuni va tarix.

   Ular faqat zaxira yoki tarix uchun ishlatiladi.
4. **Aksiyalar:** Alpaca bepul rejasi (IEX birjasi narxlari real vaqtda, bozorning bir qismi). Bepul akkaunt
   kerak.
5. **Ishlatilmaydi:**
   - Yahoo Finance va TradingView ma'lumotlari — rasmiy ochiq API yo'q va foydalanish shartlari ruxsat
     bermaydi;
   - simulyator narxlari (ADR-004).

## Jadval

| Bozor | Asosiy manba | Zaxira | Kalit yoki akkaunt | Kechikish | Bepul limit | Izoh |
|---|---|---|---|---|---|---|
| Kripto | Binance spot: `data-api.binance.vision` (REST) va `data-stream.binance.vision` (WebSocket) | Bybit v5 ochiq API (`/v5/market/kline`, ochiq WebSocket) | **Kerak emas** | Real vaqt | Binance: IP bo'yicha og'irlik limiti; Bybit: IP bo'yicha 5 soniyada 600 so'rov, WebSocket limitga kirmaydi | Ikkalasi ham AQSh IP'larini bloklaydi → server AQSh regionida bo'lmasin |
| Oltin (XAU/USD) | OANDA practice: `XAU_USD` oqimi | MT5 demo (masalan, Exness) | OANDA demo + token | Real vaqt (OANDA: instrument uchun ~250 ms) | Practice hisobi bepul | **Binance XAUUSDT** kalitsiz, lekin bu *perpetual kontrakt* narxi (funding bor, 24/7). Spot oltin emas — shunday yozib ko'rsatiladi |
| Forex | OANDA practice oqimi | MT5 demo; IBKR paper (IDEALPRO, forex ma'lumoti bepul) | OANDA demo + token | Real vaqt | — | Twelve Data Basic: 8/daqiqa → 1–2 juftlikdan ortig'iga yetmaydi |
| Indekslar | OANDA practice CFD (`SPX500_USD`, `NAS100_USD`, … — hisobingizda borligini instruments endpointi bilan tekshirish kerak) | MT5 demo | OANDA demo + token | Real vaqt | — | Kalitsiz manba topilmadi → manba bo'lmasa ekranda **"mavjud emas"** |
| Aksiyalar (AQSh) | Alpaca Basic: IEX real vaqt (WebSocket), tarix | Binance aksiya perpetuallari (TSLAUSDT va b., kalitsiz, faqat ba'zi aksiyalar); Finnhub bepul | Alpaca akkaunti (bepul) | IEX: real vaqt; tarix oxirgi 15 daqiqasiz | 200 so'rov/daqiqa | IEX — bozorning bir qismi, ekranda "IEX" deb yoziladi |
| Tarix va backtest | Kripto: `data.binance.vision` (kunlik/oylik fayllar). Forex va oltin: Dukascopy bepul eksporti | Massive bepul: 2 yillik daqiqalik tarix, 5 so'rov/daqiqa | Massive uchun bepul kalit | — | — | Dukascopy'ning oltin ma'lumoti shartlari qarama-qarshi → ishlatishdan oldin tekshiriladi |

## Robot uchun qoidalar (6-modulda kodga aylanadi)

- **Provenance:** har bir narx bilan quyidagilar saqlanadi va ekranda ko'rsatiladi (ADR-005):
  - `source` (masalan, `binance-spot`, `oanda-practice`, `binance-perp`);
  - `instrument`;
  - `ts` (manbadagi vaqt);
  - `latency_ms`;
  - `market_status`.
- **Eskirgan narx:** manba ishlamasa yoki narx eskirsa (kripto 10 s, forex/oltin 30 s), robot yangi order
  ochmaydi. U kutadi va sababini yozadi (11.17).
- **Turli bozorlarni aralashtirmaslik:** perpetual narxi spot narx sifatida ko'rsatilmaydi. Instrument nomi
  va manbasi doim birga turadi.
- **Bepul limitlar:**
  - so'rovlar navbatga qo'yiladi;
  - limitga yetganda WebSocket'ga o'tiladi yoki kutiladi;
  - limitni aylanib o'tish uchun bir nechta kalit ishlatilmaydi.
- **Server joylashuvi:** Oracle Cloud'da AQSh regionini tanlamang (masalan, Frankfurt yoki Amsterdam
  tanlang). Binance va Bybit AQSh IP'larini bloklaydi.
- **Telefon rejimi:** ilova birjaga to'g'ridan-to'g'ri ulanadi. Bu Uzbekistondagi internet orqali ishlashi
  telefonda sinab ko'rilishi kerak (6.16, 2.17).

## Sizdan kerak bo'ladi (vaqti kelganda)

- **Kripto uchun hech narsa kerak emas.** 6.02 shundan boshlanadi.
- **Forex, oltin va indekslar uchun:**
  - OANDA practice (demo) hisobini oching va token yarating;
  - tokenni serverdagi `.env` ga o'zingiz yozasiz, chatga emas;
  - OANDA sizning mamlakatingizdan ro'yxatdan o'tkazishini sign-up sahifasida tekshiring.
  - Bo'lmasa, MT5 demo (Windows) yoki IBKR paper.
- **Aksiyalar uchun:** bepul Alpaca akkaunti (ixtiyoriy).

## Manbalar

- Binance, ma'lumot uchun alohida manzillar: https://developers.binance.com/docs/binance-spot-api-docs/faqs/market_data_only
- Binance ochiq tarix fayllari: https://github.com/binance/binance-public-data/
- Binance TradFi perpetuallari (oltin, kumush): https://www.theblock.co/post/384743/binance-gold-silver-perpetual-contracts-usdt-settled
- Binance 2026 yildagi TradFi kontraktlari: https://cryptobriefing.com/binance-227-futures-pairs-2026-tradfi/
- Bybit rate limit: https://bybit-exchange.github.io/docs/v5/rate-limit
- Bybit kline: https://bybit-exchange.github.io/docs/zh-TW/v5/market/kline
- OANDA development guide (practice hostlari): https://developer.oanda.com/rest-live-v20/development-guide
- OANDA pricing endpoints: https://developer.oanda.com/rest-live-v20/pricing-ep
- Twelve Data limitlari: https://support.twelvedata.com/en/articles/5194820-api-credits-limits
- Twelve Data narxlari: https://twelvedata.com/pricing
- Alpha Vantage bepul kalit (25 so'rov/kun): https://www.alphavantage.co/support/api-key
- Massive (oldingi Polygon) valyutalar: https://massive.com/currencies
- Alpaca market data: https://docs.alpaca.markets/docs/about-market-data-api
- IBKR paper hisobidagi market data: https://www.interactivebrokers.com/support/faq/content/market-data-considerations-paper-trading-1136176599
- Dukascopy tarixiy ma'lumotlari: https://www.dukascopy.com/swiss/en/marketwatch/historical/
- Finnhub forex narxlari: https://www.finnhub.io/pricing-forex-api
