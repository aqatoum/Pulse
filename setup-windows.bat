@echo off
chcp 65001 >nul
rem PULSE X - one-time setup on Windows (needs Python 3.10+ and Node.js 18+ installed)
cd /d "%~dp0"
echo [1/3] Creating the Python environment...
python -m venv research\.venv || goto :fail
echo [2/3] Installing Python packages...
call research\.venv\Scripts\python.exe -m pip install -r research\requirements.txt || goto :fail
echo [3/3] Installing the app (Node.js packages)...
cd apps\pulse-portal
call npm install || goto :fail
cd /d "%~dp0"
echo.
echo Setup finished. Now double-click start-pulse-x.bat
pause
exit /b 0
:fail
echo.
echo Setup FAILED. Read the message above, or see docs\RUN_WINDOWS_AR.md
pause
exit /b 1
