# Deploying the Gym App to Oracle Cloud

This guide deploys the application to a **free, 24/7 server that runs without a home computer**.

Result:

- Server: Oracle Cloud **Always Free** (2 OCPU ARM, 4 GB RAM, 50 GB disk)
- Address: `https://your-domain` (free HTTPS certificate)
- Database: SQLite on the server disk; images are stored there as well
- Phone: accessible from anywhere via the gym's mobile internet
- Backup: automatic daily copy

You will need: a bank card, an email address, a phone number, and about 40 minutes.

---

## 1. Create an Oracle Cloud account

1. Open **https://signup.oraclecloud.com**.
2. **Country** — select the country where your card was registered
   (if Uzbekistan is not listed, choose the country where your card was issued).
3. Verify your email and phone number.
4. **Home region**: **Germany Central (Frankfurt)** or **Netherlands Northwest (Amsterdam)**.
   - This region cannot be changed later.
   - Always Free servers are created only in the home region.
5. Card: **Visa or Mastercard**, a regular bank card. Prepaid/virtual cards may not work.
   - A small amount (usually ~$1) is temporarily held for verification and then refunded.
6. Choose the **Always Free** account. **Do not upgrade to PAYG** — it is not needed for now
   (an upgrade may temporarily provide a larger allocation).
7. Wait for the verification email (5 minutes to several hours).

> One Free Tier account per person is allowed. Creating multiple accounts leads to blocking.

---

## 2. Create the server

In the Oracle Console:

1. **Compute → Instances → Create instance**
2. **Name**: `gym-server`
3. **Image**: **Canonical Ubuntu 22.04** (Always Free eligible)
4. **Shape**: **Ampere → VM.Standard.A1.Flex**
   - **OCPU**: `2`
   - **Memory**: `4 GB`
   - This fits within the free limits (1500 OCPU-hours / 9000 GB-hours per month).
5. **Networking**: **Create new VCN** → public subnet → **Assign a public IPv4 address: Yes**
6. **SSH keys**: **Generate a key pair for me** → **Save private key**
   - Keep the `.key` file. If you lose it, you will not be able to access the server.
   - The file is usually saved as `C:\Users\<you>\Downloads\ssh-key-....key`.
7. **Boot volume**: `50 GB` (sufficient; up to 200 GB is free).
8. **Create** → wait until the instance is **RUNNING**.
9. Copy the **Public IP** address.

### Reserving the IP address (important)

An ordinary (ephemeral) IP is lost if the server is **Stopped**, and a different IP is assigned on the next start.
Therefore:

- On the instance page, **Attached VNICs** → click the VNIC name
- **IP administration** → Public IP → **Edit**
- **Reserved public IP** → create a new reserved IP and assign it

After that, the IP will not change. Until you reserve it, do not **Stop** the server — use **Reboot** only.

### If you get an "Out of host capacity" error

The A1 (ARM) free shape is often unavailable:

- Try another **Availability Domain**.
- Try 1 OCPU / 4 GB.
- Try again after a few hours/days.
- `VM.Standard.E2.1.Micro` (1 GB RAM) is also free, but it is too tight for this application.
  Waiting until A1 becomes available is recommended. If A1 is still unavailable after a few days,
  let us know — we will adapt a swap-based variant for E2.1.Micro (it will be slower).

---

## 3. Open the ports

### 3.1 Oracle Security List

Console: **Networking → Virtual Cloud Networks → VCN → Subnets → public subnet → Security Lists → Default Security List → Add Ingress Rules**

Add two rules:

| Source CIDR | IP Protocol | Destination Port Range |
|---|---|---|
| `0.0.0.0/0` | TCP | `80` |
| `0.0.0.0/0` | TCP | `443` |

`22` (SSH) is usually already open.

### 3.2 Firewall inside Ubuntu

Open PowerShell on your computer:

```powershell
ssh -i "C:\Users\<you>\Downloads\ssh-key-....key" ubuntu@PUBLIC_IP
```

On the server:

```bash
sudo apt-get update
sudo apt-get install -y iptables-persistent
sudo iptables -I INPUT -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
sudo iptables -L INPUT -n --line-numbers
```

Check: the list should show `ACCEPT` for `dpt:80` and `dpt:443`.

> If Windows OpenSSH says "Permissions ... are too open":
>
> ```powershell
> icacls "C:\Users\<you>\Downloads\ssh-key-....key" /inheritance:r /grant:r "$env:USERNAME:R"
> ```

---

## 4. Free domain

### Option A — sslip.io (no registration, fastest)

If the Public IP is `203.0.113.10`, the domain is:

```
203-0-113-10.sslip.io
```

That is, replace the dots in the IP with hyphens. No registration is required.

### Option B — DuckDNS (nicer, free)

1. **https://www.duckdns.org** → sign in with Google/GitHub/email.
2. Enter `your-domain` as the name and click **add domain**.
3. In the **current ip** field, enter the server's Public IP → **update ip**.
4. Domain: `your-domain.duckdns.org`.

Check (on your computer):

```powershell
nslookup your-domain.duckdns.org
```

The result should show the server's Public IP.

