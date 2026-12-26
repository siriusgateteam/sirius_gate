@echo off
setlocal
cd /d "%~dp0" || exit /b 1
where node >nul 2>nul || (echo Install Node.js 24 from nodejs.org & pause & exit /b 1)
if not exist "backend\.venv\Scripts\python.exe" (
    where py >nul 2>nul || (echo Install Python 3.12 or newer from python.org & pause & exit /b 1)
    py -3.12 -m venv backend\.venv || py -3.14 -m venv backend\.venv || (pause & exit /b 1)
)
backend\.venv\Scripts\python.exe -c "import fastapi, uvicorn, sqlalchemy, pydantic_settings, httpx, chess" >nul 2>nul
if errorlevel 1 (
    backend\.venv\Scripts\python.exe -m pip install -e backend || (pause & exit /b 1)
)
if not exist "node_modules\vite\bin\vite.js" (
    where npm >nul 2>nul
    if errorlevel 1 (
        where pnpm >nul 2>nul || (echo Install npm or pnpm to install frontend dependencies. & pause & exit /b 1)
        call pnpm dlx npm@11.6.4 ci --ignore-scripts || (pause & exit /b 1)
    ) else (
        call npm ci || (pause & exit /b 1)
    )
)
backend\.venv\Scripts\python.exe -c "import socket; sockets = [socket.socket() for port in (4173, 8001)]; [s.bind(('127.0.0.1', port)) for s, port in zip(sockets, (4173, 8001))]" 2>nul
if errorlevel 1 (
    echo Port 4173 or 8001 is busy. Close the other instance before starting this project.
    pause
    exit /b 1
)
set "ENVIRONMENT=development"
if not defined AI_PROVIDER set AI_PROVIDER=local
if exist backend\.env findstr /b /c:"AI_PROVIDER=yandex" backend\.env >nul && set AI_PROVIDER=yandex
set AI_ENABLED=true
set PLUGINS_DIR=plugins
start "Sirius Gate API" /d "%~dp0backend" cmd /k ".venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001"
start "" cmd /c "timeout /t 8 >nul & start http://127.0.0.1:4173"
node "node_modules\vite\bin\vite.js" --host 127.0.0.1 --port 4173 --strictPort
pause
