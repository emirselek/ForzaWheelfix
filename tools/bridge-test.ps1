# tools\bridge-test.ps1 - side-by-side steering test, triggered by wheel movement.
# Waits until the WHEEL's X axis moves (you turn it), then records 8s of WHEEL vs vJoy X.
$ErrorActionPreference = "Stop"
$emu  = Join-Path (Split-Path $PSScriptRoot -Parent) "emuwheel"
Add-Type -Path (Join-Path $emu "SharpDX.dll")
Add-Type -Path (Join-Path $emu "SharpDX.DirectInput.dll")

$di = New-Object SharpDX.DirectInput.DirectInput
$devs = $di.GetDevices([SharpDX.DirectInput.DeviceClass]::GameControl, [SharpDX.DirectInput.DeviceEnumerationFlags]::AttachedOnly)

$wheel = $devs | Where-Object { $_.ProductGuid -eq [Guid]"c24f046d-0000-0000-0000-504944564944" } | Select-Object -First 1
$vjoys = @($devs | Where-Object { $_.ProductGuid -eq [Guid]"bead1234-0000-0000-0000-504944564944" })

$readers = [ordered]@{}
$wheelJoy = $null
if ($wheel) {
    try { $wheelJoy = New-Object SharpDX.DirectInput.Joystick($di, $wheel.InstanceGuid); $wheelJoy.Acquire(); $readers["WHEEL"] = $wheelJoy }
    catch { Write-Host "WHEEL: could not acquire (busy?)" -ForegroundColor Yellow }
}
$i = 0
foreach ($v in $vjoys) {
    $i++
    try { $vj = New-Object SharpDX.DirectInput.Joystick($di, $v.InstanceGuid); $vj.Acquire(); $readers["vJoy#$i"] = $vj }
    catch { Write-Host ("vJoy #{0}: could not acquire (busy?)" -f $i) -ForegroundColor Yellow }
}

function ReadX($joy) { $joy.Poll(); return $joy.GetCurrentState().X }

# Wait for the wheel to move (user turns it)
if ($wheelJoy) {
    $baseX = ReadX $wheelJoy
    Write-Host "Waiting for you to turn the wheel... (turn it now!)"
    $tw = (Get-Date).AddSeconds(30)
    $moved = $false
    while ((Get-Date) -lt $tw) {
        $x = ReadX $wheelJoy
        if ([Math]::Abs($x - $baseX) -gt 2000) { $moved = $true; break }
        Start-Sleep -Milliseconds 100
    }
    if (-not $moved) { Write-Host "No wheel movement detected in 30s." -ForegroundColor Red }
    else { Write-Host "Wheel movement detected - recording 8s. KEEP TURNING!" -ForegroundColor Green }
} else {
    Write-Host "Recording 8s anyway - keep turning the wheel!"
}

Write-Host ("{0,-10} {1,8}" -f "device", "X(steer)")
$deadline = (Get-Date).AddSeconds(8)
while ((Get-Date) -lt $deadline) {
    $out = @()
    foreach ($k in $readers.Keys) {
        try { $out += ("{0,-10} {1,8}" -f $k, (ReadX $readers[$k])) }
        catch { $out += ("{0,-10} {1,8}" -f $k, "err") }
    }
    Write-Host (($out -join "   |   "))
    Start-Sleep -Milliseconds 200
}

foreach ($r in $readers.Values) { try { $r.Unacquire(); $r.Dispose() } catch {} }
$di.Dispose()
Write-Host "done"