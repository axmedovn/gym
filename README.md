# Gym Management System

Gym boshqaruv tizimi: a'zolar, tariflar, obunalar, muzlatish, tashriflar, real-time davomat, Hikvision Face ID turniket integratsiyasi, moliyaviy hisobot va Telegram ogohlantirishlari.

> **Business timezone:** barcha kunlik hisob-kitoblar `Asia/Tashkent` (UTC+5) bo'yicha. API timestamp'lari UTC offset bilan qaytariladi, sana maydonlari (`start_date`, `end_date`) esa kalendar kuni sifatida ishlatiladi.

---

## 1. Imkoniyatlar

- A'zolarni ro'yxatga olish, surat/yuzni saqlash, qidirish, tahrirlash, arxivlash
- Tariflar: muddatli (`UNLIMITED_DAYS`) va tashriflar soni bilan cheklangan (`LIMITED_VISITS`)
- Obunalar navbati: amaldagi obuna tugamaguncha yangi obuna keyingi kunga rejalashtiriladi
- Muzlatish (freeze): joriy va kelajakdagi muzlatishlar, avtomatik faollashtirish/ochish, obuna muddatini uzaytirish
- Bloklash/blokdan chiqarish — faol obuna va muzlatish holatini hisobga oladi
- Turniket bilan sinxronizatsiya navbati (`hardware_sync_tasks`) va qayta urinishlar
- Real-time WebSocket monitor, zaldagi odamlar soni va davomat
- Tarix (`/history`): barcha kirish/chiqish, obuna va admin amallari, Excel eksport
- Moliyaviy bo'lim (`/profit`): tushumlar, davr hisobotlari, to'lovlar jurnali, PIN himoyasi
- Telegram: qo'lda ochilish va muhim hodisalar bo'yicha ogohlantirish
- Alembic migratsiyalari va mavjud bazani xavfsiz belgilash (stamp)

---

## 2. Talablar

- Python 3.11+
- Node.js 18+
- Hikvision terminal (ixtiyoriy; mock rejim mavjud)

---

## 3. Tez boshlash (development)

### Backend

`start-backend.bat` faylini ishga tushiring yoki qo'lda:

```bat
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

- API: http://localhost:8000
- Swagger: http://localhost:8000/docs
- Health: http://localhost:8000/health

### Frontend

`start-frontend.bat` faylini ishga tushiring yoki qo'lda:

```bat
cd frontend
npm install
npm run dev
```

- Ilova: http://localhost:3000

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

> **Eslatma:** loyiha OneDrive ichida joylashgan. OneDrive sinxronizatsiyasi va antivirus `node_modules`/`.next` bilan ishlashni sekinlashtirishi mumkin. Imkon bo'lsa, loyihani OneDrive tashqarisiga ko'chiring yoki `node_modules` va `.next` papkalarini sinxronizatsiyadan chiqaring.

### Telefon (Android) orqali foydalanish

Telefon va server bitta Wi-Fi/LAN tarmog'ida bo'lishi kerak. API so'rovlari Next.js orqali proksi qilinadi, shuning uchun telefon uchun faqat `3000`-port yetarli.

1. Kompyuterning LAN IP manzilini aniqlang: `ipconfig` → **IPv4 Address**.
2. Telefon brauzerida oching: `http://<LAN-IP>:3000` (masalan `http://192.168.100.177:3000`).
3. Login sahifasida `admin` va birinchi ishga tushirishda ko'rsatilgan parolni kiriting (quyida *Boshlang'ich kirish*).
4. Chrome menyusidan **"Bosh ekranga qo'shish"** qilib, ilova kabi ishlatish mumkin.
5. Windows Firewall'da `3000`-portga ruxsat bering. Buyruqni **Administrator** sifatida ochilgan cmd'da bajaring:

   ```bat
   netsh advfirewall firewall add rule name="Gym Frontend 3000" dir=in action=allow protocol=TCP localport=3000 profile=private,public
   ```

