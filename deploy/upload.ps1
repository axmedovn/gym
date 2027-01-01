# Gym ilovasini Oracle serverga yuklaydi va (ixtiyoriy) qayta ishga tushiradi.
#
# Birinchi marta:
#   .\deploy\upload.ps1 -ServerIp 130.61.1.2 -FirstTime -Deploy
#
# Keyingi yangilanishlar:
#   .\deploy\upload.ps1 -ServerIp 130.61.1.2 -Deploy
#
# Eslatma: -FirstTime ishlatishdan oldin lokal backendni to'xtating (stop.bat),
# shunda SQLite bazasi butun holatda nusxalanadi.

param(
    [Parameter(Mandatory = $true)]
    [string]$ServerIp,

    [string]$KeyPath = "$env:USERPROFILE\.ssh\oracle-gym.key",

    [string]$RemoteUser = "ubuntu",

    [switch]$FirstTime,

    [switch]$Deploy,

    # Ogohlantirishlarni o'tkazib yuborish (avtomatik ishga tushirish uchun).
    [switch]$Force
)

$ErrorActionPreference = "Stop"

function Fail([string]$Message) {
    Write-Host "[XATO] $Message" -ForegroundColor Red
    exit 1
}

function Info([string]$Message) {
    Write-Host "[OK] $Message" -ForegroundColor Green
}

$root = Split-Path -Parent $PSScriptRoot
$remote = "${RemoteUser}@${ServerIp}"

if (-not (Test-Path $KeyPath)) {
    Fail "SSH kalit topilmadi: $KeyPath`nOracle'dan yuklab olgan .key fayl yo'lini -KeyPath bilan bering."
}

$envFile = Join-Path $root "deploy\.env.production"
if (-not (Test-Path $envFile)) {
    Fail "deploy\.env.production topilmadi. .env.production.example'dan nusxalab to'ldiring."
}

if ($FirstTime) {
    $envText = Get-Content $envFile -Raw
    if ($envText -match "gym-yourname\.duckdns\.org" -or $envText -match "you@example\.com") {
        Fail "deploy\.env.production ichida DOMAIN yoki ACME_EMAIL hali o'zgartirilmagan."
    }

    $backend = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    if ($backend -and -not $Force) {
        Write-Host "[OGOHLANTIRISH] Lokal backend ishlayapti (port 8000)." -ForegroundColor Yellow
        Write-Host "Baza butun nusxalanishi uchun avval stop.bat ni ishga tushiring." -ForegroundColor Yellow
        $answer = Read-Host "Baribir davom etilsinmi? (y/n)"
        if ($answer -ne "y") { exit 1 }
    }
}

Write-Host "SSH kalit ruxsatlari tuzatilmoqda..."
icacls $KeyPath /inheritance:r /grant:r "$($env:USERNAME):R" | Out-Null

$archive = Join-Path $env:TEMP "gym-deploy.tar.gz"
if (Test-Path $archive) { Remove-Item $archive -Force }

