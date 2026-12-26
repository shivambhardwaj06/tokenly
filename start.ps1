# Tokenly — Launch Backend (FastAPI) & Frontend (Vite) together
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

Write-Host "Starting Tokenly Backend on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
$backend = Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\backend'; uvicorn app.main:app --reload --host 127.0.0.1 --port 8000" -PassThru

Write-Host "Starting Tokenly Frontend on http://localhost:5173 ..." -ForegroundColor Cyan
$frontend = Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root\frontend'; npm run dev" -PassThru

Write-Host ""
Write-Host "Tokenly is launching:" -ForegroundColor Green
Write-Host "  Frontend : http://localhost:5173"
Write-Host "  API Docs : http://127.0.0.1:8000/docs"
Write-Host "  Backend PID: $($backend.Id) | Frontend PID: $($frontend.Id)"
