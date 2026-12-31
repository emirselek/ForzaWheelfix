"""
build_icons.py - download Tabler icon SVGs and render app icon + UI icons.

Assets: Tabler Icons (MIT, github.com/tabler/tabler-icons), fetched from the
repo's raw outline SVGs (stable, no rate-limit). Recoloured to our palette and
rasterised to PNG (QIcons / tabs / buttons) plus a multi-size .ico app icon.

Run:  python build_icons.py
Outputs: gui/assets/*.png and gui/app.ico
"""
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
os.makedirs(ASSETS, exist_ok=True)

RAW = "https://raw.githubusercontent.com/tabler/tabler-icons/main/icons/outline/"

# Palette (match theme.py)
ACCENT = "#4f8cff"
WHITE = "#ffffff"
DIM = "#9aa3b2"
GOOD = "#3fb950"

# key -> (tabler outline icon name, stroke colour)
ICONS = {
    # tabs
    "tab_dashboard":   ("steering-wheel", ACCENT),
    "tab_ffb":         ("gauge", ACCENT),
    "tab_calibration": ("settings", ACCENT),
    "tab_profiles":    ("device-floppy", ACCENT),
    "tab_system":      ("cpu", ACCENT),
    # top bar / actions
    "connect":         ("plug", GOOD),
    "refresh":         ("refresh", DIM),
    "save":            ("device-floppy", DIM),
    "apply":           ("check", GOOD),
    "defaults":        ("restore", DIM),
    "recenter":        ("crosshair", DIM),
    "eeprom":          ("database", DIM),
}


def fetch_svg(name: str) -> str:
    req = urllib.request.Request(RAW + name + ".svg",
                                 headers={"User-Agent": "ForzaWheelfix/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8")


def recolor(svg: str, color: str) -> str:
    return svg.replace("currentColor", color)


def render_svg(svg: str, size: int):
    from PySide6.QtGui import QImage, QPainter, QColor
    from PySide6.QtSvg import QSvgRenderer
    from PySide6.QtCore import QByteArray
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    renderer.render(p)
    p.end()
    return img


def make_app_icon(size: int):
    """Rounded accent-gradient tile with a white steering wheel."""
    from PySide6.QtGui import QImage, QPainter, QColor, QPen, QBrush, QRadialGradient
    from PySide6.QtCore import Qt, QRectF, QPointF
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    # rounded-square accent background
    grad = QRadialGradient(QPointF(size * 0.35, size * 0.3), size * 1.2)
    grad.setColorAt(0, QColor("#6a9eff"))
    grad.setColorAt(1, QColor("#2f5fd0"))
    p.setBrush(QBrush(grad))
    p.setPen(Qt.NoPen)
    radius = int(size * 0.22)
    p.drawRoundedRect(QRectF(0, 0, size, size), radius, radius)
    p.end()
    # white wheel centred
    wheel = render_svg(recolor(fetch_svg("steering-wheel"), WHITE), int(size * 0.62))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    off = int(size * 0.19)
    p.drawImage(off, off, wheel)
    p.end()
    return img


def main():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)

    for key, (name, color) in ICONS.items():
        try:
            svg = recolor(fetch_svg(name), color)
            img = render_svg(svg, 256)
            out = os.path.join(ASSETS, f"{key}.png")
            img.save(out)
            print(f"  {key} <- tabler:{name}")
            time.sleep(0.15)
        except Exception as e:
            print(f"  !! {key} ({name}): {e}")

    # logo (accent wheel on transparent) for the top bar
    try:
        logo = render_svg(recolor(fetch_svg("steering-wheel"), ACCENT), 256)
        logo.save(os.path.join(ASSETS, "logo.png"))
        print("  logo <- tabler:steering-wheel")
    except Exception as e:
        print(f"  !! logo: {e}")

    # multi-size app icon
    ico_path = os.path.join(HERE, "app.ico")
    try:
        from PIL import Image
        import tempfile
        sizes = [16, 24, 32, 48, 64, 128, 256]
        imgs = []
        tmpdir = tempfile.mkdtemp()
        for s in sizes:
            tmp = os.path.join(tmpdir, f"ico_{s}.png")
            make_app_icon(s).save(tmp)
            imgs.append(Image.open(tmp).convert("RGBA"))
        imgs[0].save(ico_path, format="ICO",
                     sizes=[(s, s) for s in sizes], append_images=imgs[1:])
        print(f"  app.ico (multi-size): {ico_path}")
    except ImportError:
        make_app_icon(256).save(ico_path.replace(".ico", ".png"))
        print("  (Pillow missing) saved app.png instead of .ico")

    print("DONE")


if __name__ == "__main__":
    main()