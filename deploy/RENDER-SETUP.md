# Free Hosting: Render + Neon (No Card Required)

This setup needs **three free accounts**:

| Service | Purpose | Limit |
|---|---|---|
| **GitHub** | Store the code and deploy it to Render | free |
| **Neon** | PostgreSQL database | 1 GB, 100 CU-hours/month |
| **Render** | Site + API in a single service | 750 hours/month, 512 MB |

Cloudinary, Netlify, and a separate frontend server are **not needed**: the Next.js site is served as static files from FastAPI, and photos are stored in the `member_photos` database table.

---

## 1. Push the Code to GitHub

The first commit is already prepared, so you only need to create a **new empty repository** on GitHub (Private is fine) without adding a README. Then open PowerShell in the project folder (`gym-antigravity`) and run:

```powershell
git remote add origin https://github.com/YOUR_USERNAME/gym.git
git branch -M main
git push -u origin main
```

If you are asked for a password, create a token on GitHub under **Settings → Developer settings → Personal access tokens** and use it in place of the password. The easiest option is **GitHub Desktop**.

> `.gitignore` automatically excludes the database, photos, and `.env` files. No secrets are pushed to GitHub.

---

## 2. Neon — Database

1. [neon.com](https://neon.com) → **Sign up** (signing in with GitHub is the fastest).
2. **Create project** → Region: **Frankfurt** (closest to Uzbekistan).
3. Once the project opens, copy the **Connection string**.

Important: take the **Direct connection** line, not **Pooler**. It looks like this:

```
postgresql://neondb_owner:<PASSWORD>@ep-cool-name-123456.eu-central-1.aws.neon.tech/neondb?sslmode=require
```

Keep this line handy for now — you will need it in steps 3 and 4.

---

## 3. Render — Site and API

1. [render.com](https://render.com) → **Sign up with GitHub**.
2. **New → Blueprint** → select the repository.
3. Render reads the `render.yaml` file and asks for `DATABASE_URL` — paste the **Neon connection string**.
4. **Apply** → the first build takes 5–10 minutes.
5. When it is ready, the URL opens: `https://gym-xxxx.onrender.com`

`SECRET_KEY` is generated automatically by Render.

Optional: in the **Environment** section you can set `INITIAL_ADMIN_PASSWORD` (at least 8 characters) and `INITIAL_PROFIT_PIN` (3–8 digits). If you leave them empty, the app generates strong random values and shows them once in the first-run logs.

---

## 4. Migrating Existing Data

Write the Neon connection string to the `backend\.env.neon` file (this file is in `.gitignore` and is not pushed to GitHub):

```
DATABASE_URL=postgresql://neondb_owner:<PASSWORD>@ep-...neon.tech/neondb?sslmode=require
```

Then, on this computer, in the `backend` folder:

```powershell
.venv\Scripts\python.exe -m scripts.migrate_sqlite_to_postgres
```

The script reads the `DATABASE_URL` environment variable first, and falls back to the `backend\.env.neon` file if it is not set. You do not need to paste the password into a chat or terminal history.

The script:
- creates the database schema with Alembic,
- copies members, tariffs, subscriptions, and logs,
- embeds the photos from `backend/static/photos` into the database,
- skips old rows with broken relationships (for example, orphan subscriptions) and prints them.

If the site has already been opened once, the database contains only the admin and PIN records created at first startup — the script replaces them automatically. If you have already managed to add a new member on the site, the script stops for safety. In that case, remember that `FORCE=1` **wipes the destination database completely** and writes the SQLite copy.

Once the data is migrated, refresh the site — members and photos should be in place.

---

## 5. First Login and Security

1. Open the first-run logs in **Render → Logs**. Look for the lines
   `Initial admin created: username=... password=... - ...` and
   `Finance PIN created: ... - ...` — save the password and PIN
   immediately (they are shown only once).
   If you provided `INITIAL_ADMIN_PASSWORD` / `INITIAL_PROFIT_PIN` in the Render Environment, use those values instead of the ones generated in the logs.
2. Log in to the site with `admin` and that password.
3. Change the password via the **key** icon in the bottom-left corner, and the PIN via the **PIN** button in the Finance section.

> Even though the URL is public, do not share the temporary password/PIN from the logs with anyone, and change them after the first login.

---

## 6. Installing on a Phone (PWA)

1. Open the site in Chrome on your phone.
2. Menu (⋮) → **"Add to Home screen"**.
3. An icon appears on the home screen and the browser bar is hidden — it works like an app (APK).

Because the site uses HTTPS, photo upload and the gallery work. Over HTTP the phone's webcam does not work — this is a browser restriction.

---

## 7. Keeping the Service Awake (Optional)

Render's free service **sleeps after 15 minutes** of inactivity. The first load then takes 30–60 seconds.

To keep it always awake:

1. [uptimerobot.com](https://uptimerobot.com) → free account.
2. **Add New Monitor** → HTTP(s) → URL: `https://gym-xxxx.onrender.com/health` → interval **5 minutes**.

This uses 744 hours per month, which fits within Render's 750-hour limit.

---

## 8. Updating

After the code changes:

```powershell
git add .
git commit -m "describe the change"
git push
```

Render rebuilds automatically. Because the database and photos live in Neon, **nothing is lost**.

---

## 9. Limits and Precautions

- **512 MB RAM / 0.1 CPU** — enough for a small gym, but avoid uploading many photos at once.
- **750 hours/month** — enough for one service running 24/7 (744 hours per month).
- **Neon 5 GB egress/month** — photos are cached in the browser, so actual usage is low.
- **Backup** — Neon backs up automatically, but run `pg_dump` or export to Excel once a month.
- **Render free** — commercial use is allowed.

---

## Troubleshooting

| Symptom | Cause / solution |
|---|---|
| Build fails at `npm ci` | Check that `frontend/package-lock.json` is present on GitHub |
| 502 / long wait | The service is asleep or a build is in progress — wait 1 minute |
| `relation "members" does not exist` | Migrations did not run: check the Alembic error in the Render logs |
| Photo 404 | `member_photos` is empty — re-run the script from step 4 or upload the photo again |
| Login is not working | If `SECRET_KEY` changed, old tokens are no longer valid — log in again |
| Neon "too many connections" | Check that the direct (not pooled) connection string is being used |

---

## Why Is Cloudinary Not Needed?

Photos are compressed to at most 150 KB and stored directly in the database. 100 members ≈ 15 MB — comfortably within Neon's 1 GB limit. The browser caches them for one year (`Cache-Control: immutable`; when a photo changes, `?v=` is added to the URL).
