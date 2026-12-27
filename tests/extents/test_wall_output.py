"""Keep the sheet/solid choice reversible when adding an Extrude wall."""

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from tests.command_windows.test_host import WindowCase
from tests.sketch_workflow import test_sketch_session
from verification.actions import reopened, undo_redo


class OffsetWall(WindowCase):
    press = test_sketch_session.SketchSession.press

    def setUp(self):
        super().setUp()
        screen = self.w.screen().availableGeometry()
        self.w.move(screen.topLeft())
        self.w.resize(min(1366, screen.width() - 12), min(850, screen.height() - 60))
        self.w.activateWindow()
        self.sketch = self.d.create("sketch", "Profile", plane="ABS.XY", elements=[
            dict(type="polyline", closed=False, points=[[0, 0], [12, 0], [12, 8]])])

    def tearDown(self):
        if self.app.activePopupWidget():
            self.app.activePopupWidget().close()
        super().tearDown()

    def sheet(self, **offset):
        uid = self.d.create("extrude", "Saved sheet", section=self.sketch, end=5, output="Sheet", **offset)
        self.w.sync()
        self.w.select(uid)
        self.pump()
        return uid, self.open("edit")

    def reveal(self, panel, key):
        field = panel.fields[key]
        panel.scroll.ensureWidgetVisible(field, 0, 24)
        self.pump()
        return field

    def choose(self, panel, mode):
        combo = self.reveal(panel, "offset_mode")
        self.press(combo)
        item = combo.model().index(combo.findData(mode), 0)
        view = combo.view()
        view.scrollTo(item)
        self.pump()
        self.press(view.viewport(), view.visualRect(item).center())
        self.assertEqual(combo.currentData(), mode)

    def preview(self, panel):
        self.assertIsNotNone(panel.change, panel.feedback.text())
        return panel.change.model.parts[self.d.target].shapes[panel.change.uid]

    def test_edit_sheet_to_wall_then_restore_sheet_and_cancel(self):
        uid, panel = self.sheet()
        before = self.d.state(), self.d.depth
        self.assertAlmostEqual(self.preview(panel).Area, 100)
        for mode in ("Symmetric", "Single-Sided", "Symmetric per side", "Two-Sided"):
            self.choose(panel, mode)
            self.assertEqual(panel.value("output"), "Solid", mode)
            self.assertFalse(panel.fields["output"].isEnabled())
            self.assertEqual(len(self.preview(panel).Solids), 1)
        self.choose(panel, "Single")
        self.assertEqual(panel.value("output"), "Sheet")
        self.assertTrue(panel.fields["output"].isEnabled())
        self.assertFalse(self.preview(panel).Solids)
        self.assertAlmostEqual(self.preview(panel).Area, 100)
        self.press(panel.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)
        self.assertFalse(self.d.active.shapes[uid].Solids)

    def test_invalid_width_then_one_millimeter_through_native_reopen(self):
        uid, panel = self.sheet()
        before, depth = self.d.state(), self.d.depth
        self.choose(panel, "Symmetric")
        self.assertTrue(panel.fields["thickness"].isVisible())
        self.assertFalse(panel.fields["second_offset"].isVisible())
        for value in ("0", "1"):
            field = self.reveal(panel, "thickness")
            self.press(field)
            QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
            QTest.keyClicks(field, value)
            self.pump()
            self.assertEqual((self.d.state(), self.d.depth), (before, depth))
            if value == "0":
                self.assertIsNone(panel.change)
                self.assertFalse(panel.ok.isEnabled())
        solid = self.preview(panel)
        self.assertEqual(len(solid.Solids), 1)
        self.assertAlmostEqual(solid.Volume, 100)
        self.assertAlmostEqual(solid.Area, 250)
        self.press(panel.ok)
        self.assertIsNone(self.w.editor)
        self.assertEqual(self.d.depth, depth + 1)
        with reopened(self.d) as other:
            self.assertIn(self.sketch, other.active.parents[uid])
            wall = other.active.shapes[uid]
            self.assertTrue(wall.isValid())
            self.assertEqual(len(wall.Solids), 1)
            self.assertAlmostEqual(wall.Volume, 100)
            self.assertAlmostEqual(wall.Area, 250)
        undo_redo(self.d, before)

    def test_existing_uncapped_wall_reopens_unchanged(self):
        uid, panel = self.sheet(offset_mode="Symmetric", thickness=1)
        before = self.d.state(), self.d.depth
        self.assertEqual(panel.value("output"), "Sheet")
        self.assertEqual(panel.proposed["output"], "Sheet")
        self.assertTrue(panel.fields["output"].isEnabled())
        surface = self.preview(panel)
        self.assertFalse(surface.Solids)
        self.assertAlmostEqual(surface.Area, 210)
        self.press(panel.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)
        with reopened(self.d) as other:
            self.assertFalse(other.active.shapes[uid].Solids)
            self.assertAlmostEqual(other.active.shapes[uid].Area, 210)
