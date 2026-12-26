"""Station identity, reversal and role diagrams in the four section tools."""

from itertools import combinations
from unittest import TestCase

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton

from core.design import index
from modeling.curve.station_path import members
from tests.curve_inputs import test_curve_interaction as ui
from tests.selection_rules.test_sweep_regions import reopen
from tests.tool_icons.test_selection_art import contrast
from tests.tool_icons.test_tools import luminance, pixels, tone_mask
from ui.selection import selection_art


class StationArt(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_mesh_roles_and_add_mark_are_distinct_on_both_palettes(self):
        for dark, color in ((False, "#f2f6fa"), (True, "#233542")):
            for size, scale in ((16, 1), (23, 1), (16, 1.5), (23, 2)):
                masks = {}
                for key in ("primary", "cross", "guide", "station_add", "station_new"):
                    symbol = selection_art._art("shortcut", key, dark)
                    image = pixels(symbol.pixmap(QSize(size, size), scale))
                    self.assertEqual(image.width(), size * scale)
                    self.assertGreaterEqual(contrast(image, QColor(color).getRgb()[:3]), 8)
                    if dark:
                        image.invertPixels()
                    masks[key] = tone_mask(image)
                for a, b in combinations(masks, 2):
                    x, y = masks[a], masks[b]
                    self.assertGreaterEqual((x ^ y).bit_count() / (x | y).bit_count(),
                                            .15, (a, b, size, scale, dark))


class LiveStations(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = ui.CurveInteraction.setUp
    tearDown = ui.CurveInteraction.tearDown
    task = ui.CurveInteraction.task
    tap = ui.CurveInteraction.tap
    click = ui.CurveInteraction.click
    ready = ui.CurveInteraction.ready
    choose = ui.CurveInteraction.choose
    edit = ui.CurveInteraction.edit
    commit = ui.CurveInteraction.commit

    def frame(self):
        source = self.d.create("sketch", "Frame", plane="ABS.ZX", elements=[
            dict(type="rectangle", x=0, y=0, width=20, height=12)])
        self.ready()
        self.w.view.orient(self.d.active.frames["ABS.ZX"])
        self.w.view.scale = 14
        return source

    def press(self, button):
        self.w.editor.scroll.ensureWidgetVisible(button)
        self.app.processEvents()
        self.assertTrue(button.isVisible() and button.isEnabled(), button.text())
        self.click(button)

    def control(self, box, name):
        return next(b for b in box.findChildren(QPushButton) if b.accessibleName() == name)

    def test_pick_order_is_not_an_edge_number_and_reverse_follows_handle(self):
        source = self.frame()
        before = self.d.state(), self.d.depth
        p = self.task("through_curves")
        self.press(p.input_rows.rows["sections"].pick)
        self.choose(self.w.intent.rule, "Single")
        self.tap((6, 0, 0))
        self.tap((6, 0, 20))
        box = p.fields["sections"]
        rows = box.list
        self.assertEqual([rows.item(i).text() for i in range(2)], ["Frame · Edge4", "Frame · Edge2"])
        p.set_value("section_match", "Segments")
        self.press(p.section_order.flip)
        self.assertEqual(p.proposed["section_reverse_rows"], [2])
        self.press(self.control(box, "Move earlier"))
        self.assertEqual(p.proposed["section_reverse_rows"], [1])
        p.set_value("section_match", "Automatic")
        self.assertNotIn("Reversed", rows.item(0).toolTip())
        self.assertNotIn("section_reverse_rows", p.proposed)
        p.set_value("section_match", "Segments")
        self.assertIn("Reversed", rows.item(0).toolTip())
        self.assertFalse(self.control(box, "Move earlier").isEnabled())
        self.assertTrue(self.control(box, "Move later").isEnabled())
        box.menu.setCurrentIndex(box.menu.findData(rows.item(0).data(Qt.UserRole)))
        self.assertFalse(self.control(box, "Add selected reference").isEnabled())
        QTest.mouseClick(rows.viewport(), Qt.LeftButton, pos=rows.visualItemRect(rows.item(1)).center())
        self.app.processEvents()
        self.assertFalse(p.section_order.flip.isChecked())
        for lang, theme in (("ja", "dark"), ("en", "light")):
            self.w.appearance.apply(lang, theme)
            self.app.processEvents()
            reverse = selection_art.option_icon("reverse", theme == "dark")
            self.assertEqual(rows.item(0).icon().cacheKey(), reverse.cacheKey())
            self.assertNotEqual(rows.item(1).icon().cacheKey(), reverse.cacheKey())
            self.assertIn("Edge2", rows.item(0).toolTip())
            self.assertIn(self.w.tabs.caption("Reversed"), rows.item(0).data(Qt.AccessibleTextRole))
            self.assertEqual([rows.item(i).text() for i in range(2)], ["Frame · Edge2", "Frame · Edge4"])
            self.assertEqual((self.d.state(), self.d.depth), before)
        uid = self.commit(p)
        fresh = reopen(self, self.d)
        args = index(fresh.design[fresh.target]["features"])[uid]["args"]
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 240)
        self.assertEqual(args["section_reverse_rows"], [1])
        self.assertEqual([members(fresh.active.shapes, source, key) for key in args["section_keys"]],
                         [(source + ":Edge2",), (source + ":Edge4",)])
        self.w.sync()
        p = self.edit(uid)
        rows = p.fields["sections"].list
        self.assertEqual([rows.item(i).text() for i in range(2)], ["Frame · Edge2", "Frame · Edge4"])
        self.assertIn("Reversed", rows.item(0).toolTip())
        self.press(p.cancel)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_joined_station_shows_both_owners_and_resolved_edges(self):
        for z in (0, 20):
            for name, a, b in (("Start", 0, 12), ("Return", 18, 12)):
                self.d.create("curve_line", name + str(z), x=a, y=0, z=z, x2=b, y2=0, z2=z)
        self.ready()
        self.w.view.orient(self.d.active.frames["ABS.ZX"])
        self.w.view.scale = 12
        before = self.d.state(), self.d.depth
        p = self.task("through_curves")
        self.press(p.input_rows.rows["sections"].pick)
        self.choose(self.w.intent.rule, "Chain")
        box = p.fields["sections"]
        for i, z in enumerate((0, 20)):
            self.tap((6, 0, z))
            self.assertEqual(box.list.count(), i)
            self.tap((15, 0, z))
            self.assertEqual(box.list.count(), i + 1, self.w.prompt.text())
            item = box.list.item(i)
            self.assertEqual(item.text(), f"Start{z}:Edge1 → Return{z}:Edge1")
            self.assertEqual(item.toolTip(), f"Start{z} · Edge1 → Return{z} · Edge1")
            self.assertEqual(item.toolTip(), item.data(Qt.AccessibleTextRole))
            self.assertEqual(item.text(), box.menu.itemText(box.menu.findData(item.data(Qt.UserRole))))
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Area, 360)
        titles = [box.list.item(i).text() for i in range(2)]
        self.w.appearance.apply("ja", "dark")
        self.w.command_host.resize(282, 620)
        self.app.processEvents()
        self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual(box.list.horizontalScrollBar().maximum(), 0)
        self.assertEqual([box.list.item(i).text() for i in range(2)], titles)
        self.w.appearance.apply("en", "light")
        uid = self.commit(p)
        fresh = reopen(self, self.d)
        self.assertAlmostEqual(fresh.active.shapes[uid].Area, 360)
        self.w.sync()
        p = self.edit(uid)
        rows = p.fields["sections"].list
        self.assertEqual([rows.item(i).text() for i in range(2)], titles)
        self.assertTrue(p.change, p.feedback.text())
        self.press(p.cancel)
        self.d.undo()
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_replacement_keeps_flip_and_distinguishes_add_from_new(self):
        self.d.create("curve_line", "Opposing", x=12, y=0, z=25, x2=0, y2=0, z2=25)
        self.d.create("curve_line", "Alternate", x=0, y=0, z=30, x2=12, y2=0, z2=30)
        self.frame()
        before = self.d.state(), self.d.depth
        p = self.task("through_curves", section_match="Segments")
        box = p.fields["sections"]
        new, replace = p.station_edit.buttons["sections"]
        for control, key in ((new, "station_new"), (box.add_button, "station_add")):
            self.assertEqual(control.icon().cacheKey(), selection_art._art("shortcut", key, False).cacheKey())
        self.press(new)
        self.choose(self.w.intent.rule, "Single")
        self.tap((6, 0, 0))
        self.tap((6, 0, 20))
        self.press(p.section_order.flip)
        self.w.appearance.apply("ja", "dark")
        self.app.processEvents()
        for control, key in ((new, "station_new"), (box.add_button, "station_add")):
            self.assertEqual(control.icon().cacheKey(), selection_art._art("shortcut", key, True).cacheKey())
        self.assertEqual(box.add_button.toolTip(), self.w.tabs.caption("Add selected reference"))
        self.press(replace)
        self.assertTrue(all(not b.isEnabled() for b in (*box.order_buttons, box.add_button, new)))
        self.assertEqual(replace.property("artKey"), "cancel")
        # A crossed loft must retain the original name and direction.
        self.tap((6, 0, 25))
        self.assertEqual(replace.property("artKey"), "cancel")
        self.assertEqual(box.list.item(1).text(), "Frame · Edge2")
        self.assertIn(self.w.tabs.caption("Reversed"), box.list.item(1).toolTip())
        self.tap((6, 0, 30))
        self.assertEqual(replace.property("artKey"), "edit", self.w.prompt.text())
        row = box.list.item(1)
        # A named free line remains a whole feature, without a sub-edge key.
        self.assertEqual(row.text(), "Alternate")
        self.assertEqual(row.icon().cacheKey(), selection_art.option_icon("reverse", True).cacheKey())
        self.assertIn(self.w.tabs.caption("Reversed"), row.toolTip())
        self.assertEqual(p.proposed["section_reverse_rows"], [2])
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Area, 360)
        self.press(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_primary_and_cross_keep_single_pick_dispatch_and_distinct_art(self):
        self.frame()
        p = self.task("curve_mesh", mesh_method="Fitted network", auto_orient=True)
        for lang, theme in (("en", "light"), ("ja", "dark")):
            self.w.appearance.apply(lang, theme)
            self.app.processEvents()
            for kind, key in (("section", "primary"), ("guide", "cross")):
                button = p.edge_collectors[kind]
                self.press(button)
                self.assertEqual(p.active, kind + "s")
                self.assertEqual(self.w.intent.rule.currentData(), "Single")
                expected = selection_art._art("shortcut", key, theme == "dark")
                self.assertEqual(button.icon().cacheKey(), expected.cacheKey())
                self.assertGreaterEqual(button.width(), button.sizeHint().width())
        self.press(p.cancel)

    def test_guide_role_and_active_chain_contrast(self):
        self.frame()
        for command in ("swept", "sweep"):
            p = self.task(command)
            section, guide = ("sections", "guides") if command == "swept" else ("section", "guide")
            a, b = (p.swept_rows[k].select for k in (section, guide))
            self.assertNotEqual(a.icon().cacheKey(), b.icon().cacheKey())
            self.w.appearance.apply("ja", "dark")
            self.press(b)
            self.assertEqual(p.active, guide)
            if command == "sweep":
                toggle = p.swept_chains[section]
                self.press(toggle)
                self.assertTrue(toggle.isChecked())
                self.assertEqual(p.active, section)
                self.assertTrue(toggle.property("keepContrast"))
                bg, ink = (luminance(QColor(x).getRgb()[:3]) for x in ("#ffda59", toggle.palette().buttonText().color()))
                self.assertGreater((bg + .05) / (ink + .05), 4.5)
                extra = p.fields["chain_section"]
                for name in ("Add selected reference", "Move earlier", "Move later"):
                    btn = self.control(extra, name)
                    self.assertTrue(btn.toolTip())
                    self.assertFalse(btn.icon().isNull())
            self.press(p.cancel)
            self.w.appearance.apply("en", "light")

    def test_swept_action_bars_fit_both_section_and_guide_columns(self):
        self.frame()
        p = self.task("swept")
        self.w.command_host.resize(330, 610)
        for lang, theme in (("en", "light"), ("ja", "dark")):
            self.w.appearance.apply(lang, theme)
            self.app.processEvents()
            for key in ("sections", "guides"):
                step, box = p.swept_rows[key], p.fields[key]
                if not step.details.isChecked():
                    self.press(step.details)
                remove = box.order_buttons[-1]
                p.scroll.ensureWidgetVisible(remove)
                self.app.processEvents()
                self.assertTrue(remove.isVisible())
                self.assertGreaterEqual(remove.width(), remove.sizeHint().width())
                self.assertEqual(box.width(), step.width())
                self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
        self.press(p.cancel)
