@echo off
chcp 65001 >nul
rem PULSE X - start the engine and the app, then open the browser
cd /d "%~dp0"
start "PULSE X engine" cmd /k "cd /d %~dp0research && .venv\Scripts\python.exe -m pulse_api.app"
start "PULSE X app" cmd /k "cd /d %~dp0apps\pulse-portal && npm run dev"
timeout /t 6 /nobreak >nul
start "" http://localhost:5173
echo PULSE X is running. Keep the two black windows open. Close them to stop.
