# tools\hid-watch.ps1 - watch the wheel's HID game-controller interface appear.
#
# Use after physically replugging the wheel's USB cable (or power-cycling it).
# Prints a timeline of what enumerates, then declares whether the HID game
# controller interface came up. This is the ground-truth test for the
# cold-boot HID problem and for whether the re-attach firmware works.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File tools\hid-watch.ps1
#   (then replug the wheel when prompted)

$ErrorActionPreference = "Continue"
$vp = "VID_046D&PID_C24F"

function Show-State($label) {
    Write-Host "--- $label ---"
    $nodes = Get-PnpDevice | Where-Object { $_.InstanceId -match $vp }
    $present = $nodes | Where-Object { $_.Present }
    if (-not $present) {
        Write-Host "  (no wheel devices present)"
        return
    }
    $present | ForEach-Object {
        $tag = ""
        if ($_.InstanceId -match 'MI_02') { $tag = "  <-- HID game-controller interface" }
        if ($_.InstanceId -match 'MI_00') { $tag = "  <-- serial interface" }
        Write-Host ("  [{0}] {1}{2}" -f $_.Status, $_.FriendlyName, $tag)
    }
    $hid = $present | Where-Object { $_.InstanceId -match 'MI_02' -and $_.Status -eq 'OK' }
    if ($hid) {
        Write-Host "  RESULT: HID game-controller interface is UP." -ForegroundColor Green
    } else {
        Write-Host "  RESULT: HID game-controller interface is MISSING." -ForegroundColor Red
    }
}

Write-Host ""
Write-Host "=== Wheel HID interface watch ==="
Write-Host "Current state:"
Show-State "now (before replug)"

Write-Host ""
Write-Host ">>> PLEASE UNPLUG the wheel's USB cable now, wait 3 seconds, plug it back in. <<<"
Write-Host ">>> Watching for up to 30 seconds... <<<"
Write-Host ""

$deadline = (Get-Date).AddSeconds(30)
$lastLine = ""
while ((Get-Date) -lt $deadline) {
    $hid = Get-PnpDevice | Where-Object { $_.InstanceId -match "$vp" -and $_.InstanceId -match 'MI_02' -and $_.Present -and $_.Status -eq 'OK' }
    $serial = Get-PnpDevice | Where-Object { $_.InstanceId -match "$vp" -and $_.InstanceId -match 'MI_00|Serial' -and $_.Present -and $_.Status -eq 'OK' }
    $line = "serial=$(if($serial){'UP'}else{'--'})  hid=$(if($hid){'UP'}else{'--'})"
    if ($line -ne $lastLine) {
        Write-Host ("  {0:HH:mm:ss}  {1}" -f (Get-Date), $line)
        $lastLine = $line
    }
    if ($hid) {
        Start-Sleep -Milliseconds 500
        Show-State "after replug"
        Write-Host ""
        Write-Host "SUCCESS: the HID interface enumerated after replug." -ForegroundColor Green
        exit 0
    }
    Start-Sleep -Milliseconds 400
}

Write-Host ""
Show-State "final state"
Write-Host ""
Write-Host "TIMEOUT: HID interface did not come up within 30s." -ForegroundColor Red
Write-Host "If it's still missing, the wheel may need a deeper fix." -ForegroundColor Yellow
exit 1