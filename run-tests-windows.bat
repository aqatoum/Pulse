@echo off
chcp 65001 >nul
rem PULSE X - run the automated tests
cd /d "%~dp0research"
.venv\Scripts\python.exe -m pytest -q
pause
