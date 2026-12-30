# fix-wheel-hid.ps1 - self-healing check for the FFB wheel's HID game-controller interface.
#
# Problem it solves: after a cold boot the Arduino Leonardo composite device sometimes
# enumerates only its CDC serial interface; the HID game-controller interface (MI_02)
# stays missing until the USB cable is replugged. A PnP device restart has the same
# effect as a replug, and this script performs it automatically when needed.
#
# Runs from a scheduled task at startup (SYSTEM, highest privileges) - see
# tools\_elevated-setup.ps1 / the "ForzaWheelfix Wheel HID Autofix" task.
# Safe to run by hand; it is a no-op when the HID interface is healthy.
#
# Usage:
#   .\fix-wheel-hid.ps1           # fix only if broken
#   .\fix-wheel-hid.ps1 -Force    # restart the wheel device even if healthy (test)

param(
    [switch]$Force
)

$ErrorActionPreference = "Continue"
$logDir = Join-Path $PSScriptRoot "..\build"
$log    = Join-Path $logDir "hid-autofix.log"
function Log($msg) {
    $line = "{0:yyyy-MM-dd HH:mm:ss}  {1}" -f (Get-Date), $msg
    try { Add-Content -Path $log -Value $line -ErrorAction Stop } catch { }
}

Log "---- autofix run (Force=$Force) ----"

# The wheel appears under different VID/PIDs depending on the flashed firmware:
#   2341:8036 = stock Arduino Leonardo identity
#   046D:C24F = G29 spoof identity
$identities = @("VID_046D&PID_C24F", "VID_2341&PID_8036")
$didWork = $false

foreach ($vp in $identities) {
    $parent = Get-PnpDevice | Where-Object { $_.InstanceId -like "USB\$vp\*" } | Select-Object -First 1
    if (-not $parent) {
        Log "$vp : device not present - skip"
        continue
    }
    $hid = Get-PnpDevice | Where-Object { $_.InstanceId -match "^HID\\$vp&MI_02" } | Select-Object -First 1
    $hidStatus = if ($hid) { $hid.Status } else { "MISSING" }

    if ($hidStatus -eq "OK" -and -not $Force) {
        Log "$vp : HID interface OK - nothing to do"
        continue
    }

    Log "$vp : HID interface is '$hidStatus' -> restarting composite device $($parent.InstanceId)"
    & pnputil /restart-device "$($parent.InstanceId)" *> $null
    Start-Sleep -Seconds 8
    $hid2 = Get-PnpDevice | Where-Object { $_.InstanceId -match "^HID\\$vp&MI_02" } | Select-Object -First 1
    $after = if ($hid2) { $hid2.Status } else { "MISSING" }
    Log "$vp : HID interface after restart = '$after'"
    $didWork = $true
}

if (-not $didWork) { Log "nothing needed fixing" }
Log "---- done ----"
