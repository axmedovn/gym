# Gym ilovasini Oracle Cloud'ga joylashtirish

Bu yo'riqnoma ilovani **bepul, uy kompyuterisiz, 24/7** ishlaydigan serverga joylashtiradi.

Natija:

- Server: Oracle Cloud **Always Free** (2 OCPU ARM, 4 GB RAM, 50 GB disk)
- Manzil: `https://sizning-domen` (bepul HTTPS sertifikat)
- Baza: SQLite server diskida, rasmlar ham shu yerda
- Telefon: gymdagi mobil internet orqali istalgan joydan kiradi
- Zaxira: har kuni avtomatik nusxa

Kerak bo'ladi: bank kartasi, email, telefon, ~40 daqiqa vaqt.

---

## 1. Oracle Cloud akkaunti ochish

1. **https://signup.oraclecloud.com** sahifasini oching.
2. **Country** — kartangiz ro'yxatdan o'tgan davlatni tanlang
   (O'zbekiston ro'yxatda bo'lmasa, kartangiz qaysi davlatda ochilgan bo'lsa, o'shani).
3. Email va telefon raqamni tasdiqlang.
4. **Home region**: **Germany Central (Frankfurt)** yoki **Netherlands Northwest (Amsterdam)**.
   - Bu region keyin o'zgartirilmaydi.
   - Always Free serverlar faqat home region'da yaratiladi.
5. Karta: **Visa yoki Mastercard**, oddiy bank kartasi. Prepaid/virtual karta ishlamasligi mumkin.
   - Tekshiruv uchun kartadan kichik summa (odatda ~$1) vaqtincha ushlanadi va qaytariladi.
6. **Always Free** akkauntni tanlang. **PAYG'ga upgrade qilmang** — hozircha shart emas
   (upgrade'da vaqtincha kattaroq hold bo'lishi mumkin).
7. Tasdiqlash emailini kuting (5 daqiqadan bir necha soatgacha).

> Bitta odamga bitta Free Tier akkaunt ruxsat etilgan. Bir nechta akkaunt ochish bloklanishiga olib keladi.

---

## 2. Serverni yaratish

Oracle Console'da:

1. **Compute → Instances → Create instance**
2. **Name**: `gym-server`
3. **Image**: **Canonical Ubuntu 22.04** (Always Free eligible)
4. **Shape**: **Ampere → VM.Standard.A1.Flex**
   - **OCPU**: `2`
   - **Memory**: `4 GB`
   - Bu bepul limitga sig'adi (oyiga 1500 OCPU-soat / 9000 GB-soat).
5. **Networking**: **Create new VCN** → public subnet → **Assign a public IPv4 address: Yes**
6. **SSH keys**: **Generate a key pair for me** → **Save private key**
   - `.key` faylni saqlab qo'ying. Uni yo'qotsangiz, serverga kira olmaysiz.
   - Fayl odatda `C:\Users\ahmed\Downloads\ssh-key-....key` bo'ladi.
7. **Boot volume**: `50 GB` (yetarli; 200 GB gacha bepul).
8. **Create** → instansiya **RUNNING** bo'lishini kuting.
9. **Public IP** manzilini nusxalab oling.

### IP manzilni "reserved" qilish (muhim)

Oddiy (ephemeral) IP server **Stop** qilinsa yo'qoladi va keyingi startda boshqa IP beriladi.
Shuning uchun:

- Instance sahifasida **Attached VNICs** → VNIC nomini bosing
- **IP administration** → Public IP → **Edit**
- **Reserved public IP** → yangi reserved IP yarating va biriktiring

Shundan keyin IP o'zgarmaydi. Reserve qilmaguningizcha serverni **Stop** qilmang — faqat **Reboot** ishlating.

### Agar "Out of host capacity" xatosi chiqsa

A1 (ARM) bepul shape ko'pincha band bo'ladi:

- Boshqa **Availability Domain**ni tanlab ko'ring.
- 1 OCPU / 4 GB bilan urinib ko'ring.
- Bir necha soat/kundan keyin qayta urinib ko'ring.
- `VM.Standard.E2.1.Micro` (1 GB RAM) ham bepul, lekin bu ilova uchun juda tor.
  A1 topilmaguncha kutish tavsiya etiladi. Agar bir necha kundan keyin ham A1 bo'lmasa,
  ayting — E2.1.Micro uchun swap bilan ishlaydigan variantni moslashtiramiz (sekinroq bo'ladi).

---

## 3. Portlarni ochish

### 3.1 Oracle Security List

Console: **Networking → Virtual Cloud Networks → VCN → Subnets → public subnet → Security Lists → Default Security List → Add Ingress Rules**

Ikkita qoida qo'shing:

| Source CIDR | IP Protocol | Destination Port Range |
|---|---|---|
| `0.0.0.0/0` | TCP | `80` |
| `0.0.0.0/0` | TCP | `443` |

`22` (SSH) odatda allaqachon ochiq bo'ladi.

### 3.2 Ubuntu ichidagi firewall

Kompyuterda PowerShell oching:

```powershell
ssh -i "C:\Users\ahmed\Downloads\ssh-key-....key" ubuntu@PUBLIC_IP
```

Serverda:

```bash
sudo apt-get update
sudo apt-get install -y iptables-persistent
sudo iptables -I INPUT -p tcp --dport 80 -j ACCEPT
sudo iptables -I INPUT -p tcp --dport 443 -j ACCEPT
sudo netfilter-persistent save
sudo iptables -L INPUT -n --line-numbers
```

Tekshiring: ro'yxatda `dpt:80` va `dpt:443` uchun `ACCEPT` bo'lishi kerak.

> Windows OpenSSH "Permissions ... are too open" desa:
>
> ```powershell
> icacls "C:\Users\ahmed\Downloads\ssh-key-....key" /inheritance:r /grant:r "$env:USERNAME:R"
> ```

---

## 4. Bepul domen

### Variant A — sslip.io (ro'yxatdan o'tishsiz, eng tez)

Public IP: `130.61.1.2` bo'lsa, domen:

```
130-61-1-2.sslip.io
```

Ya'ni IP'dagi nuqtalarni chiziqcha bilan almashtirasiz. Hech qanday ro'yxatdan o'tish kerak emas.

### Variant B — DuckDNS (chiroyliroq, bepul)

1. **https://www.duckdns.org** → Google/GitHub/email bilan kiring.
2. `gymismingiz` nomini yozib **add domain** bosing.
3. **current ip** maydoniga serverning Public IP'sini kiriting → **update ip**.
4. Domen: `gymismingiz.duckdns.org`.

Tekshirish (kompyuterda):

```powershell
nslookup gymismingiz.duckdns.org
```

Natijada serverning Public IP'si chiqishi kerak.

> Server Stop/Start bo'lsa va IP o'zgarsa, DuckDNS'dagi IP'ni qo'lda yangilang.
> Reserved IP qilsangiz, bu kerak bo'lmaydi.

---

## 5. Docker o'rnatish

Serverda (SSH ichida):

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
exit
```

Qayta SSH kiring va tekshiring:

```bash
docker --version
docker compose version
```

---

## 6. Loyihani serverga yuklash

### 6.1 Sozlamalarni to'ldirish

Kompyuterda `deploy\.env.production` faylini oching va o'zgartiring:

```ini
DOMAIN=gymismingiz.duckdns.org
ACME_EMAIL=sizning@email.com
```

- `DOMAIN` — 4-qadamdagi domen, **`https://` yozmasdan**.
- `SECRET_KEY` allaqachon tasodifiy yaratilgan — o'zgartirmang.
- Bu faylni hech kimga yubormang.

### 6.2 Lokal serverni to'xtatish

**Muhim:** yuklashdan oldin lokal ilovani to'xtating (`stop.bat`), shunda SQLite bazasi butun holatda nusxalanadi.

### 6.3 Bir buyruq bilan yuklash

PowerShell'da loyiha papkasida:

```powershell
cd "C:\Users\ahmed\OneDrive\Ishchi stol\gym\gym-antigravity"

# Skript ishlashiga ruxsat (faqat shu PowerShell oynasi uchun)
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

.\deploy\upload.ps1 `
  -ServerIp PUBLIC_IP `
  -KeyPath "C:\Users\ahmed\Downloads\ssh-key-....key" `
  -FirstTime `
  -Deploy
```

Skript nima qiladi:

1. Loyihani arxivlaydi (`node_modules`, `.venv`, eski baza va snapshotlarsiz).
2. Serverga `/opt/gym` ga yuklaydi.
3. `.env.production`, mavjud `gym.db` va mijoz rasmlarini joylaydi.
4. Docker image'larni quradi va ilovani ishga tushiradi.

Birinchi build **5–10 daqiqa** oladi.

### Agar skript ishlamasa — qo'lda yuklash

```powershell
# 1) Arxiv
tar -czf "$env:TEMP\gym-deploy.tar.gz" `
  --exclude=node_modules --exclude=.next --exclude=.venv `
  --exclude=__pycache__ --exclude=snapshots --exclude=data --exclude=backups `
  --exclude=gym.db "--exclude=gym.db-*" --exclude=gym.db.* `
  --exclude=.env --exclude=.env.local --exclude=.env.production .

# 2) Kod
scp -i KEY "$env:TEMP\gym-deploy.tar.gz" ubuntu@PUBLIC_IP:/tmp/
ssh -i KEY ubuntu@PUBLIC_IP "sudo mkdir -p /opt/gym && sudo tar -xzf /tmp/gym-deploy.tar.gz -C /opt/gym && sudo chown -R ubuntu:ubuntu /opt/gym"

# 3) Sozlamalar
scp -i KEY deploy\.env.production ubuntu@PUBLIC_IP:/tmp/gym.env.production
ssh -i KEY ubuntu@PUBLIC_IP "sudo cp /tmp/gym.env.production /opt/gym/deploy/.env.production && sudo chmod 600 /opt/gym/deploy/.env.production && rm /tmp/gym.env.production"

# 4) Baza (lokal backend to'xtatilgan bo'lsin; fayllar mavjud bo'lsa)
scp -i KEY backend\gym.db backend\gym.db-wal backend\gym.db-shm ubuntu@PUBLIC_IP:/tmp/
ssh -i KEY ubuntu@PUBLIC_IP "sudo mkdir -p /opt/gym/data && sudo mv /tmp/gym.db* /opt/gym/data/ && sudo chown -R ubuntu:ubuntu /opt/gym/data"

# 5) Rasmlar va snapshotlar
tar -czf "$env:TEMP\gym-static.tar.gz" -C backend static
scp -i KEY "$env:TEMP\gym-static.tar.gz" ubuntu@PUBLIC_IP:/tmp/
ssh -i KEY ubuntu@PUBLIC_IP "mkdir -p /opt/gym/data/static && tar -xzf /tmp/gym-static.tar.gz -C /opt/gym/data && mkdir -p /opt/gym/data/static/photos /opt/gym/data/static/snapshots && rm /tmp/gym-static.tar.gz"

# 6) Ishga tushirish
ssh -i KEY ubuntu@PUBLIC_IP "cd /opt/gym && sudo docker compose --env-file deploy/.env.production up -d --build"
```

`KEY` — `.key` fayl yo'li, `PUBLIC_IP` — server IP'si.

### 6.4 Birinchi ishga tushishni tekshirish

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production ps
sudo docker compose --env-file deploy/.env.production logs -f caddy
```

Caddy logida sertifikat olingani haqida yozuv chiqadi. `Ctrl+C` bilan logdan chiqing.

Serverning o'zida tekshirish:

```bash
curl -I https://gymismingiz.duckdns.org
curl -s https://gymismingiz.duckdns.org/health
```

Brauzerda oching:

```
https://gymismingiz.duckdns.org
```

---

## 7. Birinchi kirish va xavfsizlik

1. Birinchi ishga tushirish logini oching: `sudo docker compose --env-file deploy/.env.production logs backend | grep -E "Birinchi admin|PIN"`.
   U yerda `Birinchi admin yaratildi: username=admin password=...` va
   `Moliyaviy bo'lim PIN'i yaratildi: ...` qatorlari bo'ladi. Parol va PIN'ni
   saqlab oling (ular faqat bir marta ko'rsatiladi).
   Agar `deploy/.env.production` faylida `INITIAL_ADMIN_PASSWORD` /
   `INITIAL_PROFIT_PIN` bergan bo'lsangiz, o'sha qiymatlarni ishlating.
2. Saytga `admin` va shu parol bilan kiring.
3. **Darhol o'zgartiring:**
   - **Parol**: chap pastdagi (telefonda — menyu pastida) **"Parolni o'zgartirish"** → joriy parol → yangi parol (kamida 8 belgi).
   - **PIN**: **Moliya** bo'limiga logdagi PIN bilan kiring → yuqoridagi **"PIN"** tugmasi → yangi PIN (kamida 3 belgi).
4. Tekshiring:
   - Yangi mijoz qo'shish (ism, telefon, rasm, tarif, obuna).
   - Rasmni **kamera** orqali olish — HTTPS bo'lgani uchun telefonda ishlashi kerak.
   - Mijozlar ro'yxatida holat, tarif, tugash sanasi va qolgan kunlar ko'rinishi.
   - Mijoz kartasini ochib, **Yangi obuna** qo'shish.

> Ommaviy manzil bo'lgani uchun logdagi vaqtinchalik parol va PIN bilan qoldirmang — ularni almashtirish eng muhim qadam.

> **Muhim:** serverga o'tgandan keyin ma'lumotlar faqat serverda yuritilsin.
> Lokal ilovaga yangi mijoz qo'shsangiz, ma'lumotlar ikkiga bo'linadi.
> Lokal nusxa faqat sinov uchun qolsin.

---

## 8. Har kuni avtomatik zaxira

Serverda:

```bash
sudo chmod +x /opt/gym/deploy/backup.sh /opt/gym/deploy/deploy.sh
sudo crontab -e
```

Cron fayliga qo'shing:

```
0 2 * * * /opt/gym/deploy/backup.sh >> /var/log/gym-backup.log 2>&1
```

Qo'lda sinash:

```bash
sudo /opt/gym/deploy/backup.sh
ls -lh /opt/gym/backups
```

Zaxira 30 kun saqlanadi. `backups/` ichida baza va rasmlar arxivi bo'ladi.

### Tashqi zaxira (tavsiya)

Server yo'qolsa (Oracle reclaim yoki boshqa muammo), diskdagi zaxira ham yo'qoladi.
Shuning uchun **oyda kamida bir marta** zaxirani uy kompyuteriga yuklab oling:

```powershell
scp -i KEY -r ubuntu@PUBLIC_IP:/opt/gym/backups "C:\Users\ahmed\Downloads\gym-backups"
```

Hajmi kichik (bir necha MB). Bu eng oddiy va ishonchli usul.

Keyinroq Oracle Object Storage (20 GB bepul)ga avtomatik yuborishni ham sozlash mumkin.

### Zaxiradan tiklash

Baza buzilsa yoki yangi serverga ko'chirish kerak bo'lsa:

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production down

# Eng oxirgi zaxirani tanlang
ls -lh backups/

# Joriy ma'lumotni ehtiyot uchun saqlab qo'ying
sudo mv data data-eski-$(date +%Y%m%d-%H%M%S)
sudo mkdir -p data/static

sudo cp backups/gym-YYYYMMDD-HHMMSS.db data/gym.db
sudo tar -xzf backups/static-YYYYMMDD-HHMMSS.tar.gz -C data

sudo docker compose --env-file deploy/.env.production up -d
```

`gym.db` bilan birga `-wal` va `-shm` fayllari bo'lsa, ularni tiklamang — eski WAL yangi bazaga mos kelmasligi mumkin. SQLite ularni o'zi yaratadi.

---

## 9. Yangilanish (kod o'zgarganda)

Kompyuterda:

```powershell
.\deploy\upload.ps1 -ServerIp PUBLIC_IP -KeyPath KEY -Deploy
```

Bu kodni yuklaydi va qayta build qiladi. **Baza va rasmlarga tegmaydi** (`-FirstTime` ishlatilmaydi).

Serverda qo'lda:

```bash
cd /opt/gym
./deploy/deploy.sh
```

---

## 10. Oracle "idle reclaim" — bilib qo'ying

Oracle 7 kun davomida quyidagilarning **hammasi** bo'lsa instansiyani o'chirib yuborishi mumkin:

- CPU (95-percentil) < 20%
- Tarmoq < 20%
- Xotira < 20% (faqat A1 ARM uchun)

Ilova kichik bo'lgani uchun CPU va tarmoq past bo'ladi. Xotira esa 4 GB'da odatda 20% atrofida bo'ladi.

**Nima qilish kerak:**

1. Birinchi haftadan keyin Oracle Console → Instance → **Metrics** → **Memory** ni ko'ring.
2. Agar xotira 20% dan past bo'lsa, `keepalive` xizmatini yoqing:

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production --profile keepalive up -d
```

Bu 512 MB xotirani ushlab turadi va instansiya "idle" hisoblanish ehtimolini kamaytiradi.

3. Har hafta instansiya holatini tekshiring.
4. **Tashqi zaxira**ni muntazam oling — bu eng muhim himoya.

> Agar instansiya baribir reclaim qilinsa: yangi A1 instansiya yaratib, oxirgi zaxirani yuklash kerak bo'ladi.
> Shu sababli `backups` nusxasini uy kompyuterida saqlang.

---

## 11. Muammolarni hal qilish

| Muammo | Tekshirish / yechim |
|---|---|
| Sayt ochilmayapti | `sudo docker compose ps` — hamma xizmat `Up`mi? |
| `502 Bad Gateway` | Backend ko'tarilmagan: `sudo docker compose logs backend` |
| Sertifikat olinmayapti | `nslookup DOMAIN` IP'ni ko'rsatadimi? 80/443 ochiqmi? `DOMAIN`da `https://` yo'qmi? |
| Telefon kamerasi ishlamayapti | Manzil `https://` bilan ochilganini tekshiring |
| Baza xatosi | `sudo docker compose logs backend`; `/opt/gym/data` mavjudligini tekshiring |
| Disk to'ldi | `df -h`; eski snapshotlarni tozalash |
| Server qayta ishga tushmadi | `sudo docker compose --env-file deploy/.env.production restart` |
| IP o'zgardi | Reserved IP qilinganini tekshiring; DuckDNS'da IP'ni yangilang |

Foydali buyruqlar:

```bash
cd /opt/gym
sudo docker compose --env-file deploy/.env.production ps
sudo docker compose --env-file deploy/.env.production logs -f --tail=100
sudo docker compose --env-file deploy/.env.production restart
sudo docker compose --env-file deploy/.env.production down   # data o'chmaydi
```

> `down -v` ishlatmang — bu Caddy sertifikatlarini o'chiradi (baza baribir bind mount'da qoladi).

---

## 12. Xavfsizlik eslatmalari

- `deploy/.env.production` — maxfiy fayl. U `SECRET_KEY` va webhook kalitini saqlaydi.
- Serverda faqat **80** va **443** portlar ochiq. Backend (8000) va frontend (3000) tashqaridan ko'rinmaydi.
- HTTPS sertifikat Caddy tomonidan avtomatik yangilanadi.
- Admin parol va PIN almashtirilgach, begona odam kirishi qiyin.
- Login urinishlari cheklangan (throttle), lekin baribir kuchli parol ishlating.
- Zaxira fayllarida mijoz ma'lumotlari bor — ularni begona odamga bermang.
