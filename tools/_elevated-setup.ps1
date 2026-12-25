# _elevated-setup.ps1 - one-time elevated setup for the wheel HID autofix.
# Creates the startup task, then live-tests the repair path (-Force restart of the
# wheel device) to prove it works. Run by the user through UAC once; delete after.
$ErrorActionPreference = "Continue"
$root = Split-Path $PSScriptRoot -Parent
$cmd  = Join-Path $root "tools\fix-wheel-hid.cmd"
$task = "ForzaWheelfix Wheel HID Autofix"

Write-Host "== creating scheduled task '$task' =="
schtasks /create /tn "$task" /tr "`"$cmd`"" /sc onstart /ru SYSTEM /rl highest /f
Write-Host "exit: $LASTEXITCODE"
schtasks /query /tn "$task" /fo list | Select-String "TaskName|Status|Run As User|Schedule Type|Task To Run"

Write-Host ""
Write-Host "== live test: force-restart the wheel device (proves the repair works) =="
& (Join-Path $root "tools\fix-wheel-hid.ps1") -Force

Write-Host ""
Write-Host "== test result from log =="
Get-Content (Join-Path $root "build\hid-autofix.log") -Tail 12

Write-Host ""
Write-Host "Done. Press Enter to close this window."
Read-Host | Out-Null
