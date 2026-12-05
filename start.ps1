$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot

Write-Host "Starting Indian Intraday Trading Intelligence Platform..." -ForegroundColor Cyan

$backend = Start-Process -FilePath "$Root\backend\.venv\Scripts\python.exe" `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
    -WorkingDirectory "$Root\backend" `
    -PassThru

$frontend = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" `
    -WorkingDirectory "$Root\frontend" `
    -PassThru

Start-Sleep -Seconds 3
Start-Process "http://127.0.0.1:5173"

Write-Host "Running at http://127.0.0.1:5173 (Backend PID: $($backend.Id), Frontend PID: $($frontend.Id))" -ForegroundColor Green
Write-Host "Press Enter to stop both servers..." -ForegroundColor Yellow
[void](Read-Host)

Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
Write-Host "Stopped." -ForegroundColor Gray
