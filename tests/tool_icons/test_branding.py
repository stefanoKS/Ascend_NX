"""Ascend NX application identity, independent of the modeling command catalog."""

import unittest
from xml.etree import ElementTree

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from ui.branding import SVG, app_icon
from ui.tool_icons import gallery_data


class Branding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_standalone_mark_outside_command_inventory(self):
        root = ElementTree.fromstring(SVG)
        ns = "{http://www.w3.org/2000/svg}"
        self.assertEqual(root.tag, ns + "svg")
        self.assertEqual(root.get("viewBox"), "0 0 32 32")
        self.assertEqual(root.findtext(ns + "title"), "Ascend NX")
        self.assertTrue(all(node.tag in {ns + "title", ns + "path"} for node in root))
        self.assertTrue(QSvgRenderer(SVG.encode("utf-8")).isValid())
        for row in gallery_data():
            self.assertNotIn(row["id"], ("ascend_nx", "app_icon", "branding"))
            self.assertNotIn(SVG, (row["svg"], row["svg_light"]))

    def test_native_sizes_and_transparent_margins(self):
        icon = app_icon()
        self.assertIsInstance(icon, QIcon)
        sizes = [QSize(n, n) for n in (16, 24, 32, 48, 64, 128)]
        self.assertCountEqual(icon.availableSizes(), sizes)
        for size in sizes:
            image = icon.pixmap(size, 1.0).toImage()
            self.assertEqual(image.size(), size)
            edge = size.width() - 1
            for x in (0, edge):
                for y in (0, edge):
                    self.assertEqual(image.pixelColor(x, y).alpha(), 0)
            self.assertEqual(image.pixelColor(edge // 2, edge // 2).alpha(), 255)

    def test_small_mark_keeps_both_legs_and_ascending_crossbar(self):
        icon = app_icon()
        for size in (16, 32):
            image = icon.pixmap(QSize(size, size), 1.0).toImage()
            white = set()
            amber = []
            for y in range(size):
                for x in range(size):
                    c = image.pixelColor(x, y)
                    if c.alpha() < 240:
                        continue
                    if min(c.red(), c.green(), c.blue()) > 215:
                        white.add((x, y))
                    if c.red() > 210 and 110 < c.green() < 208 and c.blue() < 100:
                        amber.append((x, y))
            row = size // 2
            self.assertTrue(any(x < row for x, y in white if y == row))
            self.assertTrue(any(x > row for x, y in white if y == row))
            self.assertNotIn((row, row), white)
            self.assertGreaterEqual(len(amber), 3)
            self.assertGreater(min(amber)[1], max(amber)[1])
