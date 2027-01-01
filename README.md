<div align="center">

# 🏋️ Gym Management System

**Zamonaviy gym uchun to'liq boshqaruv platformasi** — a'zolar, obunalar, davomat, moliya va hisobotlar bitta joyda.

[![Next.js 14](https://img.shields.io/badge/Next.js-14-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python-05998B?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://neon.tech/)
[![SQLite](https://img.shields.io/badge/SQLite-Dev-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

**O'zbekcha / English interfeys · Mobil-first · Real-time · Bepul hostingga tayyor**

</div>

> **Qisqacha:** Gym Management System — real gym biznesi uchun yaratilgan to'liq stack platforma. A'zolarni qabul qilishdan tortib obunalar navbati, muzlatish, tashriflar hisobi, moliyaviy hisobot, audit jurnali va ixtiyoriy Hikvision Face ID turniket integratsiyasigacha bo'lgan butun jarayonni qamrab oladi. Bitta Docker konteynerda **Render Free + Neon Free**'da bepul ishlashga hamda Oracle Cloud yoki oddiy Windows kompyuterda self-host qilishga moslashgan.
>
> **English overview:** A production-ready gym management platform built with FastAPI + Next.js 14. It covers members, tariffs, subscription queueing, freezes, attendance, cash-basis revenue reports, an UZ/EN interface, optional Hikvision Face ID integration and Telegram alerts. It runs free on Render + Neon as a single Docker service.
>
> **Business timezone:** barcha kunlik hisob-kitoblar `Asia/Tashkent` (UTC+5) bo'yicha. API timestamp'lari UTC offset bilan qaytariladi, sana maydonlari (`start_date`, `end_date`) esa kalendar kuni sifatida ishlatiladi.

---

## Mundarija

1. [Imkoniyatlar](#1-imkoniyatlar)
2. [Arxitektura va loyiha tuzilishi](#2-arxitektura-va-loyiha-tuzilishi)
3. [Texnologiyalar](#3-texnologiyalar)
4. [Tez boshlash](#4-tez-boshlash)
5. [Konfiguratsiya](#5-konfiguratsiya)
6. [Baza va migratsiyalar](#6-baza-va-migratsiyalar)
7. [API va autentifikatsiya](#7-api-va-autentifikatsiya)
8. [Biznes qoidalari](#8-biznes-qoidalari)
9. [Hikvision integratsiyasi](#9-hikvision-integratsiyasi)
10. [WebSocket](#10-websocket)
11. [Frontend](#11-frontend)
12. [Production deployment](#12-production-deployment)
13. [Yordamchi skriptlar](#13-yordamchi-skriptlar)
14. [Muammolarni bartaraf etish](#14-muammolarni-bartaraf-etish)
15. [Xavfsizlik](#15-xavfsizlik)

---

## 1. Imkoniyatlar

### A'zolar va obunalar

- A'zolarni ro'yxatga olish, qidirish, filtrlash, tahrirlash va arxivlash
- Surat/yuzni yuklash, JPEG optimizatsiyasi va `member_photos` jadvalida saqlash
- Tariflar: muddatli (`UNLIMITED_DAYS`) va tashriflar soni bilan cheklangan (`LIMITED_VISITS`)
- Obunalar navbati: amaldagi obuna tugamaguncha yangi obuna keyingi kunga rejalashtiriladi
- Muzlatish (freeze): joriy va kelajakdagi muzlatishlar, avtomatik faollashtirish/ochish, obuna muddatini uzaytirish
- Bloklash/blokdan chiqarish — faol obuna va muzlatish holatini hisobga oladi
- Tashrif qo'lda qo'shish va obunani qayta faollashtirish
- A'zo kartochkasida to'lovlar, obunalar, muzlatishlar va to'liq tarix

### Davomat va real-time

- Dashboard va Moliya sahifasi WebSocket orqali real vaqtda yangilanadi
- Real-time WebSocket: so'nggi tashriflar, KPI va grafiklar avtomatik yangilanadi
- Turniket eventlari: `FACE_VERIFIED`, `MANUAL_BUTTON`, `DENIED_EXPIRED`, `DENIED_UNKNOWN`
- Kirish/chiqish (IN/OUT) yo'nalishini aniqlash, `is_inside` holati va eskirgan tashriflarni avtomatik yopish
- Mock rejimda realistik tashrif simulyatori: ertalabki (07–09) va kechki (17–20) piklar bilan ikki cho'qqili soatlik taqsimot
- Simulyator kun davomida IN/OUT juftliklarini haqiqiy vaqtda yozadi va WebSocket orqali uzatadi

### Moliya va hisobotlar

- **Moliya bo'limi (`/profit`, faqat `OWNER`, PIN bilan himoyalangan):** tushumlar, davr hisobotlari, grafiklar, to'lovlar jurnali va Excel eksport
- **Tarix (`/history`):** oylik biznes tarixi — tushum, to'lovlar soni, yangi a'zolar, faol obunalar, tarif va to'lov usuli kesimida
- **Jurnal (`/history/journal`):** barcha kirish/chiqish, obuna va admin amallari; kategoriya filtrlari, qidiruv, snapshot, izohlar va Excel eksport
- To'lov usullari: naqd pul, karta/terminal, Click, Payme, boshqa
- Daromad kassa usulida (cash-basis) hisoblanadi; bekor qilingan obunalar hisobga kirmaydi

### Xavfsizlik

- Repoda tayyor (standart) admin paroli yoki PIN yo'q
- Birinchi ishga tushirishda kuchli tasodifiy parol va PIN yaratiladi yoki `INITIAL_*` muhit o'zgaruvchilaridan olinadi
- JWT (HS256) + bcrypt, login urinishlarini cheklash (`429` + `Retry-After`)
- "Remember me" — 365 kungacha amal qiladigan token
- Rollarga asoslangan kirish: `OWNER` va `RECEPTION`
- Production himoyasi: zaif `SECRET_KEY` yoki `CORS_ORIGINS=*` bilan ilova ishga tushmaydi
- Ixtiyoriy webhook maxfiy kaliti (`HIKVISION_WEBHOOK_SECRET`)

### Foydalanuvchi tajribasi va integratsiyalar

- To'liq o'zbekcha/inglizcha interfeys (`UZ` / `EN`) — sahifalar, tugmalar, modallar, filtrlar, xatolar va sanalar
- Light/dark mavzu, mobil-first moslashuvchan dizayn
- PWA manifest: Android Chrome'da HTTPS orqali bosh ekranga o'rnatish mumkin
- Telegram ogohlantirishlari (qo'lda ochilish va muhim hodisalar)
- Excel hisobotlari (`openpyxl`)
- Alembic migratsiyalari va eski SQLite bazasini xavfsiz `stamp` qilish
- Hikvision Face ID turniket integratsiyasi (ixtiyoriy; mock rejim bilan sinash mumkin)
- Bitta konteynerda Render Free + Neon Free'da ishlash; rasmlar bazada saqlanadi, persistent disk kerak emas

---

## 2. Arxitektura va loyiha tuzilishi

### Yuqori darajadagi sxema

```mermaid
flowchart LR
    Phone["📱 Telefon / Brauzer<br/>PWA (UZ/EN)"] -->|HTTPS| Web

    subgraph Container["Bitta servis / konteyner"]
        Web["Next.js 14<br/>statik UI yoki SSR"]
        API["FastAPI<br/>REST + WebSocket"]
        Sched["Background scheduler<br/>obuna · freeze · visit simulator"]
        Web -->|/api/v1 · /ws| API
        Sched --> API
    end

    API --> DB[(PostgreSQL / SQLite)]
    API --> Photos[(member_photos / static)]
    Terminal["Hikvision Face ID<br/>(ixtiyoriy)"] -. webhook .-> API
    API -. Telegram .-> TG["Telegram bot"]
```

### Deployment shakllari

| Rejim | Tarkib | Baza | Izoh |
|-------|--------|------|------|
| **Render + Neon (tavsiya)** | Root `Dockerfile`: Next.js statik eksporti + FastAPI bitta konteynerda | Neon PostgreSQL | Bepul, kartasiz; same-origin; rasmlar `member_photos` jadvalida |
| **Oracle Cloud / VPS** | `docker-compose.yml`: backend + frontend + Caddy (HTTPS/WebSocket) | SQLite (`./data/gym.db`) | Doimiy disk, avtomatik backup, Caddy TLS |
| **Lokal Windows** | `start.bat` / alohida backend + frontend | SQLite (`backend/gym.db`) | Telefon bilan LAN orqali foydalanish |

### Loyiha tuzilishi

```
gym-antigravity/
├── backend/
│   ├── app/
│   │   ├── api/v1/
│   │   │   ├── auth.py           # login, parol va profit PIN
│   │   │   ├── members.py        # a'zolar CRUD, rasm, bloklash
│   │   │   ├── tariffs.py        # tariflar CRUD
│   │   │   ├── subscriptions.py  # obuna, freeze/unfreeze, tashrif qo'shish
│   │   │   ├── logs.py           # jurnal, filtrlar, Excel eksport
│   │   │   ├── hardware.py       # Hikvision webhook, mock-event, occupancy
│   │   │   ├── websocket.py      # token bilan autentifikatsiya qilingan WS
│   │   │   ├── dashboard.py      # KPI va grafik ma'lumotlari
│   │   │   ├── history.py        # oylik biznes tarixi
│   │   │   └── profit.py         # moliyaviy hisobotlar
│   │   ├── core/
│   │   │   ├── config.py         # Pydantic Settings (.env)
│   │   │   ├── database.py       # async engine + Alembic init_db()
│   │   │   ├── security.py       # JWT, bcrypt, login throttle
│   │   │   ├── time.py           # Tashkent sana/vaqt yordamchilari
│   │   │   └── validation.py     # telefon normalizatsiyasi
│   │   ├── models/               # SQLAlchemy modellari
│   │   ├── schemas/              # Pydantic v2 sxemalari
│   │   ├── services/
│   │   │   ├── subscription_service.py
│   │   │   ├── scheduler.py
│   │   │   ├── visit_simulator.py
│   │   │   ├── hardware_sync_service.py
│   │   │   ├── hikvision_service.py
│   │   │   ├── image_service.py
│   │   │   └── telegram_service.py
│   │   └── main.py
│   ├── alembic/                  # migratsiyalar
│   ├── scripts/                  # ma'lumot va maintenance skriptlari
│   ├── alembic.ini
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── (auth)/login/
│       │   └── (dashboard)/
│       │       ├── page.tsx      # dashboard
│       │       ├── members/      # a'zolar va a'zo kartochkasi
│       │       ├── history/      # oylik tarix va jurnal
│       │       ├── tariffs/      # tariflar
│       │       └── profit/       # moliyaviy bo'lim
│       ├── components/
│       ├── hooks/use-websocket.ts
│       └── lib/                  # api, i18n, types
├── deploy/                       # Render / Oracle yo'riqnomalari, Caddy, backup
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── start.bat / start-backend.bat / start-frontend.bat / start-production.bat
└── README.md
```

---

## 3. Texnologiyalar

| Qatlam | Texnologiya |
|--------|-------------|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| Baza | SQLite (dev) / PostgreSQL (production, Neon) |
| Migratsiyalar | Alembic |
| Auth | JWT (HS256) + bcrypt, login throttle |
| Real-time | Native WebSocket (token bilan) |
| Hardware | Hikvision ISAPI, HTTP Digest Auth, multipart webhook |
| Alerts | aiogram 3.x (Telegram Bot API) |
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| UI | Recharts, Lucide React, Radix UI |
| i18n | O'zbekcha / English (`frontend/src/lib/i18n.tsx`) |
| Webcam | react-webcam |
| Hisobotlar | openpyxl (Excel), Pillow (rasm optimizatsiyasi) |
| Deployment | Docker, Render Blueprint, Neon, Docker Compose + Caddy |

---

## 4. Tez boshlash

### Talablar

- Python 3.11+
- Node.js 18.17+ (20 LTS tavsiya etiladi)
- Hikvision terminal (ixtiyoriy; mock rejim mavjud)
- Docker (ixtiyoriy; production konteyner uchun)

### Bir buyruq bilan (Windows)

```bat
start.bat
```

Launcher backend va frontendni tekshiradi, kerak bo'lsa ishga tushiradi va ilovani ochadi. To'xtatish uchun `stop.bat`.

### Backend (qo'lda)

`start-backend.bat` faylini ishga tushiring yoki qo'lda:

```bat
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- API: <http://localhost:8000>
- Swagger: <http://localhost:8000/docs>
- Health: <http://localhost:8000/health>

### Frontend (qo'lda)

`start-frontend.bat` faylini ishga tushiring yoki qo'lda:

```bat
cd frontend
npm install
npm run dev
```

- Ilova: <http://localhost:3000>

### Tez rejim (kundalik foydalanish)

Next.js dev rejimi har bir sahifani birinchi marta ochganda compile qiladi. Kundalik foydalanish uchun:

```bat
start-frontend-fast.bat
```

Bu skript:

- `node_modules` bo'lmasa o'rnatadi;
- manba fayllar o'zgargan bo'lsa bir marta `npm run build` qiladi;
- keyin `npm run start` bilan tayyor production build'ni ishga tushiradi.

Sahifalar orasidagi o'tish shu sababli ancha tez bo'ladi. Kod o'zgartirilsa, skriptni qayta ishga tushirish kifoya. Hot reload kerak bo'lsa, `start-frontend.bat` development rejimida qoladi.

> **Eslatma:** OneDrive sinxronizatsiyasi va antivirus `node_modules`/`.next` bilan ishlashni sekinlashtirishi mumkin. Imkon bo'lsa, loyihani OneDrive tashqarisiga ko'chiring yoki bu papkalarni sinxronizatsiyadan chiqaring.

### Boshlang'ich kirish

Repoda tayyor (standart) parol yoki PIN yo'q. Ular birinchi ishga tushirishda xavfsiz tarzda yaratiladi:

- Agar `INITIAL_ADMIN_PASSWORD` va `INITIAL_PROFIT_PIN` muhit o'zgaruvchilari berilgan bo'lsa, aynan o'shalar ishlatiladi (`INITIAL_PROFIT_PIN` bo'sh qoldirilsa — tasodifiy PIN yaratiladi).
- Aks holda ilova kuchli tasodifiy parol va 6 xonali PIN yaratib, ularni **faqat bir marta** ishga tushish logida ko'rsatadi:
  - Render'da **Logs** bo'limi,
  - lokalda backend terminali.
- Admin logini standart bo'yicha `admin` (`INITIAL_ADMIN_USERNAME` bilan o'zgartirish mumkin).
- Parol kamida 8 belgi, `INITIAL_PROFIT_PIN` esa 3–8 ta raqam bo'lishi shart.

> **Muhim:** birinchi kirishdan keyin logda ko'rsatilgan parolni sidebar → **Parolni o'zgartirish** orqali, PIN'ni esa Moliya bo'limidagi **PIN** tugmasi orqali almashtiring. Logdagi vaqtinchalik qiymatlarni hech kimga bermang.
>
> Ushbu qiymatlar faqat yangi (bo'sh) bazada yaratiladi. Mavjud bazada admin va PIN allaqachon bo'lsa, ular o'zgartirilmaydi.

### Telefon (Android) orqali foydalanish

Telefon va server bitta Wi-Fi/LAN tarmog'ida bo'lishi kerak. API so'rovlari Next.js orqali proksi qilinadi, shuning uchun telefon uchun faqat `3000`-port yetarli.

1. Kompyuterning LAN IP manzilini aniqlang: `ipconfig` → **IPv4 Address**.
2. Telefon brauzerida oching: `http://<LAN-IP>:3000` (masalan `http://192.168.100.177:3000`).
3. Login sahifasida `admin` va birinchi ishga tushirishda ko'rsatilgan parolni kiriting (yuqoridagi *Boshlang'ich kirish*).
4. Chrome menyusidan **"Bosh ekranga qo'shish"** qilib, ilova kabi ishlatish mumkin.
5. Windows Firewall'da `3000`-portga ruxsat bering. Buyruqni **Administrator** sifatida ochilgan cmd'da bajaring:

   ```bat
   netsh advfirewall firewall add rule name="Gym Frontend 3000" dir=in action=allow protocol=TCP localport=3000 profile=private,public
   ```

6. Dashboardning real-time yangilanishlari (WebSocket) uchun `8000`-port ham ochiq bo'lsin:

   ```bat
   netsh advfirewall firewall add rule name="Gym Backend 8000" dir=in action=allow protocol=TCP localport=8000 profile=private,public
   ```

   > Windows tarmoq profilini **Private** qilish tavsiya etiladi (Wi-Fi → xususiyatlar → Network profile → Private). Profil **Public** bo'lsa ham yuqoridagi qoidalar ishlaydi; ishonchsiz ochiq Wi-Fi'da portlarni ochmang.

Telefonda mijoz qo'shish, mijozlar ro'yxati, obuna holati, tugash sanasi va qolgan tashriflarni ko'rish mumkin. Kamera orqali rasm olish (webcam) faqat HTTPS'da ishlaydi; oddiy HTTP'da galereyadan rasm yuklanadi.

> LAN IP router tomonidan o'zgarishi mumkin. Router'da kompyuter uchun **DHCP reservation** qilib qo'yish tavsiya etiladi. Agar telefon baribir ulanmasa, router'dagi **AP isolation / client isolation** sozlamasini o'chiring.

---

## 5. Konfiguratsiya

Backend sozlamalari `backend/.env` faylidan o'qiladi (namuna: `backend/.env.example`).

```env
# development | production
ENVIRONMENT=development

# Baza
DATABASE_URL=sqlite+aiosqlite:///./gym.db
# PostgreSQL uchun: DATABASE_URL=postgresql+asyncpg://user:pass@localhost/gymdb

# Xavfsizlik
SECRET_KEY=change-me-to-a-random-48-character-secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480
CORS_ORIGINS=http://localhost:3000,http://localhost:3001

# Birinchi kirish (bo'sh qoldirilsa, tasodifiy qiymatlar logda chiqadi)
INITIAL_ADMIN_USERNAME=admin
INITIAL_ADMIN_PASSWORD=
INITIAL_PROFIT_PIN=

# Hikvision
HIKVISION_HOST=192.168.1.64
HIKVISION_PORT=80
HIKVISION_USERNAME=admin
HIKVISION_PASSWORD=<qurilma-paroli>
HIKVISION_MOCK_MODE=True
HIKVISION_WEBHOOK_SECRET=

# Mock rejimda tashriflarni simulyatsiya qilish
SIMULATE_VISITS=True

# Zal sig'imi
GYM_CAPACITY=100

# Telegram
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALERT_CHAT_ID=

# Fayl saqlash
STATIC_DIR=./static
SNAPSHOT_DIR=./static/snapshots
```

Kuchli `SECRET_KEY` yarating:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

| Sozlama | Tavsif |
|---------|--------|
| `ENVIRONMENT` | `production` bo'lsa, zaif `SECRET_KEY` yoki `CORS_ORIGINS=*` bilan ilova ishga tushmaydi |
| `SECRET_KEY` | JWT imzolash kaliti; productionda kamida 32 belgi va tasodifiy qiymat |
| `DATABASE_URL` | SQLite (`sqlite+aiosqlite:///...`) yoki PostgreSQL (`postgresql+asyncpg://...` yoki `postgresql://...`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Oddiy login tokeni amal qilish muddati (default 480 daqiqa) |
| `CORS_ORIGINS` | Vergul bilan ajratilgan aniq frontend domenlari. Productionda `*` ishlatilmaydi |
| `INITIAL_ADMIN_USERNAME` | Birinchi OWNER admin logini (default `admin`) |
| `INITIAL_ADMIN_PASSWORD` | Birinchi admin paroli (8–72 belgi). Bo'sh bo'lsa tasodifiy yaratiladi |
| `INITIAL_PROFIT_PIN` | Moliyaviy PIN (3–8 ta raqam). Bo'sh bo'lsa tasodifiy 6 xonali PIN yaratiladi |
| `HIKVISION_HOST` / `HIKVISION_PORT` | Terminal manzili |
| `HIKVISION_USERNAME` / `HIKVISION_PASSWORD` | Terminal ISAPI hisob ma'lumotlari |
| `HIKVISION_MOCK_MODE` | `True` bo'lsa real terminalga so'rov yuborilmaydi |
| `HIKVISION_WEBHOOK_SECRET` | Bo'sh bo'lmasa, webhook `X-Webhook-Secret` header yoki `?secret=` talab qiladi |
| `SIMULATE_VISITS` | `True` bo'lsa mock rejimda kunlik realistik tashriflar generatsiya qilinadi. Real turniket ulanganda `False` qiling |
| `GYM_CAPACITY` | Zal sig'imi (occupancy/health hisob-kitoblari uchun) |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_ALERT_CHAT_ID` | Telegram ogohlantirishlari |
| `STATIC_DIR` / `SNAPSHOT_DIR` | Statik fayllar va snapshot papkalari |

---

## 6. Baza va migratsiyalar

Ilova ishga tushganda `init_db()` avtomatik ravishda:

1. Alembic'dan oldin yaratilgan mavjud bazani aniqlaydi va uni `07bb5fcd9020` (initial schema) bilan **stamp** qiladi — ma'lumotlar o'chmaydi.
2. Eski bazada yetishmayotgan jadvallarni yaratadi.
3. Alembic migratsiyalarini `head` gacha qo'llaydi; eski sxema (`Float` pul maydonlari, qisqa `event_type`) `3496fe2dcde8` revision bilan normalizatsiya qilinadi.
4. Yangi (bo'sh) bazada barcha jadvallar migratsiyalar orqali yaratiladi.

Qo'lda buyruqlar:

```bat
cd backend
.venv\Scripts\alembic current
.venv\Scripts\alembic upgrade head
.venv\Scripts\alembic revision --autogenerate -m "describe change"
```

> **Birinchi ishga tushirishdan oldin** `backend\gym.db` nusxasini saqlab qo'ying:
> `copy backend\gym.db backend\gym.db.backup`

Asosiy jadvallar: `admins`, `members`, `member_photos`, `tariffs`, `subscriptions`, `freezes`, `access_logs`, `hardware_sync_tasks`, `app_settings`.

---

## 7. API va autentifikatsiya

Barcha biznes endpoint'lari JWT talab qiladi (webhook va health bundan mustasno):

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"<ADMIN_PAROL>"}'
```

`<ADMIN_PAROL>` o'rniga birinchi ishga tushirishda logda ko'rsatilgan yoki `INITIAL_ADMIN_PASSWORD`da berilgan parolni qo'ying.

Javobdagi `access_token` ni har bir so'rovda yuboring:

```
Authorization: Bearer <access_token>
```

- Login urinishlari IP + username bo'yicha cheklangan (`429` va `Retry-After`).
- `remember_me: true` bo'lsa token 365 kungacha amal qiladi.
- Parolni o'zgartirish: `POST /api/v1/auth/change-password`

  ```json
  { "current_password": "...", "new_password": "kamida-8-belgi" }
  ```

### Endpoint'lar

Barcha manzillar `/api/v1` prefiksi bilan boshlanadi. To'liq interaktiv hujjat: <http://localhost:8000/docs>.

| Guruh | Asosiy endpoint'lar |
|-------|---------------------|
| **Auth** | `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password`, `POST /auth/verify-profit-pin`, `POST /auth/set-profit-pin`, `POST /auth/register` (OWNER) |
| **Members** | `GET /members`, `POST /members`, `GET/PATCH/DELETE /members/{id}`, `POST /members/{id}/photo`, `POST /members/{id}/block`, `POST /members/{id}/unblock` |
| **Tariffs** | `GET /tariffs`, `POST /tariffs`, `PATCH /tariffs/{id}`, `DELETE /tariffs/{id}` |
| **Subscriptions** | `GET /subscriptions`, `GET /subscriptions/member/{member_id}`, `POST /subscriptions`, `DELETE /subscriptions/{id}`, `POST /subscriptions/{id}/freeze`, `POST /subscriptions/freeze/{freeze_id}/unfreeze`, `POST /subscriptions/{id}/add-visits`, `PATCH /subscriptions/{id}` |
| **Logs** | `GET /logs`, `GET /logs/manual-openings`, `PATCH /logs/{id}/note`, `GET /logs/export/excel` |
| **History** | `GET /history?month=YYYY-MM` — oylik tushum, to'lovlar, yangi a'zolar va obunalar |
| **Dashboard** | `GET /dashboard/stats`, `GET /dashboard/activity` |
| **Profit** | `GET /profit/?date_from=...&date_to=...`, `GET /profit/export/excel` (faqat OWNER) |
| **Hardware** | `POST /hardware/hikvision/events`, `POST /hardware/mock-event`, `GET /hardware/occupancy`, `POST /hardware/occupancy/{member_id}/checkout`, `GET /hardware/sync/status`, `POST /hardware/sync/retry` |
| **WebSocket** | `WS /api/v1/ws/live-monitor?token=<access_token>` |

### Moliyaviy API

Moliyaviy endpoint'lar faqat `OWNER` roli uchun ochiq. Moliyaviy bo'lim PIN bilan himoyalangan UI orqali ochiladi, ammo API darajasida ham OWNER tekshiriladi.

| Metod | Endpoint | Vazifa |
|-------|----------|--------|
| `GET` | `/api/v1/profit/?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD` | Daromad statistikasi, grafiklar va tranzaksiyalar |
| `GET` | `/api/v1/profit/export/excel` | Bitta varaqli daromad hisoboti (Excel) |

`/api/v1/profit/` quyidagi filtrlarni qabul qiladi: `date_from`, `date_to`, `tariff_id`, `admin_id`, `payment_method`, `include_deleted`. Barcha summalar faqat faol (bekor qilinmagan) obunalar bo'yicha hisoblanadi.

---

## 8. Biznes qoidalari

### Sana oralig'i

- `start_date` va `end_date` **inklyuziv**: 30 kunlik tarif bugun boshlansa, 30-kuni tugaydi.
- Kun almashinuvi Tashkent (UTC+5) bo'yicha aniqlanadi.
- API'dagi `timestamp` maydonlari UTC offset bilan qaytariladi.

### Obunalar

- A'zo yangi yaratilganda terminalga qo'shiladi, lekin obuna bo'lmaguncha holati `EXPIRED` (kirish yopiq).
- Amaldagi obuna tugamagan bo'lsa, yangi obuna **navbatga** qo'yiladi va mavjud obuna tugagach keyingi kundan boshlanadi.
- Kelajakdagi obuna darhol kirish huquqi bermaydi; scheduler kun kelganda faollashtiradi.

### Muzlatish (freeze)

- Joriy sanaga to'g'ri keladigan muzlatish a'zoni darhol `FROZEN` qiladi va terminalda yopadi.
- Kelajakdagi muzlatish rejalashtirilgan holda qoladi; scheduler boshlanish kunida faollashtiradi.
- Muzlatish tugaganda obuna `end_date` muzlatilgan kunlar soniga uzaytiriladi.
- Erta ochishda faqat haqiqatda o'tgan kunlar hisobga olinadi.

### Bloklash

- Bloklangan a'zo turniketda rad etiladi.
- Blokdan chiqarishda faol obuna va faol muzlatish qayta tekshiriladi: muzlatish bo'lsa `FROZEN`, obuna bo'lsa `ACTIVE`, aks holda `EXPIRED`.

### Tashrif limiti

- Cheklangan tarifda tashrif faqat **kirishda** kamayadi, chiqishda emas.
- Oxirgi tashrif ishlatilganda obuna nofaol bo'ladi va terminalda foydalanuvchi `Valid.enable=false` bilan yopiladi (`userType: "normal"` saqlanadi).
- Tashrif qo'lda qo'shilsa va muddat tugamagan bo'lsa, obuna qayta faollashadi.

### Muzlatish / o'chirish

- A'zo arxivlanganda faol obunalar nofaol qilinadi, faol muzlatishlar yopiladi va terminaldan o'chiriladi.
- Obuna o'chirilganda moliyaviy audit uchun yozuv saqlanadi (soft delete).

### Moliyaviy hisob

- Daromad kassa usulida (`cash-basis`) obuna yaratilgan sana bo'yicha hisoblanadi; bekor qilingan obunalar daromadga kirmaydi.
- Moliyaviy bo'lim faqat tushumlarni hisoblaydi: xarajat, sof foyda va kassa balansi yuritilmaydi.
- Sana oralig'i inklyuziv va Tashkent (UTC+5) kalendar kuni bo'yicha.

### Tashrif simulyatori (mock rejim)

`SIMULATE_VISITS=True` bo'lganda tizim jismoniy turniket bo'lmaganda ham kunlik davomatni realistik ko'rsatadi:

- Har bir mos a'zo uchun kunlik tashrif deterministik rejalashtiriladi (bir a'zo, bir kun, ko'pi bilan bir tashrif).
- Tashriflar 06:00–21:59 oralig'ida taqsimlanadi: ertalabki pik 07–09, kechki pik 17–20, tushlik payti sokin.
- Rejalashtirilgan vaqt kelganda IN, sessiya tugaganda OUT yozuvlari **haqiqiy vaqtda** qo'shiladi va WebSocket orqali uzatiladi.
- Cheklangan tarifli a'zolarda qolgan tashriflar hisobga olinadi — simulyatsiya a'zoni muddatidan oldin tugatmaydi.
- Takroriy ishga tushirishlar dublikat yaratmaydi.

---

## 9. Hikvision integratsiyasi

### Webhook

Terminal quyidagi manzilga event yuboradi:

```
POST http://<server-ip>:8000/api/v1/hardware/hikvision/events?secret=<HIKVISION_WEBHOOK_SECRET>
```

`HIKVISION_WEBHOOK_SECRET` o'rnatilgan bo'lsa, maxfiy kalit `X-Webhook-Secret` header yoki `?secret=` query parametri orqali yuborilishi shart. Hikvision qurilma sozlamalarida odatda faqat URL kiritiladi, shuning uchun query parametridan foydalaning.

Webhook ochiq qoladi (token talab qilmaydi), chunki turniket JWT yubora olmaydi. Maxfiy kalitni productionda albatta o'rnating.

### Real Hikvision terminalni ulash

1. `backend/.env` da qurilma manzilini va parolni yozing:

   ```env
   HIKVISION_HOST=192.168.1.64
   HIKVISION_PORT=80
   HIKVISION_USERNAME=admin
   HIKVISION_PASSWORD=<qurilma paroli>
   HIKVISION_MOCK_MODE=False
   SIMULATE_VISITS=False
   HIKVISION_WEBHOOK_SECRET=<uzun tasodifiy kalit>
   ```

2. Terminal veb-interfeysida **HTTP Listening / Alarm Server** ni yoqing:
   - Server manzili: backend ishlayotgan kompyuterning LAN IP'si (masalan `192.168.1.50`)
   - Port: `8000`
   - URL: `/api/v1/hardware/hikvision/events?secret=<HIKVISION_WEBHOOK_SECRET>`
   - Access Control eventlarini va rasm/snapshot yuborishni yoqing.
3. Windows Firewall'da 8000-portga kirishga ruxsat bering:

   ```powershell
   New-NetFirewallRule -DisplayName "Gym Backend 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
   ```

4. Qurilma vaqti va vaqt zonasini tekshiring (Toshkent, UTC+5). Noto'g'ri vaqt tarix va davomatni buzadi.
5. Bitta terminal kirish va chiqish uchun ishlatilsa, yo'nalish eventda bo'lmasa tizim `member.is_inside` holatiga qarab IN/OUT ni aniqlaydi. Alohida chiqish qurilmasi bo'lsa, uning webhook URL'iga `&direction=out` qo'shing (kirish qurilmasiga `&direction=in`).
6. Tizim hozircha bitta eshik uchun `doorNo: 1`, `planTemplateNo: "1"` yuboradi. Ko'p eshikli terminal bo'lsa, bu qiymatlarni qurilma konfiguratsiyasiga moslang.
7. Yuz rasmi JPEG bo'lishi kerak; amalda kamida `640x480` o'lchamdagi, sifatli va yuzi aniq ko'rinadigan rasm ishlating. Tizim rasmni avtomatik 800px gacha kichraytiradi va 200 KB dan kichik JPEG'ga aylantiradi.
8. Ulashdan keyin tekshirish:
   - a'zo yaratib, rasm yuklang; a'zo kartochkasida `SYNCED` holatini kuting;
   - terminalda yuzni skanerlang; dashboarddagi **Recent Visits / Live Feed** bo'limida `FACE_VERIFIED` eventi chiqishi kerak;
   - `/` sahifasida bugungi kirishlar va soatlik grafik yangilanishi kerak;
   - `/history/journal` da snapshot va yo'nalish (IN/OUT) to'g'ri yozilishini tekshiring.

> Agar terminal eventni qayta-qayta yuborsa, tizim `eventID`/`serialNo`/`dateTime` bo'yicha bir soat, identifikatorsiz eventlarni esa 20 soniya ichida deduplikatsiya qiladi. Bir xil yo'nalishdagi takroriy skan 30 soniya ichida e'tiborsiz qoldiriladi.
>
> Bitta jismoniy skan bir nechta `AccessControllerEvent` yuborishi mumkin (masalan, yuz tasdiqlash va eshik eventi). Yo'nalish (`direction`) ko'rsatilmagan bunday qo'shimcha event oldingi skandan keyin 5 soniya ichida kelsa, u o'sha skanning takrori deb hisoblanadi va ikkinchi IN/OUT yozilmaydi. Aniq `direction` bilan kelgan eventlar har doim qabul qilinadi; shuning uchun alohida kirish/chiqish qurilmalarida `&direction=in` / `&direction=out` ishlatish tavsiya etiladi.
>
> `subEventType` bo'yicha: `75` muvaffaqiyatli yuz autentifikatsiyasi sifatida qabul qilinadi, `76` (yuz autentifikatsiyasi xatosi yoki eshik yopilishi) e'tiborsiz qoldiriladi. `employeeNoString` mavjud bo'lgan boshqa access eventlari ham davomat sifatida qayta ishlanadi. Har xil firmware'da subtype ma'nosi farq qilishi mumkin, shuning uchun real qurilmada birinchi skandan keyin dashboard va `/history/journal` ni albatta tekshiring.

### Event turlari

| Hikvision event | Tizim amali |
|-----------------|-------------|
| Face match | `FACE_VERIFIED`, tashrif kamayadi, WS event, occupancy yangilanadi |
| Manual/remote open | `MANUAL_BUTTON`, snapshot, Telegram, WS `manual_open_alert` |
| Noma'lum yuz | `DENIED_UNKNOWN` |
| Muddati tugagan / bloklangan | `DENIED_EXPIRED`, terminal yopiladi |

### Mock rejimda sinash

`HIKVISION_MOCK_MODE=True` bo'lsa, real terminal kerak emas. Mock endpoint autentifikatsiya talab qiladi:

```bash
# 1) Token olish (ADMIN_PAROL o'rniga o'z parolingizni qo'ying)
ADMIN_PAROL='<ADMIN_PAROL>'
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"$ADMIN_PAROL\"}" \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 2) Face event
curl -X POST "http://localhost:8000/api/v1/hardware/mock-event?event_type=face_verified&employee_no=1001&direction=IN" \
  -H "Authorization: Bearer $TOKEN"

# 3) Qo'lda ochilish
curl -X POST "http://localhost:8000/api/v1/hardware/mock-event?event_type=manual_button" \
  -H "Authorization: Bearer $TOKEN"
```

PowerShell:

```powershell
$adminPassword = '<ADMIN_PAROL>'
$login = Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8000/api/v1/auth/login" `
  -ContentType "application/json" `
  -Body (@{ username = "admin"; password = $adminPassword } | ConvertTo-Json)

Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8000/api/v1/hardware/mock-event?event_type=face_verified&employee_no=1001&direction=IN" `
  -Headers @{ Authorization = "Bearer $($login.access_token)" }
```

Mock rejim o'chirilgan bo'lsa endpoint `404` qaytaradi.

---

## 10. WebSocket

Brauzer WebSocket handshake'ida header yubora olmaydi, shuning uchun token query parametrida:

```
ws://localhost:8000/api/v1/ws/live-monitor?token=<access_token>
wss://<domen>/api/v1/ws/live-monitor?token=<access_token>
```

- Noto'g'ri yoki muddati o'tgan token: server `{"type":"auth_error"}` yuboradi va ulanishni **1008** kodi bilan yopadi.
- Frontend 1008 kodida qayta ulanishni to'xtatadi, tokenni tozalaydi va `/login` ga yo'naltiradi.
- Har 25 soniyada `{"type":"ping"}` yuboriladi.

### `access_event` formati

```json
{
  "type": "access_event",
  "event_type": "FACE_VERIFIED",
  "direction": "IN",
  "timestamp": "2026-10-30T10:30:00+00:00",
  "snapshot_url": "/static/snapshots/2026-10-30/abc.jpg",
  "member": {
    "id": "...",
    "full_name": "Ali Valiyev",
    "status": "ACTIVE",
    "is_inside": true,
    "end_date": "2026-11-29",
    "remaining_visits": null
  },
  "occupancy": { "current_count": 12, "capacity_limit": 100 }
}
```

Boshqa event turlari: `occupancy_update`, `manual_open_alert`, `subscription_created`, `subscription_cancelled`, `visits_added`, `hardware_sync_event`, `ping`, `auth_error`.

---

## 11. Frontend

### Sahifalar

| Route | Vazifa |
|-------|--------|
| `/login` | Kirish, parolni ko'rsatish/yashirish, "Remember me" |
| `/` | Dashboard: KPI kartalar, oylik/kunlik/soatlik grafiklar, status taqsimoti, tugayotgan obunalar, so'nggi tashriflar (real-time) |
| `/members` | A'zolar ro'yxati, qidiruv, filtrlar, yangi a'zo ro'yxatga olish |
| `/members/detail?id=<id>` | A'zo kartochkasi: rasm, obuna, muzlatish, to'lovlar, tarix |
| `/history` | Oylik biznes tarixi: tushum, to'lovlar, yangi a'zolar, filtrlar |
| `/history/journal` | Umumiy jurnal: kirish/chiqish, obuna va admin amallari, Excel eksport |
| `/tariffs` | Tariflar boshqaruvi |
| `/profit` | Moliyaviy hisobot: daromad, to'lovlar jurnali (faqat `OWNER`, PIN himoyasi) |

Barcha asosiy sahifalar o'zbekcha va inglizcha ishlaydi; sidebar orqali til, mavzu (light/dark) va parolni almashtirish mumkin. `manifest.webmanifest` Android Chrome'da ilovani bosh ekranga o'rnatish imkonini beradi.

### API manzillari

Lokal/LAN va same-origin productionda qo'shimcha sozlash kerak emas:

- API so'rovlari Next.js rewrite'lari orqali (`/api/v1/*`, `/static/*`) proksi qilinadi; Render'da esa FastAPI statik frontendni o'zi beradi.
- WebSocket HTTPS'da `wss://<domen>/api/v1/ws/live-monitor`, LAN HTTP'da `ws://<host>:8000/api/v1/ws/live-monitor` manzilidan foydalanadi.

Frontend va backend alohida domenlarda bo'lsa, build vaqtida quyidagilarni bering:

```env
NEXT_PUBLIC_API_URL=https://api.example.com
NEXT_PUBLIC_WS_URL=wss://api.example.com/api/v1/ws/live-monitor
```

> `NEXT_PUBLIC_*` qiymatlari build vaqtida kodga singadi. Qiymatni o'zgartirsangiz, `npm run build` ni qayta bajaring.

---

## 12. Production deployment

`start-production.bat`:

- `ENVIRONMENT=production` o'rnatadi
- `SECRET_KEY` namuna qiymatda bo'lsa ishga tushmaydi
- Backend'ni **bitta worker** bilan ishga tushiradi
- Frontend'ni har safar `npm run build` qilib, keyin `npm run start` qiladi

```bat
start-production.bat
```

### Bepul online hosting (Render + Neon, kartasiz) — tavsiya etiladi

- `render.yaml` — Render Blueprint (bitta Docker servis, free plan, Frankfurt)
- `Dockerfile` — Next.js statik eksporti + FastAPI bitta konteynerda
- `backend/scripts/migrate_sqlite_to_postgres.py` — SQLite ma'lumotlarini Neon'ga ko'chirish
- `deploy/RENDER-SETUP.md` — qadam-baqadam o'zbekcha yo'riqnoma

Qisqasi:

1. Kodni GitHub'ga push qiling.
2. [Neon](https://neon.tech)'da bepul PostgreSQL yarating va connection string oling.
3. [Render](https://render.com)'da **New → Blueprint** orqali reponi tanlang.
4. `DATABASE_URL` so'ralganda Neon connection string'ini kiriting.
5. Deploy tugagach, **Logs** bo'limidan birinchi kirish paroli va PIN'ini oling.

Rasmlar bazadagi `member_photos` jadvalida saqlanadi, shuning uchun Cloudinary ham, persistent disk ham kerak emas. Bepul Render instansi bo'sh turganda uxlab qoladi; birinchi so'rov 30–60 soniya sekinroq bo'lishi mumkin.

Batafsil: [`deploy/RENDER-SETUP.md`](deploy/RENDER-SETUP.md).

### Bepul online hosting (Oracle Cloud Always Free)

Gymda Wi-Fi va kompyuter bo'lmasa, ilovani uy kompyuterisiz 24/7 ishlatish uchun Docker + Caddy konfiguratsiyasi tayyor:

- `docker-compose.yml` — backend, frontend, Caddy (HTTPS va WebSocket proksi), ixtiyoriy `keepalive` profili
- `deploy/Caddyfile` — `/api`, `/static` va `wss://` yo'naltirish
- `deploy/ORACLE-SETUP.md` — Oracle akkauntidan birinchi kirishgacha to'liq yo'riqnoma
- `deploy/upload.ps1` — Windows'dan serverga bir buyruq bilan yuklash
- `deploy/backup.sh` — har kuni avtomatik SQLite + rasm zaxirasi

Qisqa yo'l:

```powershell
.\deploy\upload.ps1 -ServerIp PUBLIC_IP -KeyPath KEY -FirstTime -Deploy
```

Batafsil: [`deploy/ORACLE-SETUP.md`](deploy/ORACLE-SETUP.md).

### Nega bitta worker?

Quyidagi komponentlar jarayon ichida (in-process) ishlaydi:

- WebSocket ulanishlar menejeri
- Fon scheduler (freeze/obuna/occupancy va tashrif simulyatori vazifalari)
- Login throttle
- SQLite bilan ishlash

Bir nechta worker ishlatilsa, WebSocket eventlar barcha mijozlarga yetib bormaydi, scheduler bir necha marta ishlaydi va throttle holati bo'linadi. Shuning uchun bitta worker talab qilinadi.

Bir nechta worker kerak bo'lsa, avval quyidagilarni alohida xizmatlarga ajratish zarur:

- Redis/PostgreSQL asosidagi WebSocket pub/sub
- Alohida scheduler jarayoni (masalan, Celery beat)
- Redis asosidagi login throttle
- PostgreSQL

### Production checklist

- [ ] `ENVIRONMENT=production`
- [ ] Kuchli `SECRET_KEY`
- [ ] Aniq `CORS_ORIGINS` (frontend domeni; same-origin Render'da bo'sh)
- [ ] `HIKVISION_WEBHOOK_SECRET` o'rnatilgan
- [ ] Real terminal bo'lmasa `HIKVISION_MOCK_MODE=True` va `SIMULATE_VISITS=True`; real terminal ulangan bo'lsa ikkalasi `False`
- [ ] Birinchi kirishdan keyin admin paroli va moliyaviy PIN almashtirilgan
- [ ] Frontend API/WS manzillari to'g'ri (Docker + Caddy'da same-origin avtomatik ishlaydi)
- [ ] HTTPS va WebSocket upgrade uchun reverse proxy (Nginx/Caddy)
- [ ] `backend/gym.db` va `backend/static/` uchun muntazam backup (yoki Neon backup)
- [ ] Snapshot/photo papkalari faqat kerakli foydalanuvchilarga ochiq

### Nginx misoli

```nginx
server {
    listen 80;
    server_name gym.example.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /api/v1/ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }

    location /static/ {
        proxy_pass http://127.0.0.1:8000;
    }
}
```

### Backup

SQLite uchun eng xavfsiz usul — ilovani to'xtatib, faylni nusxalash:

```bat
copy backend\gym.db backend\backups\gym-%date:~-4%-%date:~3,2%-%date:~0,2%.db
```

WAL rejimi ishlatilgani uchun `gym.db`, `gym.db-wal` va `gym.db-shm` fayllarini birgalikda saqlang yoki SQLite backup API'dan foydalaning. To'liq JSON zaxira uchun `python -m scripts.backup_database` skriptidan foydalaning (natija `backups/` ga yoziladi, u gitignored).

---

## 13. Yordamchi skriptlar

Barcha skriptlar `backend` papkasidan virtual muhit bilan ishga tushiriladi. Ko'pchilik skriptlar sukut bo'yicha **dry-run** rejimida ishlaydi va faqat `--apply` bilan (avval JSON backup olib) bazani o'zgartiradi.

```bat
cd backend
.venv\Scripts\python.exe -m scripts.<skript_nomi>
```

| Skript | Vazifa |
|--------|--------|
| `generate_history` | Realistik a'zo, obuna va to'lov tarixini yaratadi (2026-yil oktabrdan) |
| `generate_visits` | Obunalarga mos realistik IN/OUT tashriflar qo'shadi |
| `retime_day_visits --date YYYY-MM-DD` | Bir kunning tashriflarini ish vaqti bo'yicha qayta taqsimlaydi |
| `backfill_today_schedule` | Bugungi simulyatsiya rejasini bazadagi tashriflar bilan moslashtiradi |
| `assign_member_photos` | Rasm yo'q a'zolarga internetdan portret yuklab, `member_photos` ga saqlaydi |
| `migrate_sqlite_to_postgres` | Lokal SQLite bazasini PostgreSQL/Neon'ga ko'chiradi |
| `backup_database` | Butun bazani bitta JSON faylga zaxiralaydi |

`migrate_sqlite_to_postgres` manba sifatida `backend/gym.db`, maqsad sifatida `DATABASE_URL` yoki gitignored `backend/.env.neon` faylidan foydalanadi. Batafsil ma'lumot skriptlar boshidagi docstring'larda.

---

## 14. Muammolarni bartaraf etish

| Muammo | Yechim |
|--------|--------|
| `RuntimeError: Production uchun SECRET_KEY...` | `.env` da kuchli `SECRET_KEY` o'rnating |
| `RuntimeError: ... CORS_ORIGINS ...` | `CORS_ORIGINS` ni aniq domenlar bilan yozing |
| Birinchi parol/PIN logda ko'rinmayapti | Ular faqat bo'sh bazada bir marta yaratiladi. Render'da **Logs** bo'limini, lokalda backend terminalini tekshiring; mavjud bazada qayta yaratilmaydi |
| WebSocket darhol uziladi (1008) | Token yo'q/muddati o'tgan; qayta login qiling |
| `/api/v1/hardware/mock-event` 404 | `HIKVISION_MOCK_MODE=False`; developmentda `True` qiling |
| `database is locked` | Bitta backend worker ishlating; SQLite `busy_timeout` yoqilgan |
| Bcrypt xatosi | `bcrypt<5.0.0` versiyasini saqlang (`requirements.txt`) |
| Sana bir kunga siljigan | Brauzer/server vaqt zonasini tekshiring; tizim Tashkent (UTC+5) bo'yicha hisoblaydi |
| Eski baza bilan migratsiya xatosi | Avval `backend\gym.db` nusxasini oling; `alembic current` ni tekshiring |
| Turniketda skan bor, dashboardda ko'rinmayapti | `HIKVISION_WEBHOOK_SECRET` URL'da to'g'ri ekanini, port 8000 firewall'da ochiqligini va backend logida `Hikvision event:` qatorini tekshiring |
| Bitta skanda ikki marta IN/OUT yozildi | Terminal bir skanda bir nechta event yuboryapti; `direction` maydoni yo'qligini va backend logidagi subtype'larni tekshiring. 5 soniyalik same-scan himoyasi faqat yo'nalishsiz eventlarga ta'sir qiladi |
| Yuz terminalga yuklanmayapti | Rasm JPEG va kamida 640x480 bo'lsin; backend logida `add_face` xatosini va qurilma firmware'ida `FaceDataRecord` maydon nomini tekshiring |
| Telefon LAN'dan ochilmayapti | Telefon va kompyuter bitta Wi-Fi'da bo'lsin; 3000/8000 portlar firewall'da ochiq bo'lsin; router'da AP/client isolation o'chirilgan bo'lsin |
| Render Free birinchi so'rovda sekin | Bepul instans uxlab qoladi; 30–60 soniya kutib, sahifani qayta yuklang |

---

## 15. Xavfsizlik

- **Standart parol yo'q:** repoda admin paroli yoki moliyaviy PIN saqlanmaydi. Birinchi ishga tushirishda ular tasodifiy yaratiladi yoki `INITIAL_ADMIN_PASSWORD` / `INITIAL_PROFIT_PIN` orqali beriladi.
- **Birinchi kirishdan keyin almashtiring:** logdagi vaqtinchalik parol va PIN'ni ilova ichidan o'zgartiring.
- **Maxfiy fayllarni commit qilmang:** `.env`, `*.db`, `backups/`, `backend/static/photos/`, `backend/static/snapshots/` va `deploy/.env.production` `.gitignore` bilan chiqarilgan.
- **Kuchli kalitlar:** productionda `SECRET_KEY` kamida 32 belgi, `HIKVISION_WEBHOOK_SECRET` uzun tasodifiy qiymat bo'lsin.
- **HTTPS:** productionda ilovani albatta HTTPS orqali (Render yoki Caddy/Nginx) ishlating; tokenlar va WebSocket ulanishlari himoyalangan kanalda yursin.
- **Rollar:** moliyaviy endpoint'lar API darajasida ham `OWNER` roli bilan cheklangan; xodimlarga `RECEPTION` roli bering.
- **Login throttle:** ko'p marta noto'g'ri urinishlar `429` va `Retry-After` bilan vaqtincha bloklanadi.
- **Backup:** bazani muntazam zaxiralang va zaxiralarni ochiq joyda qoldirmang.