6. Dashboard/live monitor real-time yangilanishlari uchun `8000`-port ham ochiq bo'lsin (WebSocket to'g'ridan-to'g'ri backend'ga ulanadi):

   ```bat
   netsh advfirewall firewall add rule name="Gym Backend 8000" dir=in action=allow protocol=TCP localport=8000 profile=private,public
   ```

   > Windows tarmoq profilini **Private** qilish tavsiya etiladi (Wi-Fi → xususiyatlar → Network profile → Private). Profil **Public** bo'lsa ham yuqoridagi qoidalar ishlaydi; ishonchsiz ochiq Wi-Fi'da portlarni ochmang.

Telefonda mijoz qo'shish, mijozlar ro'yxati, obuna holati, tugash sanasi va qolgan tashriflarni ko'rish mumkin. Kamera orqali rasm olish (webcam) faqat HTTPS'da ishlaydi; oddiy HTTP'da galereyadan rasm yuklanadi.

> LAN IP router tomonidan o'zgarishi mumkin. Router'da kompyuter uchun **DHCP reservation** qilib qo'yish tavsiya etiladi. Agar telefon baribir ulanmasa, router'dagi **AP isolation / client isolation** sozlamasini o'chiring.

### Boshlang'ich kirish

Repoda tayyor (standart) parol yoki PIN yo'q. Ular birinchi ishga tushirishda
xavfsiz tarzda yaratiladi:

- Agar `INITIAL_ADMIN_PASSWORD` va `INITIAL_PROFIT_PIN` muhit o'zgaruvchilari
  berilgan bo'lsa, aynan o'shalar ishlatiladi.
- Aks holda ilova kuchli tasodifiy parol va 6 xonali PIN yaratib, ularni
  **faqat bir marta** ishga tushish logida ko'rsatadi: Render'da **Logs**
  bo'limi, lokalda backend terminali.
- Admin logini standart bo'yicha `admin` (`INITIAL_ADMIN_USERNAME` bilan
  o'zgartirish mumkin).

> **Muhim:** birinchi kirishdan keyin logda ko'rsatilgan parolni sidebar ->
> *Parolni o'zgartirish* orqali, PIN'ni esa Moliya bo'limidagi **PIN**
> tugmasi orqali almashtiring. Logdagi vaqtinchalik qiymatlarni hech kimga
> bermang.

---

## 4. Loyiha tuzilishi

```
gym-antigravity/
├── backend/
│   ├── app/
│   │   ├── api/v1/
│   │   │   ├── auth.py           # login, parol va profit PIN
│   │   │   ├── members.py        # a'zolar CRUD + yuz sinxronizatsiyasi
│   │   │   ├── tariffs.py        # tariflar CRUD
│   │   │   ├── subscriptions.py  # obuna, freeze/unfreeze, tashrif qo'shish
│   │   │   ├── logs.py           # tarix, filtrlash, Excel eksport
│   │   │   ├── hardware.py       # Hikvision webhook, mock-event, occupancy
│   │   │   ├── websocket.py      # token bilan autentifikatsiya qilingan WS
│   │   │   ├── dashboard.py      # KPI va grafik ma'lumotlari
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
│   │   │   ├── hardware_sync_service.py
│   │   │   ├── hikvision_service.py
│   │   │   ├── image_service.py
│   │   │   └── telegram_service.py
│   │   └── main.py
│   ├── alembic/                  # migratsiyalar
│   ├── alembic.ini
│   ├── requirements.txt
│   ├── .env.example
│   └── gym.db                    # SQLite (development)
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── (auth)/login/
│       │   └── (dashboard)/
│       │       ├── page.tsx      # dashboard
│       │       ├── live/         # real-time monitor
│       │       ├── members/      # a'zolar ro'yxati va kartochkasi
│       │       ├── history/      # umumiy tarix va Excel
│       │       ├── tariffs/      # tariflar
│       │       └── profit/       # moliyaviy bo'lim
│       ├── components/
│       ├── hooks/use-websocket.ts
│       └── lib/
├── start-backend.bat
├── start-frontend.bat
├── start-production.bat
└── README.md
```

