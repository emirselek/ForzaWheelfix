# ForzaWheelfix

Make the Arduino FFB wheel (Arduino Leonardo, `brWheel_my` firmware) work in Forza Horizon 4 and
other non-sim / arcade racing games that ignore plain DirectInput joysticks.

## The problem
Forza detects wheels through the Windows joystick/GameInput layer, and ignores a device unless it
presents as a **wheel**. The decisive bit is **0x40 (JOY_HWS_ISCARCTRL)** in the device's
`OEMData` registry value. A bare G29 VID/PID spoof alone is not enough — the device must carry the
wheel flag. This project applies that handshake and bridges the real wheel into a vJoy device that
Forza accepts.

## How it works (verified working in FH4)
1. **Firmware:** the wheel runs the `brWheel_my` firmware flashed with a **G29 identity spoof**
   (VID_046D / PID_C24F) + joystick usage + no pedals. Source vendored under
   `Arduino-FFB-wheel/` (see `Arduino-FFB-wheel/ATTRIBUTION.md`).
2. **Registry handshake:** `emuwheel/registry/*.reg` set the `OEMData` wheel flag (0x40) + G29
   OEM name for both the wheel spoof and vJoy, plus GameInput RacingWheel declarations. Imported
   to HKCU + HKLM (admin). Read at device enumeration (a USB replug applies it to the wheel).
3. **Bridge:** `bridge/WheelBridgeGUI.exe` reads the wheel's steering (DirectInput, range
   0-65535), maps it to **vJoy Device 1** X (0-32767), and relays every 5 ms. Includes
   WheelCheck/iRacing-style Deadzone + Smoothing filters. Forza sees vJoy as a wheel; FH4 routes
   steering through it.

## Repo layout
- `gui/`          — **modern wheel control app** (PySide6): live dashboard, FFB tuning, calibration,
                  profiles, system info over the wheel's serial config port + live HID monitoring.
                  English/Turkish, iconised, windowed launcher. See "The control GUI" below.
- `bridge/`        — the shipped app: WheelBridgeGUI.exe + DLLs + source (reads the wheel, feeds vJoy).
- `emuwheel/registry/` — the OEMData / GameInput `.reg` handshakes (+ SharpDX DLLs the tools load).
- `Arduino-FFB-wheel/` — vendored firmware source (based on ranenbg/Arduino-FFB-wheel, modified).
- `revert-vjoy/`   — toggle between native-wheel-primary (default) and vJoy-primary steering.
- `tools/`         — helper scripts (axispeek, vjoycaps, fix-wheel-hid, etc.).
- `wheel.ps1`      — wheel toolbox: `find` / `status` / `flash <variant>`.
- `AGENTS.md` / `SETUP-NOTES.md` — project state + chronological build log with measurements.

## The control GUI (`gui/`)
A polished PySide6 replacement for the legacy Java wheel_control — the everyday tool for tuning the
wheel. Double-click `gui/WheelControl.bat` (or the Start-menu shortcut it creates) to run it.

- **Live dashboard** — steering angle, axis bars, button grid, encoder state, and an FFB monitor.
- **Force Feedback** — per-effect gains (rotation, general, damper, friction, constant, periodic,
  spring, inertia, centering, stop, min-torque, balance), desktop effects, and motor driver (PWM/DAC)
  selection; apply / save-to-EEPROM / load-defaults.
- **Calibration** — rotary encoder (CPR, re-center, Z-index), pedals, shifter/brake load cell.
- **Profiles** — 64 PC profile slots + wheel-memory (EEPROM) read/save.
- **System** — firmware capabilities, serial utilities, and an activity log.
- **English / Turkish** — switch live from the top bar or the Language menu; the choice is saved.
- **Seamless UX** — a guided "no wheel connected" onboarding card until you connect, then it flips
  to the live dashboard automatically. Runs windowed (no console window).
- Compatible with firmware **v220 – v250** (all option letters); auto-detects the wheel's COM port.

Requires Python 3.10+ (the launcher installs `PySide6`, `pyserial`, `hidapi` on first run).

## Status
**FH4 verified working** (wheel detected + steering). See `AGENTS.md` for current state and next
steps. A fully self-contained double-click installer (Inno Setup `Setup.exe`) is the planned next
packaging step — see the "Future goal" section in `AGENTS.md`.

## License / attribution
Firmware is based on ranenbg/Arduino-FFB-wheel (see `Arduino-FFB-wheel/ATTRIBUTION.md`). vJoy is by
Shaul Eizikovich. Bridge + handshake scripts are this project's own.