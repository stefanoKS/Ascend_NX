"""Exercise actual catalog entries, published SVGs and Qt's final pixel output."""

from collections import defaultdict
from hashlib import sha256
import json
import unittest
from xml.etree import ElementTree

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication, QMenu

from ui.style import GLYPHS, PATHS, icon
from ui.window import ALIASES, NAMES, TABS


class Inventory(unittest.TestCase):
    def test_no_copy_between_distinct_tools(self):
        signatures = defaultdict(list)
        for key in sorted(NAMES):
            signatures[GLYPHS.get(key, (PATHS.get(key), ""))].append(key)
        repeated = [ids for ids in signatures.values() if len(ids) > 1]
        self.assertFalse(repeated, f"{len(repeated)} duplicate groups, first three {repeated[:3]}")

    def test_ribbon_and_gallery(self):
        from ui.tool_icons import gallery_data, svg_for

        # The window adds commands and contextual Sketch after loading catalog.py.
        self.assertIn("Sketch", TABS)
        ribbon = {key for groups in TABS.values() for group in groups for key in group.split()}
        self.assertFalse(ribbon - NAMES.keys())
        self.assertGreaterEqual(len(NAMES), 463)
        self.assertFalse(NAMES.keys() - GLYPHS.keys() - PATHS.keys())
        rows = json.loads(json.dumps(gallery_data()))
        self.assertCountEqual([row["id"] for row in rows], NAMES)
        for row in rows:
            key = row["id"]
            self.assertTrue(row["family"])
            self.assertFalse(row["diagnostics"], key)
            self.assertFalse(row["fallback"], key)
            self.assertEqual(row["svg"], svg_for(key))
            self.assertEqual(row["svg_light"], svg_for(key, True))
            for markup in (row["svg"], row["svg_light"]):
                root = ElementTree.fromstring(markup)
                self.assertEqual(root.attrib["viewBox"], "0 0 32 32")
                self.assertGreater(len(root), 0)
                for path in root:
                    self.assertEqual(path.tag, "{http://www.w3.org/2000/svg}path")
                    self.assertTrue(path.attrib["d"].strip(), key)

    def test_legacy_and_missing(self):
        from ui.tool_icons import svg_for

        for key in ("assembly", "linked", "imported", "body", "csys", "favorites", "saveas"):
            self.assertIn("<path", svg_for(key))
        with self.assertRaises(KeyError):
            svg_for("missing_command")


SIZES = (16, 17, 19, 24, 27, 32)


def pixels(pix):
    return pix.toImage().convertToFormat(QImage.Format.Format_RGBA8888)


