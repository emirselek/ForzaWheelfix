# wheel.ps1 - Arduino FFB wheel toolbox (auto-detects the wheel on ANY COM port)
#
# Usage:
#   .\wheel.ps1 find               -> find the wheel's COM port + firmware version
#   .\wheel.ps1 status             -> same as find (alias)
#   .\wheel.ps1 flash <variant>    -> flash firmware; variants: joystick | gamepad | gamepad-nopedals | joystick-nopedals
#   .\wheel.ps1 gui                -> auto-detect port, fix GUI's COM_cfg.txt, launch wheel_control GUI
#
# Detection method: opens each candidate port (115200 8N1, DTR enabled - required by this
# firmware), sends "V", expects an "fw-vXXX" reply. Ports belonging to the Arduino VID
# (2341) are tried first; other ports are fallbacks. A port that is BUSY (held by another
# program, e.g. the wheel_control GUI) is reported as the likely wheel port too, since
# nothing else on a typical PC claims serial ports like this.

param(
    [Parameter(Position = 0)]
    [string]$Command = "find",
    [Parameter(Position = 1)]
    [string]$Arg1
)

$ErrorActionPreference = "Stop"
$root   = $PSScriptRoot
$cli    = Join-Path $root "tools\arduino-cli.exe"
$build  = Join-Path $root "build"
$guiDir = Join-Path $root "gui"

function Get-CandidatePorts {
    $preferred = @()
    try {
        Get-PnpDevice -PresentOnly -Class Ports -ErrorAction SilentlyContinue | ForEach-Object {
            if ($_.InstanceId -match 'VID_2341|VID_046D' -and $_.FriendlyName -match '(COM\d+)') {
                $preferred += $Matches[1]
            }
        }
    } catch { }
    $all = @()
    try { $all = [System.IO.Ports.SerialPort]::GetPortNames() } catch { }
    $others = @($all | Where-Object { $preferred -notcontains $_ })
    return ,($preferred + $others)
}

# Returns: @{Status="ok";Version="fw-vXXX"} | @{Status="busy"} | @{Status="silent"}
function Test-WheelPort {
    param([string]$Port)
    try {
        $sp = New-Object System.IO.Ports.SerialPort $Port, 115200, None, 8, One
        $sp.DtrEnable = $true          # this firmware only answers when DTR is asserted
        $sp.ReadTimeout = 2000
        $sp.WriteTimeout = 2000
        $sp.Open()
    } catch {
        return @{ Status = "busy" }    # access denied / port held by another program
    }
    try {
        $sp.Write("V")
        Start-Sleep -Milliseconds 700
        $r = $sp.ReadExisting()
        if ($r -match 'fw-v[0-9a-zA-Z]+') {
            $sp.Close()
            return @{ Status = "ok"; Version = $Matches[0] }
        }
        $sp.Close()
        return @{ Status = "silent" }
    } catch {
        try { $sp.Close() } catch { }
        return @{ Status = "silent" }
    }
}

# Returns @{Port; Version (may be $null); Busy=$true/$false} or $null
function Find-Wheel {
    $busyFound = $null
    foreach ($p in (Get-CandidatePorts)) {
        $r = Test-WheelPort $p
        if ($r.Status -eq "ok") {
            return @{ Port = $p; Version = $r.Version; Busy = $false }
        }
        if ($r.Status -eq "busy" -and -not $busyFound) {
            $busyFound = @{ Port = $p; Version = $null; Busy = $true }
        }
    }
    return $busyFound   # null if nothing found at all
}

function Show-WheelFound {
    param($w)
    if ($w -and -not $w.Busy) {
        Write-Host "Wheel found on $($w.Port)  (firmware $($w.Version))" -ForegroundColor Green
    } elseif ($w) {
        Write-Host "Wheel port identified: $($w.Port) - but the port is held by another program" -ForegroundColor Yellow
        Write-Host "(typically the wheel_control GUI). Commands handle this automatically."
    } else {
        Write-Host "No Arduino FFB wheel found on any COM port." -ForegroundColor Red
        Write-Host "Check the USB connection, then run: .\wheel.ps1 find"
    }
}

