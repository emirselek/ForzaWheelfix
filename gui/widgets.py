"""
widgets.py - custom live-display widgets for the wheel control GUI.

All widgets are pure Qt ( QPainter ), themed to match theme.py, and consume
live values pushed from the main window's polling threads.
"""

from __future__ import annotations

import math
import time
from collections import deque

from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QPainter, QColor, QPen, QBrush, QFont,
                           QPainterPath, QRadialGradient, QPolygonF)
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QFrame

import theme


def _round_pen(color, width):
    """QPen with a round cap (PySide6 QPen has no capRound kwarg)."""
    pen = QPen(QColor(color), width)
    pen.setCapStyle(Qt.RoundCap)
    return pen


# --------------------------------------------------------------------------
class WheelDisplay(QWidget):
    """Animated steering-wheel rim that rotates with the live wheel angle,
    with a centre hub showing the angle in degrees. Branding-agnostic: the
    hub text is set by the app (user's own logo/name can replace it)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(220, 220)
        self._angle = 0.0          # degrees
        self._hub_text = ""
        self._ffb_x = 0.0
        self._ffb_y = 0.0
        self._smoothing = 0.0      # 0..1 visual smoothing of the angle

    def set_angle(self, deg: float) -> None:
        self._angle = deg
        self.update()

    def set_hub_text(self, text: str) -> None:
        self._hub_text = text
        self.update()

    def set_ffb_vector(self, x: float, y: float) -> None:
        self._ffb_x, self._ffb_y = x, y
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        try:
            self._paint(p)
        finally:
            p.end()

    def _paint(self, p):
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        R = min(w, h) / 2 - 12

        # outer rim
        pen = QPen(QColor(theme.BORDER), 14)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(cx, cy), R, R)

        # rim grip accents (rotate with the wheel)
        p.save()
        p.translate(cx, cy)
        p.rotate(self._angle)
        accent = _round_pen(theme.ACCENT, 6)
        p.setPen(accent)
        for a in (0, 90, 180, 270):
            p.drawLine(QPointF(0, -R + 8), QPointF(0, -R + 22))
        # top centre marker
        p.setPen(_round_pen(theme.BAD, 6))
        p.drawLine(QPointF(0, -R + 4), QPointF(0, -R + 16))
        p.restore()

        # FFB vector (only draw if non-zero)
        if abs(self._ffb_x) > 0.01 or abs(self._ffb_y) > 0.01:
            mag = math.hypot(self._ffb_x, self._ffb_y)
            ang = math.atan2(self._ffb_y, self._ffb_x)
            length = min(R - 24, mag * (R - 24))
            p.setPen(_round_pen(theme.GOOD, 4))
            p.drawLine(QPointF(cx, cy),
                       QPointF(cx + math.cos(ang) * length,
                               cy + math.sin(ang) * length))

        # hub
        hub_r = R * 0.42
        grad = QRadialGradient(QPointF(cx, cy - hub_r * 0.3), hub_r * 1.4)
        grad.setColorAt(0, QColor(theme.BG_HOVER))
        grad.setColorAt(1, QColor(theme.BG_PANEL))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawEllipse(QPointF(cx, cy), hub_r, hub_r)

        if self._hub_text:
            p.setPen(QColor(theme.TEXT))
            f = QFont("Segoe UI", 16, QFont.Bold)
            p.setFont(f)
            p.drawText(QRectF(cx - hub_r, cy - hub_r / 2, hub_r * 2, hub_r),
                       Qt.AlignCenter, self._hub_text)


# --------------------------------------------------------------------------
class AxisBar(QWidget):
    """Vertical live bar for one axis with a numeric readout and label."""

    def __init__(self, name: str, parent=None):
        super().__init__(parent)
        self.name = name
        self.color = QColor(theme.AXIS_COLORS.get(name, theme.ACCENT))
        self._value = 0.0          # normalised -1..1
        self._raw = 0
        self.setMinimumWidth(46)
        self.setMaximumWidth(60)

    def set_value(self, raw: int, normalised: float) -> None:
        self._raw = raw
        self._value = max(-1.0, min(1.0, normalised))
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        bar_w = 14
        bx = (w - bar_w) / 2
        top, bottom = 22, h - 18
        mid = (top + bottom) / 2

        # trough
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.BG_INPUT))
        p.drawRoundedRect(QRectF(bx, top, bar_w, bottom - top), 7, 7)

        # value fill (from centre)
        v = self._value
        fill_h = abs(v) * (bottom - top) / 2
        if fill_h > 1:
            if v >= 0:
                rect = QRectF(bx, mid, bar_w, fill_h)
            else:
                rect = QRectF(bx, mid - fill_h, bar_w, fill_h)
            p.setBrush(self.color)
            p.drawRoundedRect(rect, 7, 7)

        # centre tick
        p.setPen(QPen(QColor(theme.TEXT_FAINT), 1))
        p.drawLine(QRectF(bx - 3, mid, bar_w + 6, 0).topLeft(),
                   QPointF(bx + bar_w + 3, mid))

        # labels
        p.setPen(QColor(theme.TEXT))
        f = QFont("Segoe UI", 9, QFont.Bold)
        p.setFont(f)
        p.drawText(QRectF(0, 0, w, 18), Qt.AlignCenter, self.name)
        p.setPen(QColor(theme.TEXT_DIM))
        f2 = QFont("Segoe UI", 8)
        p.setFont(f2)
        p.drawText(QRectF(0, h - 16, w, 16), Qt.AlignCenter, str(self._raw))
        p.end()


# --------------------------------------------------------------------------
class ButtonGrid(QWidget):
    """Grid of live button indicators (lit = accent, unlit = dim)."""

    def __init__(self, count: int = 24, parent=None):
        super().__init__(parent)
        self.count = count
        self._lit = [False] * count
        self._labels = [str(i + 1) for i in range(count)]
        self.setMinimumHeight(90)

    def set_count(self, count: int) -> None:
        self.count = count
        self._lit = [False] * count
        self._labels = [str(i + 1) for i in range(count)]
        self.updateGeometry()
        self.update()

    def set_states(self, states) -> None:
        n = min(len(states), self.count)
        for i in range(n):
            self._lit[i] = bool(states[i])
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        cols = max(1, w // 34)
        cell = 30
        gap = 4
        for i in range(self.count):
            r, c = divmod(i, cols)
            x = c * (cell + gap) + 4
            y = r * (cell + gap) + 4
            rect = QRectF(x, y, cell, cell)
            if self._lit[i]:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(theme.ACCENT))
                p.drawRoundedRect(rect, 7, 7)
                p.setPen(QColor("#ffffff"))
            else:
                p.setPen(QPen(QColor(theme.BORDER), 1))
                p.setBrush(QColor(theme.BG_INPUT))
                p.drawRoundedRect(rect, 7, 7)
                p.setPen(QColor(theme.TEXT_FAINT))
            f = QFont("Segoe UI", 8, QFont.Bold)
            p.setFont(f)
            p.drawText(rect, Qt.AlignCenter, self._labels[i])
        p.end()


# --------------------------------------------------------------------------
class FfbMonitor(QWidget):
    """Scrolling real-time graph of the FFB vector magnitude + axes,
    driven by the serial FFB-monitor stream (or the HID FFB readback)."""

    def __init__(self, points: int = 300, parent=None):
        super().__init__(parent)
        self.points = points
        self._x = deque(maxlen=points)
        self._y = deque(maxlen=points)
        self._mag = deque(maxlen=points)
        self.setMinimumHeight(140)
        self._active = False

    def set_active(self, on: bool) -> None:
        self._active = on
        if not on:
            self._x.clear(); self._y.clear(); self._mag.clear()
        self.update()

    def push(self, x: float, y: float) -> None:
        self._x.append(x)
        self._y.append(y)
        self._mag.append(math.hypot(x, y))
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        # background grid
        p.setPen(QPen(QColor(theme.BORDER_SOFT), 1))
        for i in range(1, 4):
            y = h * i / 4
            p.drawLine(0, int(y), w, int(y))

        if not self._active or not self._mag:
            p.setPen(QColor(theme.TEXT_FAINT))
            p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter,
                       "FFB monitor idle")
            p.end()
            return

        n = len(self._mag)
        maxv = max(1.0, max(self._mag))

        def plot(series, color):
            pen = QPen(QColor(color), 2)
            p.setPen(pen)
            prev = None
            for i, val in enumerate(series):
                x = w * i / max(1, n - 1)
                y = h / 2 - (val / maxv) * (h / 2 - 6)
                pt = QPointF(x, y)
                if prev is not None:
                    p.drawLine(prev, pt)
                prev = pt

        plot(self._x, theme.AXIS_COLORS["X"])
        plot(self._y, theme.AXIS_COLORS["Y"])
        plot(self._mag, theme.ACCENT)

        # legend
        p.setPen(QColor(theme.TEXT_DIM))
        f = QFont("Segoe UI", 8)
        p.setFont(f)
        p.drawText(QRectF(6, 4, 200, 14), Qt.AlignLeft,
                   f"peak {maxv:.0f}   X / Y / |F|")
        p.end()


# --------------------------------------------------------------------------
class StatusPill(QLabel):
    """Coloured rounded status pill (Connected / Offline / Busy ...)."""

    def __init__(self, text: str, kind: str = "idle", parent=None):
        super().__init__(text, parent)
        self.setObjectName("StatusPill")
        self.set_kind(kind)

    def set_kind(self, kind: str) -> None:
        colors = {"ok": theme.GOOD, "warn": theme.WARN, "bad": theme.BAD,
                  "idle": theme.TEXT_FAINT, "accent": theme.ACCENT}
        c = colors.get(kind, theme.TEXT_FAINT)
        bg = QColor(c)
        bg.setAlpha(40)
        self.setStyleSheet(
            f"QLabel#StatusPill {{ background: {bg.name()};"
            f" color: {c}; border: 1px solid {c}; }}"
        )

    def set_text(self, text: str) -> None:
        self.setText(text)


# --------------------------------------------------------------------------
class EncoderStateDot(QWidget):
    """Small labelled dot showing an encoder A/B/Z state (lit/unlit)."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        self.label = label
        self._on = False
        self.setFixedHeight(22)

    def set_on(self, on: bool) -> None:
        self._on = on
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = self.height()
        # dot
        d = 12
        cy = h / 2
        color = QColor(theme.GOOD) if self._on else QColor(theme.BORDER)
        p.setPen(Qt.NoPen)
        p.setBrush(color)
        p.drawEllipse(QPointF(8, cy), d / 2, d / 2)
        p.setPen(QColor(theme.TEXT_DIM))
        f = QFont("Segoe UI", 9)
        p.setFont(f)
        p.drawText(QRectF(20, 0, self.width() - 20, h),
                   Qt.AlignVCenter | Qt.AlignLeft, self.label)
        p.end()