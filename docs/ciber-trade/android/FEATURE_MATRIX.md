# CIBER TRADE Android: funksiyalar holati

**Belgilar.** KOD: yozilgan va kompilyator tekshirgan. TEST: avtomatik testi o'tgan. GITHUB: Actions'da yig'ilgan va testi
o'tgan. TELEFON: haqiqiy telefonda ko'rilgan. Belgi faqat dalil bilan qo'yiladi.

| Funksiya | Holat (2026-12-23) | Izoh |
|---|---|---|
| Qoidalar: xulosa, narx eskirishi, pozitsiya hajmi, portfel hisobi, server manzili | GITHUB | yadro modullarida 63 ta test |
| Asosiy, Bozorlar, bozor sahifasi, AI, Portfel, Sozlamalar mantig'i | GITHUB | 38 ta test |
| Shu ekranlarning ko'rinishi | GITHUB | Robolectric testlari o'tdi, suratlar `screens` arxivida; suratlarni hali hech kim ko'rib chiqmagan |
| Mavzu, til, kamroq harakat, summalarni yashirish | GITHUB | |
| Sham grafigi | GITHUB | tegib ko'rish va kattalashtirish yo'q |
| Tugma ovozi | KOD | o'zbekcha yozuv tayyor, faylni qo'shish kerak; ruscha va inglizcha yozilmagan |
| O'z serveriga ulanish: manzil, tekshirish, uzish | GITHUB | Actions 51294539861; haqiqiy https server bilan sinalmagan |
| Serverdan narx va shamlar, manba belgisi bilan | GITHUB | ilovaning mijozi `apps/backend`dan (simulyator) 6 bozor va 6 oraliqni o'qidi |
| Kirish va egasining ruxsati | YO'Q | serverda ham yo'q |
| Haqiqiy bozor narxlari | KOD | server `MARKET_DATA=binance` bo'lsa keladi; ilova bilan sinalmagan |
| Strategiya, sinov, risk sozlamasi, avtopilot | YO'Q | Figma'da bor, ilovada tugmasi ham yo'q |
| Yangiliklar, taqvim, bildirishnoma | YO'Q | |
| Broker, haqiqiy savdo | YO'Q | ataylab |
