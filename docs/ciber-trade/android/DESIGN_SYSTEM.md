# CIBER TRADE Android: dizayn tizimi

Figma: https://www.figma.com/design/lSICfijI84uE27GqRYNyEx (bo'limlar 01-15). Kod: `core/designsystem`.

| Token | Qayerda | Izoh |
|---|---|---|
| Ranglar | `CiberTheme.colors` | qorong'i va yorug' to'plam; matn kontrasti kamida 4,5:1, `PaletteTest` tekshiradi |
| Matn | `CiberTheme.typography` | Inter; raqamlar teng kenglikda (`tnum`); hammasi `sp` |
| Oraliq, shakl, o'lcham | `spacing`, `shapes`, `sizes` | bosish maydoni 48 dp |
| Harakat | `motion` | 150 va 250 ms; "Harakatni kamaytirish" yoki telefon sozlamasi yoqilsa 0 |

**Imzo elementi: `VerdictScale`.** Belgi eng yaxshi baho, uning atrofidagi tasma noaniqlik. Tasma o'rta zonaga tegsa,
xulosa "Kutish". Chegaralar 0,34 va 0,66 (`VerdictRule`).

**Qoidalar**

- Rang hech qachon yolg'iz ma'no tashimaydi: o'sish va pasayishda belgi va ishora ham bor.
- Kod ichida tasodifiy rang yoki o'lcham yozilmaydi, faqat tokenlar.
- Skelet bloklar harakatlanmaydi va foiz ko'rsatmaydi (soxta progress yo'q).
- O'zbekcha matnda ʻ (U+02BB) va ʼ (U+02BC).

Figma'ning bepul rejasi chegarasi: 3 sahifa va o'zgaruvchilarda bitta rejim. Shuning uchun 15 bo'lim 3 sahifada, yorug'
mavzu alohida to'plamda.
