@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
title Media Remote
if not exist ".venv\Scripts\python.exe" (
    echo Перший запуск: встановлення Media Remote...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" -NoPrompt
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m media_remote %*
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Media Remote зупинився з помилкою. Подробиці вище.
pause
exit /b 1
