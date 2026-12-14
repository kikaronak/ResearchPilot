# PowerShell equivalent of start.bat
Set-Location $PSScriptRoot
if (-not (Test-Path ".venv\Scripts\python.exe")) { Write-Host "Run setup.ps1 first." -ForegroundColor Red; exit 1 }
if (Get-Command ollama -ErrorAction SilentlyContinue) {
  try { Invoke-WebRequest -UseBasicParsing http://localhost:11434/api/tags -TimeoutSec 2 | Out-Null }
  catch { Start-Process ollama -ArgumentList "serve" -WindowStyle Hidden; Start-Sleep 4 }
}
& ".venv\Scripts\python.exe" -m streamlit run app.py
