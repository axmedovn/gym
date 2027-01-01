<div align="center">

# 🏋️ Gym Management System

**A complete management platform for modern gyms** — members, subscriptions, attendance, finance, and reports in one place.

[![Next.js 14](https://img.shields.io/badge/Next.js-14-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python-05998B?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-Neon-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://neon.tech/)
[![SQLite](https://img.shields.io/badge/SQLite-Dev-003B57?style=for-the-badge&logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)](LICENSE)

**Uzbek / English interface · Mobile-first · Real-time · Ready for free hosting**

</div>

> **Overview:** Gym Management System is a full-stack platform built for a real gym business. It covers everything from member registration to the subscription queue, freezes, visit tracking, financial reports, an audit journal, and optional Hikvision Face ID turnstile integration. It is designed to run free on **Render Free + Neon Free** in a single Docker container, and can also be self-hosted on Oracle Cloud or a regular Windows PC.
>
> **Business timezone:** all daily calculations use `Asia/Tashkent` (UTC+5). API timestamps are returned with a UTC offset, while date fields (`start_date`, `end_date`) are treated as calendar dates.

---

## Table of Contents

1. [Features](#1-features)
2. [Architecture and Project Structure](#2-architecture-and-project-structure)
3. [Tech Stack](#3-tech-stack)
4. [Quick Start](#4-quick-start)
5. [Configuration](#5-configuration)
6. [Database and Migrations](#6-database-and-migrations)
7. [API and Authentication](#7-api-and-authentication)
8. [Business Rules](#8-business-rules)
9. [Hikvision Integration](#9-hikvision-integration)
10. [WebSocket](#10-websocket)
11. [Frontend](#11-frontend)
12. [Production Deployment](#12-production-deployment)
13. [Helper Scripts](#13-helper-scripts)
14. [Troubleshooting](#14-troubleshooting)
15. [Security](#15-security)
16. [License](#16-license)

---

## 1. Features

### Members and subscriptions

- Register, search, filter, edit, and archive members
- Upload photos/faces, optimize them to JPEG, and store them in the `member_photos` table
- Tariffs: time-based (`UNLIMITED_DAYS`) and visit-limited (`LIMITED_VISITS`)
- Subscription queue: a new subscription is scheduled to start the next day after the current one ends
- Freezes: current and future freezes, automatic activation/expiry, and subscription end-date extension
- Block/unblock members, taking active subscriptions and freezes into account
- Add visits manually and reactivate a subscription
- Member profile with payments, subscriptions, freezes, and complete history

### Attendance and real-time

- The dashboard and Finance page update in real time over WebSocket
- Real-time WebSocket: recent visits, KPIs, and charts refresh automatically
- Turnstile events: `FACE_VERIFIED`, `MANUAL_BUTTON`, `DENIED_EXPIRED`, `DENIED_UNKNOWN`
- Entry/exit (IN/OUT) direction detection, `is_inside` state, and automatic checkout of stale visits
- Realistic visit simulator in mock mode: a bimodal hourly distribution with morning (07–09) and evening (17–20) peaks
- The simulator writes IN/OUT pairs at their real times throughout the day and broadcasts them over WebSocket

### Finance and reports

- **Finance (`/profit`, `OWNER` only, PIN-protected):** revenue, period reports, charts, payment journal, and Excel export
- **History (`/history`):** monthly business history — revenue, payment count, new members, active subscriptions, breakdown by tariff and payment method
- **Journal (`/history/journal`):** all entry/exit, subscription, and admin actions; category filters, search, snapshots, notes, and Excel export
- Payment methods: cash, card/terminal, Click, Payme, other
- Revenue is calculated on a cash basis; cancelled subscriptions are excluded

### Security

- No default admin password or PIN in the repository
- A strong random password and PIN are generated on first run, or taken from `INITIAL_*` environment variables
- JWT (HS256) + bcrypt, login attempt throttling (`429` + `Retry-After`)
- "Remember me" — token valid for up to 365 days
- Role-based access: `OWNER` and `RECEPTION`
- Production guards: the app refuses to start with a weak `SECRET_KEY` or `CORS_ORIGINS=*`
- Optional webhook secret (`HIKVISION_WEBHOOK_SECRET`)

### User experience and integrations

- Full Uzbek/English interface (`UZ` / `EN`) — pages, buttons, modals, filters, errors, and dates
- Light/dark theme and a mobile-first responsive layout
- PWA manifest: installable to the home screen on Android Chrome over HTTPS
- Telegram alerts (manual openings and important events)
- Excel reports (`openpyxl`)
- Alembic migrations and safe stamping of legacy SQLite databases
- Hikvision Face ID turnstile integration (optional; testable in mock mode)
- Runs on Render Free + Neon Free in a single container; photos are stored in the database, so no persistent disk is needed

---

## 2. Architecture and Project Structure

### High-level diagram

```mermaid
flowchart LR
    Phone["📱 Phone / Browser<br/>PWA (UZ/EN)"] -->|HTTPS| Web

    subgraph Container["Single service / container"]
        Web["Next.js 14<br/>static UI or SSR"]
        API["FastAPI<br/>REST + WebSocket"]
        Sched["Background scheduler<br/>subscriptions · freezes · visit simulator"]
        Web -->|/api/v1 · /ws| API
        Sched --> API
    end

    API --> DB[(PostgreSQL / SQLite)]
    API --> Photos[(member_photos / static)]
    Terminal["Hikvision Face ID<br/>(optional)"] -. webhook .-> API
    API -. Telegram .-> TG["Telegram bot"]
```

### Deployment modes

| Mode | Stack | Database | Notes |
|------|-------|----------|-------|
| **Render + Neon (recommended)** | Root `Dockerfile`: Next.js static export + FastAPI in one container | Neon PostgreSQL | Free, no card required; same-origin; photos stored in the `member_photos` table |
| **Oracle Cloud / VPS** | `docker-compose.yml`: backend + frontend + Caddy (HTTPS/WebSocket) | SQLite (`./data/gym.db`) | Persistent volume, automatic backups, Caddy TLS |
| **Local Windows** | `start.bat` / backend and frontend separately | SQLite (`backend/gym.db`) | Use from a phone over LAN |

### Project structure

```
gym-antigravity/
├── backend/
│   ├── app/
│   │   ├── api/v1/
│   │   │   ├── auth.py           # login, password, and finance PIN
│   │   │   ├── members.py        # member CRUD, photo, block/unblock
│   │   │   ├── tariffs.py        # tariff CRUD
│   │   │   ├── subscriptions.py  # subscriptions, freeze/unfreeze, add visits
│   │   │   ├── logs.py           # journal, filters, Excel export
│   │   │   ├── hardware.py       # Hikvision webhook, mock-event, occupancy
│   │   │   ├── websocket.py      # token-authenticated WS
│   │   │   ├── dashboard.py      # KPI and chart data
│   │   │   ├── history.py        # monthly business history
│   │   │   └── profit.py         # financial reports
│   │   ├── core/
│   │   │   ├── config.py         # Pydantic Settings (.env)
│   │   │   ├── database.py       # async engine + Alembic init_db()
│   │   │   ├── security.py       # JWT, bcrypt, login throttle
│   │   │   ├── time.py           # Tashkent date/time helpers
│   │   │   └── validation.py     # phone number normalization
│   │   ├── models/               # SQLAlchemy models
│   │   ├── schemas/              # Pydantic v2 schemas
│   │   ├── services/
│   │   │   ├── subscription_service.py
│   │   │   ├── scheduler.py
│   │   │   ├── visit_simulator.py
│   │   │   ├── hardware_sync_service.py
│   │   │   ├── hikvision_service.py
│   │   │   ├── image_service.py
│   │   │   └── telegram_service.py
│   │   └── main.py
│   ├── alembic/                  # migrations
│   ├── scripts/                  # data and maintenance scripts
│   ├── alembic.ini
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   └── src/
│       ├── app/
│       │   ├── (auth)/login/
│       │   └── (dashboard)/
│       │       ├── page.tsx      # dashboard
│       │       ├── members/      # members list and member profile
│       │       ├── history/      # monthly history and journal
│       │       ├── tariffs/      # tariffs
│       │       └── profit/       # finance section
│       ├── components/
│       ├── hooks/use-websocket.ts
│       └── lib/                  # api, i18n, types
├── deploy/                       # Render / Oracle guides, Caddy, backup
├── Dockerfile
├── docker-compose.yml
├── render.yaml
├── start.bat / start-backend.bat / start-frontend.bat / start-production.bat
└── README.md
```

---

## 3. Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2.0 (async), Pydantic v2 |
| Database | SQLite (dev) / PostgreSQL (production, Neon) |
| Migrations | Alembic |
| Auth | JWT (HS256) + bcrypt, login throttle |
| Real-time | Native WebSocket (authenticated with token) |
| Hardware | Hikvision ISAPI, HTTP Digest Auth, multipart webhook |
| Alerts | aiogram 3.x (Telegram Bot API) |
| Frontend | Next.js 14 (App Router), TypeScript, Tailwind CSS |
| UI | Recharts, Lucide React, Radix UI |
| i18n | Uzbek / English (`frontend/src/lib/i18n.tsx`) |
| Webcam | react-webcam |
| Reports | openpyxl (Excel), Pillow (image optimization) |
| Deployment | Docker, Render Blueprint, Neon, Docker Compose + Caddy |

---

## 4. Quick Start

### Requirements

- Python 3.11+
- Node.js 18.17+ (20 LTS recommended)
- Hikvision terminal (optional; mock mode is available)
- Docker (optional; for the production container)

### One command (Windows)

```bat
start.bat
```

The launcher checks the backend and frontend, starts them if needed, and opens the app. Use `stop.bat` to stop everything.

### Backend (manual)

Run `start-backend.bat`, or manually:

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

### Frontend (manual)

Run `start-frontend.bat`, or manually:

```bat
cd frontend
npm install
npm run dev
```

- App: <http://localhost:3000>

### Fast mode (daily use)

Next.js dev mode compiles each page on first visit. For daily use:

```bat
start-frontend-fast.bat
```

This script:

- installs dependencies if `node_modules` is missing;
- runs `npm run build` once if source files have changed;
- then starts the ready production build with `npm run start`.

Page navigation is much faster this way. After changing code, simply run the script again. If you need hot reload, keep using `start-frontend.bat` in development mode.

> **Note:** OneDrive sync and antivirus software can slow down work with `node_modules`/`.next`. If possible, move the project outside OneDrive or exclude these folders from sync.

### Initial access

There is no ready-made (default) password or PIN in the repository. They are created securely on first run:

- If the `INITIAL_ADMIN_PASSWORD` and `INITIAL_PROFIT_PIN` environment variables are provided, those exact values are used (if `INITIAL_PROFIT_PIN` is left empty, a random PIN is generated).
- Otherwise, the app generates a strong random password and a 6-digit PIN and shows them **only once** in the startup logs:
  - the **Logs** tab on Render,
  - the backend terminal locally.
- The default admin username is `admin` (changeable via `INITIAL_ADMIN_USERNAME`).
- The password must be at least 8 characters, and `INITIAL_PROFIT_PIN` must be 3–8 digits.

> **Important:** after the first login, change the password shown in the logs via the sidebar → **Change Password**, and change the PIN via the **PIN** button in the Finance section. Never share the temporary values from the logs with anyone.
>
> These values are only created for a fresh (empty) database. If the database already has an admin and a PIN, they are not changed.

### Using from a phone (Android)

The phone and server must be on the same Wi-Fi/LAN network. API requests are proxied through Next.js, so only port `3000` is needed for the phone.

1. Find the computer's LAN IP address: `ipconfig` → **IPv4 Address**.
2. Open it in the phone browser: `http://<LAN-IP>:3000` (for example `http://192.168.100.177:3000`).
3. On the login page, enter `admin` and the password shown on first startup (see *Initial access* above).
4. Use Chrome's menu → **Add to Home screen** to use it like an app.
5. Allow port `3000` through Windows Firewall. Run this in a cmd window opened as **Administrator**:

   ```bat
   netsh advfirewall firewall add rule name="Gym Frontend 3000" dir=in action=allow protocol=TCP localport=3000 profile=private,public
   ```

6. For dashboard real-time updates (WebSocket), port `8000` must also be open:

   ```bat
   netsh advfirewall firewall add rule name="Gym Backend 8000" dir=in action=allow protocol=TCP localport=8000 profile=private,public
   ```

   > Set the Windows network profile to **Private** (Wi-Fi → properties → Network profile → Private). The rules above still work if the profile is **Public**; do not open ports on untrusted public Wi-Fi.

From the phone you can add members, view the member list, subscription status, expiry date, and remaining visits. Taking a photo with the camera (webcam) only works over HTTPS; on plain HTTP, upload a photo from the gallery instead.

> The LAN IP may change if the router reassigns it. Setting up a **DHCP reservation** for the computer in the router is recommended. If the phone still cannot connect, disable **AP isolation / client isolation** on the router.

---

## 5. Configuration

Backend settings are read from `backend/.env` (template: `backend/.env.example`).

```env
# development | production
ENVIRONMENT=development

# Database
DATABASE_URL=sqlite+aiosqlite:///./gym.db
# For PostgreSQL: DATABASE_URL=postgresql+asyncpg://user:pass@localhost/gymdb

# Security
SECRET_KEY=change-me-to-a-random-48-character-secret
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=480
CORS_ORIGINS=http://localhost:3000,http://localhost:3001

# First-run credentials (if empty, random values are printed in the logs)
INITIAL_ADMIN_USERNAME=admin
INITIAL_ADMIN_PASSWORD=
INITIAL_PROFIT_PIN=

# Hikvision
HIKVISION_HOST=192.168.1.64
HIKVISION_PORT=80
HIKVISION_USERNAME=admin
HIKVISION_PASSWORD=<device-password>
HIKVISION_MOCK_MODE=True
HIKVISION_WEBHOOK_SECRET=

# Simulate visits in mock mode
SIMULATE_VISITS=True

# Gym capacity
GYM_CAPACITY=100

# Telegram
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALERT_CHAT_ID=

# File storage
STATIC_DIR=./static
SNAPSHOT_DIR=./static/snapshots
```

Generate a strong `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

| Setting | Description |
|---------|-------------|
| `ENVIRONMENT` | When `production`, the app refuses to start with a weak `SECRET_KEY` or `CORS_ORIGINS=*` |
| `SECRET_KEY` | JWT signing key; in production, at least 32 characters and a random value |
| `DATABASE_URL` | SQLite (`sqlite+aiosqlite:///...`) or PostgreSQL (`postgresql+asyncpg://...` or `postgresql://...`) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Normal login token lifetime (default 480 minutes) |
| `CORS_ORIGINS` | Comma-separated exact frontend origins. `*` is not allowed in production |
| `INITIAL_ADMIN_USERNAME` | First OWNER admin username (default `admin`) |
| `INITIAL_ADMIN_PASSWORD` | First admin password (8–72 characters). If empty, a random one is generated |
| `INITIAL_PROFIT_PIN` | Finance PIN (3–8 digits). If empty, a random 6-digit PIN is generated |
| `HIKVISION_HOST` / `HIKVISION_PORT` | Terminal address |
| `HIKVISION_USERNAME` / `HIKVISION_PASSWORD` | Terminal ISAPI credentials |
| `HIKVISION_MOCK_MODE` | When `True`, no requests are sent to a real terminal |
| `HIKVISION_WEBHOOK_SECRET` | When non-empty, the webhook requires `X-Webhook-Secret` header or `?secret=` |
| `SIMULATE_VISITS` | When `True`, realistic daily visits are generated in mock mode. Set to `False` when a real turnstile is connected |
| `GYM_CAPACITY` | Gym capacity (used for occupancy/health calculations) |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_ALERT_CHAT_ID` | Telegram alerts |
| `STATIC_DIR` / `SNAPSHOT_DIR` | Static files and snapshot folders |

---

## 6. Database and Migrations

On startup, `init_db()` automatically:

1. Detects an existing database created before Alembic and **stamps** it with `07bb5fcd9020` (initial schema) — no data is lost.
2. Creates any missing tables in legacy databases.
3. Applies Alembic migrations up to `head`; the old schema (`Float` money columns, short `event_type`) is normalized by revision `3496fe2dcde8`.
4. On a fresh (empty) database, all tables are created through migrations.

Manual commands:

```bat
cd backend
.venv\Scripts\alembic current
.venv\Scripts\alembic upgrade head
.venv\Scripts\alembic revision --autogenerate -m "describe change"
```

> **Before the first run**, back up `backend\gym.db`:
> `copy backend\gym.db backend\gym.db.backup`

Main tables: `admins`, `members`, `member_photos`, `tariffs`, `subscriptions`, `freezes`, `access_logs`, `hardware_sync_tasks`, `app_settings`.

---

## 7. API and Authentication

All business endpoints require a JWT (except the webhook and health check):

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"<ADMIN_PASSWORD>"}'
```

Replace `<ADMIN_PASSWORD>` with the password shown in the startup logs or provided via `INITIAL_ADMIN_PASSWORD`.

Send the returned `access_token` with every request:

```
Authorization: Bearer <access_token>
```

- Login attempts are throttled per IP + username (`429` and `Retry-After`).
- With `remember_me: true`, the token is valid for up to 365 days.
- Change password: `POST /api/v1/auth/change-password`

  ```json
  { "current_password": "...", "new_password": "at-least-8-chars" }
  ```

### Endpoints

All paths are prefixed with `/api/v1`. Full interactive docs: <http://localhost:8000/docs>.

| Group | Main endpoints |
|-------|----------------|
| **Auth** | `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password`, `POST /auth/verify-profit-pin`, `POST /auth/set-profit-pin`, `POST /auth/register` (OWNER) |
| **Members** | `GET /members`, `POST /members`, `GET/PATCH/DELETE /members/{id}`, `POST /members/{id}/photo`, `POST /members/{id}/block`, `POST /members/{id}/unblock` |
| **Tariffs** | `GET /tariffs`, `POST /tariffs`, `PATCH /tariffs/{id}`, `DELETE /tariffs/{id}` |
| **Subscriptions** | `GET /subscriptions`, `GET /subscriptions/member/{member_id}`, `POST /subscriptions`, `DELETE /subscriptions/{id}`, `POST /subscriptions/{id}/freeze`, `POST /subscriptions/freeze/{freeze_id}/unfreeze`, `POST /subscriptions/{id}/add-visits`, `PATCH /subscriptions/{id}` |
| **Logs** | `GET /logs`, `GET /logs/manual-openings`, `PATCH /logs/{id}/note`, `GET /logs/export/excel` |
| **History** | `GET /history?month=YYYY-MM` — monthly revenue, payments, new members, and subscriptions |
| **Dashboard** | `GET /dashboard/stats`, `GET /dashboard/activity` |
| **Profit** | `GET /profit/?date_from=...&date_to=...`, `GET /profit/export/excel` (OWNER only) |
| **Hardware** | `POST /hardware/hikvision/events`, `POST /hardware/mock-event`, `GET /hardware/occupancy`, `POST /hardware/occupancy/{member_id}/checkout`, `GET /hardware/sync/status`, `POST /hardware/sync/retry` |
| **WebSocket** | `WS /api/v1/ws/live-monitor?token=<access_token>` |

### Finance API

Finance endpoints are available only to the `OWNER` role. The Finance section in the UI is protected by a PIN, and the API also enforces OWNER access.

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `GET` | `/api/v1/profit/?date_from=YYYY-MM-DD&date_to=YYYY-MM-DD` | Revenue statistics, charts, and transactions |
| `GET` | `/api/v1/profit/export/excel` | Single-sheet revenue report (Excel) |

`/api/v1/profit/` accepts the filters `date_from`, `date_to`, `tariff_id`, `admin_id`, `payment_method`, and `include_deleted`. All amounts are calculated only from active (non-cancelled) subscriptions.

---

## 8. Business Rules

### Date ranges

- `start_date` and `end_date` are **inclusive**: a 30-day tariff starting today ends on day 30.
- Day boundaries are determined in Tashkent time (UTC+5).
- API `timestamp` fields are returned with a UTC offset.

### Subscriptions

- When a member is created, they are added to the terminal, but until they have a subscription their status is `EXPIRED` (entry closed).
- If the current subscription has not ended, a new subscription is **queued** and starts the day after the current one ends.
- A future subscription does not grant immediate access; the scheduler activates it on the start day.

### Freeze

- A freeze covering the current date immediately sets the member to `FROZEN` and closes access on the terminal.
- A future freeze remains scheduled; the scheduler activates it on the start date.
- When the freeze ends, the subscription `end_date` is extended by the number of frozen days.
- When unfreezing early, only the days that actually passed are counted.

### Blocking

- A blocked member is denied at the turnstile.
- When unblocking, active subscriptions and freezes are re-evaluated: `FROZEN` if frozen, `ACTIVE` if subscribed, otherwise `EXPIRED`.

### Visit limits

- For limited tariffs, a visit is deducted only on **entry**, not on exit.
- When the last visit is used, the subscription becomes inactive and the member is disabled on the terminal with `Valid.enable=false` (`userType: "normal"` is preserved).
- If visits are added manually and the subscription has not expired, it becomes active again.

### Freezing / deletion

- Archiving a member deactivates active subscriptions, closes active freezes, and removes the member from the terminal.
- Deleting a subscription keeps the record for financial audit (soft delete).

### Financial accounting

- Revenue is recognized on a cash basis by the subscription creation date; cancelled subscriptions are excluded.
- The Finance section tracks revenue only: expenses, net profit, and cash balance are not tracked.
- Date ranges are inclusive and based on the Tashkent (UTC+5) calendar day.

### Visit simulator (mock mode)

When `SIMULATE_VISITS=True`, the system still shows realistic daily attendance without a physical turnstile:

- A daily visit is deterministically planned for each eligible member (one member, one day, at most one visit).
- Visits are distributed between 06:00 and 21:59: morning peak 07–09, evening peak 17–20, quiet around midday.
- When the planned time arrives, the IN event is written; when the session ends, the OUT event is written **in real time** and broadcast over WebSocket.
- Remaining visits on limited tariffs are respected — the simulation does not expire a member early.
- Repeated runs do not create duplicates.

---

## 9. Hikvision Integration

### Webhook

The terminal sends events to:

```
POST http://<server-ip>:8000/api/v1/hardware/hikvision/events?secret=<HIKVISION_WEBHOOK_SECRET>
```

If `HIKVISION_WEBHOOK_SECRET` is set, the secret must be sent via the `X-Webhook-Secret` header or the `?secret=` query parameter. Hikvision device settings usually only accept a URL, so use the query parameter.

The webhook is unauthenticated (it does not require a token) because the turnstile cannot send a JWT. Make sure to set a secret in production.

### Connecting a real Hikvision terminal

1. Set the device address and password in `backend/.env`:

   ```env
   HIKVISION_HOST=192.168.1.64
   HIKVISION_PORT=80
   HIKVISION_USERNAME=admin
   HIKVISION_PASSWORD=<device-password>
   HIKVISION_MOCK_MODE=False
   SIMULATE_VISITS=False
   HIKVISION_WEBHOOK_SECRET=<long-random-secret>
   ```

2. Enable **HTTP Listening / Alarm Server** in the terminal web interface:
   - Server address: the LAN IP of the computer running the backend (for example `192.168.1.50`)
   - Port: `8000`
   - URL: `/api/v1/hardware/hikvision/events?secret=<HIKVISION_WEBHOOK_SECRET>`
   - Enable Access Control events and snapshot upload.
3. Allow port 8000 through Windows Firewall:

   ```powershell
   New-NetFirewallRule -DisplayName "Gym Backend 8000" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow
   ```

4. Check the device time and timezone (Tashkent, UTC+5). Incorrect time breaks history and attendance.
5. If a single terminal is used for both entry and exit and the event has no direction, the system infers IN/OUT from `member.is_inside`. If you have separate exit devices, append `&direction=out` to their webhook URL (and `&direction=in` for the entry device).
6. The system currently sends `doorNo: 1` and `planTemplateNo: "1"` for a single door. For multi-door terminals, adjust these to match the device configuration.
7. Face images must be JPEG; in practice, use at least `640x480`, a good-quality image with a clearly visible face. The system automatically resizes to 800px and compresses to a JPEG under 200 KB.
8. Verification after connecting:
   - create a member and upload a photo; wait for `SYNCED` on the member profile;
   - scan the face on the terminal; the **Recent Visits / Live Feed** section on the dashboard should show a `FACE_VERIFIED` event;
   - the `/` page should update today's entries and the hourly chart;
   - check in `/history/journal` that the snapshot and direction (IN/OUT) are recorded correctly.

> If the terminal sends events repeatedly, the system deduplicates by `eventID`/`serialNo`/`dateTime` for one hour, and identifier-less events within 20 seconds. A repeated scan in the same direction within 30 seconds is ignored.
>
> A single physical scan may emit multiple `AccessControllerEvent`s (for example, face verification and door events). When such an extra event without a `direction` arrives within 5 seconds of the previous scan, it is treated as a duplicate and no second IN/OUT is recorded. Events with an explicit `direction` are always accepted; therefore, using `&direction=in` / `&direction=out` with separate entry/exit devices is recommended.
>
> By `subEventType`: `75` is accepted as a successful face authentication, while `76` (face authentication failure or door closed) is ignored. Other access events containing `employeeNoString` are also processed as attendance. Subtype meanings may vary across firmware versions, so be sure to check the dashboard and `/history/journal` after the first real scan.

### Event types

| Hikvision event | System action |
|-----------------|---------------|
| Face match | `FACE_VERIFIED`, visit deducted, WS event, occupancy updated |
| Manual/remote open | `MANUAL_BUTTON`, snapshot, Telegram, WS `manual_open_alert` |
| Unknown face | `DENIED_UNKNOWN` |
| Expired / blocked | `DENIED_EXPIRED`, terminal closes access |

### Testing in mock mode

With `HIKVISION_MOCK_MODE=True`, no real terminal is needed. The mock endpoint requires authentication:

```bash
# 1) Get a token (replace ADMIN_PASSWORD with your password)
ADMIN_PASSWORD='<ADMIN_PASSWORD>'
TOKEN=$(curl -s -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d "{\"username\":\"admin\",\"password\":\"$ADMIN_PASSWORD\"}" \
  | python -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

# 2) Face event
curl -X POST "http://localhost:8000/api/v1/hardware/mock-event?event_type=face_verified&employee_no=1001&direction=IN" \
  -H "Authorization: Bearer $TOKEN"

# 3) Manual opening
curl -X POST "http://localhost:8000/api/v1/hardware/mock-event?event_type=manual_button" \
  -H "Authorization: Bearer $TOKEN"
```

PowerShell:

```powershell
$adminPassword = '<ADMIN_PASSWORD>'
$login = Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8000/api/v1/auth/login" `
  -ContentType "application/json" `
  -Body (@{ username = "admin"; password = $adminPassword } | ConvertTo-Json)

Invoke-RestMethod -Method Post `
  -Uri "http://localhost:8000/api/v1/hardware/mock-event?event_type=face_verified&employee_no=1001&direction=IN" `
  -Headers @{ Authorization = "Bearer $($login.access_token)" }
```

The endpoint returns `404` when mock mode is disabled.

---

## 10. WebSocket

Browsers cannot attach an Authorization header to a WebSocket handshake, so the token travels as a query parameter:

```
ws://localhost:8000/api/v1/ws/live-monitor?token=<access_token>
wss://<domain>/api/v1/ws/live-monitor?token=<access_token>
```

- Invalid or expired token: the server sends `{"type":"auth_error"}` and closes the connection with code **1008**.
- On code 1008, the frontend stops reconnecting, clears the token, and redirects to `/login`.
- A `{"type":"ping"}` message is sent every 25 seconds.

### `access_event` format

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

Other event types: `occupancy_update`, `manual_open_alert`, `subscription_created`, `subscription_cancelled`, `visits_added`, `hardware_sync_event`, `ping`, `auth_error`.

---

## 11. Frontend

### Pages

| Route | Purpose |
|-------|---------|
| `/login` | Login, show/hide password, "Remember me" |
| `/` | Dashboard: KPI cards, monthly/daily/hourly charts, status distribution, expiring subscriptions, recent visits (real-time) |
| `/members` | Member list, search, filters, register a new member |
| `/members/detail?id=<id>` | Member profile: photo, subscription, freeze, payments, history |
| `/history` | Monthly business history: revenue, payments, new members, filters |
| `/history/journal` | Global journal: entry/exit, subscription, and admin actions, Excel export |
| `/tariffs` | Tariff management |
| `/profit` | Finance reports: revenue and payment journal (`OWNER` only, PIN-protected) |

All main pages work in both Uzbek and English; the sidebar lets you switch language, theme (light/dark), and change your password. `manifest.webmanifest` allows installing the app to the home screen on Android Chrome.

### API URLs

No extra configuration is needed for local/LAN use and same-origin production:

- API requests are proxied through Next.js rewrites (`/api/v1/*`, `/static/*`); on Render, FastAPI serves the static frontend directly.
- WebSocket uses `wss://<domain>/api/v1/ws/live-monitor` over HTTPS and `ws://<host>:8000/api/v1/ws/live-monitor` over LAN HTTP.

If the frontend and backend are on different domains, provide the following at build time:

```env
NEXT_PUBLIC_API_URL=https://api.example.com
NEXT_PUBLIC_WS_URL=wss://api.example.com/api/v1/ws/live-monitor
```

> `NEXT_PUBLIC_*` values are inlined at build time. If you change them, run `npm run build` again.

---

## 12. Production Deployment

`start-production.bat`:

- sets `ENVIRONMENT=production`
- refuses to start if `SECRET_KEY` still has the example value
- starts the backend with a **single worker**
- runs `npm run build` and then `npm run start` for the frontend every time

```bat
start-production.bat
```

### Free online hosting (Render + Neon, no card required) — recommended

- `render.yaml` — Render Blueprint (single Docker service, free plan, Frankfurt)
- `Dockerfile` — Next.js static export + FastAPI in one container
- `backend/scripts/migrate_sqlite_to_postgres.py` — migrate SQLite data to Neon
- `deploy/RENDER-SETUP.md` — step-by-step guide

Quick version:

1. Push the code to GitHub.
2. Create a free PostgreSQL database on [Neon](https://neon.tech) and copy the connection string.
3. On [Render](https://render.com), choose **New → Blueprint** and select the repository.
4. When asked for `DATABASE_URL`, paste the Neon connection string.
5. After deployment finishes, open the **Logs** tab to get the first-run password and PIN.

Photos are stored in the `member_photos` database table, so neither Cloudinary nor a persistent disk is needed. The free Render instance sleeps when idle; the first request may take 30–60 seconds to wake it up.

Details: [`deploy/RENDER-SETUP.md`](deploy/RENDER-SETUP.md).

### Free online hosting (Oracle Cloud Always Free)

If the gym has no Wi-Fi or computer and you need to run the app 24/7 without a home PC, a Docker + Caddy setup is ready:

- `docker-compose.yml` — backend, frontend, Caddy (HTTPS and WebSocket proxy), optional `keepalive` profile
- `deploy/Caddyfile` — routes `/api`, `/static`, and `wss://`
- `deploy/ORACLE-SETUP.md` — full guide from creating an Oracle account to first login
- `deploy/upload.ps1` — upload from Windows to the server with one command
- `deploy/backup.sh` — daily automatic SQLite + image backup

Quick path:

```powershell
.\deploy\upload.ps1 -ServerIp PUBLIC_IP -KeyPath KEY -FirstTime -Deploy
```

Details: [`deploy/ORACLE-SETUP.md`](deploy/ORACLE-SETUP.md).

### Why a single worker?

The following components run in-process:

- WebSocket connection manager
- Background scheduler (freeze/subscription/occupancy and visit simulator jobs)
- Login throttle
- SQLite access

With multiple workers, WebSocket events would not reach all clients, the scheduler would run multiple times, and throttle state would be split. Therefore, a single worker is required.

If you need multiple workers, first split these into separate services:

- Redis/PostgreSQL-based WebSocket pub/sub
- A separate scheduler process (for example, Celery beat)
- Redis-based login throttle
- PostgreSQL

### Production checklist

- [ ] `ENVIRONMENT=production`
- [ ] Strong `SECRET_KEY`
- [ ] Exact `CORS_ORIGINS` (frontend domain; empty for same-origin Render deployments)
- [ ] `HIKVISION_WEBHOOK_SECRET` set
- [ ] Without a real terminal: `HIKVISION_MOCK_MODE=True` and `SIMULATE_VISITS=True`; with a real terminal: both `False`
- [ ] Admin password and finance PIN changed after the first login
- [ ] Frontend API/WS URLs correct (automatic same-origin with Docker + Caddy)
- [ ] Reverse proxy for HTTPS and WebSocket upgrade (Nginx/Caddy)
- [ ] Regular backups of `backend/gym.db` and `backend/static/` (or Neon backups)
- [ ] Snapshot/photo folders accessible only to the intended users

### Nginx example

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

For SQLite, the safest approach is to stop the app and copy the file:

```bat
copy backend\gym.db backend\backups\gym-%date:~-4%-%date:~3,2%-%date:~0,2%.db
```

Because WAL mode is used, keep `gym.db`, `gym.db-wal`, and `gym.db-shm` together or use the SQLite backup API. For a full JSON backup, use the `python -m scripts.backup_database` script (output goes to `backups/`, which is gitignored).

---

## 13. Helper Scripts

All scripts are run from the `backend` folder with the virtual environment. Most scripts default to **dry-run** mode and only modify the database with `--apply` (which takes a JSON backup first).

```bat
cd backend
.venv\Scripts\python.exe -m scripts.<script_name>
```

| Script | Purpose |
|--------|---------|
| `generate_history` | Generates realistic member, subscription, and payment history (starting October 2026) |
| `generate_visits` | Adds realistic IN/OUT visits matching subscriptions |
| `retime_day_visits --date YYYY-MM-DD` | Redistributes one day's visits across opening hours |
| `backfill_today_schedule` | Reconciles today's simulation plan with visits already in the database |
| `assign_member_photos` | Downloads internet portraits for members without photos and stores them in `member_photos` |
| `migrate_sqlite_to_postgres` | Copies the local SQLite database to PostgreSQL/Neon |
| `backup_database` | Writes a backup of the entire database to a single JSON file |

`migrate_sqlite_to_postgres` uses `backend/gym.db` as the source and `DATABASE_URL` or the gitignored `backend/.env.neon` file as the destination. See the docstrings at the top of each script for details.

---

## 14. Troubleshooting

| Problem | Solution |
|---------|----------|
| `RuntimeError: Production ... SECRET_KEY ...` | Set a strong `SECRET_KEY` in `.env` |
| `RuntimeError: ... CORS_ORIGINS ...` | Set `CORS_ORIGINS` to exact domains |
| First password/PIN not visible in logs | They are generated only once on an empty database. Check the **Logs** tab on Render or the backend terminal locally; they are not recreated for an existing database |
| WebSocket disconnects immediately (1008) | Token missing/expired; log in again |
| `/api/v1/hardware/mock-event` returns 404 | `HIKVISION_MOCK_MODE=False`; set it to `True` in development |
| `database is locked` | Run a single backend worker; SQLite `busy_timeout` is enabled |
| Bcrypt error | Keep the `bcrypt<5.0.0` version pin (`requirements.txt`) |
| Dates shifted by one day | Check browser/server timezone; the system calculates in Tashkent (UTC+5) |
| Migration error on a legacy database | Back up `backend\gym.db` first; check `alembic current` |
| Turnstile scan happens but nothing shows on the dashboard | Check that `HIKVISION_WEBHOOK_SECRET` matches the URL, port 8000 is open in the firewall, and the backend log contains the `Hikvision event:` line |
| One scan recorded two IN/OUT events | The terminal is sending multiple events per scan; check whether the `direction` field is missing and inspect subtypes in the backend log. The 5-second same-scan guard only affects events without a direction |
| Face is not uploaded to the terminal | Use a JPEG of at least 640x480; check the `add_face` error in the backend log and the `FaceDataRecord` field names in the device firmware |
| Phone cannot reach the app over LAN | Phone and computer must be on the same Wi-Fi; ports 3000/8000 must be open in the firewall; disable AP/client isolation on the router |
| Slow first request on Render Free | The free instance sleeps when idle; wait 30–60 seconds and reload the page |

---

## 15. Security

- **No default credentials:** no admin password or finance PIN is stored in the repository. On first run they are generated randomly or provided via `INITIAL_ADMIN_PASSWORD` / `INITIAL_PROFIT_PIN`.
- **Change after first login:** replace the temporary password and PIN from the logs from inside the app.
- **Never commit secrets:** `.env`, `*.db`, `backups/`, `backend/static/photos/`, `backend/static/snapshots/`, and `deploy/.env.production` are excluded via `.gitignore`.
- **Strong keys:** in production, `SECRET_KEY` must be at least 32 characters and `HIKVISION_WEBHOOK_SECRET` a long random value.
- **HTTPS:** always serve the app over HTTPS in production (Render or Caddy/Nginx) so tokens and WebSocket connections travel over a protected channel.
- **Roles:** finance endpoints are restricted to the `OWNER` role at the API level as well; give staff the `RECEPTION` role.
- **Login throttle:** repeated failed attempts are temporarily blocked with `429` and `Retry-After`.
- **Backups:** back up the database regularly and do not leave backups in publicly accessible locations.

---

## 16. License

This project is licensed under the [MIT License](LICENSE).
