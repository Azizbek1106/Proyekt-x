# CIBER TRADE Android: xavfsizlik

| Xavf | Hozir (0.2) | Kirish qo'shilganda |
|---|---|---|
| Kalit yoki parol ilovada qolishi | ilovada hech qanday sir yo'q | broker kalitlari faqat serverda; sessiya tokeni Android Keystore bilan shifrlanadi |
| Trafikni tinglash | faqat https, faqat tizim ishonadigan sertifikat; `http` faqat shu telefonning o'ziga (`localhost`) | shunday qoladi |
| Boshqa manzilga yo'naltirish | redirect bajarilmaydi: faqat foydalanuvchi yozgan manzil so'raladi | shunday qoladi, token boshqa manzilga ketmaydi |
| Buzuq yoki yomon server | javob 4 MB bilan cheklangan, kutish 8 va 12 soniya, tushunarsiz javob "server xatosi" bo'ladi, ilova yopilmaydi | shunday qoladi |
| Zaxira nusxa orqali chiqib ketish | bulut va qurilma ko'chirishidan butunlay chiqarilgan | shunday qoladi |
| AI matnidan savdo ochilishi | buyurtma yo'li kodda yo'q; `/bot/order` va `/bot/mode` ro'yxatga ataylab kiritilmagan | risk serverda, tasdiq va 2FA bilan |
| Namuna raqamni haqiqiy deb o'ylash | har ekranda "Namuna maʼlumot" yoki "Simulyatsiya" belgisi; server ulansa namuna butunlay yo'qoladi, test bilan | manba va vaqt har narxda |
| Begona yo'l qismi (`../`) | `Endpoint.url` harf-raqamdan boshqasini rad etadi | shunday qoladi |
| Kutubxona almashtirilishi | versiyalar qotirilgan, Actions SHA bilan | versiya o'zgarishi alohida ko'rib chiqiladi |

Debug APK egasining telefoni uchun. Do'konga chiqarish uchun alohida reliz kaliti kerak, u hali yaratilmagan.
