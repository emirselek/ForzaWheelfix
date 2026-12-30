"""
serial_protocol.py - RS232 configuration protocol for the Arduino FFB wheel.

Mirrors the firmware's configCDC() handler in brWheel_my/SerialInterface.ino,
byte-for-byte, so every firmware variant (fw-v220 .. fw-v250 and the option
letters a/b/c/d/e/f/g/h/i/k/l/m/n/p/r/s/t/u/w/x/z) stays compatible.

Transport: virtual COM port, 115200 baud, 8N1, DTR asserted.
Framing:   one uppercase command char per line; most take a sub-command char
           and/or an integer argument; the firmware replies on a line.
The protocol is synchronous: send a command, wait for the reply (timeout).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Callable, Optional

import serial  # pyserial


# Firmware option letters reported by the 'V' command (after "fw-vNNN").
# Each maps to the firmware #define that enables it (see SerialInterface.ino).
FW_OPTIONS = {
    "a": ("Autocalibration", "USE_AUTOCALIB"),
    "b": ("Two FFB axes", "USE_TWOFFBAXIS"),
    "c": ("Center button", "USE_CENTERBTN"),
    "d": ("No optical encoder", "!USE_QUADRATURE_ENCODER"),
    "w": ("AS5600 magnetic encoder", "USE_AS5600"),
    "u": ("TCA9548 i2C multiplexer", "USE_TCA9548"),
    "h": ("Hat switch (D-pad)", "USE_HATSWITCH"),
    "s": ("ADS1015 external ADC", "USE_ADS1015"),
    "i": ("Input averaging", "AVG_INPUTS"),
    "t": ("Button matrix", "USE_BTNMATRIX"),
    "f": ("XY analog shifter", "USE_XY_SHIFTER"),
    "e": ("Extra buttons", "USE_EXTRABTN"),
    "k": ("Split axis (A0 pot)", "USE_SPLITAXIS"),
    "x": ("Analog FFB axis", "USE_ANALOGFFBAXIS"),
    "n": ("External button box (Nano)", "USE_SHIFT_REGISTER"),
    "r": ("SN74ALS166 shift register", "USE_SN74ALS166N"),
    "l": ("Load cell", "USE_LOAD_CELL"),
    "g": ("MCP4725 DAC", "USE_MCP4725"),
    "p": ("No EEPROM", "!USE_EEPROM"),
    "m": ("ProMicro board", "USE_PROMICRO"),
}

# Order of the 12 FFB gain sliders, matching the 'U' read-out and 'F?' setters.
FFB_FIELDS = [
    ("rotation", "Rotation", "deg", 30, 1800),
    ("general", "General gain", "%", 0, 100),
    ("damper", "Damper gain", "%", 0, 100),
    ("friction", "Friction gain", "%", 0, 100),
    ("constant", "Constant gain", "%", 0, 100),
    ("periodic", "Periodic gain", "%", 0, 100),
    ("spring", "Spring gain", "%", 0, 100),
    ("inertia", "Inertia gain", "%", 0, 100),
    ("center", "Centering gain", "%", 0, 100),
    ("stop", "Stop gain", "%", 0, 100),
    ("mintorque", "Min torque PWM", "%", 0, 100),
    ("balance", "FFB balance L/R", "", -127, 127),
]

# 'F?' sub-command letter for each FFB gain (SerialInterface.ino case 'F').
FFB_SET_LETTER = {
    "general": "G", "constant": "C", "damper": "D", "friction": "F",
    "periodic": "S", "spring": "M", "inertia": "I", "center": "A",
    "stop": "B", "mintorque": "J",
}


@dataclass
class WheelSettings:
    """Decoded result of the 'U' command (all firmware settings)."""
    rotation: int = 900
    general: int = 100
    damper: int = 50
    friction: int = 50
    constant: int = 100
    periodic: int = 100
    spring: int = 100
    inertia: int = 0
    center: int = 70
    stop: int = 0
    mintorque: int = 0
    lc_scaling: int = 0
    effstate: int = 0
    max_torque: int = 0
    cpr: int = 0
    pwmstate: int = 0


@dataclass
class FirmwareInfo:
    """Decoded result of the 'V' command."""
    version: str = ""          # e.g. "250"
    options: str = ""          # e.g. "hx"
    @property
    def label(self) -> str:
        return f"fw-v{self.version}" + (f" {self.options}" if self.options else "")
    def has(self, letter: str) -> bool:
        return letter in self.options


class SerialLink:
    """Thread-safe synchronous wrapper around the wheel's RS232 config port."""

    def __init__(self, port: str, baud: int = 115200, timeout: float = 2.0):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self._ser: Optional[serial.Serial] = None
        self._lock = threading.Lock()

    # -- connection -------------------------------------------------------
    def open(self) -> None:
        # dtr_enable=True is required: this firmware only answers when DTR is
        # asserted (same requirement as wheel.ps1 / the original GUI).
        self._ser = serial.Serial(self.port, self.baud, timeout=self.timeout,
                                  dsrdtr=False, rtscts=False)
        self._ser.dtr = True

    def close(self) -> None:
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass
            self._ser = None

    @property
    def is_open(self) -> bool:
        return self._ser is not None and self._ser.is_open

    @staticmethod
    def list_ports() -> list[str]:
        try:
            return [p.device for p in serial.tools.list_ports.comports()]
        except Exception:
            return []

    # -- core request/response -------------------------------------------
    def _transact(self, payload: str, wait_line: bool = True) -> str:
        """Write `payload`, then read one reply line. Caller holds the lock."""
        if not self.is_open:
            raise IOError("serial port not open")
        self._ser.reset_input_buffer()
        self._ser.write((payload + "\n").encode("ascii"))
        self._ser.flush()
        if not wait_line:
            return ""
        deadline = time.time() + max(self.timeout, 1.0)
        buf = ""
        while time.time() < deadline:
            chunk = self._ser.read_until(b"\n", 0.2)
            if chunk:
                buf += chunk.decode("ascii", errors="replace")
                if "\n" in buf:
                    return buf.split("\n", 1)[0].strip()
        return buf.strip()

    def command(self, payload: str, wait_line: bool = True) -> str:
        with self._lock:
            return self._transact(payload, wait_line)

    # -- read commands ----------------------------------------------------
    def read_settings(self) -> WheelSettings:
        """'U' -> all settings, space separated."""
        line = self.command("U")
        v = line.split()
        if len(v) < 16:
            raise ValueError(f"bad 'U' reply: {line!r}")
        return WheelSettings(
            rotation=int(v[0]), general=int(v[1]), damper=int(v[2]),
            friction=int(v[3]), constant=int(v[4]), periodic=int(v[5]),
            spring=int(v[6]), inertia=int(v[7]), center=int(v[8]),
            stop=int(v[9]), mintorque=int(v[10]), lc_scaling=int(v[11]),
            effstate=int(v[12]), max_torque=int(v[13]), cpr=int(v[14]),
            pwmstate=int(v[15]),
        )

    def read_firmware(self) -> FirmwareInfo:
        """'V' -> 'fw-vNNN<options>'."""
        line = self.command("V")
        line = line.replace("fw-v", "").strip()
        digits = ""
        opts = ""
        for ch in line:
            if ch.isdigit():
                digits += ch
            else:
                opts += ch
        return FirmwareInfo(version=digits, options=opts)

    def read_ffb_state(self) -> int:
        return int(self.command("S") or 0)

    # -- write commands ---------------------------------------------------
    def set_gain(self, field: str, value: int) -> bool:
        letter = FFB_SET_LETTER[field]
        return self.command(f"F{letter} {int(value)}") == "1"

    def set_rotation(self, deg: int) -> bool:
        return self.command(f"G {int(deg)}") == "1"

    def set_effects(self, effstate: int) -> str:
        return self.command(f"E {int(effstate)}")

    def set_pwm(self, pwmstate: int) -> str:
        return self.command(f"W {int(pwmstate)}")

    def set_cpr(self, cpr: int) -> bool:
        return self.command(f"O {int(cpr)}") == "1"

    def set_brake_loadcell(self, scaling: int) -> bool:
        return self.command(f"B {int(scaling)}") == "1"

    def recalibrate_pedals(self) -> bool:
        return self.command("P") in ("0", "1")

    def recenter_wheel(self) -> str:
        return self.command("C")

    def reset_zindex(self) -> bool:
        return self.command("Z") == "1"

    def save_eeprom(self) -> bool:
        return self.command("A") in ("0", "1")

    # XY shifter (only when firmware has 'f')
    def shifter_set(self, slot: str, value: int) -> bool:
        return self.command(f"H{slot} {int(value)}") == "1"

    def shifter_read(self) -> list[int]:
        line = self.command("HG")
        try:
            return [int(x) for x in line.split()]
        except ValueError:
            return []

    # Manual pedal calibration (only when firmware lacks 'a')
    def pedal_cal(self, slot: str, value: int) -> bool:
        return self.command(f"Y{slot} {int(value)}") == "1"

    def pedal_cal_read(self) -> list[int]:
        line = self.command("YR")
        try:
            return [int(x) for x in line.split()]
        except ValueError:
            return []