function Stop-WheelGui {
    # Stop a running wheel_control GUI (java/javaw) so the COM port is released
    $procs = Get-CimInstance Win32_Process -Filter "Name='javaw.exe' OR Name='java.exe'" -ErrorAction SilentlyContinue |
             Where-Object { $_.CommandLine -match 'wheel_control' }
    foreach ($p in $procs) {
        Write-Host "Closing wheel_control GUI (PID $($p.ProcessId)) to release the port..."
        try { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue } catch { }
    }
    if ($procs) { Start-Sleep -Milliseconds 1500 }
}

switch ($Command.ToLower()) {
    "find" {
        Show-WheelFound (Find-Wheel)
    }
    "status" {
        Show-WheelFound (Find-Wheel)
    }
    "flash" {
        $variantMap = @{
            "joystick"          = "fw-joystick"
            "gamepad"           = "fw-gamepad"
            "gamepad-nopedals"  = "fw-gamepad-nopedals"
            "joystick-nopedals" = "fw-joystick-nopedals"
            "spoof"             = "fw-spoof"   # joystick usage + zeroed pedals + G29 VID/PID identity
            "spoof-pedals"      = "fw-spoof-pedals"  # G29 spoof + joystick usage + PEDALS ENABLED (no -DUSE_NO_PEDALS)
            "spoof-reattach"    = "fw-spoof-reattach"  # spoof + boot-time USB re-attach (cold-boot HID fix)
            "sweep"             = "fw-sweep"   # test build: steering axis auto-sweeps (for remote bind detection)
        }
        if (-not $Arg1 -or -not $variantMap.ContainsKey($Arg1.ToLower())) {
            Write-Host "Usage: .\wheel.ps1 flash <variant>"
            Write-Host "Variants: $($variantMap.Keys -join ' | ')"
            exit 1
        }
        $w = Find-Wheel
        Show-WheelFound $w
        if (-not $w) { exit 1 }
        if ($w.Busy) {
            Stop-WheelGui
            $w2 = Find-Wheel
            if ($w2 -and -not $w2.Busy) { $w = $w2; Show-WheelFound $w }
            else { Write-Host "Port still busy - close any program using $($w.Port) and retry." -ForegroundColor Red; exit 1 }
        }
        $src = Join-Path $build (Join-Path $variantMap[$Arg1.ToLower()] "brWheel_my.ino.hex")
        if (-not (Test-Path $src)) { Write-Host "Missing build: $src" -ForegroundColor Red; exit 1 }
        $stage = Join-Path $env:TEMP ("opencode\flash-stage-" + [guid]::NewGuid().ToString("N").Substring(0,8))
        New-Item -ItemType Directory -Force -Path $stage | Out-Null
        Copy-Item $src (Join-Path $stage "brWheel_my.ino.hex")
        Write-Host "Flashing '$Arg1' to $($w.Port) ..."
        & $cli upload -p $w.Port --fqbn arduino:avr:leonardo --input-dir $stage --verify
        $rc = $LASTEXITCODE
        Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
        if ($rc -eq 0) {
            Write-Host "Flash OK. Verifying firmware responds..." -ForegroundColor Green
            Start-Sleep -Seconds 5
            Show-WheelFound (Find-Wheel)
        } else {
            Write-Host "Flash FAILED (exit $rc)" -ForegroundColor Red
            exit $rc
        }
    }
    "gui" {
        $w = Find-Wheel
        Show-WheelFound $w
        if (-not $w) { exit 1 }
        Stop-WheelGui                      # ensure the new config is actually picked up
        $cfg = Join-Path $guiDir "data\COM_cfg.txt"
        Set-Content -Path $cfg -Value $w.Port -Encoding ASCII
        Write-Host "GUI config updated -> $cfg = $($w.Port)"
        $exe = Join-Path $guiDir "wheel_control.exe"
        Start-Process $exe -WorkingDirectory $guiDir
        Write-Host "wheel_control.exe launched"
    }
    default {
        Write-Host "Unknown command '$Command'."
        Write-Host "Commands: find | status | flash <variant> | gui"
        exit 1
    }
}