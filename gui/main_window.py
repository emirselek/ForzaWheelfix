"""
main_window.py - modern wheel control GUI (PySide6).

A complete replacement for the legacy Java wheel_control: live dashboard,
force-feedback tuning, calibration, profiles, and system info - all driven
over the wheel's RS232 config port, with live HID input monitoring.

Run:  python gui/main_window.py
"""

from __future__ import annotations

import sys
import os
import time
import json
import threading
from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal, QObject
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QLabel, QPushButton, QComboBox,
    QFrame, QVBoxLayout, QHBoxLayout, QGridLayout, QTabWidget, QSlider,
    QCheckBox, QSpinBox, QGroupBox, QScrollArea, QSizePolicy, QToolButton,
    QMessageBox, QFileDialog, QLineEdit,
)
from PySide6.QtGui import QFont, QIcon

import theme
from serial_protocol import (SerialLink, WheelSettings, FirmwareInfo,
                             FFB_FIELDS, FFB_SET_LETTER)
from widgets import (WheelDisplay, AxisBar, ButtonGrid, FfbMonitor,
                     StatusPill, EncoderStateDot)
from hid_monitor import HidMonitor

APP_NAME = "Wheel Control"          # <- user branding: change me
APP_SUB = "Arduino FFB Wheel"
PROFILES_DIR = os.path.join(os.path.dirname(__file__), "profiles")

# Desktop-effect bits carried in the effstate byte (firmware 'E' command).
EFFECT_BITS = [
    "Constant", "Spring", "Damper", "Friction",
    "Periodic", "Inertia", "Ramp", "Custom",
]


# ===========================================================================
class SerialWorker(QObject):
    """Owns the SerialLink and polls settings/firmware on a timer thread."""
    settings_ready = Signal(object)
    firmware_ready = Signal(object)
    error = Signal(str)

    def __init__(self):
        super().__init__()
        self.link: Optional[SerialLink] = None

    def connect(self, port: str) -> bool:
        try:
            self.link = SerialLink(port)
            self.link.open()
            return True
        except Exception as e:
            self.error.emit(str(e))
            return False

    def disconnect(self) -> None:
        if self.link:
            self.link.close()
            self.link = None

    def poll(self) -> None:
        if not self.link or not self.link.is_open:
            return
        try:
            self.settings_ready.emit(self.link.read_settings())
        except Exception:
            pass


