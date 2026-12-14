@echo off
setlocal
cd /d "%~dp0"
title ResearchPilot AI
if not exist ".venv\Scripts\python.exe" ( echo Please run setup.bat first. & pause & exit /b 1 )
call ".venv\Scripts\activate.bat"
where ollama >nul 2>nul
if not errorlevel 1 (
  powershell -NoProfile -Command "try { (Invoke-WebRequest -UseBasicParsing http://localhost:11434/api/tags -TimeoutSec 2) | Out-Null; exit 0 } catch { exit 1 }"
  if errorlevel 1 ( echo Starting Ollama... & start "" /B ollama serve & timeout /t 4 >nul )
) else ( echo [WARNING] Ollama not found - run setup.bat. )
echo Opening ResearchPilot AI in your browser (close this window to stop it)...
python -m streamlit run app.py
pause
