@echo off
rem restore-vjoy.bat — double-click to revert the strip (asks for one UAC prompt).
rem Re-enables + starts the vJoy service and restores the bridge auto-start shortcut.
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Requesting administrator rights...
    powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
powershell -ExecutionPolicy Bypass -File "%~dp0restore-vjoy.ps1"
echo.
pause