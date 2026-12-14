# Android ilova — kompyutersiz ishlatish

> English summary at the end.

## Qanday ishlaydi

```
 Telefon (Android ilova)  ──HTTPS──▶  Bulutli server (24/7)
   grafik, signallar,                  robot, tahlil, Risk Officer,
   boshqaruv, kill switch              Equity Guardian, jurnal, broker
```

- **Robot serverda ishlaydi.** Telefon uxlasa, internet uzilsa yoki ilova yopilsa ham robot ishlashda davom
  etadi. Stop-loss, kunlik limit (−5%) va kill switch qoidalari ham serverda.
- **Ilova — pult.** U faqat server manzilini saqlaydi. Parol, API kalitlar va pul hisoblari telefonda yo'q.
- Telefonning o'zi robot uchun server bo'la olmaydi: Android fon jarayonlarini o'chirib qo'yadi, telefon
  uxlaydi. Savdo robotiga hech qachon o'chmaydigan kompyuter kerak — shuning uchun bulutli server.

## 1-qadam. Server olish (bir marta)

Ubuntu 22.04 yoki 24.04, kamida **1 GB RAM** (2 GB yaxshiroq), ochiq IP manzil.

| Variant | Narx | Izoh |
|---|---|---|
| Oracle Cloud "Always Free" | bepul | Tasdiqlash uchun bank kartasi so'raladi; ba'zan bo'sh joy bo'lmaydi |
| Google Cloud "e2-micro" (free tier) | bepul | 1 GB RAM, faqat ba'zi AQSh hududlarida; karta so'raladi |
| Arzon VPS (Hetzner, DigitalOcean, Vultr va boshq.) | taxminan $4–6 / oy | Eng oddiy va barqaror yo'l |

Bepul tariflar shartlari o'zgarib turadi — provayder saytida tekshiring.

Serverni yaratishda **80 va 443 (TCP)** portlarini oching. Provayder sahifasida bu bo'lim "Firewall",
"Security list" yoki "Security group" deb ataladi.

## 2-qadam. Serverga telefondan kirish

- **Eng osoni:** provayder sahifasidagi **"Console"** yoki **"SSH"** tugmasi. Terminal to'g'ridan-to'g'ri
  brauzerda ochiladi.
