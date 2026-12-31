# AGENTS.md - ForzaWheelfix

Read this first. Deep details live in `SETUP-NOTES.md` (chronological log with all measurements).

## Mission
Make the Arduino FFB wheel (repo `Arduino-FFB-wheel\brWheel_my`, Arduino Leonardo — 4 force
feedback: spring, damper, constant force, vibration effects) work in Forza Horizon-series games
and other NON-sim ("arcade/casual") racing titles. Sim racing titles ALREADY work well with real
DirectInput FFB — they are not the target.

**Product goal (user, 2026-12-31):** an end-user-facing fix that is seamless and very easy to use
— the standard UI/UX style (double-click install, no fiddling), compatible out of the box with
Horizon-type games. This is why the repo must stay self-contained and friendly: the installer
release goal below IS the product goal. Favor simplicity and reliability for the end user over
cleverness; keep every user-facing step (install, first run, reboot recovery) one-click.

## Version control (2026-12-25)
Project is a git repo (branch `main`), pushed to **https://github.com/emirselek/ForzaWheelfix**
(public). Remote `origin` set; `gh` CLI authenticated as emirselek (token in keyring). Lean repo
(~21 MB working tree, ~173 tracked files after the 2026-12-31 cleanup + strip below): firmware
source vendored (nested `.git` dropped - see `Arduino-FFB-wheel/ATTRIBUTION.md`), and
`tools/arduino-cli.exe`, `build/`, `brWheel_my/wirings/` gitignored. Working mode = "update as we
go": commit + push as work progresses.
- **Cleanup (2026-12-31):** pre-v250 upstream firmware HEX history pruned (24 dirs, 248 files,
  18.2 MB; only `fw_v250` kept for both boards) and git history rewritten with `git filter-repo`
  (solo-authored repo, force-pushed). Pre-rewrite history backup:
  `%TEMP%\opencode\fw-backup\ForzaWheelfix-precleanup.bundle` (re-cover via
  `git fetch <bundle> main:refs/remotes/backup/main`).
- **Strip-down (2026-12-31):** removed non-load-bearing bulk, no function lost. Gone: `gui/`
  (legacy Java wheel_control GUI, superseded by the bridge — also `Wheel-GUI.bat` + the `wheel.ps1
  gui` command), `Arduino-FFB-wheel/arduino-1.8.5/` (bundled IDE core; only the inert vendored CI
  used it), `XLoader/` + `FFB_misc_programs/` + `tx_rw_ferrari.../` + `.github/` (old flashers /
  diagnostic exes / example sketch / inert CI), `bridge/WheelBridge.exe` + `.cs` (console fallback;
  the GUI app is the shipped one), and the duplicate vJoy DLLs in `emuwheel/` (the `tools\*.ps1`
  diagnostics keep their SharpDX DLLs). 419 -> 173 tracked files.
