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

**Hozirgi holat (halol):** server paper rejimi va telefondagi demo hozircha **sintetik narxlarda** ishlaydi.
Bu qoidaga zid. 6-modul (haqiqiy market data) va 12-modul (paper broker haqiqiy narxlarda) bilan tuzatiladi.
Ungacha ekranda "SIMULYATSIYA" belgisi bo'lishi kerak (vazifa 12.05).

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

**Topilgan nomuvofiqlik (qaror kerak, vazifa 11.03).** 4-qoida "$10 hisob uchun 0.1%" deydi. Kodda esa
$50 dan kichik hisoblar uchun maksimum **0.2%** (`SMALL_ACCOUNT_MAX_RISK_PCT`).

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