> If the server is Stopped/Started and the IP changes, update the IP in DuckDNS manually.
> If you use a Reserved IP, this will not be needed.

---

## 5. Install Docker

On the server (inside SSH):

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
exit
```

Reconnect via SSH and verify:

```bash
docker --version
docker compose version
```

---

## 6. Upload the project to the server

### 6.1 Fill in the settings

On your computer, open `deploy\.env.production` and edit it:

```ini
DOMAIN=your-domain.duckdns.org
ACME_EMAIL=you@example.com
```

- `DOMAIN` — the domain from step 4, **without `https://`**.
- `SECRET_KEY` is already randomly generated — do not change it.
- Do not share this file with anyone.

### 6.2 Stop the local server

**Important:** before uploading, stop the local application (`stop.bat`) so that the SQLite database is copied in a consistent state.

### 6.3 Upload with a single command

In PowerShell, in the project folder:

```powershell
cd "C:\path\to\gym-antigravity"

# Allow the script to run (for this PowerShell window only)
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

.\deploy\upload.ps1 `
  -ServerIp PUBLIC_IP `
  -KeyPath "C:\Users\<you>\Downloads\ssh-key-....key" `
  -FirstTime `
  -Deploy
```

What the script does:

1. Archives the project (without `node_modules`, `.venv`, the old database, and snapshots).
2. Uploads it to `/opt/gym` on the server.
3. Places `.env.production`, the existing `gym.db`, and client images.
4. Builds the Docker images and starts the application.

The first build takes **5–10 minutes**.

### If the script does not work — manual upload

```powershell
# 1) Archive
tar -czf "$env:TEMP\gym-deploy.tar.gz" `
  --exclude=node_modules --exclude=.next --exclude=.venv `
  --exclude=__pycache__ --exclude=snapshots --exclude=data --exclude=backups `
  --exclude=gym.db "--exclude=gym.db-*" --exclude=gym.db.* `
  --exclude=.env --exclude=.env.local --exclude=.env.production .

# 2) Code
scp -i KEY "$env:TEMP\gym-deploy.tar.gz" ubuntu@PUBLIC_IP:/tmp/
ssh -i KEY ubuntu@PUBLIC_IP "sudo mkdir -p /opt/gym && sudo tar -xzf /tmp/gym-deploy.tar.gz -C /opt/gym && sudo chown -R ubuntu:ubuntu /opt/gym"

# 3) Settings
scp -i KEY deploy\.env.production ubuntu@PUBLIC_IP:/tmp/gym.env.production
ssh -i KEY ubuntu@PUBLIC_IP "sudo cp /tmp/gym.env.production /opt/gym/deploy/.env.production && sudo chmod 600 /opt/gym/deploy/.env.production && rm /tmp/gym.env.production"

# 4) Database (make sure the local backend is stopped; only if the files exist)
scp -i KEY backend\gym.db backend\gym.db-wal backend\gym.db-shm ubuntu@PUBLIC_IP:/tmp/
ssh -i KEY ubuntu@PUBLIC_IP "sudo mkdir -p /opt/gym/data && sudo mv /tmp/gym.db* /opt/gym/data/ && sudo chown -R ubuntu:ubuntu /opt/gym/data"

# 5) Images and snapshots
tar -czf "$env:TEMP\gym-static.tar.gz" -C backend static
scp -i KEY "$env:TEMP\gym-static.tar.gz" ubuntu@PUBLIC_IP:/tmp/
ssh -i KEY ubuntu@PUBLIC_IP "mkdir -p /opt/gym/data/static && tar -xzf /tmp/gym-static.tar.gz -C /opt/gym/data && mkdir -p /opt/gym/data/static/photos /opt/gym/data/static/snapshots && rm /tmp/gym-static.tar.gz"

# 6) Start
ssh -i KEY ubuntu@PUBLIC_IP "cd /opt/gym && sudo docker compose --env-file deploy/.env.production up -d --build"
```

`KEY` is the path to the `.key` file, and `PUBLIC_IP` is the server IP.

