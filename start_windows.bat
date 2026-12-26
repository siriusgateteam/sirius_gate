@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python 3.12 from python.org & pause & exit /b 1)
where npm >nul 2>nul || (echo Install Node.js 24 from nodejs.org & pause & exit /b 1)
if not exist backend\.venv\Scripts\python.exe py -3.12 -m venv backend\.venv || (pause & exit /b 1)
backend\.venv\Scripts\python.exe -m pip install -q -e "backend[test,dev]" || (pause & exit /b 1)
if not exist node_modules call npm ci || (pause & exit /b 1)
if not defined AI_PROVIDER set AI_PROVIDER=local
if exist backend\.env findstr /b /c:"AI_PROVIDER=yandex" backend\.env >nul && set AI_PROVIDER=yandex
set AI_ENABLED=true
set PLUGINS_DIR=plugins
start "Sirius Gate API" /d "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001"
start "" cmd /c "timeout /t 8 >nul & start http://127.0.0.1:4173"
call npm run dev -- --strictPort
pause
