# CIBER TRADE — qarorlar (ADR)

Har bir qaror: nima tanlandi, nega, nima o'zgaradi. Yangi qaror qo'shilsa, raqam davom etadi.
Vazifalar ro'yxati va holati: [ROADMAP.md](ROADMAP.md).

---

## ADR-001. Texnologik stek (vazifa 1.02)

**Qaror.** Backend — Python + FastAPI (promptdagi tavsiya bilan bir xil) saqlanadi. Android ilova — mavjud
**React + TypeScript + Capacitor** saqlanadi; Flutter'ga qayta yozilmaydi.

**Nega:**
1. Prompt ruxsat beradi: "Bular tavsiya etilgan texnologiyalar. Amaldagi muhitga mos ravishda yaxshiroq,
   bepulroq va barqarorroq variant tanlash mumkin." Va: "Mavjud funksiyalarni sababsiz qayta yozma."
2. Ishlaydigan, testlardan o'tgan ilova va APK bor (GitHub Actions yig'adi).
3. "Telefonda ishga tushirish" rejimi (Python ilova ichida, Pyodide) veb-stekka bog'liq. Flutter'da u yo'qoladi.
4. Flutter'ga o'tish oylab ish va foydalanuvchiga yangi funksiya bermaydi. Bu vaqt haqiqiy narxlar,
   brokerlar va xavfsizlikka sarflanadi.

**Natija.** 2-modul "Flutter Android Foundation" o'rniga **"Android asosi (Capacitor)"** deb yuritiladi.
Agar baribir Flutter kerak bo'lsa, qaror sizniki: unda 2–3-modullar qayta yoziladi, backend o'zgarmaydi.

## ADR-002. Nom: CIBER TRADE (vazifa 1.03)

**Qaror.** Ilovada ko'rinadigan nom: **CIBER TRADE** (ilova nomi, sarlavhalar, brauzer sarlavhasi,
2FA ilovasidagi yozuv, API sarlavhasi).

**O'zgarmaydi:**
- Android `applicationId` `com.supertradingrobot.app`. U o'zgarsa, yangi versiya eskisining ustiga
  o'rnatilmaydi va telefondagi demo ma'lumotlar yo'qoladi.
- Repozitoriy va papka nomlari. Ular foydalanuvchiga ko'rinmaydi.

## ADR-003. Platforma doirasi (vazifa 1.04)

**Qaror.** Faqat Android ishlab chiqiladi. iOS, alohida veb-sayt va desktop ilova yo'q.

Backend o'sha UI'ni brauzerda ham ochadi. Kod bir xil, alohida ish talab qilmaydi. U server
diagnostikasi uchun qoladi, lekin alohida mahsulot sifatida rivojlantirilmaydi.

## ADR-004. Soxta ma'lumot yo'q (vazifa 1.06)

**Qaror:**
- Foydalanuvchiga ko'rsatiladigan har bir narx **haqiqiy manbadan** keladi va ADR-005 dagi ma'lumotlar bilan
  birga yuradi.
- **DEMO = virtual balans + haqiqiy narxlar.** Demo natija hech qachon real foyda sifatida ko'rsatilmaydi.
- Ma'lumot yo'q yoki eskirgan bo'lsa: ekranda "kechikkan" / "mavjud emas" deb ko'rsatiladi. Robot WAIT
  qiladi va order yubormaydi.
- Sintetik bozor (`app/market/simulator.py`) faqat avtomatik testlar va aniq belgilangan tajribalar uchun.

**Hozirgi holat (2026-12-15):** telefondagi demo standart holatda **Binance'ning haqiqiy narxlarida**
ishlaydi (to'g'ridan-to'g'ri WebSocket, kalitsiz; `app/market/binance.py`). Bozorlar: BTC, ETH, BNB, SOL, XRP
(USDT ga nisbatan). Serverda `MARKET_DATA=binance` bilan yoqiladi (standart hali `sim`, chunki testlar va
oflayn ishlash shunga tayanadi). Forex va oltin uchun haqiqiy manba yo'q (6.04): ular faqat simulyatorda,
"SIMULYATSIYA" belgisi bilan. Simulyator pulida va haqiqiy narxdagi demo pulida alohida virtual hisob bor.

## ADR-005. Narx bilan birga keladigan ma'lumotlar (provenance) (vazifa 1.07)

