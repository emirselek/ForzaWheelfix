@echo off
rem ============================================================
rem  Wheel Bridge - double-click launcher (Forza wheel -> vJoy)
rem  Starts WheelBridgeGUI.exe: reads the wheel's steering and
rem  feeds it to vJoy Device 1, which Forza sees as a wheel.
rem ============================================================
cd /d "%~dp0bridge"
start "" "WheelBridgeGUI.exe"