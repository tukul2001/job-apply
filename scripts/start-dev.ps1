# AI Career Agent — local launcher for Windows 11 (PowerShell)
# Usage:  .\scripts\start-dev.ps1
#
# This is the ONLY thing you need to run the whole stack locally.
# It never requires Oracle Cloud, any gateway, or any AI provider.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

function Start-Backend {
    $venv = "$Root\backend\venv\Scripts\python.exe"
    if (-not (Test-Path $venv)) {
        Write-Host "[setup] Creating backend virtual environment..." -ForegroundColor Yellow
        python -m venv "$Root\backend\venv"
        & "$Root\backend\venv\Scripts\pip.exe" install -r "$Root\backend\requirements.txt"
        $venv = "$Root\backend\venv\Scripts\python.exe"
    }
    Write-Host "[backend] Starting FastAPI on http://127.0.0.1:8000 ..." -ForegroundColor Cyan
    Push-Location "$Root\backend"
    Start-Process -NoNewWindow -PassThru -File $venv `
        -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" |
        ForEach-Object { $script:backendProc = $_ }
    Pop-Location
}

function Start-Frontend {
    $node = "$Root\frontend\node_modules\.bin\vite.cmd"
    if (-not (Test-Path "$Root\frontend\node_modules")) {
        Write-Host "[setup] Installing frontend dependencies (npm)..." -ForegroundColor Yellow
        Push-Location "$Root\frontend"
        npm install
        Pop-Location
    }
    Write-Host "[frontend] Starting Vite on http://127.0.0.1:5173 ..." -ForegroundColor Cyan
    Push-Location "$Root\frontend"
    npm run dev
}

Start-Backend
Start-Frontend
