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
echo [INFO] The system is already running: http://localhost:3000
start "" "http://localhost:3000"
exit /b 0

:production_start

REM 1. Backend check ---------------------------------------------
cd /d "%~dp0backend"
set VENV=.venv
if not exist "%VENV%\Scripts\python.exe" (
    echo [SETUP] Creating backend virtual environment...
    python -m venv .venv
    call .venv\Scripts\pip install -r requirements.txt --prefer-binary --quiet --no-warn-script-location
)

if not exist ".env" (
    echo [ERROR] backend\.env not found.
    echo         Copy .env.example to .env and set at least SECRET_KEY and
    echo         CORS_ORIGINS for production:
    echo             copy .env.example .env
    pause
    exit /b 1
)

findstr /B /C:"SECRET_KEY=change-me" .env >nul 2>&1
if not errorlevel 1 (
    echo [ERROR] SECRET_KEY in .env is still the example value.
    echo         Generate a strong key:
    echo         python -c "import secrets; print(secrets.token_urlsafe(48))"
    pause
    exit /b 1
)

REM Production mode: refuses to start with a weak SECRET_KEY or CORS="*".
set ENVIRONMENT=production
set PYTHONPATH=.

echo [1/2] Starting production backend (http://0.0.0.0:8000)...
echo       Note: a single worker is used. The WebSocket manager, scheduler,
echo       login throttle and SQLite all run inside one process.
start "Gym Backend Service" "%VENV%\Scripts\uvicorn" app.main:app --host 0.0.0.0 --port 8000 --workers 1

REM 2. Frontend check --------------------------------------------
cd /d "%~dp0frontend"
if not exist "node_modules" (
    echo [SETUP] Installing frontend dependencies...
    call npm install
    if errorlevel 1 (
        echo [ERROR] npm install failed.
        pause
        exit /b 1
    )
)

echo [2/2] Building the Next.js production bundle...
call npm run build
if errorlevel 1 (
    echo [ERROR] Frontend build failed.
    pause
    exit /b 1
)

echo [START] Starting the Next.js production server (http://localhost:3000)...
start "Gym Frontend Service" npm run start

echo.
echo =======================================================
echo   System started!
echo   Dashboard:   http://localhost:3000
echo   API docs:    http://localhost:8000/docs
echo   Login:       admin / password (from .env or backend logs)
echo   Finance PIN: PIN (from .env or backend logs)
echo.
echo   Change the password and PIN after the first login!
echo =======================================================
echo.
pause
