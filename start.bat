@echo off
setlocal
set "ROOT=%~dp0"
if "%ROOT:~-1%"=="\" set "ROOT=%ROOT:~0,-1%"

echo Starting Indian Intraday Trading Intelligence Platform...
start "Intraday Backend (127.0.0.1:8000)" /D "%ROOT%\backend" cmd /k .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
start "Intraday Frontend (127.0.0.1:5173)" /D "%ROOT%\frontend" cmd /k npm.cmd run dev -- --host 127.0.0.1 --port 5173

timeout /t 3 /nobreak >nul
start "" "http://127.0.0.1:5173"
echo Both servers launched. Close the two terminal windows to stop the platform.
