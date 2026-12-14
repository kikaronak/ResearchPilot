# PowerShell equivalent of setup.bat   (run:  powershell -ExecutionPolicy Bypass -File setup.ps1)
$ErrorActionPreference = "Stop"; Set-Location $PSScriptRoot
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Write-Host "Python 3.10+ not found. Install from https://www.python.org/downloads/ (tick Add to PATH)." -ForegroundColor Red; exit 1 }
if (-not (Test-Path ".venv\Scripts\python.exe")) { python -m venv .venv }
& ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt
& ".venv\Scripts\python.exe" scripts\setup.py @args
exit $LASTEXITCODE
