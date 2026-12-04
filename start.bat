@echo off
setlocal
cd /d "%~dp0"
title Media Remote
if not exist ".venv\Scripts\python.exe" (
    echo First run: installing Media Remote...
    powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1" -NoPrompt
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m media_remote %*
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Media Remote stopped with an error. See the messages above.
pause
exit /b 1
