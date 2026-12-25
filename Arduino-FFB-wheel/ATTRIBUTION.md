# Firmware attribution

The firmware under this directory is based on **ranenbg/Arduino-FFB-wheel**
(https://github.com/ranenbg/Arduino-FFB-wheel), vendored here so this repo is self-contained.

Local modifications made for the Forza wheel fix (the four files below differ from upstream):
- `brWheel_my/USBDesc.h`   — G29 VID/PID spoof options (build.vid/build.pid), USE_NO_PEDALS,
                             USE_USB_REATTACH, USE_AXIS_SWEEP, gamepad-usage option.
- `brWheel_my/HID.cpp`     — HID descriptor usage byte handling.
- `brWheel_my/USBCore.cpp` — USB core tweaks for the spoof.
- `brWheel_my/brWheel_my.ino` — pedal-zeroing / re-attach hooks.

The upstream repository's own history was removed when vendoring (its `.git`); re-clone upstream
if you need the original history. The bulky wiring-diagram images (`brWheel_my/wirings/`) are
excluded from this repo via `.gitignore` — view them on the upstream GitHub repo.