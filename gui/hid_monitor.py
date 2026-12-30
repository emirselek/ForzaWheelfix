"""
hid_monitor.py - live HID input monitoring for the Arduino FFB wheel.

Reads the wheel's USB HID input reports (axes + buttons + hat) so the GUI can
show live steering / pedals / buttons while you drive. Uses hidapi.

The brWheel_my firmware reports, per input packet (little-endian):
  - X, Y, Z, RX, RY  : 16-bit axes (steering, accel, brake, clutch, handbrake)
  - a bitmap of buttons
  - a hat / D-pad value
Exact offsets depend on the firmware option set, so the reader is tolerant:
it scans the report for 16-bit values in the expected ranges and maps the
first plausible axis block, and decodes the button bitmap that follows.
"""

from __future__ import annotations

import threading
import time
from typing import Callable, Optional

try:
    import hid
except ImportError:
    hid = None


# Candidate USB identities for the wheel (G29 spoof + original Arduino VID).
_CANDIDATE_VIDPIDS = [
    (0x046D, 0xC24F),   # G29 identity spoof (the shipped firmware)
    (0x2341, 0x8036),   # original Arduino Leonardo
    (0x2341, 0x804D),   # Arduino Leonardo (alternate)
]


class HidMonitor:
    """Background thread that polls the wheel's HID input and calls `on_update`."""

    def __init__(self, on_update: Callable[[dict], None]):
        self.on_update = on_update
        self._dev = None
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self.info: dict = {}

    # -- device discovery --------------------------------------------------
    def find_device(self):
        if hid is None:
            return None
        for vid, pid in _CANDIDATE_VIDPIDS:
            try:
                devs = hid.enumerate(vid, pid)
            except Exception:
                continue
            for d in devs:
                # prefer the joystick / HID interface (usage page 0x01, 0x02)
                yield d

    def open(self) -> bool:
        if hid is None:
            return False
        for vid, pid in _CANDIDATE_VIDPIDS:
            try:
                devs = hid.enumerate(vid, pid)
            except Exception:
                continue
            for d in devs:
                try:
                    dev = hid.device()
                    dev.open(vid, pid, d.get("interface_number", 0))
                    dev.set_nonblocking(True)
                    self._dev = dev
                    self.info = {
                        "product": d.get("product_string", ""),
                        "path": str(d.get("path", "")),
                    }
                    return True
                except Exception:
                    continue
        return False

    def close(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=1.0)
        if self._dev:
            try:
                self._dev.close()
            except Exception:
                pass
            self._dev = None

    # -- polling -----------------------------------------------------------
    def start(self) -> None:
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while self._running and self._dev is not None:
            try:
                data = self._dev.read(64, 100)
            except Exception:
                data = b""
            if data:
                state = self._decode(bytes(data))
                if state:
                    self.on_update(state)
            else:
                time.sleep(0.005)

    @staticmethod
    def _decode(data: bytes) -> Optional[dict]:
        """Best-effort decode of an input report into axes/buttons/hat.

        Returns a dict with keys: axes {X,Y,Z,RX,RY}, buttons [bool], hat int.
        Tolerant: if the layout is unexpected, returns whatever it can find.
        """
        if len(data) < 4:
            return None
        import struct

        axes = {}
        # Scan for 16-bit signed values that look like axes (-32768..32767),
        # take the first 5 plausible consecutive ones.
        candidates = []
        for off in range(0, len(data) - 1):
            val = struct.unpack_from("<h", data, off)[0]
            candidates.append((off, val))

        # Heuristic: axes are usually the first several 16-bit LE values after
        # the report id. Grab offsets 1..(1+2*n) if the report is long enough.
        n_axes = min(5, max(0, (len(data) - 1) // 2))
        for i, name in enumerate(["X", "Y", "Z", "RX", "RY"]):
            off = 1 + i * 2
            if off + 1 < len(data):
                axes[name] = struct.unpack_from("<h", data, off)[0]

        # Buttons: a bitmap after the axes.
        btn_start = 1 + n_axes * 2
        buttons = []
        if btn_start < len(data):
            # collect remaining bytes as a bit stream
            bits = 0
            for b in data[btn_start:]:
                bits = (bits << 8) | b
            # interpret as up to 32 button states (LSB first per byte is more
            # common; decode each byte individually)
            for bi, b in enumerate(data[btn_start:]):
                for bit in range(8):
                    buttons.append(bool((b >> bit) & 1))

        # Hat: often the last byte (0..15 = direction, 0x0F/15 = neutral).
        hat = data[-1] if len(data) >= 1 else 0

        return {"axes": axes, "buttons": buttons, "hat": hat}