# ===========================================================================
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} - {APP_SUB}")
        self.setMinimumSize(1180, 760)
        self.resize(1280, 820)

        self.worker = SerialWorker()
        self.worker.settings_ready.connect(self._on_settings)
        self.worker.firmware_ready.connect(self._on_firmware)
        self.worker.error.connect(self._on_error)

        self.hid = HidMonitor(self._on_hid)
        self.fw: Optional[FirmwareInfo] = None
        self.settings: Optional[WheelSettings] = None
        self._suppress_slider_signals = False

        self._build_ui()
        self._refresh_ports()

        # polling timers
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_serial)
        self._poll_timer.start(250)

    # ------------------------------------------------------------------ UI
    def _build_ui(self):
        root = QWidget()
        root.setObjectName("Root")
        root.setLayout(QVBoxLayout())
        root.layout().setContentsMargins(0, 0, 0, 0)
        root.layout().setSpacing(0)
        self.setCentralWidget(root)

        root.layout().addWidget(self._build_topbar())

        body = QWidget()
        body.setLayout(QVBoxLayout())
        body.layout().setContentsMargins(14, 14, 14, 14)
        root.layout().addWidget(body, 1)

        self.tabs = QTabWidget()
        body.layout().addWidget(self.tabs, 1)
        self.tabs.addTab(self._tab_dashboard(), "Dashboard")
        self.tabs.addTab(self._tab_ffb(), "Force Feedback")
        self.tabs.addTab(self._tab_calibration(), "Calibration")
        self.tabs.addTab(self._tab_profiles(), "Profiles")
        self.tabs.addTab(self._tab_system(), "System")

    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(64)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(18, 0, 18, 0)
        lay.setSpacing(12)

        # branding block (user can swap the logo / name)
        brand = QVBoxLayout()
        brand.setSpacing(0)
        name = QLabel(APP_NAME)
        name.setObjectName("AppName")
        sub = QLabel(APP_SUB)
        sub.setObjectName("AppSub")
        brand.addWidget(name)
        brand.addWidget(sub)
        lay.addLayout(brand)
        lay.addStretch(1)

        # firmware badge
        self.fwBadge = QLabel("fw: —")
        self.fwBadge.setObjectName("FwBadge")
        lay.addWidget(self.fwBadge)

        # COM port + connect
        lay.addWidget(QLabel("Port"))
        self.portCombo = QComboBox()
        self.portCombo.setMinimumWidth(120)
        lay.addWidget(self.portCombo)
        btn = QToolButton(bar)
        btn.setText("⟳")
        btn.setToolTip("Rescan ports")
        btn.clicked.connect(self._refresh_ports)
        lay.addWidget(btn)

        self.connectBtn = QPushButton("Connect")
        self.connectBtn.setObjectName("Primary")
        self.connectBtn.clicked.connect(self._toggle_connect)
        lay.addWidget(self.connectBtn)

        self.statusPill = StatusPill("Offline", "idle")
        lay.addWidget(self.statusPill)
        return bar

    # ---- Dashboard tab -------------------------------------------------
    def _tab_dashboard(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        # left: wheel + angle
        left = QFrame(); left.setObjectName("Card")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(16, 16, 16, 16)
        title = QLabel("Steering"); title.setObjectName("CardTitle")
        ll.addWidget(title)
        self.wheel = WheelDisplay()
        ll.addWidget(self.wheel, 1)
        ang = QHBoxLayout()
        self.angleValue = QLabel("0"); self.angleValue.setObjectName("BigValue")
        ang.addWidget(self.angleValue)
        unit = QLabel("°"); unit.setObjectName("Unit")
        ang.addWidget(unit)
        ang.addStretch(1)
        ll.addLayout(ang)
        lay.addWidget(left, 3)

        # middle: axes + buttons + encoders
        mid = QFrame(); mid.setObjectName("Card")
        ml = QVBoxLayout(mid)
        ml.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Live inputs"); t.setObjectName("CardTitle")
        ml.addWidget(t)

        axesRow = QHBoxLayout()
        self.axisBars = {}
        for name in ["X", "Y", "Z", "RX", "RY"]:
            ab = AxisBar(name)
            self.axisBars[name] = ab
            axesRow.addWidget(ab)
        ml.addLayout(axesRow)

        encRow = QHBoxLayout()
        self.encA = EncoderStateDot("A"); self.encB = EncoderStateDot("B")
        self.encZ = EncoderStateDot("Z / center")
        encRow.addWidget(self.encA); encRow.addWidget(self.encB)
        encRow.addWidget(self.encZ); encRow.addStretch(1)
        ml.addLayout(encRow)

        self.buttons = ButtonGrid(24)
        ml.addWidget(self.buttons)
        lay.addWidget(mid, 4)

        # right: FFB monitor + status
        right = QFrame(); right.setObjectName("Card")
        rl = QVBoxLayout(right)
        rl.setContentsMargins(16, 16, 16, 16)
        t2 = QLabel("FFB monitor"); t2.setObjectName("CardTitle")
        rl.addWidget(t2)
        self.monitor = FfbMonitor()
        rl.addWidget(self.monitor, 1)
        self.hidInfo = QLabel("HID: not connected")
        self.hidInfo.setObjectName("AppSub")
        rl.addWidget(self.hidInfo)
        lay.addWidget(right, 3)
        return page

    # ---- Force Feedback tab --------------------------------------------
    def _tab_ffb(self) -> QWidget:
        page = QWidget()
        outer = QHBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(14)

        # gains card
        gains = QFrame(); gains.setObjectName("Card")
        gl = QVBoxLayout(gains)
        gl.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Force feedback gains"); t.setObjectName("CardTitle")
        gl.addWidget(t)
        self.sliders = {}
        self.sliderLabels = {}
        for key, label, unit, lo, hi in FFB_FIELDS:
            row = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setFixedWidth(130)
            row.addWidget(lbl)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            s.setValue(0)
            s.valueChanged.connect(lambda v, k=key: self._on_slider(k, v))
            self.sliders[key] = s
            row.addWidget(s, 1)
            val = QLabel("0"); val.setFixedWidth(48)
            val.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.sliderLabels[key] = val
            row.addWidget(val)
            gl.addLayout(row)
        outer.addWidget(gains, 1)

        # right column: effects + pwm + actions
        right = QVBoxLayout()
        right.setSpacing(14)

        eff = QFrame(); eff.setObjectName("Card")
        el = QVBoxLayout(eff)
        el.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Desktop effects"); t.setObjectName("CardTitle")
        el.addWidget(t)
        self.effectChecks = []
        grid = QGridLayout()
        for i, name in enumerate(EFFECT_BITS):
            cb = QCheckBox(name)
            cb.stateChanged.connect(lambda: self._on_effects())
            self.effectChecks.append(cb)
            grid.addWidget(cb, i // 4, i % 4)
        el.addLayout(grid)
        right.addWidget(eff)

        pwm = QFrame(); pwm.setObjectName("Card")
        pl = QVBoxLayout(pwm)
        pl.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Motor driver (PWM / DAC)"); t.setObjectName("CardTitle")
        pl.addWidget(t)
        self.pwmCombo = QComboBox()
        self.pwmCombo.addItems([
            "Fast PWM 8kHz (default)", "Slow PWM", "PWM +- direction",
            "PWM 0-50-100", "RCM", "DAC +- ", "DAC + direction", "DAC 0-50-100",
        ])
        self.pwmCombo.currentIndexChanged.connect(self._on_pwm)
        pl.addWidget(self.pwmCombo)
        right.addWidget(pwm)

        act = QFrame(); act.setObjectName("Card")
        al = QVBoxLayout(act)
        al.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Actions"); t.setObjectName("CardTitle")
        al.addWidget(t)
        b1 = QPushButton("Apply all gains"); b1.setObjectName("Primary")
        b1.clicked.connect(self._apply_gains)
        al.addWidget(b1)
        b2 = QPushButton("Save to EEPROM")
        b2.clicked.connect(self._save_eeprom)
        al.addWidget(b2)
        b3 = QPushButton("Load defaults")
        b3.clicked.connect(self._load_defaults)
        al.addWidget(b3)
        right.addWidget(act)
        right.addStretch(1)

        outer.addLayout(right, 1)
        return page

    # ---- Calibration tab -----------------------------------------------
    def _tab_calibration(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        # encoder / rotation
        enc = QFrame(); enc.setObjectName("Card")
        el = QVBoxLayout(enc)
        el.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Rotary encoder"); t.setObjectName("CardTitle")
        el.addWidget(t)

        rotRow = QHBoxLayout()
        rotRow.addWidget(QLabel("Rotation lock"))
        self.rotSpin = QSpinBox()
        self.rotSpin.setRange(30, 1800)
        self.rotSpin.setValue(900)
        rotRow.addWidget(self.rotSpin)
        dec = QPushButton("−1°"); dec.clicked.connect(lambda: self._bump_rotation(-1))
        inc = QPushButton("+1°"); inc.clicked.connect(lambda: self._bump_rotation(1))
        rotRow.addWidget(dec); rotRow.addWidget(inc)
        el.addLayout(rotRow)

        cprRow = QHBoxLayout()
        cprRow.addWidget(QLabel("Counts per rev (CPR)"))
        self.cprSpin = QSpinBox()
        self.cprSpin.setRange(4, 600000)
        self.cprSpin.setValue(4096)
        cprRow.addWidget(self.cprSpin)
        setCpr = QPushButton("Set CPR"); setCpr.clicked.connect(self._set_cpr)
        cprRow.addWidget(setCpr)
        el.addLayout(cprRow)

        for label, fn in [("Re-center wheel", self._recenter),
                          ("Reset Z-index", self._reset_zindex),
                          ("Calibrate rotary encoder", self._calibrate_encoder)]:
            b = QPushButton(label); b.clicked.connect(fn)
            el.addWidget(b)
        el.addStretch(1)
        lay.addWidget(enc, 1)

        # pedals
        ped = QFrame(); ped.setObjectName("Card")
        pl = QVBoxLayout(ped)
        pl.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Pedals"); t.setObjectName("CardTitle")
        pl.addWidget(t)
        self.pedalAuto = QLabel("")
        self.pedalAuto.setObjectName("AppSub")
        pl.addWidget(self.pedalAuto)
        b = QPushButton("Recalibrate pedals"); b.clicked.connect(self._recalib_pedals)
        pl.addWidget(b)
        pl.addStretch(1)
        lay.addWidget(ped, 1)

        # shifter + load cell
        sh = QFrame(); sh.setObjectName("Card")
        sl = QVBoxLayout(sh)
        sl.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Shifter / load cell"); t.setObjectName("CardTitle")
        sl.addWidget(t)
        self.lcSpin = QSpinBox(); self.lcSpin.setRange(1, 255); self.lcSpin.setValue(1)
        lcRow = QHBoxLayout(); lcRow.addWidget(QLabel("Brake load cell"))
        lcRow.addWidget(self.lcSpin)
        b = QPushButton("Set"); b.clicked.connect(self._set_loadcell)
        lcRow.addWidget(b)
        sl.addLayout(lcRow)
        el.addStretch(1)
        lay.addWidget(sh, 1)
        return page

    # ---- Profiles tab ---------------------------------------------------
    def _tab_profiles(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        page_l = QHBoxLayout()
        page_l.setSpacing(14)

        # profiles list
        prof = QFrame(); prof.setObjectName("Card")
        pl = QVBoxLayout(prof)
        pl.setContentsMargins(16, 16, 16, 16)
        t = QLabel("PC profiles (64 slots)"); t.setObjectName("CardTitle")
        pl.addWidget(t)
        self.profileCombo = QComboBox()
        for i in range(1, 65):
            self.profileCombo.addItem(f"Profile {i}")
        pl.addWidget(self.profileCombo)
        row = QHBoxLayout()
        save = QPushButton("Save"); save.setObjectName("Primary")
        save.clicked.connect(self._save_profile)
        load = QPushButton("Load"); load.clicked.connect(self._load_profile)
        row.addWidget(save); row.addWidget(load)
        pl.addLayout(row)
        pl.addStretch(1)
        page_l.addWidget(prof, 1)

        # eeprom / device
        dev = QFrame(); dev.setObjectName("Card")
        dl = QVBoxLayout(dev)
        dl.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Wheel memory"); t.setObjectName("CardTitle")
        dl.addWidget(t)
        b1 = QPushButton("Save all to EEPROM"); b1.clicked.connect(self._save_eeprom)
        dl.addWidget(b1)
        b2 = QPushButton("Read settings from wheel"); b2.clicked.connect(self._poll_serial)
        dl.addWidget(b2)
        b3 = QPushButton("Read firmware version"); b3.clicked.connect(self._read_firmware)
        dl.addWidget(b3)
        dl.addStretch(1)
        page_l.addWidget(dev, 1)
        lay.addLayout(page_l)
        return page

    # ---- System tab -----------------------------------------------------
    def _tab_system(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        info = QFrame(); info.setObjectName("Card")
        il = QVBoxLayout(info)
        il.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Firmware capabilities"); t.setObjectName("CardTitle")
        il.addWidget(t)
        self.fwInfoLabel = QLabel("Connect to read firmware options.")
        self.fwInfoLabel.setWordWrap(True)
        self.fwInfoLabel.setObjectName("AppSub")
        il.addWidget(self.fwInfoLabel)
        lay.addWidget(info)

        serial = QFrame(); serial.setObjectName("Card")
        sl = QVBoxLayout(serial)
        sl.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Serial utilities"); t.setObjectName("CardTitle")
        sl.addWidget(t)
        row = QHBoxLayout()
        for label, fn in [("Read serial buffer", self._read_buffer),
                          ("Clear serial buffer", self._clear_buffer),
                          ("Show device info", self._show_info)]:
            b = QPushButton(label); b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        sl.addLayout(row)
        lay.addWidget(serial)

        log = QFrame(); log.setObjectName("Card")
        ll = QVBoxLayout(log)
        ll.setContentsMargins(16, 16, 16, 16)
        t = QLabel("Activity"); t.setObjectName("CardTitle")
        ll.addWidget(t)
        self.logBox = QLineEdit()
        self.logBox.setReadOnly(True)
        self.logBox.setPlaceholderText("Events will appear here…")
        ll.addWidget(self.logBox)
        lay.addWidget(log, 1)
        return page

    # ---------------------------------------------------------- connections
    def _refresh_ports(self):
        self.portCombo.clear()
        for p in SerialLink.list_ports():
            self.portCombo.addItem(p)

    def _toggle_connect(self):
        if self.worker.link and self.worker.link.is_open:
            self.worker.disconnect()
            self.hid.close()
            self.connectBtn.setText("Connect")
            self.statusPill.set_text("Offline"); self.statusPill.set_kind("idle")
            self._log("Disconnected.")
            return
        port = self.portCombo.currentText()
        if not port:
            QMessageBox.warning(self, "No port", "Select a COM port first.")
            return
        if self.worker.connect(port):
            self.connectBtn.setText("Disconnect")
            self.statusPill.set_text("Connected"); self.statusPill.set_kind("ok")
            self._log(f"Connected to {port}.")
            self._read_firmware()
            # try live HID
            if self.hid.open():
                self.hid.start()
                self.hidInfo.setText(f"HID: {self.hid.info.get('product','wheel')}")
        else:
            self.statusPill.set_text("Error"); self.statusPill.set_kind("bad")

    def _poll_serial(self):
        self.worker.poll()

    def _on_settings(self, s: WheelSettings):
        self.settings = s
        self._suppress_slider_signals = True
        mapping = {
            "rotation": s.rotation, "general": s.general, "damper": s.damper,
            "friction": s.friction, "constant": s.constant, "periodic": s.periodic,
            "spring": s.spring, "inertia": s.inertia, "center": s.center,
            "stop": s.stop, "mintorque": s.mintorque,
        }
        for key, val in mapping.items():
            if key in self.sliders:
                self.sliders[key].setValue(int(val))
                self.sliderLabels[key].setText(str(int(val)))
        self.rotSpin.setValue(s.rotation)
        self._suppress_slider_signals = False

    def _on_firmware(self, fw: FirmwareInfo):
        self.fw = fw
        self.fwBadge.setText(fw.label)
        lines = [f"Firmware {fw.label}"]
        for letter, (name, define) in __import__("serial_protocol").FW_OPTIONS.items():
            if fw.has(letter):
                lines.append(f"  • {name}")
        self.fwInfoLabel.setText("\n".join(lines))
        self._log(f"Firmware {fw.label} ({len(fw.options)} options).")

    def _on_error(self, msg: str):
        self._log(f"Error: {msg}")

    # ---------------------------------------------------------- HID updates
    def _on_hid(self, state: dict):
        axes = state.get("axes", {})
        norm = {"X": 32767, "Y": 32767, "Z": 2047, "RX": 2047, "RY": 2047}
        for name, ab in self.axisBars.items():
            raw = axes.get(name, 0)
            ab.set_value(raw, raw / norm.get(name, 32767))
        if "X" in axes:
            self.wheel.set_angle(axes["X"] / 32767 * (self.settings.rotation if self.settings else 900))
            self.angleValue.setText(f"{axes['X'] / 32767 * (self.settings.rotation if self.settings else 900):.1f}")
        if state.get("buttons"):
            self.buttons.set_states(state["buttons"])
        hat = state.get("hat", 0)
        # encoder state dots from Z / hat heuristics
        self.encZ.set_on(hat == 0 or hat == 15)

    # ---------------------------------------------------------- FFB actions
    def _on_slider(self, key: str, value: int):
        if self._suppress_slider_signals:
            return
        self.sliderLabels[key].setText(str(value))

    def _apply_gains(self):
        if not (self.worker.link and self.worker.link.is_open):
            return
        for key, s in self.sliders.items():
            if key in FFB_SET_LETTER:
                self.worker.link.set_gain(key, s.value())
        self.worker.link.set_rotation(self.sliders["rotation"].value())
        self._log("Applied FFB gains.")

    def _on_effects(self):
        if not (self.worker.link and self.worker.link.is_open):
            return
        byte = 0
        for i, cb in enumerate(self.effectChecks):
            if cb.isChecked():
                byte |= (1 << i)
        self.worker.link.set_effects(byte)

    def _on_pwm(self, idx: int):
        if not (self.worker.link and self.worker.link.is_open):
            return
        # map dropdown index -> pwmstate byte (firmware 'W')
        pwm_bytes = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80]
        if idx < len(pwm_bytes):
            self.worker.link.set_pwm(pwm_bytes[idx])
            self._log(f"PWM mode -> index {idx}.")

    def _save_eeprom(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.save_eeprom()
            self._log("Saved to EEPROM." if ok else "EEPROM save failed.")

    def _load_defaults(self):
        if self._suppress_slider_signals:
            return
        defaults = {"rotation": 900, "general": 100, "damper": 50,
                    "friction": 50, "constant": 100, "periodic": 100,
                    "spring": 100, "inertia": 0, "center": 70, "stop": 0,
                    "mintorque": 0}
        self._suppress_slider_signals = True
        for k, v in defaults.items():
            if k in self.sliders:
                self.sliders[k].setValue(v)
                self.sliderLabels[k].setText(str(v))
        self._suppress_slider_signals = False
        self._log("Loaded default settings (not yet applied).")

    # ------------------------------------------------------- calibration
    def _bump_rotation(self, delta: int):
        self.rotSpin.setValue(self.rotSpin.value() + delta)
        if self.worker.link and self.worker.link.is_open:
            self.worker.link.set_rotation(self.rotSpin.value())

    def _set_cpr(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.set_cpr(self.cprSpin.value())
            self._log("CPR set." if ok else "CPR set failed.")

    def _recenter(self):
        if self.worker.link and self.worker.link.is_open:
            r = self.worker.link.recenter_wheel()
            self._log(f"Re-center wheel -> {r}")

    def _reset_zindex(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.reset_zindex()
            self._log("Z-index reset." if ok else "No Z-index support.")

    def _calibrate_encoder(self):
        if self.worker.link and self.worker.link.is_open:
            self.worker.link.command("R", wait_line=False)
            self._log("Encoder calibration triggered.")

    def _recalib_pedals(self):
        if self.worker.link and self.worker.link.is_open:
            r = self.worker.link.recalibrate_pedals()
            self.pedalAuto.setText("Recalibration started." if r else "")
            self._log("Pedal recalibration.")

    def _set_loadcell(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.set_brake_loadcell(self.lcSpin.value())
            self._log("Load cell set." if ok else "Load cell set failed.")

    # ---------------------------------------------------------- profiles
    def _save_profile(self):
        os.makedirs(PROFILES_DIR, exist_ok=True)
        idx = self.profileCombo.currentIndex() + 1
        data = {k: s.value() for k, s in self.sliders.items()}
        data["effects"] = sum(1 << i for i, c in enumerate(self.effectChecks) if c.isChecked())
        path = os.path.join(PROFILES_DIR, f"profile{idx}.json")
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        self._log(f"Saved profile {idx}.")

    def _load_profile(self):
        idx = self.profileCombo.currentIndex() + 1
        path = os.path.join(PROFILES_DIR, f"profile{idx}.json")
        if not os.path.exists(path):
            self._log(f"Profile {idx} not found.")
            return
        with open(path) as f:
            data = json.load(f)
        self._suppress_slider_signals = True
        for k, v in data.items():
            if k in self.sliders:
                self.sliders[k].setValue(int(v))
                self.sliderLabels[k].setText(str(int(v)))
        self._suppress_slider_signals = False
        self._log(f"Loaded profile {idx} (not yet applied).")

    # ---------------------------------------------------------- system
    def _read_firmware(self):
        if self.worker.link and self.worker.link.is_open:
            try:
                self.worker.firmware_ready.emit(self.worker.link.read_firmware())
            except Exception as e:
                self._on_error(str(e))

    def _read_buffer(self):
        if self.worker.link and self.worker.link.is_open:
            r = self.worker.link.command("U")
            self._log(f"Settings: {r[:80]}")

    def _clear_buffer(self):
        if self.worker.link and self.worker.link.is_open:
            self.worker.link._ser.reset_input_buffer() if self.worker.link._ser else None
            self._log("Serial buffer cleared.")

    def _show_info(self):
        info = [f"App: {APP_NAME} / {APP_SUB}"]
        if self.fw:
            info.append(f"Firmware: {self.fw.label}")
        if self.settings:
            info.append(f"Rotation: {self.settings.rotation}°  CPR: {self.settings.cpr}")
        info.append(f"Port: {self.portCombo.currentText() or '—'}")
        self._log("\n".join(info))

    def _log(self, msg: str):
        stamp = time.strftime("%H:%M:%S")
        self.logBox.setText(f"[{stamp}] {msg}")


# ===========================================================================
def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(theme.QSS)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()