def tone_mask(image):
    """Eight levels of ink over white. Similar tones occupy overlapping bits."""
    values = bytes(image.constBits())
    mask = bytearray()
    for i in range(0, len(values), 4):
        r, g, b, a = values[i:i+4]
        tone = (255 - (r * 3 + g * 6 + b) // 10) * a
        levels = round(tone * 8 / 65025)
        mask.append((1 << levels) - 1)
    return int.from_bytes(mask, "little")


def nearest_pairs():
    # Compare shapes without relying on hue or the number of path elements.
    masks = [(key, tone_mask(pixels(icon(key).pixmap(16, 16)))) for key in NAMES]
    for i, (key, bits) in enumerate(masks):
        for other, mask in masks[:i]:
            yield (bits ^ mask).bit_count() / (bits | mask).bit_count(), key, other


class Render(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_robot_examples_and_tool_motion_are_distinct(self):
        from ui.tool_icons import gallery_data

        family = {row["id"]: row["family"] for row in gallery_data()}
        for key, expected in (("inverse_kinematics", "Assembly"), ("ur10e", "Examples")):
            self.assertIn(key, NAMES)
            self.assertEqual(family[key], expected)
        # Ensure the open example and tool motion keep different silhouettes
        # from each other and from the existing Open and Joint Driver actions.
        for light in (False, True):
            for size in (16, 19, 32):
                shapes = set()
                for key in ("inverse_kinematics", "ur10e", "open", "joint_driver"):
                    image = pixels(icon(key, light).pixmap(QSize(size, size), 1.0))
                    mask = bytes(a >= 96 for a in bytes(image.constBits())[3::4])
                    self.assertTrue(any(mask), key)
                    self.assertNotIn(mask, shapes, (key, size, light))
                    shapes.add(mask)

    def test_no_blank_or_identical_renderings(self):
        for light in (False, True):
            for size in SIZES:
                seen = {}
                for key in NAMES:
                    pix = icon(key, light).pixmap(QSize(size, size), 1.0)
                    self.assertEqual(pix.size(), QSize(size, size), key)
                    image = pixels(pix)
                    data = bytes(image.constBits())
                    self.assertGreater(sum(data[3::4]), 255 * size * size * 0.045, key)
                    digest = sha256(data).digest()
                    self.assertNotIn(digest, seen, (size, light, key, seen.get(digest)))
                    seen[digest] = key

    def test_finder_and_menu_artwork(self):
        from ui.parameters.relation_art import ART, artwork
        from ui.shell.discovery import CommandNames
        from ui.shell.ribbon import build_menu, command_action, paths, sections, route_icon

        def expected(route):
            key, _, method = route.partition("/")
            if key == "constraint" and method:
                self.assertIn(method, ART)
                result = artwork(method, False)
                self.assertFalse(result.isNull())
                self.assertNotEqual(result.cacheKey(), icon(key).cacheKey())
                return result
            if method:
                result = route_icon(route)
                self.assertFalse(result.isNull(), route)
                self.assertNotEqual(result.cacheKey(), icon(key).cacheKey(), route)
                return result
            return icon(key)

        # Only check decoration, never invoke any of the model commands.
        def compare(action):
            if action.menu():
                for child in action.menu().actions():
                    compare(child)
            else:
                key = action.data().partition("/")[0]
                self.assertEqual(action.icon().cacheKey(), expected(action.data()).cacheKey(), action.data())
                seen.add(key)

        seen = set()
        menu = QMenu()
        for tab, groups in TABS.items():
            for section in sections(tab, groups, NAMES):
                menu.clear()
                build_menu(menu, self, section, NAMES, True)
                for action in menu.actions():
                    compare(action)
        self.assertEqual(seen, {k for groups in TABS.values() for row in groups for k in row.split()})

        lookup = {name.lower(): key for key, name in NAMES.items()}
        lookup.update(ALIASES)
        model = CommandNames(None, lookup.keys(), lookup, NAMES, paths(TABS, NAMES))
        for row in range(model.rowCount()):
            index = model.index(row, 0)
            route = lookup[index.data()]
            key = route.partition("/")[0]
            if key in NAMES:
                self.assertEqual(index.data(Qt.DecorationRole).cacheKey(), expected(route).cacheKey(), route)
        compare(command_action(menu, self, "Extract region", ALIASES["extract region"]))
        self.assertEqual(ALIASES["extract region"].partition("/")[0], "extract_geometry")

    def test_dpi_and_contrast(self):
        problems = []
        for light in (False, True):
            bg = QColor("#006487" if light else "#ffffff")
            for key in NAMES:
                tool = icon(key, light)
                for size, scale in ((16, 1.25), (24, 1.5), (27, 2.0), (32, 3.0)):
                    pix = tool.pixmap(QSize(size, size), scale)
                    self.assertAlmostEqual(pix.devicePixelRatio(), scale, places=2, msg=key)
                    self.assertEqual(pix.width(), round(size * scale), key)
                    self.assertEqual(pix.height(), pix.width(), key)
                img = pixels(tool.pixmap(QSize(16, 16), 1.0))
                values = bytes(img.constBits())
                passed = 0
                for i in range(0, len(values), 4):
                    r, g, b, a = values[i:i+4]
                    if a < 48:
                        continue
                    src = (r, g, b)
                    mix = tuple(round((v*a+w*(255-a))/255) for v,w in zip(src,bg.getRgb()[:3]))
                    low, high = sorted((luminance(mix), luminance(bg.getRgb()[:3])))
                    if (high+.05)/(low+.05) >= 3:
                        passed += 1
                if passed < 8:
                    problems.append((key, light, passed))
        self.assertFalse(problems)

    def test_unknown_never_looks_like_a_datum(self):
        self.assertTrue(icon("missing_command").isNull())
        self.assertFalse(icon("csys").isNull())

    def test_close_grayscale_pairs(self):
        # Engineering screen for confusable pairs. Human recognition still
        # needs the operator review at the target scale and ribbon position.
        closest = sorted(pair for pair in nearest_pairs() if pair[0] < 0.15)
        self.assertFalse(closest, closest[:10])


def luminance(rgb):
    def linear(v):
        v /= 255
        return v / 12.92 if v <= .04045 else ((v + .055) / 1.055)**2.4

    r, g, b = map(linear, rgb)
    return .2126*r + .7152*g + .0722*b
