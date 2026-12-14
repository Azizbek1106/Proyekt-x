# Android ilova — kompyutersiz ishlatish

> English summary at the end.

## Ikki yo'l

| | **Telefonda** (serversiz) | **Serverda** |
|---|---|---|
| Nima kerak | faqat ilova | bulutli server (bepul yoki ~$4–6/oy) |
| Pul | faqat DEMO (virtual pul) | DEMO, keyin real (faqat serverda, qo'lda, 2FA bilan) |
| Robot qachon ishlaydi | ilova ochiq turganda | 24/7 |
| Ma'lumotlar | shu telefonda | serverda |

Boshlash uchun **telefonda** sinab ko'ring. Robotni 24/7 ishlatish yoki keyinchalik real hisobga o'tish
uchun server kerak (quyidagi 1–5-qadamlar).

## Tezkor yo'l: telefonda ishga tushirish (serversiz, DEMO)

1. APK'ni o'rnating ([4-qadam](#4-qadam-ilovani-apk-ornatish)).
2. Ilovani oching → **"Telefonda ishga tushirish"**.
3. Birinchi ishga tushish 10–40 soniya oladi (Python ilova ichida yuklanadi). Parol kerak emas: ilova
   o'z robotiga o'zi kiradi.
4. Bosh sahifada **"Avto-savdo"**ni tanlasangiz, robot virtual pul bilan savdo qiladi. Qoidalar serverdagi
   bilan bir xil: har bir bitimda stop-loss, risk ≤ 1%, kunlik −5% limit, kill switch.

Bilib qo'ying:

- Robot **faqat ilova ochiq turganda** ishlaydi. Ilova yopilsa robot to'xtaydi; keyingi safar ochilganda
  balans, savdolar tarixi va ochiq demo pozitsiyalar shu narxdan davom etadi (bozor ham "to'xtab turadi").
- Bu rejimda **real pul bilan savdo yo'q** — buning uchun server kerak.
- Narxlar **sintetik** (simulyatsiya), haqiqiy bozor emas. Bu yerdagi natijalar haqiqiy foydani ko'rsatmaydi.
- Ma'lumotlar faqat shu telefonda. Ilovani o'chirsangiz, ular ham o'chadi. Boshidan boshlash:
  **Sozlamalar → "O'chirish uchun bosib turing"**.
- Keyin serverga o'tish: **Sozlamalar → Server → O'zgartirish**.

## Server bilan qanday ishlaydi

```
 Telefon (Android ilova)  ──HTTPS──▶  Bulutli server (24/7)
   grafik, signallar,                  robot, tahlil, Risk Officer,
   boshqaruv, kill switch              Equity Guardian, jurnal, broker
```

- **Robot serverda ishlaydi.** Telefon uxlasa, internet uzilsa yoki ilova yopilsa ham robot ishlashda davom
  etadi. Stop-loss, kunlik limit (−5%) va kill switch qoidalari ham serverda.
- **Ilova — pult.** U faqat server manzilini saqlaydi. Parol, API kalitlar va pul hisoblari telefonda yo'q.
- Telefon 24/7 robot uchun server bo'la olmaydi: Android fondagi ilovalarni to'xtatadi, telefon uxlaydi.
  Hech qachon o'chmaydigan robot uchun bulutli server kerak.

## 1-qadam. Server olish (bir marta)

Ubuntu 22.04 yoki 24.04, kamida **1 GB RAM** (2 GB yaxshiroq), ochiq IP manzil.

| Variant | Narx | Izoh |
|---|---|---|
| Oracle Cloud "Always Free" | bepul | Tasdiqlash uchun bank kartasi so'raladi; ba'zan bo'sh joy bo'lmaydi |
| Google Cloud "e2-micro" (free tier) | bepul | 1 GB RAM, faqat ba'zi AQSh hududlarida; karta so'raladi |
| Arzon VPS (Hetzner, DigitalOcean, Vultr va boshq.) | taxminan $4–6 / oy | Eng oddiy va barqaror yo'l |

Bepul tariflar shartlari o'zgarib turadi — provayder saytida tekshiring.

Oracle'da server yaratishda **"Always Free-eligible"** belgili variantni tanlang: rasm (image) —
**Canonical Ubuntu 22.04/24.04**, shakl (shape) — **VM.Standard.E2.1.Micro** (1 GB) yoki joy bo'lsa
**VM.Standard.A1.Flex** (ARM, 1–4 OCPU). Oracle Ubuntu'sidagi ichki firewall'ni `install.sh` o'zi ochadi;
"Security list"da 80 va 443 portlarini ochish esa sizning qadamingiz.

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

APK'ni GitHub o'zi yig'adi (Actions → "Android APK"). `apps/frontend` yoki `apps/backend/app` o'zgarsa,
yangi build avtomatik chiqadi. Yangi versiya eskisining ustiga o'rnatiladi, telefondagi demo ma'lumotlar
saqlanib qoladi. Agar Android baribir "o'rnatib bo'lmaydi" desa (masalan, birinchi yangilanishda), eski
ilovani o'chirib, yangisini o'rnating: serverdagi ma'lumotlar saqlanadi, telefondagi demo robot esa
boshidan boshlanadi.

## 5-qadam. Ulanish

1. Ilovani oching → pastdagi **Server manzili**ga `1-2-3-4.sslip.io` ni yozing → **Tekshirish**.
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

Two ways to run it:

- **On the phone (no server, DEMO only):** install the APK, tap **"Run on this phone"**. The real backend
  runs inside the app (Python in WebAssembly via Pyodide), with the same risk rules, on synthetic prices.
  It works only while the app is open; balance, history and open demo positions are kept on the phone and
  continue from the same prices next time. No real-money mode here.
- **On a server (24/7):** the Android app is a remote control that stores only the server address.

Server setup from a phone:

1. Rent or get a free Ubuntu server with ports 80/443 open.
2. Open its browser console and run the three commands above. `infra/install.sh` installs Docker, creates
   `.env` with fresh secrets, gets free HTTPS via `<ip>.sslip.io` + Let's Encrypt, and starts the lite stack in DEMO.
3. Install the APK from the repo's **Releases → android-latest** (built by GitHub Actions).
4. Enter the address in the app, register (first user = admin), then run `robotctl.sh lock` and enable 2FA.

Real-money mode can only be enabled on the server, by hand. No push notifications yet.
