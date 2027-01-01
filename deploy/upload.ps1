# Upload the gym app to an Oracle server and optionally restart it.
#
# First deployment:
#   .\deploy\upload.ps1 -ServerIp PUBLIC_IP -FirstTime -Deploy
#
# Later updates:
#   .\deploy\upload.ps1 -ServerIp PUBLIC_IP -Deploy
#
# Note: stop the local backend (stop.bat) before -FirstTime so the SQLite
# database is copied in a consistent state.

param(
    [Parameter(Mandatory = $true)]
    [string]$ServerIp,

    [string]$KeyPath = "$env:USERPROFILE\.ssh\oracle-gym.key",

    [string]$RemoteUser = "ubuntu",

    [switch]$FirstTime,

    [switch]$Deploy,

    # Skip confirmation prompts (for automated runs).
    [switch]$Force
)

$ErrorActionPreference = "Stop"

function Fail([string]$Message) {
    Write-Host "[ERROR] $Message" -ForegroundColor Red
    exit 1
}

function Info([string]$Message) {
    Write-Host "[OK] $Message" -ForegroundColor Green
}

$root = Split-Path -Parent $PSScriptRoot
$remote = "${RemoteUser}@${ServerIp}"

if (-not (Test-Path $KeyPath)) {
    Fail "SSH key not found: $KeyPath`nPass the path to the .key file downloaded from Oracle with -KeyPath."
}

$envFile = Join-Path $root "deploy\.env.production"
if (-not (Test-Path $envFile)) {
    Fail "deploy\.env.production not found. Copy deploy\.env.production.example and fill it in."
}

if ($FirstTime) {
    $envText = Get-Content $envFile -Raw
    if ($envText -match "gym-yourname\.duckdns\.org" -or $envText -match "you@example\.com") {
        Fail "DOMAIN or ACME_EMAIL in deploy\.env.production is still the example value."
    }

    $backend = Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue
    if ($backend -and -not $Force) {
        Write-Host "[WARN] Local backend is running (port 8000)." -ForegroundColor Yellow
        Write-Host "Run stop.bat first so the database is copied in a consistent state." -ForegroundColor Yellow
        $answer = Read-Host "Continue anyway? (y/n)"
        if ($answer -ne "y") { exit 1 }
    }
}

Write-Host "Fixing SSH key permissions..."
icacls $KeyPath /inheritance:r /grant:r "$($env:USERNAME):R" | Out-Null

$archive = Join-Path $env:TEMP "gym-deploy.tar.gz"
if (Test-Path $archive) { Remove-Item $archive -Force }

Write-Host "Preparing project archive (without node_modules, .venv, .next, database or images)..."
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
    if ($LASTEXITCODE -ne 0) { throw "tar failed ($LASTEXITCODE)" }
}
finally {
    Pop-Location
}
Info "Archive: $archive"

Write-Host "Uploading archive to server..."
& scp -i $KeyPath -o StrictHostKeyChecking=accept-new $archive "${remote}:/tmp/gym-deploy.tar.gz"
if ($LASTEXITCODE -ne 0) { Fail "scp (archive) failed." }

Write-Host "Extracting files on server..."
& ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "sudo mkdir -p /opt/gym && sudo tar -xzf /tmp/gym-deploy.tar.gz -C /opt/gym && sudo chown -R ${RemoteUser}:${RemoteUser} /opt/gym && rm -f /tmp/gym-deploy.tar.gz"
if ($LASTEXITCODE -ne 0) { Fail "ssh (extract archive) failed." }

