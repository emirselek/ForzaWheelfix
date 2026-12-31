"""
main_window.py - modern wheel control GUI (PySide6).

A complete replacement for the legacy Java wheel_control: live dashboard,
force-feedback tuning, calibration, profiles, and system info - all driven
over the wheel's RS232 config port, with live HID input monitoring.

Fully localised (English / Turkish, switchable live) and iconised with
Tabler icons. Branding (name/logo) is user-replaceable.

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
    QCheckBox, QSpinBox, QToolButton, QMessageBox, QSizePolicy, QLineEdit,
    QMenuBar, QMenu, QStatusBar, QDialog, QDialogButtonBox, QStackedWidget,
)
from PySide6.QtGui import QFont, QIcon, QAction, QActionGroup

import theme
import i18n
from serial_protocol import (SerialLink, WheelSettings, FirmwareInfo,
                             FFB_FIELDS, FFB_SET_LETTER, FW_OPTIONS)
from widgets import (WheelDisplay, AxisBar, ButtonGrid, FfbMonitor,
                     StatusPill, EncoderStateDot)
from hid_monitor import HidMonitor

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
PROFILES_DIR = os.path.join(HERE, "profiles")
APP_ICO = os.path.join(HERE, "app.ico")

# ---- product identity (shown in About / status bar) ----------------------
APP_VERSION = "2.7.0"
APP_COPYRIGHT = "Copyright © 2026 · MIT License"

# ---- branding (user-replaceable) ----------------------------------------
BRANDING = {"name": "", "sub": "", "logo": ""}   # empty -> use i18n defaults
try:
    with open(os.path.join(HERE, "branding.json"), "r", encoding="utf-8") as _f:
        BRANDING.update(json.load(_f))
except Exception:
    pass

# Desktop-effect bits carried in the effstate byte (firmware 'E' command).
EFFECT_KEYS = ["effect_constant", "effect_spring", "effect_damper",
               "effect_friction", "effect_periodic", "effect_inertia",
               "effect_ramp", "effect_custom"]

PWM_KEYS = ["pwm_fast", "pwm_slow", "pwm_dir", "pwm_050100",
            "pwm_rcm", "pwm_dac_dir", "pwm_dac_plusdir", "pwm_dac_050100"]

_icon_cache: dict[str, QIcon] = {}


def icon(name: str) -> QIcon:
    """Load a Tabler PNG icon from assets/ (cached)."""
    if name not in _icon_cache:
        path = os.path.join(ASSETS, f"{name}.png")
        _icon_cache[name] = QIcon(path) if os.path.exists(path) else QIcon()
    return _icon_cache[name]


def branding_name() -> str:
    return BRANDING["name"] or i18n.t("app_name")


def branding_sub() -> str:
    return BRANDING["sub"] or i18n.t("app_sub")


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
        i18n.load()
        self._rebuilding = False

        self.worker = SerialWorker()
        self.worker.settings_ready.connect(self._on_settings)
        self.worker.firmware_ready.connect(self._on_firmware)
        self.worker.error.connect(self._on_error)

        self.hid = HidMonitor(self._on_hid)
        self.fw: Optional[FirmwareInfo] = None
        self.settings: Optional[WheelSettings] = None
        self._suppress_slider_signals = False
        self._connected = False

        if os.path.exists(APP_ICO):
            self.setWindowIcon(QIcon(APP_ICO))
        self.setWindowTitle(f"{branding_name()} - {branding_sub()}")

        self._build_chrome()
        self._build_ui()
        self._refresh_ports()
        self._center_on_screen()

        i18n.changed.connect(self._retranslate)

        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._poll_serial)
        self._poll_timer.start(250)

    def _center_on_screen(self):
        geo = self.frameGeometry()
        center = QApplication.primaryScreen().availableGeometry().center()
        geo.moveCenter(center)
        self.move(geo.topLeft())

    # ---------------------------------------------------------------- chrome
    def _build_chrome(self):
        """Menu bar + status bar (QMainWindow frame). Rebuilt on language change."""
        self._build_menubar()
        self._build_statusbar()

    def _build_menubar(self):
        mb = self.menuBar()
        mb.clear()

        file_menu = mb.addMenu(i18n.t("menu_file"))
        a_rescan = QAction(i18n.t("mi_rescan"), self)
        a_rescan.setIcon(icon("refresh"))
        a_rescan.triggered.connect(self._refresh_ports)
        file_menu.addAction(a_rescan)
        file_menu.addSeparator()
        self._mi_connect = QAction(i18n.t("mi_connect"), self)
        self._mi_connect.setIcon(icon("connect"))
        self._mi_connect.triggered.connect(self._toggle_connect)
        file_menu.addAction(self._mi_connect)
        file_menu.addSeparator()
        a_exit = QAction(i18n.t("mi_exit"), self)
        a_exit.triggered.connect(self.close)
        file_menu.addAction(a_exit)

        view_menu = mb.addMenu(i18n.t("menu_view"))
        tab_keys = ["tab_dashboard", "tab_ffb", "tab_calibration",
                    "tab_profiles", "tab_system"]
        for i, key in enumerate(tab_keys):
            a = QAction(i18n.t(key), self)
            a.triggered.connect(lambda _=False, ix=i: self.tabs.setCurrentIndex(ix))
            view_menu.addAction(a)

        lang_menu = mb.addMenu(i18n.t("menu_language"))
        grp = QActionGroup(lang_menu)
        grp.setExclusive(True)
        for code in ("en", "tr"):
            a = QAction(i18n.LANG_NAMES[code], self)
            a.setCheckable(True)
            a.setData(code)
            if code == i18n.get_language():
                a.setChecked(True)
            a.triggered.connect(lambda _=False, c=code: i18n.set_language(c))
            lang_menu.addAction(a)
            grp.addAction(a)

        help_menu = mb.addMenu(i18n.t("menu_help"))
        a_about = QAction(i18n.t("mi_about"), self)
        a_about.triggered.connect(self._show_about)
        help_menu.addAction(a_about)

    def _build_statusbar(self):
        sb = self.statusBar()
        # Remove any widgets from a previous build (QStatusBar has no clear()).
        for w in getattr(self, "_sbWidgets", []):
            sb.removeWidget(w)
            w.deleteLater()
        self._sbWidgets = []
        sb.setSizeGripEnabled(False)
        self._sbLabel = QLabel(i18n.t("sb_offline"))
        self._sbLabel.setObjectName("StatusHint")
        sb.addWidget(self._sbLabel)
        ver = QLabel(f"v{APP_VERSION}")
        sb.addPermanentWidget(ver)
        self._sbWidgets = [self._sbLabel, ver]

    def _update_statusbar(self):
        if not hasattr(self, "_sbLabel"):
            return
        if self._connected:
            fw = self.fw.label if self.fw else "—"
            port = self.portCombo.currentText() if hasattr(self, "portCombo") else "—"
            self._sbLabel.setText(i18n.t("sb_connected", fw, port))
        else:
            self._sbLabel.setText(i18n.t("sb_offline"))

    def _show_about(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(i18n.t("about"))
        dlg.setFixedSize(420, 240)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(24, 24, 24, 20)
        lay.setSpacing(10)

        head = QHBoxLayout()
        logo = QLabel()
        if os.path.exists(APP_ICO):
            logo.setPixmap(QIcon(APP_ICO).pixmap(48, 48))
        elif os.path.exists(os.path.join(ASSETS, "logo.png")):
            logo.setPixmap(QIcon(os.path.join(ASSETS, "logo.png")).pixmap(48, 48))
        head.addWidget(logo)
        titleBox = QVBoxLayout()
        titleBox.setSpacing(2)
        t = QLabel(branding_name()); t.setObjectName("AppName")
        s = QLabel(i18n.t("about_version", APP_VERSION)); s.setObjectName("AppSub")
        titleBox.addWidget(t); titleBox.addWidget(s)
        head.addLayout(titleBox)
        head.addStretch(1)
        lay.addLayout(head)

        body = QLabel(i18n.t("about_body")); body.setObjectName("EmptyBody")
        body.setWordWrap(True)
        lay.addWidget(body)

        proto = QLabel(i18n.t("about_proto")); proto.setObjectName("StatusHint")
        lay.addWidget(proto)
        lay.addStretch(1)

        copy = QLabel(i18n.t("about_copyright")); copy.setObjectName("AppSub")
        lay.addWidget(copy)

        btns = QDialogButtonBox(QDialogButtonBox.Ok)
        btns.accepted.connect(dlg.accept)
        lay.addWidget(btns)
        dlg.exec()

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
        self.tabs.addTab(self._make_tab(self._tab_dashboard(), "tab_dashboard", "tab_dashboard"), i18n.t("tab_dashboard"))
        self.tabs.addTab(self._make_tab(self._tab_ffb(), "tab_ffb", "tab_ffb"), i18n.t("tab_ffb"))
        self.tabs.addTab(self._make_tab(self._tab_calibration(), "tab_calibration", "tab_calibration"), i18n.t("tab_calibration"))
        self.tabs.addTab(self._make_tab(self._tab_profiles(), "tab_profiles", "tab_profiles"), i18n.t("tab_profiles"))
        self.tabs.addTab(self._make_tab(self._tab_system(), "tab_system", "tab_system"), i18n.t("tab_system"))

    def _make_tab(self, page: QWidget, icon_key: str, obj_name: str) -> QWidget:
        page.setObjectName(obj_name)
        ic = icon(icon_key)
        if not ic.isNull():
            page.setProperty("icon", icon_key)
        return page

    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(68)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(16, 0, 16, 0)
        lay.setSpacing(10)

        # logo + branding
        logo = QLabel()
        if BRANDING.get("logo") and os.path.exists(BRANDING["logo"]):
            logo.setPixmap(QIcon(BRANDING["logo"]).pixmap(34, 34))
        elif os.path.exists(os.path.join(ASSETS, "logo.png")):
            logo.setPixmap(QIcon(os.path.join(ASSETS, "logo.png")).pixmap(34, 34))
        logo.setFixedSize(36, 36)
        lay.addWidget(logo)

        brand = QVBoxLayout()
        brand.setSpacing(0)
        name = QLabel(branding_name())
        name.setObjectName("AppName")
        sub = QLabel(branding_sub())
        sub.setObjectName("AppSub")
        brand.addWidget(name)
        brand.addWidget(sub)
        lay.addLayout(brand)
        lay.addStretch(1)

        # firmware badge
        self.fwBadge = QLabel(i18n.t("fw_label"))
        self.fwBadge.setObjectName("FwBadge")
        lay.addWidget(self.fwBadge)

        # language selector
        langLbl = QLabel(i18n.t("language"))
        langLbl.setObjectName("AppSub")
        lay.addWidget(langLbl)
        self.langCombo = QComboBox()
        self.langCombo.addItem("English", "en")
        self.langCombo.addItem("Türkçe", "tr")
        self.langCombo.setToolTip(i18n.t("tip_language"))
        idx = self.langCombo.findData(i18n.get_language())
        if idx >= 0:
            self.langCombo.setCurrentIndex(idx)
        self.langCombo.currentIndexChanged.connect(self._on_language)
        lay.addWidget(self.langCombo)

        # COM port + connect
        portLbl = QLabel(i18n.t("port"))
        portLbl.setObjectName("AppSub")
        lay.addWidget(portLbl)
        self.portCombo = QComboBox()
        self.portCombo.setMinimumWidth(110)
        lay.addWidget(self.portCombo)

        refresh = QToolButton()
        refresh.setIcon(icon("refresh"))
        refresh.setToolTip(i18n.t("tip_rescan"))
        refresh.clicked.connect(self._refresh_ports)
        lay.addWidget(refresh)

        self.connectBtn = QPushButton(i18n.t("connect"))
        self.connectBtn.setObjectName("Primary")
        self.connectBtn.setIcon(icon("connect"))
        self.connectBtn.setToolTip(i18n.t("tip_connect"))
        self.connectBtn.clicked.connect(self._toggle_connect)
        lay.addWidget(self.connectBtn)

        self.statusPill = StatusPill(i18n.t("offline"), "idle")
        lay.addWidget(self.statusPill)
        return bar

    def _on_language(self, idx: int):
        if self._rebuilding:
            return
        lang = self.langCombo.itemData(idx)
        if lang:
            i18n.set_language(lang)

    def _retranslate(self):
        """Rebuild the whole UI in the (new) language, preserving live state."""
        self._rebuilding = True
        self.setWindowTitle(f"{branding_name()} - {branding_sub()}")
        saved_settings = self.settings
        saved_fw = self.fw
        saved_connected = self._connected
        saved_port = self.portCombo.currentText() if hasattr(self, "portCombo") else ""

        self._build_chrome()
        self._build_ui()
        if saved_port:
            ix = self.portCombo.findText(saved_port)
            if ix >= 0:
                self.portCombo.setCurrentIndex(ix)
        if saved_settings:
            self._on_settings(saved_settings)
        if saved_fw:
            self.fwBadge.setText(saved_fw.label)
        self._update_statusbar()
        self._rebuilding = False

    # ---- Dashboard tab -------------------------------------------------
    def _tab_dashboard(self) -> QWidget:
        stack = QStackedWidget()
        stack.addWidget(self._dash_empty())      # index 0: no wheel connected
        stack.addWidget(self._dash_live())       # index 1: live content
        self.dashStack = stack
        stack.setCurrentIndex(0)
        return stack

    def _dash_empty(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame(); card.setObjectName("Card")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(40, 36, 40, 36)
        cl.setSpacing(14)

        iconLbl = QLabel()
        if os.path.exists(os.path.join(ASSETS, "logo.png")):
            pix = QIcon(os.path.join(ASSETS, "logo.png")).pixmap(64, 64)
            iconLbl.setPixmap(pix)
        iconLbl.setAlignment(Qt.AlignHCenter)
        cl.addWidget(iconLbl)

        title = QLabel(i18n.t("empty_title")); title.setObjectName("EmptyTitle")
        title.setAlignment(Qt.AlignHCenter)
        cl.addWidget(title)

        body = QLabel(i18n.t("empty_body")); body.setObjectName("EmptyBody")
        body.setAlignment(Qt.AlignHCenter)
        cl.addWidget(body)

        cl.addSpacing(6)
        for key in ("empty_step1", "empty_step2", "empty_step3"):
            step = QLabel(i18n.t(key)); step.setObjectName("EmptyStep")
            step.setAlignment(Qt.AlignHCenter)
            cl.addWidget(step)

        outer.addStretch(1)
        outer.addWidget(card, 0, Qt.AlignHCenter)
        outer.addStretch(1)
        return page

    def _dash_live(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        # left: wheel + angle
        left = QFrame(); left.setObjectName("Card")
        ll = QVBoxLayout(left)
        ll.setContentsMargins(16, 16, 16, 16)
        title = QLabel(i18n.t("steering")); title.setObjectName("CardTitle")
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
        t = QLabel(i18n.t("live_inputs")); t.setObjectName("CardTitle")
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
        self.encZ = EncoderStateDot(i18n.t("enc_z"))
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
        t2 = QLabel(i18n.t("ffb_monitor")); t2.setObjectName("CardTitle")
        rl.addWidget(t2)
        self.monitor = FfbMonitor()
        rl.addWidget(self.monitor, 1)
        self.hidInfo = QLabel(i18n.t("hid_not_connected"))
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
        t = QLabel(i18n.t("ffb_gains")); t.setObjectName("CardTitle")
        gl.addWidget(t)
        self.sliders = {}
        self.sliderLabels = {}
        # map field key -> i18n label key
        label_key = {"rotation": "ffb_rotation", "general": "ffb_general",
                     "damper": "ffb_damper", "friction": "ffb_friction",
                     "constant": "ffb_constant", "periodic": "ffb_periodic",
                     "spring": "ffb_spring", "inertia": "ffb_inertia",
                     "center": "ffb_center", "stop": "ffb_stop",
                     "mintorque": "ffb_mintorque", "balance": "ffb_balance"}
        for key, _label, unit, lo, hi in FFB_FIELDS:
            row = QHBoxLayout()
            lbl = QLabel(i18n.t(label_key.get(key, key)))
            lbl.setFixedWidth(140)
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
        t = QLabel(i18n.t("desktop_effects")); t.setObjectName("CardTitle")
        el.addWidget(t)
        self.effectChecks = []
        grid = QGridLayout()
        for i, key in enumerate(EFFECT_KEYS):
            cb = QCheckBox(i18n.t(key))
            cb.stateChanged.connect(lambda: self._on_effects())
            self.effectChecks.append(cb)
            grid.addWidget(cb, i // 4, i % 4)
        el.addLayout(grid)
        right.addWidget(eff)

        pwm = QFrame(); pwm.setObjectName("Card")
        pl = QVBoxLayout(pwm)
        pl.setContentsMargins(16, 16, 16, 16)
        t = QLabel(i18n.t("motor_driver")); t.setObjectName("CardTitle")
        pl.addWidget(t)
        self.pwmCombo = QComboBox()
        self.pwmCombo.addItems([i18n.t(k) for k in PWM_KEYS])
        self.pwmCombo.currentIndexChanged.connect(self._on_pwm)
        pl.addWidget(self.pwmCombo)
        right.addWidget(pwm)

        act = QFrame(); act.setObjectName("Card")
        al = QVBoxLayout(act)
        al.setContentsMargins(16, 16, 16, 16)
        t = QLabel(i18n.t("actions")); t.setObjectName("CardTitle")
        al.addWidget(t)
        b1 = QPushButton(i18n.t("apply_gains")); b1.setObjectName("Primary")
        b1.setIcon(icon("apply")); b1.clicked.connect(self._apply_gains)
        al.addWidget(b1)
        b2 = QPushButton(i18n.t("save_eeprom")); b2.setIcon(icon("eeprom"))
        b2.clicked.connect(self._save_eeprom)
        al.addWidget(b2)
        b3 = QPushButton(i18n.t("load_defaults")); b3.setIcon(icon("defaults"))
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
        t = QLabel(i18n.t("rotary_encoder")); t.setObjectName("CardTitle")
        el.addWidget(t)

        rotRow = QHBoxLayout()
        rotRow.addWidget(QLabel(i18n.t("rotation_lock")))
        self.rotSpin = QSpinBox()
        self.rotSpin.setRange(30, 1800)
        self.rotSpin.setValue(900)
        rotRow.addWidget(self.rotSpin)
        dec = QPushButton(i18n.t("minus_one_deg")); dec.clicked.connect(lambda: self._bump_rotation(-1))
        inc = QPushButton(i18n.t("plus_one_deg")); inc.clicked.connect(lambda: self._bump_rotation(1))
        rotRow.addWidget(dec); rotRow.addWidget(inc)
        el.addLayout(rotRow)

        cprRow = QHBoxLayout()
        cprRow.addWidget(QLabel(i18n.t("counts_per_rev")))
        self.cprSpin = QSpinBox()
        self.cprSpin.setRange(4, 600000)
        self.cprSpin.setValue(4096)
        cprRow.addWidget(self.cprSpin)
        setCpr = QPushButton(i18n.t("set_cpr")); setCpr.clicked.connect(self._set_cpr)
        cprRow.addWidget(setCpr)
        el.addLayout(cprRow)

        for key, fn in [("recenter", self._recenter),
                        ("reset_zindex", self._reset_zindex),
                        ("calibrate_encoder", self._calibrate_encoder)]:
            b = QPushButton(i18n.t(key)); b.clicked.connect(fn)
            el.addWidget(b)
        el.addStretch(1)
        lay.addWidget(enc, 1)

        # pedals
        ped = QFrame(); ped.setObjectName("Card")
        pl = QVBoxLayout(ped)
        pl.setContentsMargins(16, 16, 16, 16)
        t = QLabel(i18n.t("pedals")); t.setObjectName("CardTitle")
        pl.addWidget(t)
        self.pedalAuto = QLabel("")
        self.pedalAuto.setObjectName("AppSub")
        pl.addWidget(self.pedalAuto)
        b = QPushButton(i18n.t("recalib_pedals")); b.setIcon(icon("recenter"))
        b.clicked.connect(self._recalib_pedals)
        pl.addWidget(b)
        pl.addStretch(1)
        lay.addWidget(ped, 1)

        # shifter + load cell
        sh = QFrame(); sh.setObjectName("Card")
        sl = QVBoxLayout(sh)
        sl.setContentsMargins(16, 16, 16, 16)
        t = QLabel(i18n.t("shifter_loadcell")); t.setObjectName("CardTitle")
        sl.addWidget(t)
        self.lcSpin = QSpinBox(); self.lcSpin.setRange(1, 255); self.lcSpin.setValue(1)
        lcRow = QHBoxLayout(); lcRow.addWidget(QLabel(i18n.t("brake_loadcell")))
        lcRow.addWidget(self.lcSpin)
        b = QPushButton(i18n.t("set")); b.clicked.connect(self._set_loadcell)
        lcRow.addWidget(b)
        sl.addLayout(lcRow)
        sl.addStretch(1)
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
        t = QLabel(i18n.t("pc_profiles")); t.setObjectName("CardTitle")
        pl.addWidget(t)
        self.profileCombo = QComboBox()
        for i in range(1, 65):
            self.profileCombo.addItem(i18n.t("profile_n", i))
        pl.addWidget(self.profileCombo)
        row = QHBoxLayout()
        save = QPushButton(i18n.t("save")); save.setObjectName("Primary")
        save.setIcon(icon("save")); save.clicked.connect(self._save_profile)
        load = QPushButton(i18n.t("load")); load.setIcon(icon("save"))
        load.clicked.connect(self._load_profile)
        row.addWidget(save); row.addWidget(load)
        pl.addLayout(row)
        pl.addStretch(1)
        page_l.addWidget(prof, 1)

        # eeprom / device
        dev = QFrame(); dev.setObjectName("Card")
        dl = QVBoxLayout(dev)
        dl.setContentsMargins(16, 16, 16, 16)
        t = QLabel(i18n.t("wheel_memory")); t.setObjectName("CardTitle")
        dl.addWidget(t)
        b1 = QPushButton(i18n.t("save_all_eeprom")); b1.setIcon(icon("eeprom"))
        b1.clicked.connect(self._save_eeprom)
        dl.addWidget(b1)
        b2 = QPushButton(i18n.t("read_settings")); b2.setIcon(icon("refresh"))
        b2.clicked.connect(self._poll_serial)
        dl.addWidget(b2)
        b3 = QPushButton(i18n.t("read_firmware")); b3.setIcon(icon("refresh"))
        b3.clicked.connect(self._read_firmware)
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
        t = QLabel(i18n.t("fw_capabilities")); t.setObjectName("CardTitle")
        il.addWidget(t)
        self.fwInfoLabel = QLabel(i18n.t("connect_to_read_fw"))
        self.fwInfoLabel.setWordWrap(True)
        self.fwInfoLabel.setObjectName("AppSub")
        il.addWidget(self.fwInfoLabel)
        lay.addWidget(info)

        serial = QFrame(); serial.setObjectName("Card")
        sl = QVBoxLayout(serial)
        sl.setContentsMargins(16, 16, 16, 16)
        t = QLabel(i18n.t("serial_utilities")); t.setObjectName("CardTitle")
        sl.addWidget(t)
        row = QHBoxLayout()
        for key, fn in [("read_buffer", self._read_buffer),
                        ("clear_buffer", self._clear_buffer),
                        ("show_info", self._show_info)]:
            b = QPushButton(i18n.t(key)); b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        sl.addLayout(row)
        lay.addWidget(serial)

        log = QFrame(); log.setObjectName("Card")
        ll = QVBoxLayout(log)
        ll.setContentsMargins(16, 16, 16, 16)
        t = QLabel(i18n.t("activity")); t.setObjectName("CardTitle")
        ll.addWidget(t)
        self.logBox = QLineEdit()
        self.logBox.setReadOnly(True)
        self.logBox.setPlaceholderText(i18n.t("events_placeholder"))
        ll.addWidget(self.logBox)
        lay.addWidget(log, 1)
        return page

    # ---------------------------------------------------------- connections
    def _refresh_ports(self):
        current = self.portCombo.currentText()
        self.portCombo.clear()
        for p in SerialLink.list_ports():
            self.portCombo.addItem(p)
        if current:
            ix = self.portCombo.findText(current)
            if ix >= 0:
                self.portCombo.setCurrentIndex(ix)

    def _toggle_connect(self):
        if self._connected:
            self.worker.disconnect()
            self.hid.close()
            self._connected = False
            self.connectBtn.setText(i18n.t("connect"))
            self.connectBtn.setIcon(icon("connect"))
            self.statusPill.set_text(i18n.t("offline")); self.statusPill.set_kind("idle")
            if hasattr(self, "dashStack"):
                self.dashStack.setCurrentIndex(0)
            if hasattr(self, "_mi_connect"):
                self._mi_connect.setText(i18n.t("mi_connect"))
                self._mi_connect.setIcon(icon("connect"))
            self._update_statusbar()
            self._log(i18n.t("log_disconnected"))
            return
        port = self.portCombo.currentText()
        if not port:
            QMessageBox.warning(self, i18n.t("no_port"), i18n.t("select_com_first"))
            return
        if self.worker.connect(port):
            self._connected = True
            self.connectBtn.setText(i18n.t("disconnect"))
            self.statusPill.set_text(i18n.t("connected")); self.statusPill.set_kind("ok")
            if hasattr(self, "dashStack"):
                self.dashStack.setCurrentIndex(1)
            if hasattr(self, "_mi_connect"):
                self._mi_connect.setText(i18n.t("mi_disconnect"))
            self._update_statusbar()
            self._log(i18n.t("log_connected_to", port))
            self._read_firmware()
            if self.hid.open():
                self.hid.start()
                self.hidInfo.setText(f"HID: {self.hid.info.get('product', 'wheel')}")
        else:
            self.statusPill.set_text(i18n.t("error")); self.statusPill.set_kind("bad")
            self._update_statusbar()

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
        lines = [i18n.t("fw_options_header", fw.label)]
        for letter, (name, _define) in FW_OPTIONS.items():
            if fw.has(letter):
                lines.append(f"  • {name}")
        self.fwInfoLabel.setText("\n".join(lines))
        self._update_statusbar()
        self._log(i18n.t("log_fw_read", fw.label, len(fw.options)))

    def _on_error(self, msg: str):
        self._log(i18n.t("log_error", msg))

    # ---------------------------------------------------------- HID updates
    def _on_hid(self, state: dict):
        axes = state.get("axes", {})
        norm = {"X": 32767, "Y": 32767, "Z": 2047, "RX": 2047, "RY": 2047}
        for name, ab in self.axisBars.items():
            raw = axes.get(name, 0)
            ab.set_value(raw, raw / norm.get(name, 32767))
        if "X" in axes:
            rot = self.settings.rotation if self.settings else 900
            deg = axes["X"] / 32767 * rot
            self.wheel.set_angle(deg)
            self.angleValue.setText(f"{deg:.1f}")
        if state.get("buttons"):
            self.buttons.set_states(state["buttons"])
        hat = state.get("hat", 0)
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
        self._log(i18n.t("log_gains_applied"))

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
        pwm_bytes = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80]
        if idx < len(pwm_bytes):
            self.worker.link.set_pwm(pwm_bytes[idx])
            self._log(i18n.t("log_pwm_mode", idx))

    def _save_eeprom(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.save_eeprom()
            self._log(i18n.t("log_eeprom_saved") if ok else i18n.t("log_eeprom_failed"))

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
        self._log(i18n.t("log_defaults_loaded"))

    # ------------------------------------------------------- calibration
    def _bump_rotation(self, delta: int):
        self.rotSpin.setValue(self.rotSpin.value() + delta)
        if self.worker.link and self.worker.link.is_open:
            self.worker.link.set_rotation(self.rotSpin.value())

    def _set_cpr(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.set_cpr(self.cprSpin.value())
            self._log(i18n.t("log_cpr_set") if ok else i18n.t("log_cpr_failed"))

    def _recenter(self):
        if self.worker.link and self.worker.link.is_open:
            r = self.worker.link.recenter_wheel()
            self._log(i18n.t("log_recenter", r))

    def _reset_zindex(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.reset_zindex()
            self._log(i18n.t("log_zindex_reset") if ok else i18n.t("log_zindex_unsupported"))

    def _calibrate_encoder(self):
        if self.worker.link and self.worker.link.is_open:
            self.worker.link.command("R", wait_line=False)
            self._log(i18n.t("log_encoder_cal"))

    def _recalib_pedals(self):
        if self.worker.link and self.worker.link.is_open:
            r = self.worker.link.recalibrate_pedals()
            self.pedalAuto.setText(i18n.t("log_pedal_started") if r else "")
            self._log(i18n.t("log_pedal_recal"))

    def _set_loadcell(self):
        if self.worker.link and self.worker.link.is_open:
            ok = self.worker.link.set_brake_loadcell(self.lcSpin.value())
            self._log(i18n.t("log_loadcell_set") if ok else i18n.t("log_loadcell_failed"))

    # ---------------------------------------------------------- profiles
    def _save_profile(self):
        os.makedirs(PROFILES_DIR, exist_ok=True)
        idx = self.profileCombo.currentIndex() + 1
        data = {k: s.value() for k, s in self.sliders.items()}
        data["effects"] = sum(1 << i for i, c in enumerate(self.effectChecks) if c.isChecked())
        path = os.path.join(PROFILES_DIR, f"profile{idx}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        self._log(i18n.t("log_profile_saved", idx))

    def _load_profile(self):
        idx = self.profileCombo.currentIndex() + 1
        path = os.path.join(PROFILES_DIR, f"profile{idx}.json")
        if not os.path.exists(path):
            self._log(i18n.t("log_profile_notfound", idx))
            return
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        self._suppress_slider_signals = True
        for k, v in data.items():
            if k in self.sliders:
                self.sliders[k].setValue(int(v))
                self.sliderLabels[k].setText(str(int(v)))
        self._suppress_slider_signals = False
        self._log(i18n.t("log_profile_loaded", idx))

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
            self._log(i18n.t("log_settings", r[:80]))

    def _clear_buffer(self):
        if self.worker.link and self.worker.link.is_open:
            if self.worker.link._ser:
                self.worker.link._ser.reset_input_buffer()
            self._log(i18n.t("log_buffer_cleared"))

    def _show_info(self):
        info = [i18n.t("log_app_info", branding_name(), branding_sub())]
        if self.fw:
            info.append(i18n.t("log_fw_info", self.fw.label))
        if self.settings:
            info.append(i18n.t("log_rot_cpr", self.settings.rotation, self.settings.cpr))
        info.append(i18n.t("log_port_info", self.portCombo.currentText() or "—"))
        self._log("\n".join(info))

    def _log(self, msg: str):
        stamp = time.strftime("%H:%M:%S")
        self.logBox.setText(f"[{stamp}] {msg}")


# ===========================================================================
APP_USER_MODEL_ID = "ForzaWheelfix.WheelControl"


def _set_app_user_model_id() -> None:
    """Give this process a stable AppUserModelID so Windows shows the right
    taskbar icon and groups its windows correctly (best-effort on Windows)."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.OleDLL("shell32").SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def main():
    _set_app_user_model_id()
    app = QApplication(sys.argv)
    app.setStyleSheet(theme.QSS)
    if os.path.exists(APP_ICO):
        app.setWindowIcon(QIcon(APP_ICO))
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()