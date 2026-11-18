@echo off
setlocal
title Gym Management System - Stop
cd /d "%~dp0"

echo =========================================
echo   Gym Management System - To'xtatish
echo =========================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop-gym.ps1"

echo.
echo [OK] To'xtatish buyrug'i bajarildi.
timeout /t 3 /nobreak >nul
exit /b 0
