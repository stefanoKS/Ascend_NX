"""Original Ascend NX application mark, shared by the desktop and offline guide."""

from functools import lru_cache
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtGui import QIcon


# An amber insert above a machined socket. Its parting line steps down at
# both shoulders. Keep this the sole source for the app, installer and guides.
SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">
  <title>Ascend NX</title>
  <path fill="#074F91" d="M16 4 30 11.5V23.5L16 31 2 23.5V11.5Z"/>
  <path fill="#1089CD" d="M2 11.5 16 19V31L2 23.5Z"/>
  <path fill="#24DECF" d="M16 4 30 11.5 16 19 2 11.5Z"/>
  <path fill="#00BEB8" d="M16 4 30 11.5 16 19Z"/>
  <path fill="#043960" d="M16 6.6 25.2 11.5 16 16.4 6.8 11.5Z"/>
  <path fill="#092F54" d="M16 6.6 25.2 11.5 16 16.4Z"/>
  <path fill="#114F8F" d="M2 17 16 24.5V31L2 23.5Z"/>
  <path fill="#083E72" d="M16 24.5 30 17V23.5L16 31Z"/>
  <path fill="#EAFBFF" d="M2 15.3 8 18.5V20.5L16 24.8 24 20.5V18.5L30 15.3V17.9L26.4 19.8V21.8L16 27.4 5.6 21.8V19.8L2 17.9Z"/>
  <path fill="#FF8116" d="M16 1 22.4 4.4V10.8L16 14.2 9.6 10.8V4.4Z"/>
  <path fill="#FFAC17" d="M9.6 4.4 16 7.8V14.2L9.6 10.8Z"/>
  <path fill="#FFDA64" d="M16 1 22.4 4.4 16 7.8 9.6 4.4Z"/>
</svg>"""

ICON_SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


@lru_cache(maxsize=len(ICON_SIZES))
def render_mark(size: int):
    """Rasterize the mark with transparent corners and smooth diagonal seams."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    renderer = QSvgRenderer(SVG.encode("utf-8"))
    canvas = QImage(4 * size, 4 * size, QImage.Format_ARGB32_Premultiplied)
    canvas.fill(Qt.transparent)
    with QPainter(canvas) as painter:
        renderer.render(painter)
    return canvas.scaled(size, size, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def app_icon() -> "QIcon":
    """Render each size directly from the SVG after Qt application startup."""
    from PySide6.QtGui import QGuiApplication, QIcon, QPixmap

    if QGuiApplication.instance() is None:
        raise RuntimeError("Create the Qt application before requesting the Ascend NX icon.")
    result = QIcon()
    for size in ICON_SIZES:
        result.addPixmap(QPixmap.fromImage(render_mark(size)))
    return result
