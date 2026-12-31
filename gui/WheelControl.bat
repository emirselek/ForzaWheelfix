@echo off
rem ============================================================
rem  Wheel Control - double-click launcher (modern GUI)
rem  Runs fully windowed (no console window). Installs any
rem  missing dependencies silently on first run, then starts
rem  the app and creates a Start-menu shortcut with its icon.
rem ============================================================
setlocal
cd /d "%~dp0"

rem Prefer pythonw (windowed, no console). Fall back to python.
set "PYWIN=pythonw"
where pythonw >nul 2>nul || set "PYWIN=python"
where %PYWIN% >nul 2>nul || (
    echo Python is not installed or not on PATH.
    echo Install Python 3.10+ from https://python.org and retry.
    pause
    exit /b 1
)

rem Ensure dependencies (silent; only does work on first run).
%PYWIN% -m pip install --quiet --disable-pip-version-check -r "%~dp0requirements.txt" >nul 2>nul

rem Start-menu shortcut with the app icon (best-effort).
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws=New-Object -ComObject WScript.Shell;" +
  "$lnk=$ws.CreateShortcut(\"$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Wheel Control.lnk\");" +
  "$lnk.TargetPath='%PYWIN%.exe';" +
  "$lnk.Arguments='\"%~dp0main_window.py\"';" +
  "$lnk.WorkingDirectory='%~dp0';" +
  "$lnk.IconLocation='%~dp0app.ico,0';" +
  "$lnk.Save()"  >nul 2>nul

rem Launch windowed - no console window.
start "" %PYWIN% "%~dp0main_window.py"
endlocal