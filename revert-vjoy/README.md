# revert-vjoy — toggle vJoy-primary vs native-wheel steering

This folder lets you switch between the two steering setups and undo either one.

## What the "strip" did (2026-12-25)
Stripped the vJoy dependency so steering runs through the **native wheel** directly:
1. **FH4 profile edited** — native wheel (VID_046D/PID_C24F = 74302031) made the *primary*
   steering device + primary steering axis; vJoy (VID_1234/PID_BEAD = 305446573) demoted to
   secondary. (`PrimaryDeviceVidPid` / `FFBDeviceVidPid` repointed to the wheel.)
2. **vJoy service disabled** — `Stop-Service` is rejected by vJoy (error 1052), so it was
   stopped + set to Disabled via an elevated run. The vJoy HID node now shows `Error`
   (non-functional), so FH4 no longer routes steering through it.
3. **Bridge auto-start removed** — the wheel→vJoy feeder is no longer needed for steering.

The wheel itself is unchanged (G29-spoof firmware, OEMData 0x40 wheel flag) and is the
steering source now.

## Revert (back to vJoy-primary)
Double-click **`restore-vjoy.bat`** (one UAC prompt). It:
- restores the FH4 profile from `InputTranslationManager_Profiles.Profiles.bak`,
- re-enables + starts the vJoy service,
- restores the bridge auto-start shortcut.

If FH4 still doesn't see vJoy after revert, the virtual HID node may need a reboot to
re-enumerate (it's virtual — nothing to replug).

## Files
- `strip-vjoy.bat` / `strip-vjoy.ps1`   — disable vJoy (elevated).
- `restore-vjoy.bat` / `restore-vjoy.ps1` — revert (elevated).
- `*.bak`, `*.reg`, `*.txt` — local backups/state of THIS machine (gitignored; not shipped).