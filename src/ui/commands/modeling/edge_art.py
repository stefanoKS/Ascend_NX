"""Original cross sections and radius laws for the live edge command."""

from functools import lru_cache

from PySide6.QtCore import QSize

from ui.editor import ChoiceBox
from ui.style import render_svg
from ui.tool_icons import svg_layers
from ui.viewport.glyphs import _layers, active, glass, hot, line, mark, metal, points, wire


ART = {
    "Constant": (metal("M3 4H12A16 16 0 0 1 28 20V29H3Z"),
                 active("M12 4A16 16 0 0 1 28 20"),
                 mark("M12 20 23 9M17 9H23V15", "blue", 2.6), points((12, 20), r=2.6)),
    "Variable": (metal("M3 4H24Q29 4 29 9V28H3Z"),
                 hot("M3 4H7Q22 4 29 22V28H25Q19 10 7 10H3Z"),
                 wire("M8 18H16M12 14V22"), points((6, 7), (26, 23), r=2.8)),
    "Symmetric": (metal("M3 8H10L24 22V29H3Z"), active("M10 8 24 22"),
                  wire("M10 3H24M29 8V22"), line("M17 1V6M26 15H31")),
    "Two distances": (metal("M3 9H6L23 16V29H3Z"), active("M6 9 23 16"),
                      wire("M6 4H23M28 9V16"), points((6, 4), (23, 4), (28, 9), (28, 16), r=2)),
    "Distance and angle": (glass("M3 5H29V26Z"), wire("M3 5H29"),
                           active("M3 5 29 26"), line("M21 5Q21 12 17 16", "ink", 3)),
    "Linear": (line("M3 3V29H29"), active("M5 24 16 7 28 17"),
               points((5, 24), (16, 7), (28, 17), r=3)),
    "Smooth": (line("M3 3V29H29"), wire("M5 24C18 24 13 6 27 6"),
               points((5, 24), (27, 6), r=3)),
}


@lru_cache(maxsize=14)
def artwork(method, dark):
    return render_svg(svg_layers(_layers(ART[method]), dark), "edge_detail_" + method)


class EdgeMethod(ChoiceBox):
    def __init__(self, choices, current, dark):
        super().__init__()
        self.setSizeAdjustPolicy(self.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.setIconSize(QSize(21, 21))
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
