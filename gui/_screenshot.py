import sys, os, math
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
import theme, i18n
from main_window import MainWindow

HERE = os.path.dirname(os.path.abspath(__file__))
app = QApplication(sys.argv)
app.setStyleSheet(theme.QSS)
win = MainWindow()
win.resize(1280, 820)
win.show()
app.processEvents()


def populate():
    win.fwBadge.setText("fw-v250 hx")
    win.statusPill.set_text(i18n.t("connected")); win.statusPill.set_kind("ok")
    win._suppress_slider_signals = True
    for k, v in {"rotation": 900, "general": 100, "damper": 50, "friction": 50,
                 "constant": 100, "periodic": 100, "spring": 100, "inertia": 0,
                 "center": 70, "stop": 0, "mintorque": 0}.items():
        if k in win.sliders:
            win.sliders[k].setValue(v); win.sliderLabels[k].setText(str(v))
    win._suppress_slider_signals = False
    for i in range(80):
        win.monitor.push(math.sin(i / 6) * 40, math.cos(i / 7) * 25)
    win.monitor.set_active(True)
    win.wheel.set_angle(35); win.wheel.set_hub_text("35.0°"); win.wheel.set_ffb_vector(0.6, 0.3)
    for name, (raw, norm) in {"X": (11468, 32767), "Y": (2048, 32767), "Z": (1024, 2047),
                              "RX": (-512, 2047), "RY": (300, 2047)}.items():
        win.axisBars[name].set_value(raw, raw / norm)
    win.buttons.set_states([True, True, False, True, False, False, True, False, True,
                            False, False, False, True, False, False, False, False, False,
                            False, False, False, False, False, False])
    win.encA.set_on(True); win.encB.set_on(True); win.encZ.set_on(True)
    win.hidInfo.setText("HID: Logitech G HUB G29 Driving Force")
    win._log(i18n.t("log_connected_to", "COM5"))
    app.processEvents()


def snap(path):
    img = QImage(win.size(), QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(theme.BG))
    win.render(img)
    img.save(path)


# English
i18n.set_language("en")
win._retranslate(); populate()
snap(os.path.join(HERE, "..", "build", "gui_en.png"))

# Turkish (dashboard)
i18n.set_language("tr")
win._retranslate(); populate()
snap(os.path.join(HERE, "..", "build", "gui_tr.png"))

# Turkish (Force Feedback tab)
win.tabs.setCurrentIndex(1)
app.processEvents()
snap(os.path.join(HERE, "..", "build", "gui_tr_ffb.png"))

with open(os.path.join(HERE, "..", "build", "gui_shots.status"), "w") as f:
    f.write("done")
win.close()