### 6.4 Verify the first launch

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production ps
sudo docker compose --env-file deploy/.env.production logs -f caddy
```

The Caddy log will show that the certificate has been obtained. Press `Ctrl+C` to exit the logs.

Check on the server itself:

```bash
curl -I https://your-domain.duckdns.org
curl -s https://your-domain.duckdns.org/health
```

Open in a browser:

```
https://your-domain.duckdns.org
```

---

## 7. First login and security

1. Open the first-launch logs: `sudo docker compose --env-file deploy/.env.production logs backend | grep -E "Initial admin|Finance PIN"`.
   They contain lines such as `Initial admin created: username=admin password=... - ...` and
   `Finance PIN created: ... - ...`. Save the password and PIN
   (they are shown only once).
   If you provided `INITIAL_ADMIN_PASSWORD` /
   `INITIAL_PROFIT_PIN` in `deploy/.env.production`, use those values.
2. Sign in to the site as `admin` with that password.
3. **Change them immediately:**
   - **Password**: bottom-left (on mobile, at the bottom of the menu) **"Change Password"** → current password → new password (at least 8 characters).
   - **PIN**: enter the **Finance** section with the PIN from the logs → the **"PIN"** button at the top → new PIN (at least 3 characters).
4. Verify:
   - Adding a new client (name, phone, photo, plan, subscription).
   - Taking a photo via the **camera** — it should work on the phone because the site uses HTTPS.
   - The clients list showing status, plan, end date, and remaining days.
   - Opening a client card and adding a **New subscription**.

> Because the address is public, do not leave the temporary password and PIN from the logs in place — changing them is the most important step.

> **Important:** after moving to the server, keep data only on the server.
> If you add new clients to the local application, the data will split in two.
> Keep the local copy for testing only.

---

## 8. Automatic daily backup

On the server:

```bash
sudo chmod +x /opt/gym/deploy/backup.sh /opt/gym/deploy/deploy.sh
sudo crontab -e
```

Add this line to the crontab file:

```
0 2 * * * /opt/gym/deploy/backup.sh >> /var/log/gym-backup.log 2>&1
```

Test manually:

```bash
sudo /opt/gym/deploy/backup.sh
ls -lh /opt/gym/backups
```

Backups are kept for 30 days. `backups/` contains the database and an archive of images.

### External backup (recommended)

If the server is lost (Oracle reclaim or another issue), the backups on its disk are lost too.
Therefore, **at least once a month**, download the backups to your home computer:

```powershell
scp -i KEY -r ubuntu@PUBLIC_IP:/opt/gym/backups "C:\Users\<you>\Downloads\gym-backups"
```

The size is small (a few MB). This is the simplest and most reliable method.

Later, automatic upload to Oracle Object Storage (20 GB free) can also be configured.

### Restore from backup

If the database is corrupted or you need to move to a new server:

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production down

# Choose the latest backup
ls -lh backups/

# Keep the current data aside for safety
sudo mv data data-old-$(date +%Y%m%d-%H%M%S)
sudo mkdir -p data/static

sudo cp backups/gym-YYYYMMDD-HHMMSS.db data/gym.db
sudo tar -xzf backups/static-YYYYMMDD-HHMMSS.tar.gz -C data

sudo docker compose --env-file deploy/.env.production up -d
```

If there are `-wal` and `-shm` files alongside `gym.db`, do not restore them — the old WAL may not match the new database. SQLite creates them itself.

---

## 9. Updating (when the code changes)

On your computer:

```powershell
.\deploy\upload.ps1 -ServerIp PUBLIC_IP -KeyPath KEY -Deploy
```

This uploads the code and rebuilds it. It **does not touch the database or images** (`-FirstTime` is not used).

Manually on the server:

```bash
cd /opt/gym
./deploy/deploy.sh
```

---

## 10. Oracle "idle reclaim" — be aware

Oracle may terminate an instance if, for 7 days, **all** of the following are true:

- CPU (95th percentile) < 20%
- Network < 20%
- Memory < 20% (A1 ARM only)

Because the application is small, CPU and network usage stay low. Memory on 4 GB is usually around 20%.

**What to do:**

1. After the first week, check Oracle Console → Instance → **Metrics** → **Memory**.
2. If memory is below 20%, enable the `keepalive` service:

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production --profile keepalive up -d
```

This holds 512 MB of memory and reduces the chance of the instance being considered "idle".

3. Check the instance status weekly.
4. Take **external backups** regularly — this is the most important protection.

> If the instance is still reclaimed: create a new A1 instance and upload the latest backup.
> That is why you should keep a copy of `backups` on your home computer.

---

## 11. Troubleshooting

| Problem | Check / solution |
|---|---|
| Site does not open | `sudo docker compose ps` — are all services `Up`? |
| `502 Bad Gateway` | Backend is not up: `sudo docker compose logs backend` |
| Certificate is not issued | Does `nslookup DOMAIN` show the IP? Are 80/443 open? Is there no `https://` in `DOMAIN`? |
| Phone camera does not work | Check that the address is opened with `https://` |
| Database error | `sudo docker compose logs backend`; verify that `/opt/gym/data` exists |
| Disk is full | `df -h`; clean up old snapshots |
| Server did not restart | `sudo docker compose --env-file deploy/.env.production restart` |
| IP changed | Check that a Reserved IP is configured; update the IP in DuckDNS |

Useful commands:

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production ps
sudo docker compose --env-file deploy/.env.production logs -f --tail=100
sudo docker compose --env-file deploy/.env.production restart
sudo docker compose --env-file deploy/.env.production down   # data is not deleted
```

> Do not use `down -v` — it deletes the Caddy certificates (the database remains on the bind mount anyway).

---

## 12. Security notes

- `deploy/.env.production` is a secret file. It stores `SECRET_KEY` and the webhook key.
- Only ports **80** and **443** are open on the server. The backend (8000) and frontend (3000) are not exposed externally.
- The HTTPS certificate is renewed automatically by Caddy.
- Once the admin password and PIN have been changed, unauthorized access is difficult.
- Login attempts are rate-limited (throttled), but still use a strong password.
- Backup files contain client data — do not share them with anyone.
