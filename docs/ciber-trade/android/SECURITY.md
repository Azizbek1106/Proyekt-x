# CIBER TRADE Android: xavfsizlik

| Xavf | 0.1 da | Server ulanganda |
|---|---|---|
| Kalit yoki parol ilovada qolishi | ilovada hech qanday sir yo'q | broker kalitlari faqat serverda; sessiya tokeni Android Keystore bilan shifrlanadi |
| Trafikni tinglash | INTERNET ruxsati yo'q | faqat https, `usesCleartextTraffic=false` allaqachon qo'yilgan |
| Zaxira nusxa orqali chiqib ketish | bulut va qurilma ko'chirishidan butunlay chiqarilgan | shunday qoladi |
| AI matnidan savdo ochilishi | buyurtma yo'li kodda yo'q; `/bot/order` va `/bot/mode` ro'yxatga ataylab kiritilmagan | risk serverda, tasdiq va 2FA bilan |
| Namuna raqamni haqiqiy deb o'ylash | har ekranda "Namuna maʼlumot" belgisi, test bilan | manba va vaqt har narxda |
| Begona yo'l qismi (`../`) | `Endpoint.url` harf-raqamdan boshqasini rad etadi | shunday qoladi |
| Kutubxona almashtirilishi | versiyalar qotirilgan, Actions SHA bilan | versiya o'zgarishi alohida ko'rib chiqiladi |

Debug APK egasining telefoni uchun. Do'konga chiqarish uchun alohida reliz kaliti kerak, u hali yaratilmagan.
