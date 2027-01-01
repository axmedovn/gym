@echo off
setlocal
title Gym Frontend Dev
cd /d "%~dp0frontend"

echo =========================================
echo   Gym Management System - Frontend Dev
echo =========================================
echo.

echo [INFO] Development mode: pages compile on first visit.
echo [INFO] For faster daily use, run start-frontend-fast.bat instead.
echo.

where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js not found. Install Node.js 18.17+: https://nodejs.org
    pause
    exit /b 1
)

REM Already running? Just open it.
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/login' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if not errorlevel 1 (
    echo [INFO] Frontend is already running: http://localhost:3000
    start "" "http://localhost:3000"
    exit /b 0
)

if not exist "node_modules" (
    echo [SETUP] Installing dependencies...
    call npm install
    if errorlevel 1 (
        echo [ERROR] npm install failed.
        pause
        exit /b 1
    )
)

REM Port 3000 is busy but the frontend does not answer: offer to free it.
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 goto :port_busy
goto :start

:port_busy
echo.
echo [WARN] Port 3000 is in use, but the frontend is not responding.
choice /C YN /N /M "Stop the old process using the port? [Y/N]: "
if errorlevel 2 goto :abort
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1
timeout /t 2 /nobreak >nul
goto :start

:abort
echo [INFO] Startup cancelled.
pause
exit /b 1

:start
echo.
echo [START] Starting Next.js dev server: http://localhost:3000
echo [INFO]  The backend must be running at http://localhost:8000.
echo.
call npm run dev
echo.
echo [ERROR] Frontend stopped. Check the message above.
pause
