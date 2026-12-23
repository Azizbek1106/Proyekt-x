# CIBER TRADE Android: arxitektura

```
app ── feature:home, markets, intelligence, portfolio, settings
 │         │
 │         ├── core:ui ── core:designsystem
 │         └── core:domain ── core:common
 ├── core:data      (DataStore: foydalanuvchi tanlovlari)
 ├── core:sample    (namuna ma'lumot, vaqtincha)
 └── core:network   (server shartnomasi; hali ulanmagan)
```

- **Ma'lumot bir tomonga oqadi:** repository → `Flow<DataState>` → ViewModel (`StateFlow`) → ekran. Ekran faqat voqea
  yuboradi.
- **`DataState`**: Loading, Empty, Content, Failure (sabab va oxirgi ma'lum qiymat). Xato bo'lsa ekran bo'shab qolmaydi,
  eski ma'lumot belgi bilan qoladi.
- **Narx holati** (`QuoteState`) har soniyada qayta hisoblanadi. Narx kelmay qolsa, server xabarisiz ham "Eskirgan" bo'ladi.
- **`AppContainer`**: ma'lumot manbasini tanlaydigan yagona joy. Server ulanganda uchta namuna repository shu yerda
  almashtiriladi, ekranlar o'zgarmaydi.
- **Kesishmaslik:** feature modullari bir-biriga bog'lanmaydi. `core:domain`, `core:common`, `core:network`, `core:sample`
  Android'siz sof Kotlin.
- **Navigatsiya:** Navigation Compose, yo'l nomlari Figma'dagi jadval bilan bir xil (`home`, `asset/{symbol}`, ...).

Kengayish tartibi: `core:network`ga HTTP mijoz → `core:data`da server repository'lari → `AppContainer`da almashtirish →
manifestga INTERNET va faqat https ruxsat beruvchi sozlama.
