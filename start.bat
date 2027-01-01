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
    echo [1/3] Backend allaqachon ishlayapti.
) else (
    echo [1/3] Backend ishga tushirilmoqda...
    start "Gym Backend" /min "%~dp0start-backend.bat"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=(Get-Date).AddSeconds(120); while((Get-Date) -lt $d){ try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 2 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] Backend 120 soniya ichida ishga tushmadi.
        echo         "Gym Backend" oynasidagi xatolarni tekshiring.
        pause
        exit /b 1
    )
    echo [OK] Backend tayyor.
)

REM 2. Frontend ------------------------------------------------
set "FRONTEND_UP=0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/login' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; exit 1" >nul 2>&1
if not errorlevel 1 set "FRONTEND_UP=1"

if "%FRONTEND_UP%"=="1" (
    echo [2/3] Frontend allaqachon ishlayapti.
) else (
    echo [2/3] Frontend ishga tushirilmoqda... Birinchi marta build biroz vaqt oladi.
    start "Gym Frontend" /min "%~dp0start-frontend-fast.bat"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "$d=(Get-Date).AddSeconds(300); while((Get-Date) -lt $d){ try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/login' -TimeoutSec 5).StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Seconds 3 }; exit 1"
    if errorlevel 1 (
        echo [ERROR] Frontend 300 soniya ichida ishga tushmadi.
        echo         "Gym Frontend" oynasidagi xatolarni tekshiring.
        pause
        exit /b 1
    )
    echo [OK] Frontend tayyor.
)

REM 3. Browser -------------------------------------------------
echo [3/3] Brauzer ochilmoqda...
start "" "http://localhost:3000"

echo.
echo =========================================
echo   TIZIM TAYYOR
echo   Manzil:    http://localhost:3000
echo   Login:     admin / parol (.env yoki backend logi)
echo   Moliya PIN: PIN (.env yoki backend logi)
echo   API Docs:  http://localhost:8000/docs
echo =========================================
timeout /t 4 /nobreak >nul
exit /b 0