Write-Host "Loyiha arxivi tayyorlanmoqda (node_modules, .venv, .next, baza va rasmlarsiz)..."
Push-Location $root
try {
    & tar -czf $archive `
        --exclude=node_modules `
        --exclude=.next `
        --exclude=.venv `
        --exclude=__pycache__ `
        --exclude=snapshots `
        --exclude=data `
        --exclude=backups `
        --exclude=*.log `
        --exclude=gym.db `
        "--exclude=gym.db-*" `
        --exclude=gym.db.* `
        --exclude=.env `
        --exclude=.env.local `
        --exclude=.env.production `
        .
    if ($LASTEXITCODE -ne 0) { throw "tar xatolik bilan tugadi ($LASTEXITCODE)" }
}
finally {
    Pop-Location
}
Info "Arxiv: $archive"

Write-Host "Arxiv serverga yuklanmoqda..."
& scp -i $KeyPath -o StrictHostKeyChecking=accept-new $archive "${remote}:/tmp/gym-deploy.tar.gz"
if ($LASTEXITCODE -ne 0) { Fail "scp (arxiv) xatolik bilan tugadi." }

Write-Host "Serverda fayllar ochilmoqda..."
& ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "sudo mkdir -p /opt/gym && sudo tar -xzf /tmp/gym-deploy.tar.gz -C /opt/gym && sudo chown -R ${RemoteUser}:${RemoteUser} /opt/gym && rm -f /tmp/gym-deploy.tar.gz"
if ($LASTEXITCODE -ne 0) { Fail "ssh (arxiv ochish) xatolik bilan tugadi." }

if ($FirstTime) {
    Write-Host "Birinchi sozlash: .env.production yuklanmoqda..."
    & scp -i $KeyPath -o StrictHostKeyChecking=accept-new $envFile "${remote}:/tmp/gym.env.production"
    if ($LASTEXITCODE -ne 0) { Fail "scp (.env.production) xatolik bilan tugadi." }

    & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "sudo mkdir -p /opt/gym/data /opt/gym/backups && sudo cp /tmp/gym.env.production /opt/gym/deploy/.env.production && sudo chown ${RemoteUser}:${RemoteUser} /opt/gym/deploy/.env.production && sudo chmod 600 /opt/gym/deploy/.env.production && rm -f /tmp/gym.env.production"
    if ($LASTEXITCODE -ne 0) { Fail "ssh (.env.production) xatolik bilan tugadi." }

    $dbNames = @()
    foreach ($name in @("gym.db", "gym.db-wal", "gym.db-shm")) {
        if (Test-Path (Join-Path $root "backend\$name")) { $dbNames += $name }
    }

    if ($dbNames.Count -gt 0) {
        Write-Host "Mavjud baza yuklanmoqda: $($dbNames -join ', ')"
        $dbArchive = Join-Path $env:TEMP "gym-db.tar.gz"
        if (Test-Path $dbArchive) { Remove-Item $dbArchive -Force }

        & tar -czf $dbArchive -C (Join-Path $root "backend") @dbNames
        if ($LASTEXITCODE -ne 0) { Fail "Baza arxivi yaratilmadi." }

        & scp -i $KeyPath -o StrictHostKeyChecking=accept-new $dbArchive "${remote}:/tmp/gym-db.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "scp (baza) xatolik bilan tugadi." }

        & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "tar -xzf /tmp/gym-db.tar.gz -C /opt/gym/data && rm -f /tmp/gym-db.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "ssh (baza ochish) xatolik bilan tugadi." }
        Remove-Item $dbArchive -Force
    }

    $staticDir = Join-Path $root "backend\static"
    if (Test-Path $staticDir) {
        Write-Host "Mijoz rasmlari va snapshotlar yuklanmoqda..."
        $staticArchive = Join-Path $env:TEMP "gym-static.tar.gz"
        if (Test-Path $staticArchive) { Remove-Item $staticArchive -Force }

        & tar -czf $staticArchive -C (Join-Path $root "backend") "static"
        if ($LASTEXITCODE -ne 0) { Fail "Rasm arxivi yaratilmadi." }

        & scp -i $KeyPath -o StrictHostKeyChecking=accept-new $staticArchive "${remote}:/tmp/gym-static.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "scp (rasmlar) xatolik bilan tugadi." }

        & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "mkdir -p /opt/gym/data/static && tar -xzf /tmp/gym-static.tar.gz -C /opt/gym/data && mkdir -p /opt/gym/data/static/photos /opt/gym/data/static/snapshots && rm -f /tmp/gym-static.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "ssh (rasmlar ochish) xatolik bilan tugadi." }
        Remove-Item $staticArchive -Force
    }

    Info "Baza va rasmlar joylashtirildi."
}

Remove-Item $archive -Force

if ($Deploy) {
    Write-Host "Docker image'lar qurilmoqda va ilova ishga tushirilmoqda (5-10 daqiqa)..."
    & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "cd /opt/gym && sudo docker compose --env-file deploy/.env.production up -d --build"
    if ($LASTEXITCODE -ne 0) { Fail "Deploy xatolik bilan tugadi. Serverda 'sudo docker compose logs' bilan tekshiring." }
    Info "Deploy tugadi."
}
else {
    Write-Host ""
    Write-Host "Keyingi qadam — serverda ishga tushirish:"
    Write-Host "  ssh -i `"$KeyPath`" $remote" -ForegroundColor Yellow
    Write-Host "  cd /opt/gym" -ForegroundColor Yellow
    Write-Host "  sudo docker compose --env-file deploy/.env.production up -d --build" -ForegroundColor Yellow
}

$envText = Get-Content $envFile -Raw
$domainMatch = [regex]::Match($envText, "(?m)^DOMAIN=(.+)$")
if ($domainMatch.Success) {
    Write-Host ""
    Info "Sayt manzili: https://$($domainMatch.Groups[1].Value.Trim())"
    Write-Host "Birinchi kirish: admin / backend logida ko'rsatilgan parol (yoki INITIAL_ADMIN_PASSWORD), PIN esa logda (yoki INITIAL_PROFIT_PIN). Darhol o'zgartiring!" -ForegroundColor Yellow
}
