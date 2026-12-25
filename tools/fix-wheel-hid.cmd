@echo off
rem Wrapper so the scheduled task can run the HID autofix without nested-quote issues.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0fix-wheel-hid.ps1"
