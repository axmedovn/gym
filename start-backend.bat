@echo off
setlocal
title Gym Backend
cd /d "%~dp0backend"

echo =========================================
echo   Gym Management System - Backend
echo =========================================
echo.

set "VENV=.venv"

REM Already running? Then do nothing.
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if not errorlevel 1 (
    echo [INFO] Backend is already running: http://localhost:8000
    echo [INFO] API docs: http://localhost:8000/docs
    exit /b 0
)

REM Create the virtual environment only when it is missing.
if not exist "%VENV%\Scripts\python.exe" (
    echo [SETUP] Creating virtual environment...
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python not found. Install Python 3.11+: https://python.org
        pause
        exit /b 1
    )
    python -m venv "%VENV%"
    if errorlevel 1 (
        echo [ERROR] Failed to create the virtual environment.
        pause
        exit /b 1
    )
    "%VENV%\Scripts\python.exe" -m pip install -r requirements.txt --prefer-binary --quiet --no-warn-script-location
)

REM Install dependencies only when they are missing or broken.
"%VENV%\Scripts\python.exe" -c "import fastapi, uvicorn, sqlalchemy, alembic, openpyxl" >nul 2>&1
if errorlevel 1 (
    echo [SETUP] Installing dependencies...
    "%VENV%\Scripts\python.exe" -m pip install -r requirements.txt --prefer-binary --quiet --no-warn-script-location
    if errorlevel 1 (
        echo [ERROR] Failed to install dependencies.
        pause
        exit /b 1
    )
)

REM Copy .env when it does not exist yet.
if not exist ".env" (
    if exist ".env.example" (
        echo [SETUP] Creating .env...
        copy .env.example .env >nul
    ) else (
        echo [ERROR] backend\.env not found.
        pause
        exit /b 1
    )
)

REM Port 8000 is busy but the backend does not answer: offer to free it.
powershell -NoProfile -ExecutionPolicy Bypass -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }" >nul 2>&1
if errorlevel 1 goto :port_busy
goto :start

:port_busy
echo.
echo [WARN] Port 8000 is in use, but the backend is not responding.
choice /C YN /N /M "Stop the old process using the port? [Y/N]: "
if errorlevel 2 goto :abort
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }" >nul 2>&1
timeout /t 2 /nobreak >nul
goto :start

:abort
echo [INFO] Startup cancelled.
pause
exit /b 1

:start
echo.
echo [START] Starting FastAPI server: http://localhost:8000
echo [INFO]  API docs:    http://localhost:8000/docs
echo [INFO]  Login:       admin / password (from .env or backend logs)
echo [INFO]  Finance PIN: PIN (from .env or backend logs)
echo.
set PYTHONPATH=.
"%VENV%\Scripts\python.exe" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
echo.
echo [ERROR] Backend stopped. Check the message above.
pause
