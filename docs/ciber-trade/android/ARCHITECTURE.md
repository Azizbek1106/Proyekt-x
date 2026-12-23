# CIBER TRADE Android: arxitektura

```
app ── feature:home, markets, intelligence, portfolio, settings
 │         │
 │         ├── core:ui ── core:designsystem
 │         └── core:domain ── core:common
 ├── core:data      (DataStore: foydalanuvchi tanlovlari)
 ├── core:sample    (namuna ma'lumot, faqat server ulanmaganda)
 └── core:network   (serverga ulanish: manzil, HTTP, narx va shamlar; faqat o'qish)
```

- **Ma'lumot bir tomonga oqadi:** repository → `Flow<DataState>` → ViewModel (`StateFlow`) → ekran. Ekran faqat voqea
  yuboradi.
- **`DataState`**: Loading, Empty, Content, Failure (sabab va oxirgi ma'lum qiymat). Xato bo'lsa ekran bo'shab qolmaydi,
  eski ma'lumot belgi bilan qoladi.
- **Narx holati** (`QuoteState`) har soniyada qayta hisoblanadi. Narx kelmay qolsa, server xabarisiz ham "Eskirgan" bo'ladi.
- **`AppContainer`**: ma'lumot manbasini tanlaydigan yagona joy: foydalanuvchi yozgan server yoki belgilangan namuna. Almashish
  `core:data`dagi `Sourced…` sinflarida, ekranlar buni bilmaydi.
- **Kesishmaslik:** feature modullari bir-biriga bog'lanmaydi. `core:domain`, `core:common`, `core:network`, `core:sample`
  Android'siz sof Kotlin.
- **Navigatsiya:** Navigation Compose, yo'l nomlari Figma'dagi jadval bilan bir xil (`home`, `asset/{symbol}`, ...).

**Server yo'li (0.2):** `ServerAddress` (manzil qoidalari) → `ServerGateway` (u yerda bizning server bormi) → sozlamada saqlash →
`HttpMarketApi` → `ServerMarketRepository` (har 3 va 10 soniyada, faqat ekran ochiq bo'lsa) → ekranlar.
