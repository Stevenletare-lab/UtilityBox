@echo off
REM UtilityBox launcher for Windows. Creates a virtual environment on first run.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python 3.10 or newer is required. Install it from python.org and tick "Add to PATH". & pause & exit /b 1)
if not exist .venv\Scripts\python.exe (
    echo Creating virtual environment...
    python -m venv .venv || (echo Could not create the virtual environment. & pause & exit /b 1)
)
.venv\Scripts\python.exe -m pip install -q -r requirements.txt || (echo Dependency installation failed. & pause & exit /b 1)
start "" .venv\Scripts\pythonw.exe -m app.main
