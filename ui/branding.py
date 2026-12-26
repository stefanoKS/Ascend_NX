"""Original Ascend NX application mark, shared by the desktop and offline guide."""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtGui import QIcon


# The amber crossbar rises along an isometric edge. Its ends tuck under the
# white legs so the junctions stay closed when rasterized at small sizes.
SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">
  <title>Ascend NX</title>
  <path fill="#06486b" d="M16 1 30 8V24L16 31 2 24V8Z"/>
  <path fill="#009b9c" d="M2 8 16 1 30 8 16 15Z"/>
  <path fill="#006d96" d="M2 8 16 15V31L2 24Z"/>
  <path fill="#ffab22" d="M9 25 11 20.5 19.5 16.25 21 19Z"/>
  <path fill="#ffffff" d="M5 23 14 7H18L27 23 23 25 16 11 9 25Z"/>
</svg>"""


def app_icon() -> "QIcon":
    """Render each size directly from the SVG after Qt application startup."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QIcon, QPainter, QPixmap
    from PySide6.QtSvg import QSvgRenderer

    if QGuiApplication.instance() is None:
        raise RuntimeError("Create the Qt application before requesting the Ascend NX icon.")
    renderer = QSvgRenderer(SVG.encode("utf-8"))
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128):
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.transparent)
        with QPainter(pixmap) as painter:
            renderer.render(painter)
        result.addPixmap(pixmap)
    return result
