"""U13V section shortcuts, active rules and small Direct Edit artwork."""

from itertools import combinations
from math import pi
from unittest import TestCase

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStyle, QStyleOptionButton

from tests.command_windows.test_host import WindowCase
from tests.tool_icons.test_selection_art import contrast
from tests.tool_icons.test_tools import pixels, tone_mask
from ui.selection.selection_art import rule_icon
from ui.shell.language import japanese
from ui.style import icon


RULES = ("Single", "Connected", "Tangent", "Face edges", "section_face",
         "region_pick", "region_toggle", "region_remove")


class SectionSymbols(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_icons_at_command_size_and_high_dpi(self):
        for dark, color in ((False, "#f2f6fa"), (True, "#233542")):
            background = QColor(color).getRgb()[:3]
            tools = {key: rule_icon(key, dark, family="section") for key in RULES}
            tools.update({key: icon(key, dark) for key in ("move_face", "move_edge")})
            for size, scale in ((16, 1), (23, 1), (16, 1.5), (23, 2)):
                masks = {}
                for key, tool in tools.items():
                    ref = key, dark, size, scale
                    pm = tool.pixmap(QSize(size, size), scale)
                    self.assertEqual(pm.size(), QSize(size, size) * scale, ref)
                    self.assertAlmostEqual(pm.devicePixelRatio(), scale, places=2, msg=ref)
                    image = pixels(pm)
                    self.assertGreaterEqual(contrast(image, background), 8, ref)
                    if dark:
                        image.invertPixels()  # Measure light ink against the dark panel.
                    masks[key] = tone_mask(image)
                for a, b in combinations(masks, 2):
                    x, y = masks[a], masks[b]
                    diff = (x ^ y).bit_count() / (x | y).bit_count()
                    minimum = .30 if (a, b) == ("move_face", "move_edge") else .15
                    self.assertGreaterEqual(diff, minimum, (a, b, dark, size, scale))


class LiveSectionArt(WindowCase):
    def check_button(self, button, source, key, lang, dark):
        self.assertTrue(button.isVisible(), source)
        expected = japanese(source) if lang == "ja" else source
        if lang == "ja":
            self.assertNotEqual(expected, source)
        self.assertEqual(button.text(), expected)
        plate = rule_icon(key, dark, family="section")
        self.assertFalse(plate.isNull())
        self.assertEqual(button.icon().cacheKey(), plate.cacheKey(), source)
        opt = QStyleOptionButton()
        button.initStyleOption(opt)
        area = button.style().subElementRect(QStyle.SE_PushButtonContents, opt, button)
        text_width = button.fontMetrics().horizontalAdvance(button.text())
        self.assertGreaterEqual(area.width(), text_width + button.iconSize().width() + 4, source)
        self.assertGreaterEqual(button.height(), button.sizeHint().height(), source)

    def test_extrude_cells_keep_icons_and_hit_targets_across_display_changes(self):
        w, d = self.w, self.d
        w.resize(1250, 820)
        source = d.create("sketch", "Divider", plane="ABS.XY", elements=[
            dict(type="rectangle", x=0, y=0, width=40, height=24),
            dict(type="line", x=16, y=0, x2=16, y2=24),
            dict(type="circle", x=7, y=12, diameter=6),
        ])
        w.sync()
        w.select(source)
        original = d.state(), d.depth
        p = self.open("extrude")
        p.set_value("end", 5)
        view = w.view
        view.orient(d.active.frames["ABS.XY"])
        view.scale = 9
        cells = p.region_cells

        def pick(x):
            pos = view.project((x, 6, 0)).toPoint()
            self.assertTrue(view.rect().contains(pos))
            QTest.mouseClick(view, Qt.LeftButton, pos=pos)
            self.pump()

        def volume():
            self.assertTrue(p.change, p.feedback.text())
            return p.change.model.parts[d.target].shapes[p.change.uid].Volume

        self.click(p.pick_region)
        pick(3)
        self.assertAlmostEqual(volume(), (16 * 24 - 9 * pi) * 5)
        self.assertFalse(cells.remove.isEnabled())
        self.assertFalse(cells.remove.icon().isNull())
        self.click(cells.toggle)
        self.assertTrue(p.region_picker.running)
        self.assertEqual(w.intent.rule.currentData(), "region_toggle")
        self.assertEqual(w.intent.rule.itemIcon(w.intent.rule.currentIndex()).cacheKey(),
                         cells.toggle.icon().cacheKey())
        pick(31)
        self.assertTrue(cells.remove.isEnabled())
        self.host.resize(330, 560)
        for lang, theme in (("en", "light"), ("ja", "dark"), ("ja", "light"), ("en", "dark")):
            with self.subTest(lang=lang, theme=theme):
                w.appearance.apply(lang, theme)
                self.pump()
                p.scroll.ensureWidgetVisible(cells.toggle)
                self.pump()
                dark = theme == "dark"
                for button, title, key in (
                    (p.pick_boundary, "Pick section face", "section_face"),
                    (p.pick_region, "Region Boundary Curves", "region_pick"),
                    (cells.toggle, "Add or remove cell", "region_toggle"),
                    (cells.remove, "Remove cell", "region_remove"),
                ):
                    self.check_button(button, title, key, lang, dark)
                    self.assertEqual(button.visibleRegion().boundingRect().width(), button.width())
                self.assertLessEqual(cells.actions.minimumSizeHint().width(), 240)
                self.assertFalse(cells.toggle.geometry().intersects(cells.remove.geometry()))
                self.assertAlmostEqual(volume(), (40 * 24 - 9 * pi) * 5)
                self.assertEqual(original, (d.state(), d.depth))
        self.click(cells.remove)
        self.assertAlmostEqual(volume(), (16 * 24 - 9 * pi) * 5)
        self.click(p.cancel)
        self.assertEqual(original, (d.state(), d.depth))

    def test_extrude_strip_matches_picker_and_revolve_uses_same_symbols(self):
        for command in ("extrude", "revolve"):
            p = self.open(command)
            for lang, theme in (("ja", "dark"), ("en", "light")):
                self.w.appearance.apply(lang, theme)
                self.pump()
                dark = theme == "dark"
                strip = self.w.intent.rule
                for key in RULES[:6]:
                    index = strip.findData(key)
                    self.assertGreaterEqual(index, 0, key)
                    self.assertEqual(strip.itemIcon(index).cacheKey(),
                                     rule_icon(key, dark, family="section").cacheKey(), key)
                for button, key in ((p.pick_boundary, "section_face"), (p.pick_region, "region_pick")):
                    self.assertEqual(button.icon().cacheKey(), strip.itemIcon(strip.findData(key)).cacheKey())
            self.click(p.pick_boundary)
            self.assertEqual(self.w.intent.rule.currentData(), "section_face")
            self.click(p.cancel)
