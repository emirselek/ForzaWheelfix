# vjoycaps.ps1 - report exactly what the vJoy device exposes through DirectInput
# (axes, buttons, POV hats, supported force-feedback effects)
$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$emu  = Join-Path $root "emuwheel"
Add-Type -Path (Join-Path $emu "SharpDX.dll")
Add-Type -Path (Join-Path $emu "SharpDX.DirectInput.dll")

$di  = New-Object SharpDX.DirectInput.DirectInput
$dev = $di.GetDevices([SharpDX.DirectInput.DeviceClass]::GameControl, [SharpDX.DirectInput.DeviceEnumerationFlags]::AttachedOnly) |
       Where-Object { $_.ProductGuid -eq [Guid]"bead1234-0000-0000-0000-504944564944" } |
       Select-Object -First 1
if (-not $dev) { Write-Host "vJoy device not found" -ForegroundColor Red; exit 1 }

$joy = New-Object SharpDX.DirectInput.Joystick($di, $dev.InstanceGuid)
$objs = $joy.GetObjects()
$axes = $objs | Where-Object { $_.Aspect -eq [SharpDX.DirectInput.ObjectAspect]::Axis }
$btns = $objs | Where-Object { $_.Aspect -eq [SharpDX.DirectInput.ObjectAspect]::Button }
$povs = $objs | Where-Object { $_.Aspect -eq [SharpDX.DirectInput.ObjectAspect]::PointOfViewController }
Write-Host "vJoy device: $($dev.ProductName)"
Write-Host "  axes    ($($axes.Count)): $((($axes | ForEach-Object { $_.Name }) -join ', '))"
Write-Host "  buttons : $($btns.Count)"
Write-Host "  POV hats: $($povs.Count)"

# Force-feedback capability check
try {
    $joy.Acquire()
    $ff = $joy.GetEffects()
    Write-Host "  FFB effects ($($ff.Count)):"
    foreach ($e in $ff) { Write-Host "    $e" }
} catch {
    Write-Host "  FFB query failed: $($_.Exception.Message)" -ForegroundColor Yellow
} finally {
    try { $joy.Unacquire() } catch { }
    $joy.Dispose()
    $di.Dispose()
}
