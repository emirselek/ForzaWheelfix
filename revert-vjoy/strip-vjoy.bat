@echo off
rem strip-vjoy.bat — double-click to strip vJoy (asks for one UAC prompt).
rem Disables the vJoy service so FH4 falls back to the native wheel. Reversible.
net session >nul 2>&1
if %errorlevel% neq 0 (
    echo Requesting administrator rights...
    powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)
powershell -ExecutionPolicy Bypass -File "%~dp0strip-vjoy.ps1"
echo.
pause