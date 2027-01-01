# Bepul hosting: Render + Neon (kartasiz)

Bu yo'lda **uchta bepul akkaunt** yetadi:

| Xizmat | Nima uchun | Cheklov |
|---|---|---|
| **GitHub** | Kodni saqlash va Render'ga uzatish | bepul |
| **Neon** | PostgreSQL baza | 1 GB, 100 CU-soat/oy |
| **Render** | Sayt + API bitta servisda | 750 soat/oy, 512 MB |

Cloudinary, Netlify va alohida frontend server **kerak emas**: Next.js sayti statik fayl sifatida FastAPI ichida beriladi, rasmlar esa bazadagi `member_photos` jadvalida saqlanadi.

---

## 1. Kodni GitHub'ga yuklash

Birinchi commit allaqachon tayyorlangan, shuning uchun faqat GitHub'da **yangi bo'sh repository** yarating (Private bo'lsa ham bo'ladi), README qo'shmang. Keyin loyiha papkasida (`gym-antigravity`) PowerShell ochib, quyidagini bajaring:

```powershell
git remote add origin https://github.com/FOYDALANUVCHI/gym.git
git branch -M main
git push -u origin main
```

Parol so'rasa, GitHub'da **Settings → Developer settings → Personal access tokens** dan token yarating va parol o'rniga uni qo'ying. Eng osoni — **GitHub Desktop** dasturi.

> `.gitignore` bazani, rasmlarni va `.env` fayllarini avtomatik chiqarib tashlaydi. Maxfiy ma'lumot GitHub'ga tushmaydi.

---

## 2. Neon — baza

