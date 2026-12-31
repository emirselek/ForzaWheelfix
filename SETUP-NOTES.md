# ForzaWheelfix - Setup & Fix Notes

> Resume aid: `AGENTS.md` (project root) is the auto-loaded quick-start for new agent
> sessions: current state, next steps, tools, rules and gotchas. This file is the detailed
> chronological log. Keep BOTH updated as work progresses.

Working dir: `C:\Users\Limonnb\Documents\AI-Projects\ForzaWheelfix` (2026-12-23 .. 2026-12-31;
now `C:\Users\Limonnb\Documents\GitHub\ForzaWheelfix` — the AI-Projects copy is gone)
Date started: 2026-12-23

## Problem

Arduino FFB wheel (ranenbg/Arduino-FFB-wheel firmware, brWheel_my) works in sim racing games
(real DirectInput FFB) but is ignored by Forza Horizon-series / arcade racing games.

## Root cause evidence

- Repo maintainer (issue #9): XInput-oriented games (e.g. Forza) do not accept plain
  DirectInput joystick devices; workaround = DInput<->XInput bridge software (EmuWheel/vJoy).
- Issue #37: maintainer suggests changing HID device usage in hid.cpp from Joystick (0x04)
  to Gamepad (0x05); user positron96 proved a descriptor change made SnowRunner detect an
  Arduino wheel (gamepad usage + axes + hat + buttons) with FFB passing through.
- Forza additionally keeps a per-model wheel whitelist (VID/PID/product identity); a usage
  change alone may not be enough for Forza - test empirically, EmuWheel bridge as fallback.

## Hardware identified (measured)

- Wheel board: **Arduino Leonardo** (USB VID_2341&PID_8036, product "Arduino Leonardo")
- Ports: COM5 = CDC config serial (MI_00); HID game controller = MI_02
- Installed firmware (queried over COM5, command "V"): **fw-v250** plain
  (= quadrature encoder, EEPROM on, no extra options) - matches master defaults
- Serial gotcha: .NET SerialPort must set **DtrEnable = $true** or the wheel never answers
- FIRMWARE_VERSION in source = 0xFA = 250 decimal -> flashing same-version build
  **preserves EEPROM settings/calibration** (Config.ino only resets on version change)

## Toolchain (verified working)

- arduino-cli 1.6.1: `tools\arduino-cli.exe` (SHA256 verified vs GitHub release digest, Defender clean)
- AVR core 1.6.21 installed; README modified-core procedure applied
  (`%LOCALAPPDATA%\Arduino15\packages\arduino\hardware\avr\1.6.21\cores\arduino` = repo core
  + IPAddress/new files copied back from `arduino_org`; original kept as `arduino_org`)
- Libraries copied to `%USERPROFILE%\Documents\Arduino\libraries`
- Compile flag note: CLI 1.6.x uses `--fqbn` (NOT `--board`); `upload` has NO `--build-property`
  - stage the hex and use `upload --input-dir`
- Leonardo upload works via arduino-cli's automatic 1200bps touch reset (CATERIN bootloader found)

## Firmware change: USE_GAMEPAD_USAGE (arcade compat layer)

- Option lives in `Arduino-FFB-wheel\brWheel_my\USBDesc.h` (NOT Config.h - Config.h contains
  function definitions (`update`, `calcTOP`) and cannot be included from HID.cpp; that caused
  multiple-definition link errors. Keep it that way.)
- HID.cpp: descriptor usage byte is now conditional:
  `#ifdef USE_GAMEPAD_USAGE -> 0x09, 0x05 (Gamepad) #else -> 0x09, 0x04 (Joystick)`
- Verified: both builds 25748 bytes (89% flash); hex diff = exactly ONE byte (04 -> 05)

## Build artifacts

- `build\fw-joystick\brWheel_my.ino.hex`  - stock behavior (sim-racing fallback)
- `build\fw-gamepad\brWheel_my.ino.hex`   - arcade compat (usage 0x05)  **<- flashed 2026-12-23**
- Rebuild gamepad variant:
  `tools\arduino-cli.exe compile --fqbn arduino:avr:leonardo --build-property "compiler.c.extra_flags=-DUSE_GAMEPAD_USAGE" --build-property "compiler.cpp.extra_flags=-DUSE_GAMEPAD_USAGE" Arduino-FFB-wheel\brWheel_my`
  (or uncomment USE_GAMEPAD_USAGE in USBDesc.h and plain-compile)

## Reflash commands

- Flash gamepad build: stage hex in a clean dir, then
  `tools\arduino-cli.exe upload -p COM5 --fqbn arduino:avr:leonardo --input-dir <dir> --verify`
- Flash joystick fallback: same with `build\fw-joystick` hex staged
- Query firmware version: open COM5 115200 8N1, **DtrEnable=true**, send "V" -> expect "fw-v250"
- If X-axis calibration looks wrong after descriptor changes: reset device calibration with
  DXtweak2 (in `Arduino-FFB-wheel\FFB_misc_programs`)

## GUI (Arduino FFB gui / wheel_control)

- Repo: ranenbg/Arduino-FFB-gui, release v2.6.6rev2
- `gui\wheel_control.exe` (SHA256 bc6ec49ca410af46281d828c73e180f58365941ad92a4ada346e9557d3ad377c
  verified, Defender clean); Processing export with bundled JRE; launched 2026-12-23

## Test plan (user is the bench)

1. joy.cpl: wheel listed, axes move, buttons work
2. Regression: sim racing game must still work (flash joystick fallback if broken)
3. Arcade/Forza game: check detection now
4. If Forza still ignores it -> EmuWheel + vJoy bridge (community-proven for FH5; maintainer-endorsed)
5. Later: runtime auto-switch layer (serial command + USB re-enumeration + host game watcher)
   so mode flips automatically per game - only needed if 0x05 breaks sim games

## Open questions for user

- Which games exactly (FH4/FH5/FH6, others) and Steam vs Microsoft Store edition?
- "Doesn't work" = not detected at all, or detected without steering/FFB?

## FH4 mechanics (measured 2026-12-23 from Steam install: media\inputmappingprofiles.zip)

- Two mapping systems in the profiles zip:
  - RawGameControllerInputMappingProfile per model, keyed by PrimaryDeviceVidPid/FFBDeviceVidPid
    (e.g. LogitechG29 = 0x046dc24f). The Default profile is an EMPTY placeholder (VidPid
    0xffffffff, zero bindings) - unmatched devices get no mappings from this system.
  - Legacy DInput WheelProfile: DefaultWheelMappingProfile.xml carries WheelVidPid=16777215
    (wildcard) with GAS/BRAKE/CLUTCH/STEERING mapped from "Set up USB game controllers" (joy.cpl)
    indices; comment says anything unmapped is treated as normal controller input.
- CustomWheelMappingProfile1-5 and CustomRawGameControllerProfile1-5 = user-creatable in-game layouts.
- Implication: if FH4 lists the wheel at all (wheel device OR controller/gamepad category after the
  usage 0x05 change), custom in-game binding may work without firmware tricks. If enumeration
  ignores it entirely -> product-identity spoof or EmuWheel/vJoy bridge.
- User testing FH4 (Steam edition, appid 1293830) 2026-12-23 with gamepad-usage firmware flashed.
- Extracted reference profiles for study: %TEMP%\opencode\fh4profiles\

## USE_NO_PEDALS (added 2026-12-23, user reports garbage pedal values - pedal set not wired)

- Floating analog pins (accel/brake/clutch/hbrake) read noise -> games see phantom pedal input.
- Option in USBDesc.h: //#define USE_NO_PEDALS ; zeroing block in brWheel_my.ino right after
  "#endif // end of lc" (common convergence point, before AUTOCALIB and SendInputReport).
- Build artifacts (gamepad-usage + nopedals = primary; joystick + nopedals = full fallback):
  - build\fw-gamepad-nopedals\brWheel_my.ino.hex
  - build\fw-joystick-nopedals\brWheel_my.ino.hex
- Steering/FFB unaffected; reports stay stable "released".

## G29 identity spoof (2026-12-23) - CURRENT FLASHED BUILD

- FH4 result with gamepad-usage build: wheel NOT detected (user test). FH4 keys wheels by
  VidPid (RawGameController profiles); unknown devices get an empty default profile.
- Fix: firmware flashed with build.vid=0x046D / build.pid=0xC24F (G29 identity from FH4's
  DefaultRawGameControllerMappingProfileLogitechG29.xml), joystick usage (0x04) + USE_NO_PEDALS.
  Built via: --build-property "build.vid=0x046D" --build-property "build.pid=0xC24F"
  (+ compiler extra_flags -DUSE_NO_PEDALS). Zero code cost: 25650 bytes.
- Device now enumerates as USB\VID_046D&PID_C24F, COM port moved COM5 -> COM7 (auto-found by
  wheel.ps1). Product string still "Arduino Leonardo".
- wheel.ps1 variants: joystick | gamepad | gamepad-nopedals | joystick-nopedals | spoof
- User test pending: restart FH4, check wheel detection, steering, FFB.
- FFB caveat: FH4 may send G29-style effect packets; brWheel parses its own format - if FFB is
  absent/wrong, next levers: product-string spoof or EmuWheel/vJoy bridge.

## Session 2 (2026-12-23, after reboot) - EmuWheel/vJoy bridge route, direct-spoof route parked

### Why the bridge
FH4 does not accept the wheel even spoofed as G29 (RawGameController profiles keyed by
VidPid match, but the DInput report set / product identity does not satisfy it). EmuWheel
(DInput -> vJoy feeder with FFB redirect) is the community-proven path: Forza sees ONE
virtual wheel (vJoy) with correct FFB, fed from our real wheel.

### Windows-side wheel identity (already done in session 1/2, persisted)
- OEM key HKLM+HKCU \...\MediaProperties\PrivateProperties\Joystick\OEM\VID_046D&PID_C24F:
  OEMName = "BRWheel Joystick" (this is what joy.cpl/DInput show - NOT the USB product string),
  OEMData = 03 00 80 11 18 00 00 00, plus OEMForceFeedback\Effects with 11 DInput effect GUIDs.
- GameInput RacingWheel declaration imported: HKLM \SYSTEM\CurrentControlSet\Control\GameInput\
  Devices\1234BEAD00010004 (vJoy VID_1234/PID_BEAD): Description "Forza EmuWheel",
  RacingWheel MaxWheelAngle=450, axis/button labels. This is what lets Forza treat vJoy as a
  wheel rather than an unknown joystick. Source: emuwheel\registry\vjoy.reg (imported already).

### vJoy
- Driver 2.1.9 installed (C:\Program Files\vJoy). Device 1 present (ROOT\HIDCLASS\0000),
  DirectInput-visible, FFB effects exposed (12 effects measured via tools\vjoycaps.ps1).
- Required by EmuWheel: 8 axes, 128 buttons, 1 hat (4-direction), all FFB effects.
  vJoyConfig.exe CANNOT change config without admin (silently no-ops); use vJoyConf.exe (admin).
- vJoy axes sit at fixed values when no feeder runs - that is normal, not a fault.

### EmuWheel (emuwheel\)
- Forza EmuWheel v1.3.2 (bridge + Hush muter), Configurator 1.3.1.0. Setup guide:
  https://forzatools.weebly.com/forza-emuwheel-setup-guide.html
- Configurator v1.3.2.1 from github.com/EmuWheel-RE/Configurator is a signed bugfix drop-in
  (5% axis movement required before binding; fixes noisy-device binding bugs).
- configuration.json schema (from decompiled source):
  List<Controller> { ProductGuid, InstanceGuid, InstanceName, ProductName,
  Axes: [{Id: Steering|Throttle|Brake|Clutch|Handbrake, AxisIndex (X=0..Sliders1=7),
  Inverted (0/1/-1 gamepad-hb), Deadzone 0..1}],
  Buttons: [{Id: XboxView|XboxMenu|XBoxA..|PreviousGear|NextGear|ForwardGear1-7|Button27..32,
  Index}], DPad: {Index}, FFBParameters { Const {Magnitude, MaximumForce, MinimumForce,
  FilterThreshold, MinimumCoefficient}, Sine {Magnitude, Frequency, MaximumForce,
  MinimumForce, Phase 0.375 def, EngineVibrations{Frequency, Strength 0.03}, 
  GearShiftVibrations{Frequency, Strength 0.1}}, Spring {Coefficient, Saturation},
  Damper {Coefficient, Saturation} } }
- vJoy's ProductGuid = bead1234-0000-0000-0000-504944564944 (excluded from Configurator list).
- Binding needs real axis movement (BindDetection waits for buffered data changes) - hence
  fw-sweep build (USE_AXIS_SWEEP: X axis auto-sweeps mid +-2000*8 over ~16 s) for headless binds.
- Flow: vJoyConf (admin) -> reboot -> Configurator (bind + Save) -> Hush Mute ->
  Forza EmuWheel Start -> game.

### Wheel HID quirk (IMPORTANT)
- After a cold boot / reboot the wheel's HID game-controller interface often does NOT
  enumerate (only the CDC serial port appears; PnP shows MI_02 children as "Unknown").
  Replugging the wheel's USB cable fixes it immediately. Restarting the device via PnP
  (Disable/Enable-PnpDevice) also works but needs admin.
- COM port number is not stable across reboots (COM5 -> COM7 -> COM8 -> COM7 observed).
  wheel.ps1 auto-detects; gui\data\COM_cfg.txt must be updated after reboots (wheel.ps1 gui).

### Live measurement notes
- Steering axis maps to DInput X (index 0). Hat = PointOfView, 4 directions. Pedals read 0
  when USE_NO_PEDALS (no pedal set wired).
- fw-sweep identified live by tools\axispeek.ps1: X climbing ~504 counts/250 ms sample,
  wrap at 65535 -> sweep confirmed. The plain spoof build holds X steady.
- tools\axispeek.ps1 = live DInput axis/button peek (wheel + any game controller).
- tools\vjoycaps.ps1 = vJoy axis/button/POV/FFB capability report.

### Cold-boot HID fix: USE_USB_REATTACH (firmware software replug)
- Symptom: after a Windows reboot the wheel often enumerates ONLY the CDC serial interface;
  the HID game-controller interface (MI_02) stays "Unknown" until the USB cable is replugged.
- Fix (flashed 2026-12-23): firmware performs a software replug in setup() - waits 4 s,
  detaches USB (UDCON=1), 250 ms, USBDevice.attach(), waits 4 s - before CDC init.
  Option lives in USBDesc.h (USE_USB_REATTACH + USB_REATTACH_DELAY_MS).
- Build: wheel.ps1 flash spoof-reattach (build\fw-spoof-reattach; same flags as spoof plus
  -DUSE_USB_REATTACH). arduino-cli exits 1 after upload even though avrdude verifies OK -
  its post-flash port reopen trips over the re-attach cycle; the flash itself is valid.
- Verification pending: needs one Windows reboot; after reboot HID interface should be
  present WITHOUT replug.
- Alternative (if the firmware fix doesn't hold): scheduled task "ForzaWheelfix Wheel HID
  Autofix" running tools\fix-wheel-hid.ps1 elevated at startup (restarts the device node).
  Setup script: tools\_elevated-setup.ps1 (needs one UAC approval).

### Current bench state (end of session 2)
- Flashed: fw-spoof (plain spoof, no sweep). FH4 running once (Steam appid 1293830,
  C:\Program Files (x86)\Steam\steamapps\common\ForzaHorizon4; `steam://rungameid` didn't
  fire reliably - direct exe launch works with Steam running).
- Wheel HID interface missing until replug (see quirk above).
- Pending: replug wheel; admin vJoyConf config (8 axes/128 btn/1 hat/FFB all); Configurator
  bind + save; Hush mute; EmuWheel start; FH4 wheel test.

## Session 3 (2026-12-25) - Reboot test done; cold-boot HID miss confirmed; replug works

### Reboot test result
- Windows was restarted 2026-12-25 11:14. After it came back the wheel enumerated SERIAL-ONLY:
  composite node `USB\VID_046D&PID_C24F\7&335E83F1&0&3` present as "USB Serial Device (COM8)",
  but MI_00/MI_02 children were ghosts (Present=False). DirectInput saw NO wheel controller
  (only vJoy + Logitech F310 gamepad PID_C21D). => the USE_USB_REATTACH fix did NOT survive
  the restart.
- Verified the re-attach build is correct: build\fw-spoof-reattach\build.options.json carries
  `-DUSE_NO_PEDALS -DUSE_USB_REATTACH`; compiled brWheel_my.ino.cpp contains the re-attach code;
  hex flashed+verified 2026-12-23 11:42. So the fix is on the chip but ineffective across restart.

### Replug test result (user did it)
- User unplugged + replugged the wheel USB. Immediately: composite "USB Composite Device" OK,
  MI_00 serial OK (COM7 - renumbered from COM8), MI_02 "HID-compliant game controller" OK.
  DirectInput now lists "BRWheel Joystick" (OEM name for VID_046D&PID_C24F) + vJoy + F310.
  wheel_control GUI works again. => hardware + firmware + HID descriptor are all healthy;
  a full power-cycle (replug) reliably brings the HID interface up.

### Diagnosis / open question
- A physical replug = full VBUS power-cycle + fresh enumeration => works.
- A Windows restart may NOT power-cycle the Arduino (USB VBUS often stays on), so the
  setup()-time re-attach never re-runs; OR the restart re-enumerates but only binds serial.
  UNRESOLVED: need to observe a reboot (does COM/HID come up without replug?).
- Tools added: tools\hid-watch.ps1 (watches the HID interface appear after a replug).
- COM renumbers on replug (COM8->COM7 observed). wheel.ps1 / Wheel-GUI.bat auto-detect, so OK.

### Bench state (end of session 3)
- Wheel healthy RIGHT NOW (replugged): HID + serial OK, DirectInput "BRWheel Joystick", GUI up.
- Next: make it survive reboots automatically (firmware re-attach route vs elevated startup task),
  then proceed to EmuWheel/vJoy bridge + FH4 test.

## Session 4 (2026-12-25) - FH4 VERIFIED WORKING; OEMData handshake; simplify + reliability

### Root cause (final, confirmed)
FH4/Forza ignore a device unless Windows presents it as a **wheel** at the joystick level.
The decisive bit is **0x40 (JOY_HWS_ISCARCTRL) inside the device's OEMData registry value**.
The bare G29 VID/PID spoof failed earlier because the device never carried the 0x40 wheel flag.
Matches the community trick (EmuWheel `vjoy_is_car_controller.reg`, LeadMagnet Steam guide,
JoystickGremlin #471).

### Handshake applied (emuwheel\registry\wheel_is_g29.reg, elevated import exit 0, HKCU + HKLM)
- Wheel spoof VID_046D&PID_C24F: OEMName="Logitech G HUB G29 Driving Force Racing Wheel USB",
  OEMData=43 00 08 10 19 00 00 00 (real G29 bytes, 0x40 flag).
- vJoy VID_1234&PID_BEAD: OEMData=43 00 88 01 FE 00 00 00 (EmuWheel value, 0x40 flag).
- GameInput RacingWheel declaration for the spoof populated (emuwheel\registry\spoof_gameinput.reg;
  it was empty before). vJoy's 1234BEAD00010004 was already fully populated.

### Re-enumeration (only the wheel picked it up)
OEMData is read only at enumeration. Programmatic re-enumeration ALL blocked this session:
pnputil /restart-device -> exit 3010 "reboot needed" (arrival times did not change);
Disable/Enable-PnpDevice -> "Generic failure"; sc stop vjoy -> 1052 (driver refuses to stop).
A physical USB replug worked: wheel re-enumerated fresh 13:53:37, and DirectInput then named it
"Logitech G HUB G29 Driving Force Racing Wheel USB" (was "BRWheel Joystick"). Handshake live.
vJoy's HID node did NOT re-enumerate (needs a reboot) - but FH4 does not need vJoy's OEMData.

### FH4 verification (user, ~13:56) - PASS
User launched FH4; steering works. From Steam userdata
(C:\Program Files (x86)\Steam\userdata\403438617\1293830\remote\InputTranslationManager_Profiles.Profiles,
written 13:56:50), the user's CustomWheelProfile_1:
- PrimaryDeviceVidPid=305446573 (0x1234:BEAD = vJoy), FFBDeviceVidPid=vJoy.
- 103 bindings reference 74302031 (0x046D:C24F = the native G29 spoof); vJoy referenced only 3x.
- Steering action (Key=2): vJoy X IsPrimary=1, wheel X IsPrimary=0 (secondary).
=> FH4 sees BOTH devices as wheels; steering routes through vJoy (bridge-fed), wheel is secondary.
=> **The bridge is load-bearing** - keep it running whenever this profile is used.

### Simplification + cleanup (this session)
- Bridge reliability fix: WheelBridgeGUI.cs wheel-search loop changed from a 15-attempt bounded
  loop to an INFINITE retry (while running). At boot the wheel can appear late (HID autofix +
  enumeration); the old build silently gave up after 15 s. Recompiled (csc .NET 4), smoke test
  PASS (vJoy FREE->BUSY, wheel found as G29, relay running). Backups: WheelBridgeGUI.exe.bak/.cs.bak.
- Bridge auto-start at login: Startup-folder shortcut WheelBridge.lnk -> bridge\WheelBridgeGUI.exe
  (WorkingDirectory=bridge). Non-elevated, easy to remove.
- Deleted: tools\_wheel-trick-enumerate{,2,3,4,5}.ps1 (failed experiments), build\wheel-trick.log,
  build\build1-7.log, build\flash-gamepad (stale staging), emuwheel dead binaries
  (Configurator.exe, Forza EmuWheel.exe, Hush.exe, Newtonsoft.Json.dll, configuration.json).
- Kept in emuwheel\: registry\ (the handshake .reg files) + SharpDX.dll, SharpDX.DirectInput.dll,
  vJoyInterface.dll, vJoyInterfaceWrap.dll (tools\axispeek/vjoycaps/bridge-test load these).
- Killed two stale Java wheel_control GUIs (PIDs 5564, 6528) - freed COM7.

### Open (next reboot)
- Cold-boot HID miss: weakest link. pnputil restart blocked; reliable fix = physical replug.
  Decide between the startup task (tools\_elevated-setup.ps1, one UAC; its pnputil restart may not
  work), a DTR-reset "software replug" (COM now free), or a manual replug.
- FFB self-centering: ConstantForce E_INVALIDARG; separate tested step (native Spring 242/Damper 243).

## Session 5 (2026-12-25) - vJoy stripped (native-wheel steering) + pedals fixed

### vJoy strip (native-wheel-primary steering)
- User's gut: vJoy not required. Analysis confirmed: in CustomWheelProfile_1, vJoy (0x1234:BEAD)
  is referenced only 3x (PrimaryDeviceVidPid, FFBDeviceVidPid, 1 steering binding); the native
  wheel (0x046D:C24F) carries 103 bindings + a healthy steering axis. So vJoy was load-bearing
  only for the "primary steering" marker, not functionally unique.
- Strip (reversible, backups in revert-vjoy\):
  1. FH4 profile edited (InputTranslationManager_Profiles.Profiles): native wheel made
     PrimaryDeviceVidPid + FFBDeviceVidPid; wheel steering axis IsPrimary 0->1, vJoy steering
     IsPrimary 1->0. XML re-validated (20 profiles intact). Profile backed up (.bak) + cloud cache.
  2. vJoy service stopped + Disabled. NOTE: Stop-Service is REJECTED by vJoy (error 1052); had to
     disable via an elevated (UAC) run. vJoy HID node now shows Status=Error (non-functional).
  3. Bridge auto-start shortcut (Startup\WheelBridge.lnk) removed.
- Steam cloud: profile is cloud-synced (remotecache.vdf sha/size); local edit made newer so Steam
  uploads it on launch. Revert = revert-vjoy\restore-vjoy.bat (restores profile .bak + re-enables
  vJoy + auto-start). UNTESTED in FH4 at commit time; user to validate.

### Pedals fixed
- Problem: pedals wired but not responding. Cause: flashed spoof firmware was built with
  -DUSE_NO_PEDALS (added 12-23 when no pedal set was wired; zeroing block forces accel/brake/
  clutch/hbrake to 0 every cycle). So pedals never reached DirectInput (Sliders/axes read 0).
- Fix: built new variant spoof-pedals = same G29 spoof (build.vid=0x046D, build.pid=0xC24F via
  platform.txt build.usb_flags -> -DUSB_VID/-DUSB_PID) + joystick usage, but WITHOUT
  -DUSE_NO_PEDALS. Compiled 25748 bytes (vs 25650 nopedals) -> build\fw-spoof-pedals.
- Flashed via wheel.ps1 flash spoof-pedals (added to variant map). CATERIN programmer, Flash OK,
  wheel re-enumerated COM7 fw-v250. GUI (javaw PID 9104) auto-closed to free COM.
- User confirmed: pedals respond ("it is fixed").
- Note: a prior AI agent had "changed something" re: pedals (unclear what); source was git-clean
  so built fresh from committed source. EEPROM calibration preserved across same-version reflash.

## Session 6 (2026-12-31) - Modern PySide6 GUI (replaces the legacy Java wheel_control)

### Why
- The legacy Java `wheel_control` GUI was removed in the strip (commit 3b6968f). The user asked for
  a polished, end-user-friendly replacement: every legacy function preserved, compatible with all
  firmware variants, no branding, Turkish language support, and assets found online (not hand-drawn).

### Tech stack (compared, then chosen)
- **PySide6 6.12.1** (+ QtCharts) + `pyserial` + `hidapi`. Chosen over CustomTkinter (limited
  styling/charts), Tauri/Electron (heavy, needs Node/Rust toolchain), and staying on Java (dated).
- i18n via a dictionary module (not Qt .ts/.qm) - simpler to maintain, no extra toolchain.

### What was built (`gui/`, commit dd68f1d)
- `serial_protocol.py` - byte-identical RS232 config protocol matching the firmware's `configCDC`
  (`Arduino-FFB-wheel/brWheel_my/SerialInterface.ino`): 115200 8N1, DTR asserted. Settings read,
  firmware read (`V` -> `fw-vXXX`), FFB gains (per-field `S` letters), PWM mode, EEPROM save,
  calibration (CPR / recenter / Z-index / encoder / pedals / load cell), profiles. Auto-detects the
  wheel COM port (never trusts a fixed number); `FW_OPTIONS` maps option letters for fw-v220..v250.
- `hid_monitor.py` - live HID monitoring via hidapi (axes / buttons / hat), separate from serial.
- `theme.py` - dark QSS theme; single cool-blue accent; palette + axis colours as constants.
- `widgets.py` - custom-drawn widgets: WheelDisplay (steering + FFB vector), AxisBar, ButtonGrid,
  FfbMonitor (live graph), StatusPill, EncoderStateDot.
- `main_window.py` - QMainWindow: live dashboard, Force-Feedback tuning, Calibration, Profiles,
  System tabs; serial worker thread + polling; live HID updates.
- `WheelControl.bat` + `requirements.txt` - double-click launcher + deps.
- PySide6 gotchas fixed en route: `QPen(capRound=...)` invalid -> `_round_pen()` helper; offscreen
  `render()` needs a QPaintDevice (not QPainter); app exits 0 (the "crash" was only the `grab()`
  screenshot helper). Verified via offscreen render (`QT_QPA_PLATFORM=offscreen`): layout / wheel /
  axis bars / buttons / FFB graph all draw. Text shows as boxes offscreen (no Segoe UI there) -
  renders correctly on the real desktop.

## Session 7 (2026-12-31) - Polish to a "legit shipped app" + i18n + windowed launch

### Icons & branding (commits 78a149f, then chrome in 1627164)
- `build_icons.py` - downloads **Tabler Icons** (MIT) outline SVGs from GitHub raw
  (`raw.githubusercontent.com/tabler/tabler-icons/main/icons/outline/*.svg`), recolours, renders UI
  PNGs to `gui/assets/` + a multi-size `gui/app.ico` (accent tile + white steering wheel) via Pillow.
  (Iconify CDN was unreliable: colon form 404s, slash form rate-limits - GitHub raw is the source.)
- App icon set everywhere: window/taskbar icon (`setWindowIcon` + `app.ico`), top-bar logo, icons on
  all 5 tabs and on action buttons (Connect/Apply/Save/EEPROM/Defaults/Recenter/Refresh).
- **AppUserModelID** (`ForzaWheelfix.WheelControl`) set at startup so Windows shows the right taskbar
  icon and groups the window correctly.
- User-replaceable branding via `gui/branding.json` (name / sub / logo); empty -> i18n defaults.

### English / Turkish localisation
- `gui/i18n.py` - complete EN + TR dictionaries (every label, tab, button, message, log line), the
  active language persisted to `gui/config.json` (gitignored), and a `changed` signal. A language
  selector in the top bar + a Language menu **rebuild the whole UI live** (no restart). Verified
  EN -> TR -> EN switches every string, including Turkish tabs (Gosterge Paneli, Kayit Geri
  Besleme, Kalibrasyon, Profiller, Sistem) and menus (Dosya / Gorunum / Dil / Yardim).

### "Legit app" chrome (commit 1627164)
- **Menu bar** (File / View / Language / Help) with icons, localised, rebuilt on language change.
- **Status bar** (connection state + firmware + version). Fixed a rebuild bug: `QStatusBar` has no
  `clear()` - removed widgets explicitly instead.
- **Onboarding / empty state**: the Dashboard is a `QStackedWidget` - index 0 shows a friendly
  centered card (logo + "No wheel connected" + explanation + 3 numbered steps) when nothing is
  connected; index 1 is the live dashboard, switched on Connect. Fixed a double-layout bug that
  orphaned the card (two `QVBoxLayout(page)` on one widget - the second replaced the first).
- **About dialog** (version 2.7.0, copyright, protocol compatibility v220-v250).
- **Tooltips** on connect / rescan / language / apply / save / defaults.
- Window centers on screen; title set and kept in sync on language change.

### No console window behind the app
- `WheelControl.bat` rewritten: resolves `pythonw` (preferred) or `python` **once**, launches the app
  windowed via `pythonw` (zero console), silently installs missing deps on first run, and creates a
  Start-menu shortcut carrying `app.ico`. Verified: the app runs as `pythonw` with no attached
  console (the stray cmd/conhost windows in the taskbar were other processes, not the app).

### State at end of session
- All GUI work committed + pushed to `main` (dd68f1d, 78a149f, 1627164). `git status` clean.
- Wheel was unplugged and FH4 is not on this PC -> the GUI is design/verified-offscreen only; no
  live flash or in-game test this session. The onboarding flow is the intended seamless UX.
- Deferred (aspirational): the double-click Inno Setup installer bundling GUI + vJoy + registry
  handshake + firmware HEX + flasher (see "Future goal" in AGENTS.md).
