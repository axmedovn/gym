@echo off
setlocal
title Gym Management System - Launcher
cd /d "%~dp0"

echo =========================================
echo   GYM MANAGEMENT SYSTEM
echo =========================================
echo.

REM 1. Backend -------------------------------------------------
set "BACKEND_UP=0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if not errorlevel 1 set "BACKEND_UP=1"

if "%BACKEND_UP%"=="1" (
    echo [1/3] Backend is already running.
) else (
    echo [1/3] Starting backend...
    start "Gym Backend" /min "%~dp0start-backend.bat"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=(Get-Date).AddSeconds(120); while((Get-Date) -lt $d){ try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 2 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] Backend did not start within 120 seconds.
        echo         Check the "Gym Backend" window for errors.
        pause
        exit /b 1
    )
    echo [OK] Backend is ready.
)

REM 2. Frontend ------------------------------------------------
set "FRONTEND_UP=0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/login' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if not errorlevel 1 set "FRONTEND_UP=1"

if "%FRONTEND_UP%"=="1" (
    echo [2/3] Frontend is already running.
) else (
    echo [2/3] Starting frontend... The first build may take a few minutes.
    start "Gym Frontend" /min "%~dp0start-frontend-fast.bat"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=(Get-Date).AddSeconds(300); while((Get-Date) -lt $d){ try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/login' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 3 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] Frontend did not start within 300 seconds.
        echo         Check the "Gym Frontend" window for errors.
        pause
        exit /b 1
    )
    echo [OK] Frontend is ready.
)

REM 3. Browser -------------------------------------------------
echo [3/3] Opening browser...
start "" "http://localhost:3000"

echo.
echo =========================================
echo   SYSTEM READY
echo   App:        http://localhost:3000
echo   API docs:   http://localhost:8000/docs
echo   Login:      admin / password (from .env or backend logs)
echo   Finance PIN: PIN (from .env or backend logs)
echo =========================================
timeout /t 4 /nobreak >nul
exit /b 0
