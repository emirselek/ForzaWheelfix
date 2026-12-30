@echo off
rem ============================================================
rem  Wheel Control - double-click launcher (modern GUI)
rem  Installs dependencies on first run, then starts the app.
rem ============================================================
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
    echo Python is not installed or not on PATH.
    echo Install Python 3.10+ from https://python.org and retry.
    pause
    exit /b 1
)
python -m pip install --quiet -r "%~dp0requirements.txt" >nul 2>nul
python "%~dp0main_window.py"
if errorlevel 1 pause