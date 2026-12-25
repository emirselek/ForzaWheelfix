# strip-vjoy.ps1 — Disable vJoy so FH4 is forced onto the native wheel. Run as Administrator.
# Reversible: revert-vjoy\restore-vjoy.ps1 (or re-enable + start the service).
$ErrorActionPreference = "Stop"
Write-Host "=== Stripping vJoy (disable service) ==="
$svc = Get-Service vJoy -ErrorAction Stop
Write-Host ("  before: Status={0} StartType={1}" -f $svc.Status, $svc.StartType)
if ($svc.Status -eq "Running") { Stop-Service vJoy -Force }
Set-Service vJoy -StartupType Disabled
$svc2 = Get-Service vJoy
Write-Host ("  after:  Status={0} StartType={1}" -f $svc2.Status, $svc2.StartType)
Write-Host "vJoy service disabled. vJoy virtual device should now be gone from FH4."