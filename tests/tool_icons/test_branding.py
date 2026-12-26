"""Ascend NX application identity, independent of the modeling command catalog."""

import unittest
import struct
from pathlib import Path
from xml.etree import ElementTree

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

from ui.branding import ICON_SIZES, SVG, app_icon, render_mark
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
        sizes = [QSize(n, n) for n in ICON_SIZES]
        self.assertCountEqual(icon.availableSizes(), sizes)
        for size in sizes:
            image = icon.pixmap(size, 1.0).toImage()
            self.assertEqual(image.size(), size)
            edge = size.width() - 1
            for x in (0, edge):
                for y in (0, edge):
                    self.assertEqual(image.pixelColor(x, y).alpha(), 0)
            self.assertEqual(image.pixelColor(edge // 2, edge // 2).alpha(), 255)

    def test_small_mark_has_insert_socket_and_stepped_parting_line(self):
        icon = app_icon()
        for size in (16, 32):
            image = icon.pixmap(QSize(size, size), 1.0).toImage()
            white = set()
            amber = []
            teal = []
            for y in range(size):
                for x in range(size):
                    c = image.pixelColor(x, y)
                    if c.alpha() < 240:
                        continue
                    if min(c.red(), c.green(), c.blue()) > 195:
                        white.add((x, y))
                    if c.red() > 215 and c.green() > 80 and c.blue() < 128:
                        amber.append((x, y))
                    if c.green() > 150 and c.red() < 90 and c.green() > c.blue() - 10:
                        teal.append((x, y))
            self.assertGreaterEqual(len(amber), 12)
            self.assertTrue(all(y < size // 2 for _, y in amber))
            self.assertTrue(any(x < size // 3 for x, _ in teal))
            self.assertTrue(any(x >= 2 * size // 3 for x, _ in teal))
            self.assertTrue(any(x < size // 4 for x, _ in white))
            self.assertTrue(any(x >= 3 * size // 4 for x, _ in white))
            self.assertTrue(all(y >= size // 2 for _, y in white))

    def test_installer_artwork_and_native_windows_icon(self):
        folder = Path(__file__).resolve().parents[2] / "bat"
        png = QImage(str(folder / "AscendNX.png"))
        expected = render_mark(256)
        self.assertEqual(png.convertToFormat(expected.format()), expected)
        raw = (folder / "AscendNX.ico").read_bytes()
        self.assertEqual(struct.unpack_from("<HHH", raw), (0, 1, len(ICON_SIZES)))
        icon = QIcon(str(folder / "AscendNX.ico"))
        for i, size in enumerate(ICON_SIZES):
            w, h, _, _, planes, depth, length, start = struct.unpack_from("<BBBBHHII", raw, 6+16*i)
            self.assertEqual((w or 256, h or 256, planes, depth), (size, size, 1, 32))
            self.assertLessEqual(start + length, len(raw))
            image = icon.pixmap(QSize(size, size), 1.0).toImage()
            self.assertEqual(image.size(), QSize(size, size))
            self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
            self.assertGreater(image.pixelColor(size // 2, size // 4).red(), 220)
            self.assertGreater(image.pixelColor(size // 2, 7*size//8).blue(), 90)