if ($FirstTime) {
    Write-Host "First-time setup: uploading .env.production..."
    & scp -i $KeyPath -o StrictHostKeyChecking=accept-new $envFile "${remote}:/tmp/gym.env.production"
    if ($LASTEXITCODE -ne 0) { Fail "scp (.env.production) failed." }

    & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "sudo mkdir -p /opt/gym/data /opt/gym/backups && sudo cp /tmp/gym.env.production /opt/gym/deploy/.env.production && sudo chown ${RemoteUser}:${RemoteUser} /opt/gym/deploy/.env.production && sudo chmod 600 /opt/gym/deploy/.env.production && rm -f /tmp/gym.env.production"
    if ($LASTEXITCODE -ne 0) { Fail "ssh (.env.production) failed." }

    $dbNames = @()
    foreach ($name in @("gym.db", "gym.db-wal", "gym.db-shm")) {
        if (Test-Path (Join-Path $root "backend\$name")) { $dbNames += $name }
    }

    if ($dbNames.Count -gt 0) {
        Write-Host "Uploading existing database: $($dbNames -join ', ')"
        $dbArchive = Join-Path $env:TEMP "gym-db.tar.gz"
        if (Test-Path $dbArchive) { Remove-Item $dbArchive -Force }

        & tar -czf $dbArchive -C (Join-Path $root "backend") @dbNames
        if ($LASTEXITCODE -ne 0) { Fail "Could not create the database archive." }

        & scp -i $KeyPath -o StrictHostKeyChecking=accept-new $dbArchive "${remote}:/tmp/gym-db.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "scp (database) failed." }

        & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "tar -xzf /tmp/gym-db.tar.gz -C /opt/gym/data && rm -f /tmp/gym-db.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "ssh (extract database) failed." }
        Remove-Item $dbArchive -Force
    }

    $staticDir = Join-Path $root "backend\static"
    if (Test-Path $staticDir) {
        Write-Host "Uploading member photos and snapshots..."
        $staticArchive = Join-Path $env:TEMP "gym-static.tar.gz"
        if (Test-Path $staticArchive) { Remove-Item $staticArchive -Force }

        & tar -czf $staticArchive -C (Join-Path $root "backend") "static"
        if ($LASTEXITCODE -ne 0) { Fail "Could not create the image archive." }

        & scp -i $KeyPath -o StrictHostKeyChecking=accept-new $staticArchive "${remote}:/tmp/gym-static.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "scp (images) failed." }

        & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "mkdir -p /opt/gym/data/static && tar -xzf /tmp/gym-static.tar.gz -C /opt/gym/data && mkdir -p /opt/gym/data/static/photos /opt/gym/data/static/snapshots && rm -f /tmp/gym-static.tar.gz"
        if ($LASTEXITCODE -ne 0) { Fail "ssh (extract images) failed." }
        Remove-Item $staticArchive -Force
    }

    Info "Database and images uploaded."
}

Remove-Item $archive -Force

if ($Deploy) {
    Write-Host "Building Docker images and starting the app (5-10 minutes)..."
    & ssh -i $KeyPath -o StrictHostKeyChecking=accept-new $remote "cd /opt/gym && sudo docker compose --env-file deploy/.env.production up -d --build"
    if ($LASTEXITCODE -ne 0) { Fail "Deployment failed. Check 'sudo docker compose logs' on the server." }
    Info "Deployment complete."
}
else {
    Write-Host ""
    Write-Host "Next step - start the app on the server:"
    Write-Host "  ssh -i `"$KeyPath`" $remote" -ForegroundColor Yellow
    Write-Host "  cd /opt/gym" -ForegroundColor Yellow
    Write-Host "  sudo docker compose --env-file deploy/.env.production up -d --build" -ForegroundColor Yellow
}

$envText = Get-Content $envFile -Raw
$domainMatch = [regex]::Match($envText, "(?m)^DOMAIN=(.+)$")
if ($domainMatch.Success) {
    Write-Host ""
    Info "Site URL: https://$($domainMatch.Groups[1].Value.Trim())"
    Write-Host "First login: admin / password from the backend logs (or INITIAL_ADMIN_PASSWORD); PIN from the logs (or INITIAL_PROFIT_PIN). Change them immediately!" -ForegroundColor Yellow
}
