@echo off
rem Starts Media Remote without a console window (log: %APPDATA%\MediaRemote\media-remote.log).
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -m media_remote --background
