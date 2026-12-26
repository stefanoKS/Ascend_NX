"""Explicit desktop palettes. Keep CAD materials, selection colors and saved models separate."""
from functools import lru_cache
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette

from ui.style import STYLE
from .workspace_skin import CHROME


def palette(dark):
    p = QPalette()
    for key, day, night in (
        ("Window", "#f5f7f9", "#1f2b35"), ("WindowText", "#193344", "#edf4f8"),
        ("Base", "#ffffff", "#15212b"), ("AlternateBase", "#eef4f8", "#263745"),
        ("Text", "#142c39", "#e9f1f5"), ("Button", "#edf2f5", "#304451"),
        ("ButtonText", "#153443", "#f0f6fa"), ("Light", "#ffffff", "#556a7a"),
        ("Midlight", "#c9d5db", "#3d5361"), ("Mid", "#9dafba", "#344c5c"),
        ("Dark", "#586e7a", "#0e1920"), ("Shadow", "#3e5563", "#0e161c"),
        ("ToolTipBase", "#152f45", "#d3e9f4"), ("ToolTipText", "#ffffff", "#142c3a"),
        ("PlaceholderText", "#526674", "#aec3ce"), ("Link", "#006486", "#8bdcf6"),
        ("LinkVisited", "#654c99", "#dcc2ff"), ("Highlight", "#a2d8ef", "#176184"),
        ("HighlightedText", "#102e42", "#ffffff"), ("BrightText", "#ffffff", "#ffffff"),
    ):
        p.setColor(getattr(QPalette.ColorRole,key), QColor(night if dark else day))
    for role in (QPalette.Text, QPalette.WindowText, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor("#96acba" if dark else "#627985"))
    return p


# Inline task styles and the shell use the same conversion. Resolve foreground,
# surface and border *roles* separately. Do not recolor selectors, canvas pixels,
# material swatches, vector art, alert stripes or amber active-input highlights.
_COLOR = re.compile(r"(?<!\w)(?:#[0-9a-f]{6}|#[0-9a-f]{3}|white|black)(?!\w)", re.I)
_DECL = re.compile(r"(?P<role>[\w-]+)\s*:\s*(?P<value>[^;{}]+)")
_BLOCK = re.compile(r"([^{}]*)\{([^{}]*)\}")
_AMBER = ("#ffda59","#ffe382","#ffd86c","#ffde73","#ffdc67","#ffde59")
_PALETTE = {
    "#00647c":"#00596d", "#152f45":"#162938", "#006681":"#006c86",
    "#f7f9fb":"#1f2b35", "#f5f6f7":"#21303c", "#e2e8eb":"#2c4351",
    "#fff1de":"#563c20", "#fff1cf":"#58441e", "#edf1f2":"#203643",
    "#e9f3f5":"#223e49", "#d7eff6":"#304f62", "#b8e3f1":"#145775",
    "#d2edee":"#155574", "#deefef":"#1b516a", "#eaf1f4":"#304552",
    "#e3edf4":"#293c49", "#e1f1f2":"#25485c", "#c2e8f3":"#275d76",
    "#ffda59":"#ffda59", "#ffe382":"#ffe382",
}


def _mapped(value, role, amber):
    value = value.lower()
    rgb = QColor(value)
    if not rgb.isValid():
        return value
    r,g,b,_ = rgb.getRgb()
    lum = (r*3+g*6+b)/10
    if "border" in role:
        return "#486171" if lum > 170 else value
    if "background" in role:
        if value in _PALETTE:
            return _PALETTE[value]
        if value in _AMBER or lum < 150:
            return value
        if g-r > 15 or b-r > 15:
            return "#304e60"
        return "#263642" if lum < 250 else "#1d2c37"
    if "color" in role:
        if amber:
            return "#162933"
        if lum > 204:
            return value
        if r > b+38:
            return "#ffc184" if g > 60 else "#ffa196"
        if g > r+48 and g > b+24:
            return "#8be2b2"
        if b > r+73 or g > r+64:
            return "#9adef5"
        return "#b8ceda" if lum > 108 else "#e7f0f6"
    return value


def _body(plain):
    amber = any(rgb in plain.lower() for rgb in _AMBER)
    def change(m):
        role, value = m["role"], m["value"]
        return role+":"+_COLOR.sub(lambda x:_mapped(x.group(),role,amber), value)
    return _DECL.sub(change,plain)


@lru_cache(maxsize=384)
def dark_style(source):
    if not source:
        return ""
    if "{" not in source:
        return _body(source)
    return _BLOCK.sub(lambda m:m[1]+"{"+_body(m[2])+"}",source)


EXTRA = """
QDialog, QMenu, QMessageBox, QWidget#shell {background:#f7f9fb;}
QMenu::item, QDialog QLabel, QDialog QRadioButton, QDialog QCheckBox {color:#173444;}
QGroupBox {border:1px solid #adbcc5; margin-top:7px; padding-top:6px;}
QGroupBox::title {subcontrol-origin:margin; left:5px; padding:0 3px;}
QSpinBox, QDoubleSpinBox {min-height:20px;}
QLabel:disabled, QCheckBox:disabled, QRadioButton:disabled {color:#778b97;}
QToolButton#languageSwitch, QToolButton#themeSwitch {min-height:18px;}
"""
NIGHT = """
QMainWindow, QDialog, QMessageBox, #shell, #status, #stripe, #nav, #editor {background:#1f2b35;}
#ribbon, QFrame#ribbonGroup, #ribbonGroup QLabel#groupCaption {background:#243643;}
QAbstractItemView, QComboBox QAbstractItemView, QTreeWidget, #nav QTreeWidget, QListWidget,
 QComboBox, QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox, #finder, #stripe QComboBox {
    color:#edf4f7; background:#15212b; selection-background-color:#155775; selection-color:#ffffff;}
QHeaderView, QHeaderView::section, QTableCornerButton::section {color:#e9f2f7; background:#2c4150;}
QToolButton:hover, #ribbon QToolButton:hover, QPushButton:hover {background:#365464;}
QPushButton, QTabBar::tab {color:#e4eff4; background:#304551;}
QMenu {background:#223441;}
QMenu::item:selected, QTreeWidget::item:selected, QListWidget::item:selected {background:#165979; color:white;}
QPushButton#primary:enabled {background:#006b84; color:white;}
QAbstractItemView:disabled, QLineEdit:disabled, QComboBox:disabled, QPushButton:disabled {
    color:#97acba; background:#2b3c49;}
QToolTip {color:#102639; background:#dfedf5;}
"""


def sheet(dark, japanese):
    source = STYLE + CHROME + EXTRA
    if dark:
        source = dark_style(source) + NIGHT
    if japanese:
        source = source.replace("font-family:'Segoe UI'", "font-family:'Yu Gothic UI','Meiryo','Segoe UI'")
    return source


def apply_desktop(app):
    from PySide6.QtGui import QGuiApplication
    app.setStyle("Fusion")
    hints=QGuiApplication.styleHints()
    if hasattr(hints,"setColorScheme"):
        hints.setColorScheme(Qt.ColorScheme.Light)
    app.setPalette(palette(False))