- **Yoki** [Termux](https://f-droid.org/packages/com.termux/) ilovasi:
  `pkg install openssh`, keyin `ssh ubuntu@SERVER_IP`.

## 3-qadam. O'rnatish (3 ta buyruq)

```bash
sudo apt-get update && sudo apt-get install -y git
git clone -b claude/trading-platform-mvp https://github.com/Azizbek1106/Proyekt-x.git super-trading-robot
cd super-trading-robot && sudo bash infra/install.sh
```

`Proyekt-x` ochiq (public) bo'lsa, login so'ralmaydi. Repo **private** bo'lsa, `git clone` login so'raydi:

- **Username:** GitHub login.
- **Password:** parol emas, **token**. Uni GitHub → Settings → Developer settings → Fine-grained tokens
  bo'limida yarating: faqat shu repo, *Contents: Read-only*.

Skript (5–15 daqiqa) quyidagilarni bajaradi:

- Docker'ni o'rnatadi.
- Kichik serverga swap qo'shadi.
- `.env` faylini tasodifiy maxfiy kalitlar bilan yaratadi. Kalitlar serverdan chiqmaydi va ekranga chiqarilmaydi.
- Bepul HTTPS manzil oladi va robotni **DEMO** rejimida ishga tushiradi.

Oxirida shunday manzil chiqadi:

```
Server address for the Android app:   1-2-3-4.sslip.io
```

> HTTPS ishlamasa, provayderda 80 va 443 portlari ochiqligini tekshiring. Oracle serverlarida
> qo'shimcha ravishda: `sudo iptables -I INPUT -p tcp -m multiport --dports 80,443 -j ACCEPT`

## 4-qadam. Ilovani (APK) o'rnatish

1. Telefon brauzerida GitHub'ga kiring → repo → **Releases** → **"Android app — build N"**.
2. `super-trading-robot.apk` faylini yuklab oling va oching.
3. Android "noma'lum manbadan o'rnatish"ga ruxsat so'raydi → bir marta ruxsat bering → **O'rnatish**.
4. Play Protect "tekshirilmagan ilova" deyishi mumkin — bu o'zingizning loyihangizdan yig'ilgan ilova,
   **"Baribir o'rnatish"** ni tanlang.

APK'ni GitHub o'zi yig'adi (Actions → "Android APK"). `apps/frontend` o'zgarsa, yangi build avtomatik chiqadi.
Yangisini o'rnatishda Android "o'rnatib bo'lmaydi" desa, avval eski ilovani o'chiring. Ma'lumotlaringiz
serverda saqlanadi, telefonda emas, shuning uchun hech narsa yo'qolmaydi.

## 5-qadam. Ulanish

1. Ilovani oching → **Server manzili**ga `1-2-3-4.sslip.io` ni yozing → **Tekshirish**.
2. "Robot topildi · DEMO" chiqadi → **Ulanish**.
3. **Ro'yxatdan o'ting.** Birinchi akkaunt — admin.
4. Ro'yxatdan o'tishni yoping: serverda `sudo bash infra/robotctl.sh lock`.
5. Ilovada **Sozlamalar → 2FA** ni yoqing.

## Kundalik buyruqlar (serverda)

```bash
sudo bash infra/robotctl.sh status    # holat va sog'lik
sudo bash infra/robotctl.sh logs      # robot loglari
sudo bash infra/robotctl.sh kill      # FAVQULODDA TO'XTATISH (kill switch)
sudo bash infra/robotctl.sh backup    # bazani backups/ papkaga saqlash
sudo bash infra/robotctl.sh update    # backup + yangi kod + qayta ishga tushirish
sudo bash infra/robotctl.sh address   # ilovaga kiritiladigan manzil
```

Kill switch'ni ilovadagi qizil tugma bilan ham yoqish mumkin (bosib turiladi).

## Xavfsizlik

- Ulanish **HTTPS** orqali: manzil sslip.io, sertifikat Let's Encrypt'dan avtomatik olinadi.
  `http://` manzil faqat sinov uchun — ilova bu haqda ogohlantiradi.
- Ilovada **real pul rejimini yoqib bo'lmaydi.** Bu faqat serverda, `.env` faylini qo'lda o'zgartirish
  orqali qilinadi: [go-live-checklist.md](go-live-checklist.md).
- Login ma'lumotlari Android zaxira nusxalariga (Google backup) tushmaydi.
- Broker API kalitlari faqat serverdagi `.env` da turadi: faqat savdo ruxsati bilan, pul yechish o'chirilgan.

## Cheklovlar (halol)

- **Push-bildirishnomalar hali yo'q.** Xabarlar faqat ilova ochiq paytda ko'rinadi.
  Robot baribir serverda qoidalar bo'yicha ishlaydi.
- Faqat Android; iOS versiyasi yo'q. Lekin web versiya (`https://<manzil>`) iPhone'da ham ishlaydi.
- **Foyda kafolatlanmaydi.** Bir necha hafta DEMO'da sinang.

---

### English summary

The robot runs 24/7 on a small cloud server; the Android app is a remote control that stores only the
server address. Setup from a phone:

1. Rent or get a free Ubuntu server with ports 80/443 open.
2. Open its browser console and run the three commands above. `infra/install.sh` installs Docker, creates
   `.env` with fresh secrets, gets free HTTPS via `<ip>.sslip.io` + Let's Encrypt, and starts the lite stack in DEMO.
3. Install the APK from the repo's **Releases → android-latest** (built by GitHub Actions).
4. Enter the address in the app, register (first user = admin), then run `robotctl.sh lock` and enable 2FA.

Real-money mode can only be enabled on the server, by hand. No push notifications yet.
