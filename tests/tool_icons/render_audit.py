"""Optional offscreen comparison sheets. Run explicitly through run.cmd test."""
import os
import sys
from heapq import nsmallest
from pathlib import Path
import unittest

import FreeCAD
import PySide6
from PySide6.QtCore import QRect, Qt, qVersion
from PySide6.QtGui import QColor, QImage, QPainter, QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

from ui.style import icon
from ui.tool_icons import gallery_data
from ui.window import NAMES, TABS
from .test_tools import nearest_pairs

DEST = Path(".runtime/ux-20261225")


def sheet(path, keys, columns, sizes, dark=False):
    width = sum(sizes) + 10 * (len(sizes) + 1)
    height = max(sizes) + 36
    image = QImage(columns * width, height * ((len(keys) + columns - 1) // columns),
                   QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor("#006487" if dark else "#ffffff"))
    painter = QPainter(image)
    try:
        font = QFont("Segoe UI")
        font.setPixelSize(11)
        painter.setFont(font)
        painter.setPen(QColor("#ffffff" if dark else "#22394b"))
        for idx, key in enumerate(keys):
            x, y = idx % columns * width, idx // columns * height
            left = x + 10
            for size in sizes:
                painter.drawPixmap(left, y + 8 + (max(sizes) - size)//2,
                                   icon(key, dark).pixmap(size, size))
                left += size + 10
            rect = QRect(x, y + height - 27, width, 27)
            painter.drawText(rect, Qt.AlignCenter | Qt.TextWordWrap, key.replace("_", " "))
    finally:
        painter.end()
    if not image.save(str(path)):
        raise OSError(path)


class Comparison(unittest.TestCase):
    def test_draw_contact_sheets(self):
        self.app = QApplication.instance() or QApplication([])
        if "WINDIR" in os.environ:
            QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts/segoeui.ttf"))
        DEST.mkdir(exist_ok=True, parents=True)
        ids = [row["id"] for row in gallery_data()]
        print("FreeCAD", ".".join(FreeCAD.Version()[:3]), "Python", sys.version.split()[0],
              "PySide6", PySide6.__version__, "Qt", qVersion(), self.app.platformName())
        print("Catalog", len(NAMES), "ribbon", len({k for groups in TABS.values()
                                                   for row in groups for k in row.split()}),
              "gallery", len(ids))
        pairs = nsmallest(24, nearest_pairs())
        print("Nearest 16 px grayscale pairs", [(round(d, 3), a, b) for d, a, b in pairs])
        sheet(DEST / "u3-nearest.png", [key for _, a, b in pairs for key in (a, b)],
              8, (32, 24, 16))
        for index in range(0, len(ids), 120):
            sheet(DEST / f"u3-commands-{index//120 + 1}.png", ids[index:index+120],
                  10, (32, 24, 16))
        priority = (
            "plane csys axis point sketch extrude revolve hole trim fillet chamfer "
            "face_blend extract_geometry sheet_faces work_part move_face delete_face "
            "replace_face offset_region resize_blend move_body add_component move_component "
            "constraint seat_components fix curve_on_surface through_curves curve_mesh "
            "studio_spline sweep swept tube mirror_component display_part parent_part "
            "linear_dimension angular_dimension radial_dimension line curve_line "
            "finish_sketch cancel_sketch new open save undo redo"
        ).split()
        for dark in (False, True):
            suffix = "dark" if dark else "white"
            sheet(DEST / f"u3-priority-{suffix}.png", priority, 6,
                  (32, 27, 24, 19, 17, 16), dark)
