@echo off
setlocal
title Gym Frontend Dev
cd /d "%~dp0frontend"

echo =========================================
echo   Gym Management System - Frontend Dev
echo =========================================
echo.

echo [INFO] Development rejimi: sahifalar ochilganda compile bo'ladi.
echo [INFO] Tez kundalik rejim uchun start-frontend-fast.bat ishlating.
echo.

where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js topilmadi. Node.js 18+ o'rnating: https://nodejs.org
    pause
    exit /b 1
)

REM Already running? Just open it.
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/login' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if not errorlevel 1 (
    echo [INFO] Frontend allaqachon ishlayapti: http://localhost:3000
    start "" "http://localhost:3000"
    exit /b 0
)

if not exist "node_modules" (
    echo [SETUP] Kutubxonalar o'rnatilmoqda...
    call npm install
    if errorlevel 1 (
        echo [ERROR] npm install xatolik bilan tugadi.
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
echo [WARN] 3000-port band, lekin frontend javob bermayapti.
choice /C YN /N /M "Portdagi eski jarayon to'xtatilsinmi? [Y/N]: "
if errorlevel 2 goto :abort
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 3000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1
timeout /t 2 /nobreak >nul
goto :start

:abort
echo [INFO] Ishga tushirish bekor qilindi.
pause
exit /b 1

:start
echo.
echo [START] Next.js dev serveri ishga tushirilmoqda: http://localhost:3000
echo [INFO]  Backend server http://localhost:8000 da ishlashi shart.
echo.
call npm run dev
echo.
echo [ERROR] Frontend to'xtadi. Yuqoridagi xabarni tekshiring.
pause