---

## 5. Konfiguratsiya (`backend/.env`)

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
HIKVISION_PASSWORD=Admin12345
HIKVISION_MOCK_MODE=True
HIKVISION_WEBHOOK_SECRET=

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

Muhim sozlamalar:

| Sozlama | Tavsif |
|---------|--------|
| `ENVIRONMENT` | `production` bo'lsa, zaif `SECRET_KEY` yoki `CORS_ORIGINS=*` bilan ilova ishga tushmaydi |
| `CORS_ORIGINS` | Vergul bilan ajratilgan aniq frontend domenlari. Productionda `*` ishlatilmaydi |
| `HIKVISION_WEBHOOK_SECRET` | Bo'sh bo'lmasa, webhook `X-Webhook-Secret` header yoki `?secret=` talab qiladi |
| `HIKVISION_MOCK_MODE` | `True` bo'lsa real terminalga so'rov yuborilmaydi |
| `GYM_CAPACITY` | Dashboard/occupancy uchun zal sig'imi |

---

## 6. Baza va migratsiyalar (Alembic)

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

---

## 7. Autentifikatsiya va API

Barcha biznes endpoint'lari JWT talab qiladi:

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"<ADMIN_PAROL>"}'
```

`<ADMIN_PAROL>` o'rniga birinchi ishga tushirishda logda ko'rsatilgan yoki
`INITIAL_ADMIN_PASSWORD`da berilgan parolni qo'ying.

Javobdagi `access_token` ni har bir so'rovda yuboring:

```
Authorization: Bearer <access_token>
```

- Login urinishlari IP + username bo'yicha cheklangan (`429` va `Retry-After`).
- Parolni o'zgartirish: `POST /api/v1/auth/change-password`
  ```json
  { "current_password": "...", "new_password": "kamida-8-belgi" }
  ```

### WebSocket

Brauzer WebSocket handshake'ida header yubora olmaydi, shuning uchun token query parametrida:

```
ws://localhost:8000/api/v1/ws/live-monitor?token=<access_token>
```

- Noto'g'ri yoki muddati o'tgan token: server `{"type":"auth_error"}` yuboradi va ulanishni **1008** kodi bilan yopadi.
- Frontend 1008 kodida qayta ulanishni to'xtatadi, tokenni tozalaydi va `/login` ga yo'naltiradi.
- Har 25 soniyada `{"type":"ping"}` yuboriladi.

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
   - terminalda yuzni skanerlang; `/live` sahifasida `FACE_VERIFIED` eventi chiqishi kerak;
   - `/` sahifasida bugungi kirish va zaldagi odamlar soni yangilanishi kerak;
   - `/history` da snapshot va yo'nalish (IN/OUT) to'g'ri yozilishini tekshiring.

> Agar terminal eventni qayta-qayta yuborsa, tizim `eventID`/`serialNo`/`dateTime` bo'yicha bir soat, identifikatorsiz eventlarni esa 20 soniya ichida deduplikatsiya qiladi. Bir xil yo'nalishdagi takroriy skan 30 soniya ichida e'tiborsiz qoldiriladi.
>
> Bitta jismoniy skan bir nechta `AccessControllerEvent` yuborishi mumkin (masalan, yuz tasdiqlash va eshik eventi). Yo'nalish (`direction`) ko'rsatilmagan bunday qo'shimcha event oldingi skandan keyin 5 soniya ichida kelsa, u o'sha skanning takrori deb hisoblanadi va ikkinchi IN/OUT yozilmaydi. Aniq `direction` bilan kelgan eventlar har doim qabul qilinadi; shuning uchun alohida kirish/chiqish qurilmalarida `&direction=in` / `&direction=out` ishlatish tavsiya etiladi.
>
> `subEventType` bo'yicha: `75` muvaffaqiyatli yuz autentifikatsiyasi sifatida qabul qilinadi, `76` (yuz autentifikatsiyasi xatosi yoki eshik yopilishi) e'tiborsiz qoldiriladi. `employeeNoString` mavjud bo'lgan boshqa access eventlari ham davomat sifatida qayta ishlanadi. Har xil firmware'da subtype ma'nosi farq qilishi mumkin, shuning uchun real qurilmada birinchi skandan keyin `/live` va `/history` ni albatta tekshiring.

### Event turlari

| Hikvision event | Tizim amali |
|-----------------|-------------|
| Face match | `FACE_VERIFIED`, tashrif kamayadi, WS event, occupancy |
| Manual/remote open | `MANUAL_BUTTON`, snapshot, Telegram, WS alarm |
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

## 10. WebSocket event formati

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

Qo'shimcha: `occupancy_update`, `manual_open_alert`, `ping`, `auth_error`.

---

## 11. Frontend

Muhim sahifalar:

| Route | Vazifa |
|-------|--------|
| `/` | KPI, oylik/kunlik/soatlik grafiklar, zaldagi odamlar |
| `/live` | Real-time turniket monitori va audio signal |
| `/members` | A'zolar ro'yxati, yangi a'zo wizard |
| `/members/[id]` | A'zo kartochkasi, obuna, freeze, to'lovlar, loglar |
| `/history` | Umumiy tarix, filtrlar, snapshot, Excel eksport |
| `/tariffs` | Tariflar boshqaruvi |
| `/profit` | Moliyaviy hisobot: daromad, to'lovlar jurnali (PIN himoyasi) |

Frontend build vaqtida API manzillarini `.env.local` orqali bering:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000/api/v1/ws/live-monitor
```

