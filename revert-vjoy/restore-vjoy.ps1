# restore-vjoy.ps1 — revert the "strip vJoy" back to the working vJoy-primary state.
# Run as Administrator (or via restore-vjoy.bat). Reversible.
#
# The strip did TWO things: (1) disabled the vJoy service, (2) edited the FH4 profile so the
# native wheel is the primary steering device. This script undoes BOTH.
$ErrorActionPreference = "Continue"
$root = Split-Path -Parent $PSScriptRoot      # repo root
$rev  = $PSScriptRoot

Write-Host "=== Reverting: restore vJoy-primary steering ==="

# 1. Restore the FH4 profile (undo the native-wheel-primary edit)
$prof = "C:\Program Files (x86)\Steam\userdata\403438617\1293830\remote\InputTranslationManager_Profiles.Profiles"
$bak  = Join-Path $rev "InputTranslationManager_Profiles.Profiles.bak"
if (Test-Path $bak) {
    Copy-Item $bak $prof -Force
    Write-Host "  FH4 profile restored from backup (vJoy-primary steering)."
} else {
    Write-Host "  profile backup NOT found - FH4 may need steering re-bound in-game."
}

# 2. Re-enable + start the vJoy service
$svc = Get-Service vJoy -ErrorAction SilentlyContinue
if ($svc) {
    Set-Service vJoy -StartupType Manual
    if ($svc.Status -ne "Running") { Start-Service vJoy }
    Write-Host ("  vJoy service: {0} ({1})" -f $svc.Status, $svc.StartType)
} else {
    Write-Host "  vJoy service not found - reinstall vJoy, then re-run."
}

# 3. Restore the bridge auto-start shortcut
$lnk = "$env:APPDATA\Microsoft\Windows\Start Menu\Programs\Startup\WheelBridge.lnk"
$exe = Join-Path $root "bridge\WheelBridgeGUI.exe"
if (Test-Path $exe) {
    $ws = New-Object -ComObject WScript.Shell
    $sc = $ws.CreateShortcut($lnk)
    $sc.TargetPath = $exe
    $sc.WorkingDirectory = Join-Path $root "bridge"
    $sc.Save()
    Write-Host "  bridge auto-start shortcut restored."
}

Write-Host ""
Write-Host "NOTE: the vJoy HID node may show 'Error' until it re-enumerates."
Write-Host "      If FH4 still doesn't see vJoy, replug nothing (it's virtual) - just reboot,"
Write-Host "      or start the bridge manually (bridge\WheelBridgeGUI.exe) to feed Device 1."
Write-Host "Revert complete. Launch FH4 to confirm vJoy-primary steering is back."