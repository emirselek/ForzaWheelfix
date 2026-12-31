"""
theme.py - modern dark theme (Qt Style Sheets) for the wheel control GUI.

A clean, professional look: deep neutral background, one accent colour,
subtle borders, generous spacing, and clear typographic hierarchy. No
branding baked in - the app name / logo are injected by the main window.
"""

from __future__ import annotations

# Core palette (dark, neutral, single accent).
BG          = "#15171c"   # window background
BG_PANEL    = "#1c1f26"   # panel / card background
BG_INPUT    = "#23272f"   # input / slider trough
BG_HOVER    = "#2a2f39"
BORDER      = "#2e3440"
BORDER_SOFT = "#262b34"
TEXT        = "#e6e9ef"   # primary text
TEXT_DIM    = "#9aa3b2"   # secondary text
TEXT_FAINT  = "#6b7482"
ACCENT      = "#4f8cff"   # primary accent (cool blue)
ACCENT_DIM  = "#3a5a8f"
GOOD        = "#3fb950"   # connected / ok
WARN        = "#d29922"
BAD         = "#f85149"

# Axis bar colours (vivid but not neon), keyed by axis name.
AXIS_COLORS = {
    "X":  "#f85149",
    "Y":  "#3fb950",
    "Z":  "#d29922",
    "RX": "#4f8cff",
    "RY": "#bc8cff",
}

QSS = f"""
* {{
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
    color: {TEXT};
    outline: none;
}}

QWidget#Root {{
    background: {BG};
}}

/* ---- top bar ---- */
QFrame#TopBar {{
    background: {BG_PANEL};
    border-bottom: 1px solid {BORDER};
}}
QLabel#AppName {{
    font-size: 18px;
    font-weight: 700;
    color: {TEXT};
    letter-spacing: 0.5px;
}}
QLabel#AppSub {{
    font-size: 11px;
    color: {TEXT_FAINT};
}}
QLabel#FwBadge {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 10px;
    padding: 3px 10px;
    font-size: 12px;
    color: {ACCENT};
    font-weight: 600;
}}

/* ---- panels / cards ---- */
QFrame#Card {{
    background: {BG_PANEL};
    border: 1px solid {BORDER_SOFT};
    border-radius: 12px;
}}
QLabel#CardTitle {{
    font-size: 12px;
    font-weight: 700;
    color: {TEXT_DIM};
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QLabel#BigValue {{
    font-size: 30px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#Unit {{
    font-size: 13px;
    color: {TEXT_FAINT};
}}

/* ---- status pill ---- */
QLabel#StatusPill {{
    border-radius: 11px;
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 600;
}}

/* ---- buttons ---- */
QPushButton {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 7px 14px;
    font-weight: 600;
}}
QPushButton:hover {{
    background: {BG_HOVER};
    border-color: {ACCENT_DIM};
}}
QPushButton:pressed {{
    background: {BG_PANEL};
}}
QPushButton:disabled {{
    color: {TEXT_FAINT};
    background: {BG_PANEL};
}}
QPushButton#Primary {{
    background: {ACCENT};
    border: none;
    color: #ffffff;
}}
QPushButton#Primary:hover {{
    background: #6a9eff;
}}
QPushButton#Danger {{
    background: transparent;
    border: 1px solid {BAD};
    color: {BAD};
}}
QPushButton#Danger:hover {{
    background: #2a1a1c;
}}

/* ---- combo boxes ---- */
QComboBox {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 10px;
    min-width: 90px;
}}
QComboBox:hover {{ border-color: {ACCENT_DIM}; }}
QComboBox::drop-down {{
    border: none;
    width: 22px;
}}
QComboBox QAbstractItemView {{
    background: {BG_PANEL};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT_DIM};
    border-radius: 8px;
    padding: 4px;
}}

/* ---- line edits / spin boxes ---- */
QLineEdit, QSpinBox, QDoubleSpinBox {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 10px;
    selection-background-color: {ACCENT_DIM};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {ACCENT};
}}

/* ---- sliders ---- */
QSlider::groove:horizontal {{
    height: 6px;
    background: {BG_INPUT};
    border-radius: 3px;
}}
QSlider::sub-page:horizontal {{
    background: {ACCENT};
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: {TEXT};
    width: 16px;
    margin: -5px -5px -5px -5px;
    border-radius: 8px;
    border: 2px solid {BG_PANEL};
}}
QSlider::handle:horizontal:hover {{
    background: {ACCENT};
}}
QSlider:disabled::groove:horizontal {{ background: {BG_PANEL}; }}

/* ---- checkboxes ---- */
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{
    width: 18px; height: 18px;
    border-radius: 5px;
    border: 1px solid {BORDER};
    background: {BG_INPUT};
}}
QCheckBox::indicator:checked {{
    background: {ACCENT};
    border-color: {ACCENT};
}}

/* ---- tabs ---- */
QTabWidget::pane {{
    border: 1px solid {BORDER_SOFT};
    border-radius: 12px;
    top: -1px;
    background: {BG_PANEL};
}}
QTabBar::tab {{
    background: transparent;
    color: {TEXT_DIM};
    padding: 9px 18px;
    border: none;
    border-bottom: 2px solid transparent;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    color: {TEXT};
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover {{ color: {TEXT}; }}

/* ---- group boxes ---- */
QGroupBox {{
    border: 1px solid {BORDER_SOFT};
    border-radius: 10px;
    margin-top: 12px;
    padding-top: 8px;
    font-weight: 700;
    color: {TEXT_DIM};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
}}

/* ---- scroll areas ---- */
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{
    background: transparent; width: 10px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER}; border-radius: 5px; min-height: 30px;
}}
QScrollBar::handle:vertical:hover {{ background: {ACCENT_DIM}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}

/* ---- tooltips ---- */
QToolTip {{
    background: {BG_PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 8px;
}}

/* ---- menu bar ---- */
QMenuBar {{
    background: {BG_PANEL};
    border-bottom: 1px solid {BORDER};
    padding: 2px 6px;
}}
QMenuBar::item {{
    background: transparent;
    padding: 6px 12px;
    border-radius: 6px;
}}
QMenuBar::item:selected {{
    background: {BG_HOVER};
}}
QMenu {{
    background: {BG_PANEL};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 26px 7px 12px;
    border-radius: 6px;
}}
QMenu::item:selected {{
    background: {ACCENT_DIM};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER_SOFT};
    margin: 5px 6px;
}}

/* ---- status bar ---- */
QStatusBar {{
    background: {BG_PANEL};
    border-top: 1px solid {BORDER};
    color: {TEXT_DIM};
}}
QStatusBar::item {{ border: none; }}
QLabel#StatusHint {{ color: {TEXT_FAINT}; font-size: 12px; }}

/* ---- empty / onboarding state ---- */
QLabel#EmptyTitle {{
    font-size: 20px;
    font-weight: 700;
    color: {TEXT};
}}
QLabel#EmptyBody {{
    font-size: 13px;
    color: {TEXT_DIM};
}}
QLabel#EmptyStep {{
    font-size: 13px;
    color: {TEXT_DIM};
    font-family: "Consolas", "Segoe UI", monospace;
}}
"""