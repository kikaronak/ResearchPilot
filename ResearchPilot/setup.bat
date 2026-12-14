@echo off
setlocal
cd /d "%~dp0"
title ResearchPilot AI - Setup
echo ==== ResearchPilot AI setup ====
where python >nul 2>nul
if errorlevel 1 (
  echo.
  echo [ERROR] Python 3.10 or newer was not found.
  echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH", then run setup.bat again.
  pause & exit /b 1
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)"
if errorlevel 1 ( echo [ERROR] Python is older than 3.10. Please upgrade. & pause & exit /b 1 )
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv .venv || ( echo [ERROR] Could not create the virtual environment. & pause & exit /b 1 )
)
call ".venv\Scripts\activate.bat"
echo Installing/validating Python packages (already-installed ones are skipped)...
python -m pip install --disable-pip-version-check -q -r requirements.txt
if errorlevel 1 ( echo [ERROR] Package installation failed. Check your internet connection, then run setup.bat again. & pause & exit /b 1 )
python scripts\setup.py %*
if errorlevel 1 ( echo. & echo Setup finished with problems. See TROUBLESHOOTING.md. & pause & exit /b 1 )
echo.
echo Done. Double-click start.bat to launch ResearchPilot AI.
pause
