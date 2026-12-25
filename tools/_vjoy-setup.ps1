# _vjoy-setup.ps1 - one-time elevated setup: create vJoy Device 1 with the EmuWheel layout.
# Run via UAC. Creates Device 1: 8 axes, 128 buttons, 1 discrete hat (POV), all FFB effects.
# Then reports the result so the caller can verify.
$ErrorActionPreference = "Continue"
$vc = "C:\Program Files\vJoy\x64\vJoyConfig.exe"

Write-Host "== creating vJoy Device 1 (8 axes / 128 buttons / 1 hat / all FFB) =="
& $vc 1 -f -a x y z rx ry rz sl0 sl1 -b 128 -s 1 -e all
Write-Host "vJoyConfig exit: $LASTEXITCODE"

Start-Sleep -Seconds 2

Write-Host ""
Write-Host "== current vJoy configuration =="
& $vc -t -c

Write-Host ""
Write-Host "== registry device keys =="
Get-ChildItem "HKLM:\SYSTEM\CurrentControlSet\Services\vjoy\Parameters" -ErrorAction SilentlyContinue |
    ForEach-Object { Write-Host $_.PSChildName }

Write-Host ""
Write-Host "vJoy Device 1 setup complete."