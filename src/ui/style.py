"""Desktop theme and original command icons."""

from functools import lru_cache

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .viewport.glyphs import GLYPHS, PATHS  # Re-export for legacy inventory consumers.
from .tool_icons import registered, svg_for


@lru_cache(maxsize=1536)
def _render_icon(key, light):
    result = render_svg(svg_for(key,light),key)
    if key in ("first_feature","previous_feature","next_feature","last_feature"):
        # Disabled timeline arrows remain visible at a history endpoint. Qt's
        # automatic disabled tint can be almost white on the pale resource bar.
        muted = render_svg(svg_for(key,light,muted=True),key)
        for size in muted.availableSizes():
            result.addPixmap(muted.pixmap(size,1.0),QIcon.Mode.Disabled)
    return result


def render_svg(markup, key):
    renderer = QSvgRenderer(markup.encode("utf-8"))
    if not renderer.isValid():
        raise ValueError(f"Invalid tool SVG for {key}")
    result = QIcon()
    # Render at the target pixel grids. Qt selects the appropriate physical
    # size for the current screen, including when a window moves between DPIs.
    for size in (16, 17, 19, 24, 25, 27, 32, 48, 64, 96):
        pix = QPixmap(size, size)
        pix.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pix)
        try:
            renderer.render(painter)
        finally:
            painter.end()
        result.addPixmap(pix)
    return result


def icon(key, light=False):
    """Return a detachable Qt icon. Unknown history types have no icon."""
    if not registered(key):
        return QIcon()
    return QIcon(_render_icon(key, bool(light)))


STYLE = """
QWidget {font-family:'Segoe UI'; font-size:13px; color:#223b50;}
QMainWindow, QDialog, QMessageBox, #shell { background:#f7f9fb; }
QDialog, QMessageBox, QCheckBox, QRadioButton { color:#223b50; }
QComboBox QAbstractItemView {background:white; color:#18384f; selection-color:#123d51; selection-background-color:#b8e3f1;}
QComboBox QAbstractItemView::item {padding:3px; min-height:19px;}
QToolButton#languageSwitch, QToolButton#themeSwitch {font-size:12px; font-weight:600; padding:3px 8px;}
QFrame#top {background:#152f45;}
#top QLabel, #top QToolButton {color:#f5fafc;}
#brand {font-size:15px; font-weight:700; padding:0 10px 0 2px;}
QLabel#heading {font-weight:600;font-size:17px;color:#183e59;}
QLabel#small {color:#536b80;font-size:12px;}
QLabel#feedback {background:#e9f3f5;padding:10px;border-radius:5px;font-weight:600;}
QToolButton {border:none; padding:4px 7px; border-radius:4px; background:transparent;}
#ribbon QToolButton {font-size:12px; padding:3px 6px; color:#173d55;}
#ribbon QToolButton:hover {background:#e1f1f2;color:#064650;}
QToolButton:hover, QToolButton:pressed {background:#dfedf5;}
#top QToolButton:hover {background:#34536b;}
QToolButton::menu-indicator {image:none;}
QToolButton:disabled {color:#9eaeb8;}
QTabBar::tab {padding:8px 13px; color:#365167;border-bottom:3px solid transparent;}
QTabBar::tab:selected {color:#006e71; border-bottom-color:#068b89;font-weight:600;}
QTabBar::tab:hover {background:#e7f0f6;}
#ribbon {background:#fff; border-top:1px solid #d9e3e9;border-bottom:1px solid #c8d5df;}
#nav,#editor {background:white;border:1px solid #d6e0e9;}
QLineEdit, QComboBox {background:#fff; border:1px solid #c5d4de;border-radius:4px;padding:5px 7px;min-height:18px;selection-color:white;selection-background-color:#007d80;}
QComboBox {padding-right:18px;}
QLineEdit:focus, QComboBox:focus {border-color:#008780;}
#finder {background:#29475f; border:1px solid #547288; color:white;selection-background-color:#007d80;}
#finder:focus {border-color:#75ccca;}
QPushButton {background:#f2f6fa;border:1px solid #c3d3df;padding:6px 8px;border-radius:4px;font-weight:600;}
QPushButton:hover, QPushButton:checked {background:#d3efec;border-color:#00958d;}
QPushButton#primary {background:#087f7c;border-color:#087f7c;color:white;}
QPushButton#primary:hover {background:#006662;}
QPushButton:disabled, QPushButton#primary:disabled {background:#e5ebef; color:#8898a6;border-color:#d9e0e5;}
QAbstractItemView, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox {
    color:#18384f;background:#ffffff;alternate-background-color:#f0f6f9;
    border:1px solid #c4d4df;border-radius:4px;
    selection-color:#063b46;selection-background-color:#c6ebe9;outline:none;
}
QListWidget::item,QListView::item {padding:5px 4px;min-height:18px;}
QListWidget::item:hover,QListView::item:hover {background:#e6f2f6;}
QListWidget::item:selected,QListView::item:selected {color:#074f5d;background:#d2edee;}
QPlainTextEdit,QTextEdit {padding:4px;}
QPlainTextEdit:focus,QTextEdit:focus,QListWidget:focus {border-color:#008780;}
QHeaderView::section {background:#edf4f9;color:#25465b;padding:5px;border:1px solid #d6e0e9;}
QTreeWidget {background:white;border:0;outline:none;}
QTreeWidget::item {padding:4px 2px; height:22px;border-radius:3px;}
QTreeWidget::item:selected {background:#d2edee;color:#074f5d;}
QTreeWidget::item:hover {background:#eaf4fa;}
QMenu {background:white;border:1px solid #c5d3dd;padding:4px;}
QMenu::item {padding:6px 18px;}
QMenu::item:selected {background:#deefef;}
QScrollArea,QScrollArea>QWidget>QWidget {background:transparent;}
QScrollBar:vertical {width:10px;background:#f6f9fc;}
QScrollBar::handle:vertical {background:#c0d2df;min-height:18px;border-radius:4px;}
#status {background:#e3edf4; border-top:1px solid #c2d3df;}
#status QLabel {font-size:12px;color:#334e63;}
#stripe {background:#f4f8fb;border-bottom:1px solid #c8d7e1;}
#stripe QLabel {font-size:12px;color:#284c66;}
#stripe QComboBox {padding-top:2px;padding-bottom:2px;}
QToolTip {background:#183c55;color:white;padding:5px;border:none;}
"""