> `NEXT_PUBLIC_*` qiymatlari build vaqtida kodga singadi. Boshqa kompyuterdan foydalanilsa, `localhost` o'rniga server IP/domenini yozib, `npm run build` ni qayta bajaring.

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

### Bepul online hosting (Oracle Always Free)

Gymda Wi-Fi va kompyuter bo'lmasa, ilovani uy kompyuterisiz 24/7 ishlatish uchun Docker + Caddy konfiguratsiyasi tayyor:

- `docker-compose.yml` — backend, frontend, Caddy (HTTPS va WebSocket proksi)
- `deploy/Caddyfile` — `/api`, `/static` va `wss://` yo'naltirish
- `deploy/ORACLE-SETUP.md` — Oracle akkauntidan birinchi kirishgacha to'liq yo'riqnoma
- `deploy/upload.ps1` — Windows'dan serverga bir buyruq bilan yuklash
- `deploy/backup.sh` — har kuni avtomatik SQLite + rasm zaxirasi

Qisqa yo'l:

```powershell
.\deploy\upload.ps1 -ServerIp PUBLIC_IP -KeyPath KEY -FirstTime -Deploy
```

Batafsil: [`deploy/ORACLE-SETUP.md`](deploy/ORACLE-SETUP.md).

### Bepul online hosting (Render + Neon, kartasiz)

Oracle ishlamasa yoki karta talab qilsa, to'liq bepul va kartasiz muqobil:

- `render.yaml` — Render Blueprint (bitta Docker servis, free plan)
- `Dockerfile` — Next.js statik eksporti + FastAPI bitta konteynerda
- `backend/scripts/migrate_sqlite_to_postgres.py` — SQLite ma'lumotlarini Neon'ga ko'chirish
- `deploy/RENDER-SETUP.md` — qadam-baqadam o'zbekcha yo'riqnoma

Qisqasi: GitHub → Neon (baza) → Render (Blueprint). Rasmlar bazadagi `member_photos` jadvalida saqlanadi, shuning uchun Cloudinary ham, persistent disk ham kerak emas.