- **Fresh clone:** machine-local artifacts are gitignored and must be re-created on a new PC:
  `build\` (firmware builds via `wheel.ps1 flash <variant>`), `tools\arduino-cli.exe` (+ AVR core),
  `brWheel_my\wirings\`, and `*.bak` backups. None of them are needed for a read/clone-only
  checkout; everything else ships in the repo.

## Current state (2026-12-25, session 5 — FH4 VERIFIED WORKING)
- **FH4 VERIFIED: wheel detected + steering works** (user tested 2026-12-25 ~13:56, then asked
  to simplify + make reliable). This is the end-to-end proof the mission needed.
- Wheel connected via USB, firmware `fw-v250`, VID_046D/PID_C24F (G29 identity spoof build).
- ROOT CAUSE (confirmed): FH4/Forza ignore a device unless it presents as a **wheel** at the
  Windows joystick level. The decisive bit is **0x40 (JOY_HWS_ISCARCTRL) in the device's OEMData
  registry value**. A plain DirectInput joystick (no 0x40) is never seen as a wheel — that is why
  the bare G29 VID/PID spoof failed earlier. Fix = apply the OEMData wheel-flag handshake.
- **Handshake applied** (`emuwheel\registry\wheel_is_g29.reg`, imported to HKCU + HKLM):
  - Wheel spoof `VID_046D&PID_C24F`: OEMName="Logitech G HUB G29 Driving Force Racing Wheel USB",
    OEMData=`43 00 08 10 19 00 00 00` (0x40 flag + real G29 bytes).
  - vJoy `VID_1234&PID_BEAD`: OEMData=`43 00 88 01 FE 00 00 00` (0x40 flag, EmuWheel's value).
  - GameInput RacingWheel declarations populated for both (`spoof_gameinput.reg` + `vjoy.reg`).
  - OEMData is read only at enumeration -> the wheel picked it up on a USB replug (verified:
    DirectInput now names the wheel "Logitech G HUB G29..."). vJoy needs a reboot to read its
    OEMData, but FH4 does not need that (vJoy's GameInput declaration is already live).
- **How FH4 uses the stack** (from the user's CustomWheelProfile_1 in
  `InputTranslationManager_Profiles.Profiles`): FH4 sees BOTH devices as wheels. The profile binds
  103 controls to the native G29 spoof (0x046D:C24F). Originally steering = vJoy X primary, wheel X
  secondary (bridge load-bearing). **SUPERSEDED 2026-12-25 by the vJoy strip below** — steering is
  now native-wheel-primary; the bridge/vJoy feeder is no longer load-bearing for steering.
- **vJoy STRIPPED (2026-12-25, post-session-5 — UNTESTED in FH4, revert path ready):** user's gut
  said vJoy isn't required; analysis confirmed it (vJoy = 1 steering binding + primary/FFB marker;
  native wheel = 103 controls + healthy steering axis). Strip = (1) edited the FH4 profile so the
  native wheel (74302031) is PrimaryDeviceVidPid + primary steering axis (IsPrimary=1), vJoy
  (305446573) demoted; (2) vJoy service stopped+Disabled (note: `Stop-Service` is rejected by vJoy
  with error 1052 — had to disable via an elevated run; vJoy HID node now shows `Error`); (3) bridge
  auto-start shortcut removed. Wheel unchanged (fw-v250, OEMData 0x40). **Revert:** `revert-vjoy\
  restore-vjoy.bat` (restores profile .bak + re-enables vJoy + auto-start). See `revert-vjoy\README.md`.
  FH4 profile is Steam-cloud-synced (edit made local-newer so Steam uploads it; revert restores .bak).
- **SOLUTION = single app `bridge\WheelBridgeGUI.exe`**: auto-detects the wheel by Product GUID,
  reads steering (0–65535), maps to vJoy Device 1 X (0–32767, ÷2), relays every 5 ms. GUI shows
  live wheel X -> vJoy X, WheelCheck/iRacing-style **Deadzone + Smoothing** filters (live-tunable),
  Start/Stop, FFB self-centering toggle (off by default).
  VERIFIED: steering relay PASS; GUI smoke test PASS; **FH4 in-game steering PASS**.
- **Reliability (added this session):** the bridge now retries **indefinitely** until the wheel
  appears (it used to give up after 15 s — a boot-time failure mode); and it **auto-starts at
  login** via a Startup-folder shortcut (`WheelBridge.lnk`), so FH4 always has its vJoy feeder.
- **Pedals FIXED (2026-12-25):** pedals are now wired, but the flashed spoof firmware zeroed them
  (`-DUSE_NO_PEDALS`, added 12-23 when no pedal set was wired -> floating-pin garbage). Built +
  flashed a new variant **`spoof-pedals`** = same G29 VID/PID + joystick usage but pedals ENABLED
  (no `-DUSE_NO_PEDALS`; 25748 bytes vs 25650). User confirmed pedals respond. Added to
  `wheel.ps1` variant map -> `build\fw-spoof-pedals` (build/ gitignored; rebuild via arduino-cli
  `--build-property build.vid=0x046D build.pid=0xC24F`, no -DUSE_NO_PEDALS, if ever needed).
- FFB self-centering: STILL OPEN (ConstantForce E_INVALIDARG). Off by default; needs a separate
  tested fix. Wheel exposes native Spring (242) / Damper (243) PID effects.
- Reboot survival: STILL OPEN. Cold-boot HID miss is real (Arduino is not power-cycled on a
  VBUS-held restart). This is the weakest link — see Next step 1.
- Cleanup (this session): deleted failed re-enumeration experiment scripts + logs, stale
  `flash-gamepad` staging dir, dead EmuWheel/Hush/Configurator binaries (kept `emuwheel\registry\`
  + the SharpDX/vJoy DLLs that `tools\*.ps1` load), killed two stale Java `wheel_control` GUIs.

## Next steps (in priority order)
1. **Cold-boot HID miss — the weakest reliability link.** After a restart the wheel often
   enumerates SERIAL-ONLY (HID MI_02 missing). Programmatic PnP restarts are BLOCKED this
   session (pnputil exit 3010 "reboot needed"; Disable-PnpDevice "Generic failure") — verified.
   The only 100% reliable fix observed = a physical USB replug. Options to decide/test on the
   next reboot: (a) register the elevated startup task `tools\_elevated-setup.ps1` (one UAC)
   which runs `fix-wheel-hid.ps1` at boot — but its pnputil restart may not actually work;
   (b) a DTR reset over the wheel's COM port as a "software replug" (COM is now free since the
   stale Java GUIs were killed); (c) accept a manual replug after each reboot. NOT yet resolved.
2. **Fix FFB self-centering** (spring/damper + vibration): ConstantForce threw E_INVALIDARG.
   Revisit effect creation/parameters (or native PID Spring/Damper). Separate tested step.
3. **(Optional) native-only simplification:** FH4 also sees the wheel directly as a G29. If the
   user rebinds steering to the native wheel in-game, the bridge/vJoy could become optional.
   NOT done — the current vJoy-primary profile works; don't fix what isn't broken.

## Shipped artifact (2026-12-25)
- **`WheelBridge.bat`** (root, double-click) -> `bridge\WheelBridgeGUI.exe`. Steering relay +
  Deadzone/Smoothing filters. Also **auto-starts at login** (Startup-folder `WheelBridge.lnk`).
- `bridge\` = self-contained: WheelBridgeGUI.exe (+ `WheelBridgeGUI.exe.bak` = pre-retry-fix
  build) + SharpDX.dll, SharpDX.DirectInput.dll, vJoyInterfaceWrap.dll, vJoyInterface.dll +
  source (`WheelBridgeGUI.cs` / `.cs.bak`). (The console `WheelBridge.exe` fallback was removed
  in the 2026-12-31 strip; the GUI app is the shipped one.)
- One-time setup (DONE, persistent across reboots): firmware G29 spoof flashed; registry
  handshake imported to HKCU+HKLM (`emuwheel\registry\wheel_is_g29.reg`, `spoof_gameinput.reg`,
  `vjoy.reg`). FH4's custom wheel profile is saved in Steam userdata (persists).
- NOT yet shipped (deferred): FFB self-centering, automatic cold-boot HID resilience.

## Control GUI (2026-12-31, sessions 6-7 — `gui\`)
A modern **PySide6** app replacing the legacy Java wheel_control (removed in the strip). It is the
everyday tuning tool: live dashboard (steering/axes/buttons/FFB monitor), FFB gains + desktop effects
+ motor driver, calibration (encoder/pedals/load cell), 64 PC profiles + wheel EEPROM, system info.
- **Stack:** PySide6 6.12.1 + pyserial + hidapi (chosen over CustomTkinter/Tauri/Electron/Java).
- **Protocol:** `gui\serial_protocol.py` is byte-identical to the firmware's `configCDC`
  (`Arduino-FFB-wheel\brWheel_my\SerialInterface.ino`); auto-detects the COM port, reads `fw-vXXX`,
  compatible with **v220-v250** (all option letters via `FW_OPTIONS`).
- **i18n:** `gui\i18n.py` — full EN/TR dictionaries, live switch (top-bar selector + Language menu),
  choice persisted to `gui\config.json` (gitignored).
- **Icons/branding:** `gui\build_icons.py` fetches Tabler (MIT) SVGs -> `gui\assets\*.png` +
  `gui\app.ico`; user-replaceable `gui\branding.json`; AppUserModelID set for the taskbar icon.
- **UX:** menu bar + status bar + About dialog + tooltips; Dashboard is an onboarding card
  ("No wheel connected" + 3 steps) that flips to live on Connect. Window centers on screen.
- **Launch:** `gui\WheelControl.bat` runs windowed via `pythonw` (no console), installs deps on first
  run, and creates a Start-menu shortcut with the app icon. Requires Python 3.10+.
- Commits: dd68f1d (GUI), 78a149f (polish/i18n/icons), 1627164 (chrome/windowed). **Not yet
  live-tested** (wheel unplugged, FH4 not on this PC) — verified offscreen only. See SETUP-NOTES.

## Future goal: double-click installer + GitHub release (user, 2026-12-25)
User wants the whole thing packaged so friends can set it up with a double-click installer,
hosted on GitHub. **DECIDED: the repo must be FULLY SELF-CONTAINED — ship everything required
inside it; no external downloads at setup time.** Friend double-clicks one `Setup.exe`.
**DECIDED (installer form): a classic Windows install WIZARD .exe (Inno Setup recommended), NOT a
batch script — user wants it to feel like a normal app install ("otherwise it will feel sketchy").**
Inno Setup is free, scriptable, produces a Next-Next-Finish `Setup.exe`, bundles everything into one
file, declares UAC (single elevate prompt), creates Start-Menu + Startup shortcuts + an uninstaller.
Caveat to flag: an UNSIGNED installer trips Windows SmartScreen ("unknown publisher" -> friends must
click "More info > Run anyway"); removing that needs a paid code-signing cert. For a GitHub hobby
release, accept the SmartScreen click-through OR sign it — user's call.
Pieces ALREADY in place: registry handshake `.reg` files (`emuwheel\registry\`), self-contained
bridge (`bridge\` exe + 4 DLLs), firmware G29-spoof build (`build\fw-spoof` + `wheel.ps1 flash`),
vJoy 2.1.9 installed.
TO BUNDLE for true one-click: vJoy installer (~1 MB), bridge exe + 4 DLLs, the `.reg` handshakes,
the prebuilt firmware HEX, an `Install.bat` (UAC: install vJoy + Device-1 layout, import `.reg`s,
copy bridge + Startup shortcut, optional HID-autofix task), friend-facing README, firmware source.
OPEN WRINKLES + my recommendation (measured sizes):
- vJoy Device-1 layout config (vJoyConf is an admin GUI — need a scriptable/seeded way).
- Firmware flashing: arduino-cli route needs arduino-cli (43 MB) + AVR core (16.5 MB) even to
  UPLOAD a prebuilt hex (FQBN resolution). avrdude.exe is only 525 KB; avr-gcc toolchain is 154 MB
  (NOT needed — we ship a prebuilt HEX). **RECOMMENDATION: bundle the prebuilt HEX
  (`build\fw-spoof\brWheel_my.ino.hex`, 72 KB) + a minimal AVRDude-based flasher script
  (avrdude + Leonardo/CATERIN 1200-bps touch-reset config) = a few MB, fully self-contained,
  no 43 MB cli / no core.** Keep the arduino-cli route only for re-building firmware from source.
- Bundle: official vJoySetup-2.1.9.exe (~1 MB, fetch for the repo), bridge exe + 4 DLLs, the
  `.reg` handshakes, HEX + flasher, `Install.bat` (UAC: install vJoy + Device-1 layout, import
  `.reg`s, flash wheel, copy bridge + Startup shortcut, optional HID-autofix task), README, source.
NOT started — aspirational, do when the user asks.

## Tools (in `tools\`)
- `axispeek.ps1 [-Seconds N] [-Filter text]` - live DirectInput axis/button peek (wheel + any
  controller). Also identifies the sweep firmware (steering axis moving by itself).
- `vjoycaps.ps1` - reports vJoy axes/buttons/POV/FFB effects via DirectInput.
- `fix-wheel-hid.ps1 [-Force]` - self-healing HID check: restarts the wheel device node when
  the HID interface is missing/bad (needs admin; logs to `build\hid-autofix.log`).
- `fix-wheel-hid.cmd` - wrapper for the scheduled task.
- `_elevated-setup.ps1` - one-time elevated setup: registers the startup task + live test.
- `arduino-cli.exe` - firmware build/upload toolchain (AVR core + libs already installed).

## Rules and gotchas (learned the hard way)
- NEVER trust COM port numbers across reboots (observed COM5->7->8->7). Always run
  `powershell -ExecutionPolicy Bypass -File wheel.ps1 find` to detect the wheel.
- The wheel is identified by answering "V" with `fw-vXXX` (115200 8N1, DtrEnable=true).
- The legacy Java wheel_control GUI was removed (2026-12-31 strip); the shipped app is
  `bridge\WheelBridgeGUI.exe` (launched by `WheelBridge.bat`), which reads steering via DirectInput
  (not the COM port). `wheel.ps1 flash` still auto-detects the port and closes any program holding it.
- The G29 spoof makes the device enumerate under VID_046D&PID_C24F; Windows may keep ghost
  ("Unknown" status) nodes. Only PresentOnly nodes matter.
- `arduino-cli upload` may exit 1 even when avrdude verified the flash (post-flash port
  reopen trips over the re-attach firmware). Check the avrdude "verified" line, not the code.
- `vJoyConfig.exe` silently no-ops without admin. vJoy layout changes need admin vJoyConf.
- `pnputil /restart-device`, Disable/Enable-PnpDevice, scheduled-task registration: all need
  admin. This shell is NOT admin. UAC prompts are visible to the user (they canceled once).
- DirectInput scripting uses the SharpDX DLLs bundled in `emuwheel\` (`Add-Type -Path`).
  This SharpDX version: `DeviceEnumerationFlags` (not DeviceAttachFlags), `Joystick($di,$guid)`
  constructor, `DeviceObjectInstance.ObjectType` is a Guid field (use `.Aspect` to classify).
- EmuWheel Configurator binding requires REAL axis movement (>=5% of range) - that's why the
  `sweep` firmware variant exists (`USE_AXIS_SWEEP`, steering auto-sweeps; flash via
  `wheel.ps1 flash sweep`, then back to `spoof-reattach` after binding).
- Firmware variants: `wheel.ps1 flash <variant>`: joystick | gamepad | gamepad-nopedals |
  joystick-nopedals | spoof | spoof-reattach | sweep. Builds live in `build\fw-*`.
- Firmware source options live in `Arduino-FFB-wheel\brWheel_my\USBDesc.h`
  (NOT Config.h - Config.h has function definitions and breaks HID.cpp linking).
- Reflashing the same FIRMWARE_VERSION (0xFA=250) preserves EEPROM calibration.
- If USB gets wedged: the CATERIN bootloader runs ~8 s at every power-up, so recovery is
  always possible; or replug the USB cable.

## User context
- User speaks English (some messages terse/typos: "Visu" = wheel_control GUI).
- Wheel: Arduino Leonardo (original VID 2341:8036), quadrature encoder, EEPROM on.
- No pedal set wired -> USE_NO_PEDALS in builds.
- FH4 = Steam edition. User is the bench; ask them to turn/press things when needed.
