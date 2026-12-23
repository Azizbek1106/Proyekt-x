# CIBER TRADE Android: talablar (0.1)

**Kim uchun.** Egasi va u ruxsat bergan bir necha kishi. Ommaviy xizmat emas.

**Ilova nima qiladi.** Bozorni ko'rsatadi, tahlilni dalili va noaniqligi bilan tushuntiradi, riskni nazoratda ushlaydi.
Foyda va'da qilmaydi. "Kutish" har doim teng huquqli javob.

**0.2 versiya chegarasi**

| Bor | Yo'q (ataylab) |
|---|---|
| Asosiy, Bozorlar, bozor sahifasi, AI, Portfel, Profil | Kirish, shuning uchun serverdagi portfel va AI xulosasi |
| O'z serveriga ulanish: narx va shamlar, manba belgisi bilan | Servergacha jonli oqim (WebSocket) |
| Qorong'i va yorug' mavzu, uz/ru/en, kamroq harakat, summalarni yashirish | Buyurtma yuborish (kodda ham yo'q) |
| Yuklanish, bo'sh, xato, eski ma'lumot holatlari | Broker, LIVE rejim |
| Tugma ovozi (yozuv qo'shilganda) | Bildirishnoma |

**Buzilmaydigan qoidalar**

1. Namuna yoki simulyatsiya raqami hech qachon bozor narxi deb ko'rsatilmaydi.
2. Eskirgan narx o'zi "Eskirgan" bo'lib qoladi: kripto 10 s, qolgani 30 s (ADR-005).
3. AI matni hech qachon to'g'ridan-to'g'ri buyurtmaga aylanmaydi.
4. Risk tekshiruvining oxirgi so'zi serverda; ilovadagi hisob faqat ko'rsatish uchun.
5. Pul va narx `BigDecimal`da hisoblanadi, `Float` faqat chizishda.
6. Tugma ovozi xulosa, narx yoki savdoni aytmaydi.
