@echo off
setlocal
title Gym Management System - Production Server
echo =======================================================
echo   GYM MANAGEMENT SYSTEM - PRODUCTION LAUNCHER
echo =======================================================
echo.

REM If both services already answer, just open the app.
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if errorlevel 1 goto :production_start
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/login' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if errorlevel 1 goto :production_start
echo [INFO] Tizim allaqachon ishlayapti: http://localhost:3000
start "" "http://localhost:3000"
exit /b 0

:production_start

REM ── 1. Backend check ────────────────────────────────────
cd /d "%~dp0backend"
set VENV=.venv
if not exist "%VENV%\Scripts\python.exe" (
    if exist "C:\gym-venv\Scripts\python.exe" (
        set VENV=C:\gym-venv
    ) else (
        echo [SETUP] Backend virtual environment yaratilmoqda...
        python -m venv .venv
        call .venv\Scripts\pip install -r requirements.txt --prefer-binary --quiet --no-warn-script-location
    )
)

if not exist ".env" (
    echo [ERROR] backend\.env topilmadi.
    echo         .env.example dan nusxa oling va kamida SECRET_KEY hamda
    echo         CORS_ORIGINS ni production uchun sozlang:
    echo             copy .env.example .env
    pause
    exit /b 1
)

findstr /B /C:"SECRET_KEY=change-me" .env >nul 2>&1
if not errorlevel 1 (
    echo [ERROR] .env ichidagi SECRET_KEY hali ham namuna qiymatda.
    echo         Kuchli kalit yarating:
    echo         python -c "import secrets; print(secrets.token_urlsafe(48))"
    pause
    exit /b 1
)

REM Production rejimi: noto'g'ri SECRET_KEY yoki CORS="*" bilan ishga tushmaydi.
set ENVIRONMENT=production
set PYTHONPATH=.

echo [1/2] Production backend ishga tushirilmoqda (http://0.0.0.0:8000)...
echo       Eslatma: bitta worker ishlatiladi. WebSocket manager, scheduler,
echo       login throttle va SQLite bitta jarayon ichida ishlaydi.
start "Gym Backend Service" "%VENV%\Scripts\uvicorn" app.main:app --host 0.0.0.0 --port 8000 --workers 1

REM ── 2. Frontend check ───────────────────────────────────
cd /d "%~dp0frontend"
if not exist "node_modules" (
    echo [SETUP] Frontend kutubxonalari o'rnatilmoqda...
    call npm install
    if errorlevel 1 (
        echo [ERROR] npm install muvaffaqiyatsiz tugadi.
        pause
        exit /b 1
    )
)

echo [2/2] Next.js production build qurilmoqda...
call npm run build
if errorlevel 1 (
    echo [ERROR] Frontend build muvaffaqiyatsiz tugadi.
    pause
    exit /b 1
)

echo [START] Next.js production serveri ishga tushirilmoqda (http://localhost:3000)...
start "Gym Frontend Service" npm run start

echo.
echo =======================================================
echo   Tizim ishga tushirildi!
echo   Boshqaruv paneli: http://localhost:3000
echo   API hujjatlari:  http://localhost:8000/docs
echo   Jonli monitor:   http://localhost:3000/live
echo   Kirish: admin / parol (.env yoki backend logi)  (Moliya PIN: PIN)
echo.
echo   Birinchi kirishdan keyin parolni va PIN ni o'zgartiring!
echo =======================================================
echo.
pause
