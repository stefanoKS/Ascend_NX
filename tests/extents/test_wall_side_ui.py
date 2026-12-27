"""Signed offset controls on a bent open section, measured from the first tangent."""
from math import dist

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest

from core.design import index
from core.frames import ABS
from tests.command_windows.test_host import WindowCase
from tests.extents import test_wall_output
from tests.sketch_workflow import test_sketch_session
from verification.actions import reopened, undo_redo


class WallSide(WindowCase):
    press = test_sketch_session.SketchSession.press
    ribbon = test_sketch_session.SketchSession.ribbon
    reveal = test_wall_output.OffsetWall.reveal
    choose = test_wall_output.OffsetWall.choose
    preview = test_wall_output.OffsetWall.preview

    def setUp(self):
        super().setUp()
        w, d = self.w, self.d
        screen = w.screen().availableGeometry()
        w.move(screen.topLeft())
        w.resize(min(1366, screen.width() - 12), min(850, screen.height() - 60))
        w.activateWindow()
        self.plane = d.add("plane", "Raised", mode="offset", plane="ABS.XY", distance=5)
        self.sketch = d.create("sketch", "Profile", plane=self.plane, elements=[
            dict(type="polyline", closed=False, points=[[0, 0], [12, 0], [12, 8]])])
        w.sync()
        w.select("")
        self.pump()
        v = w.view
        v.camera, v.focus, v.scale = ABS, (6, 4, 5), 10
        v.pan = QPointF(40 + v.width() % 2 / 2, v.height() % 2 / 2)
        v.update()
        self.pump()
        self.before = self.state()

    def tearDown(self):
        if self.app.activePopupWidget():
            self.app.activePopupWidget().close()
        super().tearDown()

    def state(self):
        return self.d.state(), self.d.depth

    def type_number(self, field, value, *, enter=False):
        field.window().activateWindow()
        self.pump()
        self.press(field)
        self.assertIs(self.app.focusWidget(), field)
        QTest.keyClick(field, Qt.Key_A, Qt.ControlModifier)
        QTest.keyClicks(field, value)
        if enter:
            QTest.keyClick(field, Qt.Key_Return)
        self.pump()

    def toggle(self, panel, key):
        box = self.reveal(panel, key)
        prior = box.isChecked()
        self.press(box, QPoint(8, box.rect().center().y()))
        self.assertNotEqual(box.isChecked(), prior)

    def new_wall(self, *, preselect=False):
        w, v = self.w, self.w.view
        if preselect:
            tree = w.tree
            cell = tree.indexFromItem(w.items[self.sketch], 0)
            tree.scrollTo(cell)
            self.pump()
            self.press(tree.viewport(), tree.visualRect(cell).center())
        p = self.ribbon("extrude")
        if not preselect:
            self.assertFalse(p.change)
            self.press(v, v.project((6, 0, 5)).toPoint())
        self.assertEqual(p.proposed["section"], self.sketch)
        self.assertEqual(p.proposed["output"], "Sheet")
        self.type_number(p.dimensions.boxes["end"][1], "5", enter=True)
        self.assertAlmostEqual(self.preview(p).Area, 100)
        offset = p.form.section_heading(p.fields["offset_mode"])
        self.assertFalse(offset.isChecked())
        p.scroll.ensureWidgetVisible(offset, 0, 24)
        self.pump()
        self.press(offset)
        self.choose(p, "Two-Sided")
        self.assertIs(p.form.section_heading(p.fields["reverse_section"]), offset)
        self.assertFalse(p.section_options.isChecked())
        self.assertTrue(p.fields["reverse_section"].isVisible())
        self.type_number(self.reveal(p, "first_offset"), "0")
        self.type_number(self.reveal(p, "second_offset"), "1")
        self.assertTrue(p.proposed["offset_follows_vector"])
        self.assertEqual(self.state(), self.before)
        return p

    def check_wall(self, shape, *, outer, down=False):
        # The outer bend adds a 1 mm square, the inner bend removes one.
        self.assertTrue(shape.isValid())
        self.assertEqual(len(shape.Solids), 1)
        self.assertAlmostEqual(shape.Volume, 105 if outer else 95)
        self.assertAlmostEqual(shape.Area, 262 if outer else 238)
        box = shape.BoundBox
        self.assertLess(dist((box.XMin, box.YMin, box.ZMin), (0, -1 if outer else 0, 0 if down else 5)), 1e-6)
        self.assertLess(dist((box.XMax, box.YMax, box.ZMax), (13 if outer else 12, 8, 5 if down else 10)), 1e-6)

    def check_offset(self, panel, sign):
        self.press(self.reveal(panel, "second_offset"))
        v = self.w.view
        v.repaint()
        start, end = v.dimensions.segments["second_offset"][:2]
        self.assertLess(dist(start, (6, 0, 5)), 1e-6)
        self.assertLess(dist(end, (6, sign, 5)), 1e-6)
        self.assertEqual(v.handle.extent_key, "second_offset")
        self.assertLess(dist(v.handle.axis.z, (0, sign, 0)), 1e-6)

    def test_view_pick_reverse_offset_invalid_width_and_native_reopen(self):
        p = self.new_wall()
        self.check_wall(self.preview(p), outer=True)
        self.check_offset(p, -1)
        self.toggle(p, "reverse_section")
        self.check_wall(self.preview(p), outer=False)
        self.check_offset(p, 1)
        self.toggle(p, "reverse_section")
        self.type_number(self.reveal(p, "second_offset"), "0")
        self.assertIsNone(p.change)
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(self.state(), self.before)
        self.type_number(self.reveal(p, "second_offset"), "1")
        uid = p.change.uid
        self.press(p.ok)
        self.assertIsNone(self.w.editor)
        self.assertEqual(self.d.depth, self.before[1] + 1)
        with reopened(self.d) as other:
            args = index(other.design[other.target]["features"])[uid]["args"]
            self.assertTrue(args["offset_follows_vector"])
            self.assertIn(self.sketch, other.active.parents[uid])
            self.check_wall(other.active.shapes[uid], outer=True)
        undo_redo(self.d, self.before[0])

    def test_preselect_reverse_extrusion_drag_inward_and_cancel(self):
        p = self.new_wall(preselect=True)
        self.toggle(p, "reverse")
        self.assertFalse(p.value("reverse_section"))
        self.check_wall(self.preview(p), outer=False, down=True)
        self.check_offset(p, 1)
        # In this top view the positive offset now points up the screen.
        v = self.w.view
        knob = v.handle.knob
        delta = QPointF(0, -v.scale)
        for kind, pos, button, held in (
            (QEvent.MouseButtonPress, knob, Qt.LeftButton, Qt.LeftButton),
            (QEvent.MouseMove, knob + delta, Qt.NoButton, Qt.LeftButton),
            (QEvent.MouseButtonRelease, knob + delta, Qt.LeftButton, Qt.NoButton),
        ):
            screen = v.mapToGlobal(pos)
            self.assertIs(self.app.widgetAt(screen.toPoint()), v)
            at = self.w.mapFromGlobal(screen)
            event = QMouseEvent(kind, at, at, screen, button, held, Qt.NoModifier)
            self.app.sendEvent(self.w.windowHandle(), event)
            self.pump()
        self.assertAlmostEqual(float(p.value("second_offset")), 2)
        self.assertAlmostEqual(self.preview(p).Volume, 180)
        self.press(p.cancel)
        self.assertEqual(self.state(), self.before)

    def test_legacy_wall_keeps_its_original_side_on_edit(self):
        d = self.d
        uid = d.create("extrude", "Legacy", section=self.sketch, output="Solid", end=5,
                       offset_mode="Two-Sided", first_offset=0, second_offset=1)
        self.check_wall(d.active.shapes[uid], outer=False)
        self.w.sync()
        self.w.select(uid)
        p = self.open("edit")
        self.check_wall(self.preview(p), outer=False)
        self.check_offset(p, 1)
        self.type_number(self.reveal(p, "second_offset"), "2")
        self.assertAlmostEqual(self.preview(p).Volume, 180)
        self.press(p.ok)
        self.assertIsNone(self.w.editor)
        with reopened(d) as other:
            args = index(other.design[other.target]["features"])[uid]["args"]
            self.assertFalse(args.get("offset_follows_vector"))
            self.assertAlmostEqual(other.active.shapes[uid].Volume, 180)
