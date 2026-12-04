@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m media_remote --stop
timeout /t 2 >nul
