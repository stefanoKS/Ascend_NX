"""Top border selection artwork, independent of window or gesture handling."""

import json
import unittest
from xml.etree import ElementTree

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from ui.tool_icons import gallery_data, selection_gallery_data, svg_for
from ui.window import NAMES


KEYS = (
    "select_rect", "select_lasso", "select_circle", "select_polygon", "select_box",
    "select_inside", "select_crossing", "select_outside", "select_invert", "select_all",
    "deselect_all", "reset_filters", "select_filters", "select_name", "select_add", "select_pointer",
)


def render(key, size, light):
    svg = QSvgRenderer(svg_for(key, light).encode("utf-8"))
    if not svg.isValid():
        raise ValueError(key)
    image = QImage(size, size, QImage.Format_RGBA8888)
    image.fill(Qt.transparent)
    with QPainter(image) as painter:
        svg.render(painter)
    return image


class SelectionIcons(unittest.TestCase):
    def test_gallery_contract(self):
        rows = json.loads(json.dumps(selection_gallery_data()))
        self.assertEqual([row["id"] for row in rows], list(KEYS))
        commands = gallery_data()
        self.assertCountEqual([row["id"] for row in commands], NAMES)
        self.assertTrue(set(KEYS).isdisjoint(row["id"] for row in commands))
        for light, field in ((False, "svg"), (True, "svg_light")):
            occupied = {row[field] for row in commands}
            for row in rows:
                self.assertTrue(row["name"])
                self.assertEqual(row["family"], "Selection")
                svg = row[field]
                self.assertEqual(svg, svg_for(row["id"], light))
                self.assertNotIn(svg, occupied, row["id"])
                occupied.add(svg)
                root = ElementTree.fromstring(svg)
                self.assertEqual(root.get("viewBox"), "0 0 32 32")
                self.assertGreater(len(root), 0)
                for layer in root:
                    self.assertEqual(layer.tag, "{http://www.w3.org/2000/svg}path")
                    self.assertTrue(layer.get("d", "").strip())
        with self.assertRaises(KeyError):
            svg_for("select_unregistered")

    def test_toolbar_size_and_double_density(self):
        for light in (False, True):
            for size in (16, 19, 32, 38):
                silhouettes = {}
                for key in KEYS:
                    image = render(key, size, light)
                    alpha = bytes(image.constBits())[3::4]
                    # Ignore color entirely. A change of palette alone cannot
                    # distinguish two different selection gestures.
                    mask = bytes(value >= 96 for value in alpha)
                    self.assertGreater(sum(mask), size * size * .07, (key, size, light))
                    self.assertNotIn(mask, silhouettes, (key, silhouettes.get(mask), size, light))
                    silhouettes[mask] = key

    def test_window_relationships_at_the_toolbar_scale(self):
        for size in (16, 19):
            for light in (False, True):
                for key in ("select_inside", "select_crossing", "select_outside"):
                    image = render(key, size, light)
                    center = [image.pixelColor(x, size // 2) for x in range(size)]
                    blue = [x for x, c in enumerate(center)
                            if c.alpha() > 100 and c.blue() > c.red() + 40]
                    orange = [x for x, c in enumerate(center)
                              if c.alpha() > 100 and c.red() > c.blue() + 60]
                    self.assertTrue(blue and orange, (key, size, light))
                    boundary = max(blue)
                    if key == "select_inside":
                        self.assertLess(min(blue), min(orange))
                        self.assertLess(max(orange), boundary)
                    elif key == "select_crossing":
                        self.assertLess(min(orange), boundary)
                        self.assertGreater(max(orange), boundary)
                    else:
                        self.assertGreater(min(orange), boundary)
