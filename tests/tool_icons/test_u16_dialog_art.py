"""Real command rows, staged choices, compact layouts and the two formed profiles."""

from itertools import combinations

import Part
from PySide6.QtCore import QMimeData, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialogButtonBox, QStyle, QStyleOptionComboBox

from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from tests.surface_options.test_thicken_options import body
from tests.tool_icons.test_selection_art import contrast
from tests.tool_icons.test_tools import pixels, tone_mask
from ui.commands.surfaces.law_art import ART, artwork
from ui.selection.selection_art import rule_icon
from ui.shell.language import japanese
from ui.style import icon


class DialogArtwork(WindowCase):
    def setUp(self):
        super().setUp()
        self.w.resize(1180, 800)
        self.pump()

    def layouts(self):
        default = self.host.size()
        for lang, theme in (("en", "light"), ("ja", "dark"), ("ja", "light"), ("en", "dark")):
            self.w.appearance.apply(lang, theme)
            for size in (default, QSize(330, 560)):
                self.host.resize(size)
                self.pump()
                self.assertEqual(self.w.editor.scroll.horizontalScrollBar().maximum(), 0,
                                 (lang, theme, size.width()))
                yield lang, theme == "dark"

    def check_row(self, row):
        p = self.w.editor
        p.scroll.ensureWidgetVisible(row)
        self.pump()
        for button in (row.select, row.more, row.target):
            self.assertFalse(button.icon().isNull(), row.key)
            self.assertEqual(button.visibleRegion().boundingRect().width(), button.width(), row.key)
        self.assertFalse(row.more.geometry().intersects(row.target.geometry()))
        self.assertGreaterEqual(row.select.width(), row.select.sizeHint().width(), row.select.text())
        if row.select.property("keepContrast"):
            image = pixels(row.select.icon().pixmap(row.select.iconSize()))
            self.assertGreaterEqual(contrast(image, QColor("#ffda59").getRgb()[:3]), 8, row.key)

    def check_choices(self, box):
        option = QStyleOptionComboBox()
        box.initStyleOption(option)
        room = box.style().subControlRect(QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxEditField, box)
        for i in range(box.count()):
            label = box.itemText(i)
            self.assertFalse(box.itemIcon(i).isNull(), label)
            need = box.fontMetrics().horizontalAdvance(label) + 4 + box.iconSize().width()
            self.assertGreaterEqual(room.width(), need, label)

    def choose(self, box, data):
        i = box.findData(data)
        self.assertGreaterEqual(i, 0)
        box.showPopup()
        self.pump()
        view = box.view()
        rect = view.visualRect(box.model().index(i, 0))
        QTest.mouseClick(view.viewport(), Qt.LeftButton, pos=rect.center())
        self.pump()
        self.assertEqual(box.currentData(), data)

    def test_active_inputs_and_compact_caption_in_extrude_and_revolve(self):
        for cmd in ("extrude", "revolve"):
            p = self.open(cmd)
            rows = p.extent_rows
            if cmd == "extrude":
                # New Extrude keeps extra collectors behind Section Options.
                # Exercise the opening layout before comparing the revealed rows.
                self.assertFalse(p.section_options.isChecked())
                self.assertFalse(rows["sections"].isVisible())
                self.assertFalse(rows["section_keys"].isVisible())
                self.check_row(rows["section"])
                self.click(p.section_options)
                self.assertTrue(p.section_options.isChecked())
                self.assertTrue(rows["sections"].isVisible())
                self.assertTrue(rows["section_keys"].isVisible())
            for _ in self.layouts():
                for key in ("section", "sections", "section_keys",
                            "direction" if cmd == "extrude" else "axis"):
                    self.check_row(rows[key])
                self.assertEqual(rows["sections"].select.icon().cacheKey(),
                                 rule_icon("Feature", self.w.tabs.dark).cacheKey())
                self.assertNotEqual(p.snap_start.icon().cacheKey(), p.snap_end.icon().cacheKey())
            self.click(rows["sections"].select)
            self.check_row(rows["sections"])
            self.assertEqual(p.active, "sections")
            self.assertEqual(rows["sections"].select.icon().cacheKey(), rule_icon("Feature").cacheKey())
            self.click(p.pick_region)
            self.check_row(rows["section"])
            self.click(p.cancel)

    def test_toggle_and_staged_sweep_rule_leave_the_guide_intact(self):
        d = self.d
        profile = d.create("sketch", "Profile", plane="ABS.XY", elements=[
            dict(type="rectangle", x=0, y=0, width=20, height=12)])
        guide = d.create("curve_line", "Guide", z=0, z2=24)
        self.w.sync()
        before = d.state(), d.depth
        p = self.open("sweep")
        p.set_value("section", profile)
        p.set_value("guide", guide)
        p.set_value("placement", "On guide")
        p.set_value("output", "Solid")
        row = p.swept_rows["guide"]
        toggle = p.swept_chains["guide"]
        title = "Add connected curves to the current guide"
        for lang, dark in self.layouts():
            self.check_row(p.swept_rows["section"])
            self.check_row(row)
            self.check_choices(p.guide_rule)
            self.assertEqual(toggle.toolTip(), japanese(title) if lang == "ja" else title)
            self.assertFalse(toggle.icon().isNull())
            self.assertGreaterEqual(toggle.width(), 23)
            self.assertGreaterEqual(toggle.height(), 23)
        toggle.setFocus()
        QTest.keyClick(toggle, Qt.Key_Space)
        self.pump()
        self.assertTrue(toggle.isChecked())
        self.assertTrue(toggle.property("keepContrast"))
        self.assertEqual(p.active, "guide")
        self.assertTrue(p.fields["chain_guide"].isVisible())
        self.click(row.more)
        dialog = row.options_dialog
        self.assertTrue(dialog.isVisible())
        self.choose(dialog.rule, "Tangent")
        self.assertNotEqual(self.w.intent.rule.currentData(), "Tangent")
        self.click(dialog.actions.button(QDialogButtonBox.Cancel))
        self.assertEqual(p.value("guide"), guide)
        self.assertTrue(toggle.isChecked())
        self.click(toggle)
        self.assertFalse(toggle.isChecked())
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[d.target].shapes[p.change.uid].Volume, 240 * 24)
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_target_and_method_controls_fit_beside_their_own_captions(self):
        stock = self.d.create("block", "Stock", length=30, width=20, height=10)
        self.w.sync()
        for cmd, method in (("fillet", "blend_type"), ("chamfer", "chamfer_type")):
            self.w.select(stock)
            p = self.open(cmd)
            self.click(p.edge_step.select)
            for _ in self.layouts():
                self.check_row(p.edge_step)
                self.check_choices(p.edge_rule)
                self.check_choices(p.fields[method])
            self.click(p.edge_step.more)
            options = p.edge_step.options_dialog
            self.choose(options.rule, "Connected")
            self.click(options.actions.button(QDialogButtonBox.Ok))
            self.assertEqual(p.edge_rule.currentData(), "Connected")
            self.assertEqual(self.w.intent.rule.currentData(), "Connected")
            self.click(p.cancel)

    def test_tab_leaves_manual_edges_and_radius_rows_without_changing_the_text(self):
        stock = self.d.create("block", "Stock", length=30, width=20, height=10)
        self.w.sync()
        before = self.d.state(), self.d.depth
        for cmd in ("law_extension", "fillet", "chamfer"):
            self.w.select(stock)
            p = self.open(cmd)
            if cmd != "law_extension":
                self.click(p.edge_step.details)
            if cmd == "fillet":
                p.set_value("blend_type", "Variable")
            self.host.activateWindow()
            for key in (("edges", "radius_points") if cmd == "fillet" else ("edges",)):
                box = p.fields[key]
                p.scroll.ensureWidgetVisible(box)
                box.setFocus()
                self.pump()
                self.assertTrue(box.hasFocus(), (cmd, key))
                # Exercise the plain text paste path without replacing the user's clipboard.
                data = QMimeData()
                data.setText("15, 0, 10" if key == "edges" else "35, 1.5")
                box.selectAll()
                box.insertFromMimeData(data)
                QTest.keyClick(box, Qt.Key_Return)
                self.pump()
                entered = data.text() + "\n"
                self.assertEqual(box.toPlainText(), entered)
                QTest.keyClick(box, Qt.Key_Tab)
                self.pump()
                next_field = self.host.focusWidget()
                self.assertIsNotNone(next_field)
                self.assertIsNot(next_field, box)
                QTest.keyClick(next_field, Qt.Key_Backtab)
                self.pump()
                self.assertTrue(box.hasFocus(), (cmd, key))
                self.assertEqual(box.toPlainText(), entered)
            self.click(p.cancel)
            self.assertEqual((self.d.state(), self.d.depth), before)

    def test_thicken_face_and_sheet_share_the_row_without_losing_target(self):
        sheet = body(self.d, Part.makePlane(20, 10))
        self.w.sync()
        self.w.select(sheet)
        before = self.d.state(), self.d.depth
        p = self.open("thicken")
        for _ in self.layouts():
            self.check_row(p.wall_step)
            self.check_choices(p.fields["face_rule"])
            self.assertGreaterEqual(p.pick_sheet.width(), p.pick_sheet.sizeHint().width())
            self.assertFalse(p.pick_face.geometry().intersects(p.pick_sheet.geometry()))
            remove = p.wall_sources.order_buttons[-1]
            self.assertGreaterEqual(remove.width(), remove.sizeHint().width())
        self.click(p.pick_face)
        self.assertEqual(self.w.filter.currentData(), "face")
        self.click(p.pick_sheet)
        self.assertEqual(self.w.filter.currentData(), "sheet")
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_law_icons_survive_recolor_and_choose_the_actual_length_graph(self):
        sheet = body(self.d, Part.makePlane(20, 10))
        self.w.sync()
        self.w.select(sheet)
        self.w.view.orient(ABS)
        before = self.d.state(), self.d.depth
        p = self.open("law_extension")
        self.click(p.law_curve_step.target)
        pos = self.w.view.project((0, 5, 0)).toPoint()
        QTest.mouseClick(self.w.view, Qt.LeftButton, pos=pos)
        self.pump()
        self.assertTrue(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Area, 55)
        marks = self.w.view.selection_marks
        for _, dark in self.layouts():
            self.check_row(p.law_curve_step)
            self.assertEqual(self.w.view.selection_marks, marks)
            for key in ("length_law", "angle_law", "side", "reference"):
                box = p.fields[key]
                self.check_choices(box)
                for i in range(box.count()):
                    plate = artwork(box.itemData(i), dark)
                    self.assertEqual(box.itemIcon(i).cacheKey(), plate.cacheKey())
        box = p.fields["length_law"]
        p.scroll.ensureWidgetVisible(box)
        self.pump()
        self.choose(box, "Constant")
        self.assertFalse(p.fields["end_distance"].isVisible())
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Area, 30)
        self.choose(box, "Linear")
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Area, 55)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_emboss_menu_and_form_ribbon_open_their_own_tool(self):
        w = self.w
        for lang, theme in (("en", "light"), ("ja", "dark")):
            w.appearance.apply(lang, theme)
            for key, tab in (("emboss", "Modeling"), ("sheet_form", "Sheet Metal")):
                w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.key(i) == tab))
                self.pump()
                expected = icon(key, w.tabs.dark)
                if key == "emboss":
                    group = next(g for g in w._sections if key in g.spec.commands)
                    root = group.more.menu() if group.mode != 2 else group.fold.menu()
                    menu, item = next((a.menu(), b) for a in root.actions() if a.menu()
                                      for b in a.menu().actions() if b.data() == key)
                    self.assertEqual(item.icon().cacheKey(), expected.cacheKey())
                    menu.popup(w.rect().topLeft())
                    self.pump()
                    QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(item).center())
                    self.pump()
                else:
                    button = w.ribbon_buttons[key]
                    self.assertTrue(button.isVisible())
                    self.assertEqual(button.icon().cacheKey(), expected.cacheKey())
                    self.click(button)
                self.assertEqual(w.editor.kind, key)
                self.assertEqual(self.host.bar.options.icon().cacheKey(), icon(key, True).cacheKey())
                self.click(w.editor.cancel)

    def test_formed_profiles_and_law_graphs_remain_distinct_at_16_px(self):
        for dark, color in ((False, "#f2f6fa"), (True, "#233542")):
            for size, scale in ((16, 1), (19, 1), (16, 1.5), (32, 2)):
                for names, threshold in ((("emboss", "sheet_form"), .35), (ART, .25)):
                    masks = {}
                    for key in names:
                        tool = artwork(key, dark) if key in ART else icon(key, dark)
                        image = pixels(tool.pixmap(QSize(size, size), scale))
                        self.assertGreaterEqual(contrast(image, QColor(color).getRgb()[:3]), 8, key)
                        if dark:
                            image.invertPixels()
                        masks[key] = tone_mask(image)
                    for a, b in combinations(names, 2):
                        x, y = masks[a], masks[b]
                        self.assertGreaterEqual((x ^ y).bit_count() / (x | y).bit_count(),
                                                threshold, (a, b, dark, size, scale))
