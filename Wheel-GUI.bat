@echo off
setlocal EnableExtensions
title Wheel Control Launcher
cd /d "%~dp0"

rem Find the wheel's CURRENT COM port, update the GUI config, and launch it.
rem The port is re-detected every time, so a stale port (the cause of the gray
rem screen) can never happen. If the wheel is not plugged in, we show a clear
rem message instead of opening a blank/gray window.

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0wheel.ps1" gui

if errorlevel 1 (
    echo.
    echo  =========================================================
    echo   The wheel GUI could not be started.
    echo.
    echo    - Make sure the wheel is plugged in via USB.
    echo    - If it already is, unplug it, wait a few seconds,
    echo      plug it back in, and run this again.
    echo.
    echo  =========================================================
    echo.
    pause
)
endlocal