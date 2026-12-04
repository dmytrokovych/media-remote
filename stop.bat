@echo off
rem Зупиняє Media Remote. Автоматичне відновлення не запускатиме його, доки ви знову не запустите start.bat.
chcp 65001 >nul
cd /d "%~dp0"
".venv\Scripts\python.exe" -m media_remote --stop
timeout /t 2 >nul
