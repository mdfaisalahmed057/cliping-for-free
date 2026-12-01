#requires -Version 5.1
<#
.SYNOPSIS
  One-shot local setup for Clipping Studio on Windows.

.DESCRIPTION
  Creates a Python virtualenv, installs backend + frontend dependencies,
  generates a git-ignored .env with strong local secrets, and enables the
  secret-scanning pre-commit hook. Safe to re-run.
#>
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Invoke-Step {
    param([string] $Exe, [string[]] $Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed (exit $LASTEXITCODE): $Exe $($Arguments -join ' ')"
    }
}

Write-Host "==> Clipping Studio setup" -ForegroundColor Cyan
Write-Host "repo: $Root"

if (-not (Test-Path "backend/requirements.txt")) {
    throw "Run this script from the repository root (backend/requirements.txt not found)."
}

# --- Python virtualenv -------------------------------------------------------
$VenvPython = Join-Path $Root "backend/.venv/Scripts/python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "==> Creating Python virtualenv (backend/.venv)"
    $created = $false
    if (Get-Command py -ErrorAction SilentlyContinue) {
        try {
            Invoke-Step -Exe "py" -Arguments @("-3.11", "-m", "venv", "backend/.venv")
            $created = $true
        } catch { $created = $false }
    }
    if (-not $created) {
        Invoke-Step -Exe "python" -Arguments @("-m", "venv", "backend/.venv")
    }
    if (-not (Test-Path $VenvPython)) {
        throw "Could not create backend/.venv. Install Python 3.11+ and retry."
    }
}

Write-Host "==> Installing backend dependencies"
Invoke-Step -Exe $VenvPython -Arguments @("-m", "pip", "install", "--upgrade", "pip")
Invoke-Step -Exe $VenvPython -Arguments @("-m", "pip", "install", "-r", "backend/requirements.txt")

# --- Local configuration -----------------------------------------------------
Write-Host "==> Generating local .env (secrets are never printed)"
Invoke-Step -Exe $VenvPython -Arguments @("scripts/generate_env.py")

if (-not (Test-Path "frontend/.env.local")) {
    Copy-Item "frontend/.env.example" "frontend/.env.local"
    Write-Host "==> Created frontend/.env.local"
}

# --- Frontend ----------------------------------------------------------------
Write-Host "==> Installing frontend dependencies"
Push-Location frontend
try {
    if (Test-Path "package-lock.json") {
        Invoke-Step -Exe "npm" -Arguments @("ci")
    } else {
        Invoke-Step -Exe "npm" -Arguments @("install")
    }
} finally {
    Pop-Location
}

# --- Git safety --------------------------------------------------------------
if (Test-Path ".git") {
    Invoke-Step -Exe "git" -Arguments @("config", "core.hooksPath", ".githooks")
    Write-Host "==> Enabled secret-scanning pre-commit hook"
}

# --- Preflight checks --------------------------------------------------------
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
    Write-Host "==> ffmpeg found" -ForegroundColor Green
} else {
    Write-Warning "ffmpeg is not on PATH. Install it before rendering clips:"
    Write-Host "    winget install Gyan.FFmpeg"
    Write-Host "    choco install ffmpeg      # if you use Chocolatey"
}

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "1. Edit .env and add your AI/transcription/social API keys."
Write-Host "2. Backend:  backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
Write-Host "             (run from the backend\ folder)"
Write-Host "3. Frontend: cd frontend; npm run dev"
Write-Host "4. Open http://localhost:3000"
Write-Host ""
Write-Host "Security: keep LOCAL_AUTO_LOGIN=true only on your own laptop. Set it to false" -ForegroundColor Yellow
Write-Host "and configure JWT_SECRET before exposing the app to a network." -ForegroundColor Yellow
