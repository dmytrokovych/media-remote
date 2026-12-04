@echo off
rem Запускає Media Remote без вікна консолі (журнал: %APPDATA%\MediaRemote\media-remote.log).
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -m media_remote --background