Har bir kotirovka quyidagi maydonlar bilan keladi (6-modulda amalga oshiriladi):

| Maydon | Ma'nosi |
|---|---|
| `instrument` | masalan `BTCUSDT`, `EURUSD` |
| `bid`, `ask`, `last` | narxlar |
| `source` | masalan `binance`, `bybit` |
| `ts_source` | manba bergan vaqt (UTC) |
| `ts_received` | server qabul qilgan vaqt |
| `latency_ms` | `ts_received − ts_source` |
| `delayed` | manba ataylab kechiktirsa (bepul tariflar) |
| `market_status` | `open` / `closed` / `pre` / `post` / `unknown` |

**Eskirish chegaralari (taklif, 6-modulda yakunlanadi):**
- kripto: 10 s;
- forex va oltin: 30 s (ish vaqtida);
- indekslar va aksiyalar: manba kechikishiga qarab.

Chegaradan oshsa: order yo'q, UI'da ogohlantirish.

## ADR-006. Demo va Real ajratish (vazifa 1.08)

- Har bir savdoda `mode = demo | real` bor (`Trade.mode`). Hisobotlar ularni hech qachon qo'shib yubormaydi.
- Hozircha bitta server = bitta broker hisobi. Bir nechta hisob — 4.16 / 5.19.
- **Real rejim faqat:**
  - serverda `.env` faylida `DEMO_MODE=false` — buni **foydalanuvchi o'zi, qo'lda** yozadi;
  - 2FA yoqilgan bo'lishi kerak;
  - ilovada aniq tasdiq.
- Broker kalitlari faqat serverdagi `.env`'da. Ular ilovaga yuborilmaydi, logga yozilmaydi va chatga
  joylanmaydi. Kalitda **pul yechish ruxsati bo'lmasligi** kerak.
- **Telefon (2026-12-15, sizning "ha" javobingiz bilan):** Binance **testnet** kalitlari telefonning
  xavfsiz omborida (Android Keystore, `capacitor-secure-storage-plugin`) saqlanadi. Ilova ishga tushganda
  ular to'g'ridan-to'g'ri telefondagi backendga beriladi; diskka, logga yozilmaydi, hech qaysi endpoint
  qaytarmaydi, ekranda faqat oxirgi 4 belgi ko'rinadi. Brauzerda (Pages) kalit saqlanmaydi.
  - Telefon faqat testnet bilan ishlaydi (`device_mode_allowed`): real kalit berilsa, demo hisob ishga
    tushadi va sababi ko'rsatiladi. Telefondan real pul — keyingi alohida qadam (2FA + aniq tasdiq +
    kalitning withdraw ruxsati yo'qligini birjadan tekshirish), oldin sizdan so'raladi.
  - Spot'da har bir xariddan keyin stop-loss (va take-profit) **birjaning o'zida** order bo'lib turadi
    (OCO yoki STOP_LOSS). Qo'yib bo'lmasa, pozitsiya darhol sotiladi — stopsiz pozitsiya qolmaydi.

## ADR-007. O'zgarmas xavfsizlik qoidalari va ularning koddagi joyi (vazifa 1.05)

