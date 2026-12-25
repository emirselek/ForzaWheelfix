# axispeek.ps1 - live DirectInput axis/button peek for the FFB wheel and any game controller
#
# Why: the wheel firmware has a USE_AXIS_SWEEP test mode that continuously sweeps the
# steering axis. This script shows live axis values so you can (a) confirm which firmware
# variant is flashed (sweep = values changing on their own), (b) watch pedal/button states.
#
# Usage:
#   .\tools\axispeek.ps1                # peek all game controllers for 3 s
#   .\tools\axispeek.ps1 -Seconds 10    # peek longer
#   .\tools\axispeek.ps1 -Filter c24f   # only devices whose instance path matches

param(
    [double]$Seconds = 3,
    [string]$Filter = ""
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$emu  = Join-Path $root "emuwheel"

Add-Type -Path (Join-Path $emu "SharpDX.dll")
Add-Type -Path (Join-Path $emu "SharpDX.DirectInput.dll")

$di = New-Object SharpDX.DirectInput.DirectInput
$devs = $di.GetDevices([SharpDX.DirectInput.DeviceClass]::GameControl, [SharpDX.DirectInput.DeviceEnumerationFlags]::AttachedOnly)

$targets = @()
foreach ($d in $devs) {
    if ($Filter -and ($d.InstanceName + $d.ProductName) -notmatch $Filter) { continue }
    $targets += $d
    Write-Host "Device: $($d.ProductName)  [$($d.InstanceName)]  GUID=$($d.InstanceGuid)  ProductGUID=$($d.ProductGuid)"
}
if (-not $targets) { Write-Host "No matching game controllers found." -ForegroundColor Red; exit 1 }

# JoystickState property names differ between SharpDX versions - print whatever exists.
$stateType = ([SharpDX.DirectInput.Joystick].GetMethod("GetCurrentState", [Type[]]@())).ReturnType
if (-not $stateType) { $stateType = [SharpDX.DirectInput.JoystickState] }
$stateProps = $stateType.GetProperties() | Where-Object { $_.GetIndexParameters().Count -eq 0 }

$end = (Get-Date).AddSeconds($Seconds)
foreach ($d in $targets) {
    $joy = New-Object SharpDX.DirectInput.Joystick($di, $d.InstanceGuid)
    try { $joy.Acquire() } catch { Write-Host "  (could not acquire - busy?) $($d.ProductName)" -ForegroundColor Yellow; $joy.Dispose(); continue }
    # F310-style XInput devices enumerate under DirectInput but never report through the
    # joystick path we use here; skip pure XInput wrappers to keep output readable.
    if ($d.ProductName -match 'Gamepad F310') { $joy.Unacquire(); $joy.Dispose(); continue }
    Write-Host "--- $($d.ProductName) ---"
    while ((Get-Date) -lt $end) {
        $joy.Poll()
        $s = $joy.GetCurrentState()
        $parts = foreach ($p in $stateProps) {
            $v = $p.GetValue($s, $null)
            if ($null -ne $v -and $v.ToString() -notmatch '^(0|False)( 0| False)*$') { "$($p.Name)=$v" }
        }
        if (-not $parts) { $parts = @("(all-zero state)") }
        Write-Host ("  {0:HH:mm:ss.fff}  {1}" -f (Get-Date), ($parts -join "  "))
        Start-Sleep -Milliseconds 250
    }
    $joy.Unacquire()
    $joy.Dispose()
}
$di.Dispose()
Write-Host "done" -ForegroundColor Green