Batafsil: [`deploy/RENDER-SETUP.md`](deploy/RENDER-SETUP.md).

### Nega bitta worker?

Quyidagi komponentlar jarayon ichida (in-process) ishlaydi:

- WebSocket ulanishlar menejeri
- Fon scheduler (freeze/obuna/occupancy vazifalari)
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
- [ ] Aniq `CORS_ORIGINS` (frontend domeni)
- [ ] `HIKVISION_WEBHOOK_SECRET` o'rnatilgan
- [ ] `HIKVISION_MOCK_MODE=False`
- [ ] Birinchi kirishdan keyin admin paroli va moliyaviy PIN almashtirilgan (standart qiymatlar yo'q)
- [ ] Frontend API/WS manzillari to'g'ri (Docker + Caddy'da same-origin avtomatik ishlaydi)
- [ ] HTTPS va WebSocket upgrade uchun reverse proxy (Nginx/Caddy)
- [ ] `backend/gym.db` va `backend/static/` uchun muntazam backup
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

### Backup (SQLite)

Eng xavfsiz usul — ilovani to'xtatib, faylni nusxalash:

```bat
copy backend\gym.db backend\backups\gym-%date:~-4%-%date:~3,2%-%date:~0,2%.db
```

WAL rejimi ishlatilgani uchun `gym.db`, `gym.db-wal` va `gym.db-shm` fayllarini birgalikda saqlang yoki SQLite backup API'dan foydalaning.

---

## 13. Muammolarni bartaraf etish

| Muammo | Yechim |
|--------|--------|
| `RuntimeError: Production uchun SECRET_KEY...` | `.env` da kuchli `SECRET_KEY` o'rnating |
| `RuntimeError: ... CORS_ORIGINS ...` | `CORS_ORIGINS` ni aniq domenlar bilan yozing |
| WebSocket darhol uziladi (1008) | Token yo'q/muddati o'tgan; qayta login qiling |
| `/hardware/mock-event` 404 | `HIKVISION_MOCK_MODE=False`; developmentda `True` qiling |
| `database is locked` | Bitta backend worker ishlating; SQLite `busy_timeout` yoqilgan |
| Bcrypt xatosi | `bcrypt<5.0.0` versiyasini saqlang (requirements.txt) |
| Sana bir kunga siljigan | Brauzer/server vaqt zonasini tekshiring; tizim Tashkent (UTC+5) bo'yicha hisoblaydi |
| Eski baza bilan migratsiya xatosi | Avval `backend\gym.db` nusxasini oling; `alembic current` ni tekshiring |
| Turniketda skan bor, `/live` bo'sh | `HIKVISION_WEBHOOK_SECRET` URL'da to'g'ri ekanini, port 8000 firewall'da ochiqligini va backend logida `Hikvision event:` qatorini tekshiring |
| Bitta skanda ikki marta IN/OUT yozildi | Terminal bir skanda bir nechta event yuboryapti; `direction` maydoni yo'qligini va backend logidagi subtype'larni tekshiring. 5 soniyalik same-scan himoyasi faqat yo'nalishsiz eventlarga ta'sir qiladi |
| Yuz terminalga yuklanmayapti | Rasm JPEG va kamida 640x480 bo'lsin; backend logida `add_face` xatosini va qurilma firmware'ida `FaceDataRecord` maydon nomini tekshiring |

---

## 14. Texnologiyalar

| Qatlam | Texnologiya |
|--------|-------------|
| Backend | Python 3.11, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| Baza | SQLite (dev) / PostgreSQL (production) |
| Migratsiyalar | Alembic |
| Auth | JWT (HS256) + bcrypt, login throttle |
| Hardware | Hikvision ISAPI, HTTP Digest Auth, multipart webhook |
| Alerts | aiogram 3.x (Telegram Bot API) |
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| UI | Recharts, Lucide React, Radix UI |
| Real-time | Native WebSocket (token bilan) |
| Webcam | react-webcam |
