"""Cross sections and graphs for the Law Extension method lists."""

from functools import lru_cache

from PySide6.QtCore import QSize

from ui.editor import ChoiceBox
from ui.selection.selection_art import filter_icon
from ui.style import render_svg
from ui.tool_icons import svg_layers
from ui.viewport.glyphs import _layers, active, glass, hot, line, points, wire


_AXES = line("M3 3V28H29")
_BASE = wire("M3 16H29")
_UP = active("M16 16V3L11 8M16 3L21 8")

ART = {
    "Constant": (_AXES, active("M6 11H28"), points((6, 11), (28, 11), r=3)),
    "Linear": (_AXES, wire("M6 23L27 5"), points((6, 23), (27, 5), r=3)),
    "Cubic": (_AXES, active("M5 23C24 23 9 6 28 6")),
    "By Equation": (wire("M3 10Q13 44 29 5"), line("M5 4H16M5 10H16", "rim", 3)),
    "By Law Curve": (glass("M3 26V18C10 0 17 25 28 5V26Z"),
                     active("M3 18C10 0 17 25 28 5"), wire("M3 26H28"),
                     line("M19 16V26M15 21L19 16L23 21")),
    "Multi-transition": (wire("M3 25L10 7H19L29 21"),
                         points((3, 25), (10, 7), (19, 7), (29, 21), r=3)),
    "One-sided": (glass("M3 16H29V26H3Z"), _BASE, _UP),
    "Symmetric": (_BASE, _UP, active("M16 16V29L11 24M16 29L21 24")),
    "Asymmetric": (hot("M3 19H29V26H3Z"), wire("M3 19H29"),
                   line("M9 19V3L4 8M9 3L14 8M23 19V29L18 24M23 29L28 24", "ink", 2.5)),
}


@lru_cache(maxsize=24)
def artwork(key, dark):
    if key in ("Faces", "Vector"):
        return filter_icon("face" if key == "Faces" else "direction", dark)
    return render_svg(svg_layers(_layers(ART[key]), dark), "extension_" + key)


class LawChoice(ChoiceBox):
    def __init__(self, choices, current, dark):
        super().__init__()
        self.setSizeAdjustPolicy(self.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setIconSize(QSize(19, 19))
        for key in choices:
            self.addItem(key, key)
        self.setCurrentIndex(self.findData(current))
        self.setProperty("selectionArtwork", "panel")
        self.refresh_artwork(dark)

    def refresh_artwork(self, dark):
        for i in range(self.count()):
            plate = artwork(self.itemData(i), dark)
            if self.itemIcon(i).cacheKey() != plate.cacheKey():
                self.setItemIcon(i, plate)