1. [neon.com](https://neon.com) → **Sign up** (GitHub bilan kirish eng tez).
2. **Create project** → Region: **Frankfurt** (O'zbekistonga eng yaqin).
3. Loyiha ochilgach **Connection string** ni nusxalang.

Muhim: **Direct connection** qatorini oling, **Pooler** emas. Ko'rinishi:

```
postgresql://neondb_owner:PAROL@ep-cool-name-123456.eu-central-1.aws.neon.tech/neondb?sslmode=require
```

Bu qatorni vaqtincha saqlab turing — 3 va 4-qadamda kerak.

---

## 3. Render — sayt va API

1. [render.com](https://render.com) → **Sign up with GitHub**.
2. **New → Blueprint** → repository'ni tanlang.
3. Render `render.yaml` faylini o'qiydi va `DATABASE_URL` so'raydi — **Neon connection string**ni qo'ying.
4. **Apply** → birinchi build 5–10 daqiqa davom etadi.
5. Tayyor bo'lgach URL ochiladi: `https://gym-xxxx.onrender.com`

`SECRET_KEY` Render tomonidan avtomatik generatsiya qilinadi.

Ixtiyoriy: **Environment** bo'limida `INITIAL_ADMIN_PASSWORD` (kamida 8 belgi)
va `INITIAL_PROFIT_PIN` (3–8 raqam) qo'yishingiz mumkin. Bo'sh qoldirsangiz,
ilova kuchli tasodifiy qiymatlarni yaratib, ularni birinchi ishga tushish
logida bir marta ko'rsatadi.

---

## 4. Mavjud ma'lumotlarni ko'chirish

Neon connection string'ini `backend\.env.neon` fayliga yozing (bu fayl `.gitignore` ichida, GitHub'ga tushmaydi):

```
DATABASE_URL=postgresql://neondb_owner:PAROL@ep-...neon.tech/neondb?sslmode=require
```

Keyin bu kompyuterda, `backend` papkasida:

```powershell
.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres
```

Skript avval `DATABASE_URL` muhit o'zgaruvchisini, u bo'lmasa `backend\.env.neon` faylini o'qiydi. Parolni chatga yoki terminal tarixiga yozish shart emas.

Skript:
- bazani Alembic bilan yaratadi,
- 4 mijoz, tariflar, obunalar, loglarni ko'chiradi,
- `static/photos` dagi rasmlarni bazaga joylaydi,
- buzilgan bog'lanishli eski qatorlarni (masalan, `mem1` orphan obuna) o'tkazib yuboradi va nomini chiqaradi.

Agar sayt allaqachon bir marta ochilgan bo'lsa, bazada faqat birinchi ishga tushirishda yaratilgan admin va PIN yozuvi bo'ladi — skript ularni o'zi almashtiradi. Agar siz saytda yangi mijoz qo'shib ulgurgan bo'lsangiz, skript xavfsizlik uchun to'xtaydi. O'sha holatda `FORCE=1` faqat manzil bazasini **butunlay tozalab**, SQLite nusxasini yozishini unutmang.

Ma'lumot ko'chirilgach saytni yangilang — mijozlar va rasmlar joyida bo'lishi kerak.

---

## 5. Birinchi kirish va xavfsizlik

1. **Render → Logs** bo'limida birinchi ishga tushish yozuvlarini oching. U yerda
   `Birinchi admin yaratildi: username=... password=...` va
   `Moliyaviy bo'lim PIN'i yaratildi: ...` qatorlari bo'ladi — parol va PIN'ni
   hoziroq saqlab oling (ular faqat bir marta ko'rsatiladi).
   Agar Render Environment'da `INITIAL_ADMIN_PASSWORD` / `INITIAL_PROFIT_PIN`
   bergan bo'lsangiz, logdagi o'rniga o'sha qiymatlarni ishlating.
2. Saytga `admin` va shu parol bilan kiring.
3. Chap pastdagi **kalit** belgisi orqali parolni, Moliya bo'limidagi **PIN**
   tugmasi orqali PIN'ni almashtiring.

> Ommaviy URL bo'lsa ham logdagi vaqtinchalik parol/PIN'ni hech kimga bermang
> va birinchi kirishdan keyin ularni almashtiring.

---

## 6. Telefonga o'rnatish (PWA)

1. Telefonda Chrome'da saytni oching.
2. Menyu (⋮) → **"Add to Home screen"** / **"Ilovaga qo'shish"**.
3. Ekranda ikonka paydo bo'ladi, brauzer qatori ko'rinmaydi — APK kabi ishlaydi.

HTTPS bo'lgani uchun rasm yuklash va galereya ishlaydi. HTTP'da telefon webcam'i ishlamaydi — bu brauzer cheklovi.

---

## 7. Uxlab qolmasligi uchun (ixtiyoriy)

Render bepul servisi **15 daqiqa** harakatsizlikdan keyin uxlaydi. Birinchi ochilish 30–60 soniya sekin bo'ladi.

Doim uyg'oq turishi uchun:

1. [uptimerobot.com](https://uptimerobot.com) → bepul akkaunt.
2. **Add New Monitor** → HTTP(s) → URL: `https://gym-xxxx.onrender.com/health` → interval **5 daqiqa**.

Bu oyiga 744 soat sarflaydi, Render'ning 750 soatlik limitiga sig'adi.

---

## 8. Yangilash

Kod o'zgargach:

```powershell
git add .
git commit -m "o'zgarish tavsifi"
git push
```

Render avtomatik qayta build qiladi. Baza va rasmlar Neon'da bo'lgani uchun **hech narsa yo'qolmaydi**.

---

## 9. Cheklovlar va ehtiyot choralari

- **512 MB RAM / 0.1 CPU** — kichik gym uchun yetarli, lekin bir vaqtda ko'p rasm yuklamang.
- **750 soat/oy** — bitta servis 24/7 ishlashi uchun yetadi (oyiga 744 soat).
- **Neon 5 GB egress/oy** — rasmlar brauzerda keshlanadi, shuning uchun amalda kam sarflanadi.
- **Backup** — Neon avtomatik zaxira qiladi, lekin oyda bir marta `pg_dump` yoki Excel eksport qilib turing.
- **Render free** — tijoriy foydalanishga ruxsat berilgan.

---

## Nosozliklar

| Belgi | Sabab / yechim |
|---|---|
| Build `npm ci` da yiqildi | `frontend/package-lock.json` GitHub'da borligini tekshiring |
| 502 / uzoq kutish | Servis uxlagan yoki build ketmoqda — 1 daqiqa kuting |
| `relation "members" does not exist` | Migratsiya ishlamagan: Render logs'da Alembic xatosini ko'ring |
| Rasm 404 | `member_photos` bo'sh — 4-qadamdagi skriptni qayta ishga tushiring yoki rasmni qayta yuklang |
| Login ishlamayapti | `SECRET_KEY` o'zgargan bo'lsa, eski tokenlar kuchga kirmaydi — qayta kiring |
| Neon "too many connections" | To'g'ri (pooler emas) connection string ishlatilganini tekshiring |

---

## Nega Cloudinary kerak emas?

Rasmlar 150 KB gacha siqiladi va to'g'ridan-to'g'ri bazaga yoziladi. 100 mijoz ≈ 15 MB — Neon'ning 1 GB limitiga bemalol sig'adi. Brauzer ularni bir yil keshda saqlaydi (`Cache-Control: immutable`, rasm o'zgarsa URL'ga `?v=` qo'shiladi).