| Qoida (CLAUDE.md) | Kodda |
|---|---|
| 1. Foyda kafolatlanmaydi | matnlar, `Disclaimer` |
| 2. Standart DEMO, real faqat 2FA + qo'lda | `core/config.py`, `api/bot.py` (step-up 2FA), `device.py` |
| 3. Har bir orderda stop-loss | `risk/officer.py` → `stop_loss` tekshiruvi |
| 4. Bitim riski ≤ 2% (standart 1%) | `officer.py` `risk_per_trade`, `HARD_MAX_RISK_PER_TRADE_PCT` |
| 5. Kunlik zarar 5% → pauza | `risk/guardian.py` |
| 6. Martingale / grid yo'q | strategiyalarda yo'q; `no_stacking` tekshiruvi |
| 7. Kalitlar faqat `.env`'da | `core/config.py`, `.claude/hooks/block_secrets.sh` |
| 8. Faqat savdo ruxsatli kalitlar | hujjatlar (API orqali tekshirish — 13.18) |
| 9. Real min $10, TP ≥ 2×SL | `officer.py` `min_real_deposit`, `min_rr` |
| 10. Kill switch doim ishlaydi | `execution/killswitch.py` (fayl, DB/Redis'siz) |

**Nomuvofiqlik hal qilindi (2026-12-14, vazifa 11.03).** 4-qoida "$10 hisob uchun 0.1%" deydi, kodda esa
0.2% edi. Siz qoidadagi 0.1% ni tanladingiz. Endi $50 dan kichik hisoblar uchun maksimum **0.1%**
(`SMALL_ACCOUNT_MAX_RISK_PCT`); test standart qiymat qoidaga mosligini tekshiradi.

Amaldagi oqibati (`RiskOfficer` bilan tekshirildi, SL 10 pip / 1%, TP 2R):

| Hisob | EURUSD | BTCUSDT |
|---|---|---|
| $10 | rad: eng kichik lot (0.01) ham risk chegarasidan katta | hajm sig'adi, lekin spread va komissiyadan keyin R:R 2 dan past → rad |
| $100 | rad: minimal lot riski 1% dan oshadi | qabul |
| $1000 | qabul | qabul |

Ya'ni $10 hisobda robot deyarli savdo qilmaydi va kutadi (WAIT). Bu xato emas: qoida pulni himoya qiladi.
Haqiqiy birjalarda minimal order summasi bor (masalan, ~$5). Uni hisobga olish — vazifa 13.13.

## ADR-008. Hosting (vazifa 1.12 uchun asos)

- 24/7 robot uchun ishonchli bepul variant — **Oracle Cloud Always Free**. Ro'yxatdan o'tishda bank kartasi
  bilan tasdiqlash so'raladi.
- Uxlab qoladigan bepul tariflar (so'rov bo'lmasa to'xtaydigan xizmatlar) **real savdo uchun yaroqsiz**.
  Robot uxlab qolsa, ochiq pozitsiyani hech kim kuzatmaydi.
- Batafsil jadval (limitlar, uxlash, narx) — vazifa 1.12.
- Server uxlasa yoki uzilsa yangi order yuborilmaydi (fail-safe) — vazifa 1.13.

## ADR-009. LLM (vazifa 1.09)

- LLM ixtiyoriy qo'shimcha: qarorni tabiiy tilda izohlash va savollarga javob berish.
- **Savdo qarori va risk LLM'siz ishlaydi** (qoidaga asoslangan, testlangan kod). LLM javob bermasa, hech
  narsa buzilmaydi.
- LLM kaliti faqat serverda saqlanadi. LLM xizmatlari odatda pullik, shuning uchun majburiy emas.

## ADR-010. Oddiy ilova, aqlli backend (2026-12-14, sizning ko'rsatmangiz)

Sizning so'zlaringiz: "ichki dizaynni unchalik murakkab qilma, ishlash jarayoni (backend) murakkab bo'lsin,
200 MB bo'lsin app, lekin frontend xalaqit qilmaydigan, oson va go'zal; o'zini ishini bilib ishlaydigan
bo'lsin".

- **Ekranlar oddiy va tinch:**
  - kam tugma, kam raqam, katta va o'qiladigan yozuvlar;
  - asosiy amal 1–2 bosishda;
  - og'ir effektlar yo'q.
- Master promptdagi AMOLED qora fon va ko'k/binafsha aksent qoladi, lekin glass va 3D faqat yengil
  ishlatiladi. 3D shamlar o'chirib qo'yish mumkin bo'lgan tanlov sifatida qoladi.
- **Murakkablik backendda:**
  - bir nechta timeframe tahlili;
  - haqiqiy narxlar va ularning manbasi;
  - risk;
  - o'z-o'zini tekshirish (ma'lumot eskirdimi, broker ulanganmi, bozor ochiqmi);
  - avtonom ishlash.
- Foydalanuvchi har detalni boshqarishi shart emas: robot o'zi kutadi, o'zi to'xtaydi, sababini qisqa
  yozadi.
- **Ilova hajmi 200 MB gacha** bo'lishi mumkin (hozir 27 MB). Bu telefonda ko'proq hisob-kitob va oflayn
  ma'lumot saqlashga imkon beradi. Chegarani CI tekshiradi (vazifa 2.13).
- 3-modul (UI) vazifalari shu qoidaga ko'ra bajariladi. Shubha bo'lsa, oddiyrog'i tanlanadi.

## ADR-011. "Flight Deck": 3 agent, holatlar mashinasi, Safe Mode (2026-12-14, sizning yo'riqnomangiz)

Sizning talabingiz: uchta lokal agent (Analiz, Xavf, Ijro), bulutsiz qaror, deterministik holatlar
mashinasi, Safe Mode, audit logi, "Flight Deck" interfeysi.

- **Uch agent** (har biri allaqachon mavjud, sinovdan o'tgan kod):
  - Analiz agenti: `app/analysis` (indikatorlar, 15 ta agent kengashi, professional tahlil).
  - Xavf agenti: `app/risk` (RiskOfficer + Equity Guardian). Har bir orderga oxirgi so'z unda.
  - Ijro agenti: dvigateldagi order/pozitsiya boshqaruvi va broker adapteri.
- **Holatlar mashinasi:** `app/execution/deck.py`, toza funksiya `next_state(holat, hodisa)` va qat'iy
  o'tishlar jadvali. Jadvalda yo'q o'tish rad etiladi va audit logiga yoziladi.
  - Holatlar: boot → standby (faqat tahlil) ⇄ scanning/monitoring → proposing → awaiting_approval
    ("ruxsat so'raydi") yoki risk_review → executing.
  - Istalgan holatdan safe_mode (nosozlik) yoki halted (favqulodda to'xtatish) ga o'tadi.
- **Safe Mode:** yangi savdo ochilmaydi; ochiq pozitsiyalarning stop-lossi va boshqaruvi davom etadi.
  - Sabablar:
    - narx ma'lumoti eskirgan: haqiqiy kripto narxlarida 10 s (ADR-005), boshqa brokerlarda 30 s;
    - broker uzilgan;
    - ketma-ket 3 ta dvigatel xatosi.
  - Chiqish: vaqtinchalik sabablarda (ma'lumot, ulanish) tizim 3 ta sog'lom tsikldan keyin o'zi chiqadi.
    Dvigatel xatolarida esa faqat foydalanuvchi "Davom ettirish" tugmasini bosgandan keyin chiqadi.
    Bu ehtiyotkorlik uchun shunday; xohlasangiz o'zgartiramiz.
- **Bulutsiz:** qarorlar qoidaga asoslangan lokal modellarda qabul qilinadi. Tashqi LLM yoki bulut
  xizmati ishlatilmaydi. Telefon rejimida hammasi qurilmaning o'zida ishlaydi (ADR-009 ham shunday).
- **To'g'ridan-to'g'ri soketlar (2026-12-15):** narxlar Binance'ning ochiq WebSocket'idan keladi, orada
  bulut yoki bizning serverimiz yo'q (`app/market/binance.py`). Telefonda bu brauzerning o'z WebSocket'i.
- **Javoblar (2026-12-15, "ha"):** real hisob — tavsiya qilingan yo'l (kripto birja telefondan, avval
  Binance); kalitlar telefonning xavfsiz omborida (Android Keystore) saqlanadi. Bu yangi kutubxona va
  ".env only" qoidasining telefon uchun o'zgarishi — sizning ruxsatingiz bilan. Amalga oshirish alohida
  qadamlarda: avval testnet, keyin real (2FA + aniq tasdiq bilan).

## ADR-012. Yangi native Android ilova, eskisining yonida (2026-12-23, sizning topshirig'ingiz)

**Qaror.** `apps/android`da Kotlin va Jetpack Compose'dagi yangi ilova boshlandi. Bu ADR-001'ni (Capacitor saqlanadi)
o'zgartiradi. Eski ilova (`apps/frontend`) va uning APK'si joyida qoladi, bitta fayli ham o'zgarmadi.

- Paket nomi `com.ciber.trade`: ikkala ilova bitta telefonda yonma-yon turadi, eskisining ma'lumoti yo'qolmaydi.
- **Ogohlantirish.** "Shu telefonda ishga tushirish" (Pyodide, demo robot) faqat eski ilovada. Yangi ilova server bilan
  ishlaydi. Eskisini qachon to'xtatish alohida qaror.
- 0.1 versiyada haqiqiy savdo yo'q va buyurtma yo'li kodda ham yo'q.

## ADR-013. Bog'lanishlar qo'lda, tayyor kutubxonasiz (2026-12-23)

Hilt yoki Koin o'rniga bitta `AppContainer`. Sabab: ilova kichik, Hilt'ning AGP 9.5 va Kotlin 2.5 bilan mosligi bu muhitda
tekshirilmadi, Kiber ilovasida shu usul GitHub'da sinalgan. Ilova kattalashsa qayta ko'riladi.

## ADR-014. Grafik Compose Canvas'da (2026-12-23)

TradingView Lightweight Charts ko'rib chiqildi. Uning Android varianti WebView ustidagi o'ram, ko'rinadigan havola (attribution)
talab qiladi. 0.1 uchun shamlar o'zimizning kichik chizmada: WebView yo'q, mavzu va kirish imkoniyati bir xil. Indikator va
chizish vositalari kerak bo'lganda qaytamiz.

## ADR-015. Hali keraksiz narsa qo'shilmaydi (2026-12-23)

Room, WorkManager, Keystore va HTTP mijoz hozir yo'q: saqlanadigan yozuv, fon ishi, sir va tarmoq hali yo'q. Har biri o'z
bosqichida keladi (`docs/ciber-trade/android/PLAN.md`). Kutubxona versiyalari Kiber ilovasida GitHub'da ishlagan to'plam.

## ADR-016. Tugma ovozi (2026-12-23, sizning so'rovingiz)

Tugmalar bajarilgan ishni qisqa so'z bilan aytadi ("Bozorlar", "Kuzatuvga qo'shildi").

- Ovoz ElevenLabs'da (model `eleven_v4`, ovoz Dilzoda) **bir marta** yoziladi va ilova ichida turadi: internet, kalit va har
  bosishga pul kerak emas.
- Tizim tovushi sifatida chalinadi: telefon ovozsiz rejimda bo'lsa jim. TalkBack yoqilgan bo'lsa ham jim, chunki u o'zi o'qiydi.
- Xulosa, narx va savdo hech qachon ovozda aytilmaydi: maslahatdek eshitiladi.
- Profilda o'chiriladi. To'liq yozuvi yo'q tilda sozlama ko'rinmaydi.
- **Litsenziya.** Bepul rejada yozilgan ovoz faqat notijorat maqsadda va "elevenlabs.io" ko'rsatilgan holda ishlatiladi.
  Ilova pullik yoki ommaviy bo'lsa, pullik rejada qayta yozish kerak.

## ADR-017. Serverga ulanish: faqat o'qish, kutubxonasiz (2026-12-23)

**Qaror.** Foydalanuvchi Profil → Server sahifasida o'z serveri manzilini yozadi. Ilova undan narx, sham va narxlar manbasini
o'qiydi. Kirish, portfel va AI xulosasi keyingi bosqichda.

- **Kutubxona qo'shilmadi.** Rejada OkHttp turgan edi. Bu bosqichda bir nechta kichik GET bor, xolos, shuning uchun Android'ning
  o'zidagi `HttpURLConnection` yetadi. Jonli oqim (WebSocket) kerak bo'lganda OkHttp alohida so'raladi.
- **Faqat https.** Istisno bitta: shu telefonning o'zidagi server (`localhost`). Yo'naltirish (redirect) bajarilmaydi, javob
  4 MB dan oshsa to'xtatiladi, faqat telefon tizimi ishonadigan sertifikatlar qabul qilinadi.
- **Manzil tekshirilgandan keyin saqlanadi:** u yerda CIBER TRADE serveri javob bersagina.
- **Namuna va haqiqiy raqam aralashmaydi.** Server ulansa, namuna portfel va namuna tahlil butunlay yo'qoladi. O'rnida nima
  uchun bo'shligi yoziladi. Namuna ma'lumot faqat serversiz holatda qoladi (rejada butunlay olib tashlanadi deyilgan edi).
- **Narx "jonli" deyilishi uchun** server o'zi shuni aytishi kerak. Buning uchun ochiq `GET /market/source` yo'li qo'shildi:
  manba nomi, simulyatsiyami, ulanganmi, yangimi. Xato matnlari avvalgidek faqat kirganlarga (`GET /bot/market`).
- Narx har 3 soniyada, sham har 10 soniyada so'raladi, faqat ekran ochiq bo'lsa. Xatodan keyin oraliq 24 soniyagacha uzayadi.

**Tekshiruv.** GitHub'da ilovaning o'z mijozi `apps/backend`dagi haqiqiy serverga ulanadi (`server-contract` ishi).
