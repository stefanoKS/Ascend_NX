"""Thicken history, BREP measurements and the actual offscreen workspace."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton

from core.cad_values import bounds
from core.design import packed_shape
from core.frames import ABS
from core.model import Document
from modeling.surface.thicken import consumed
from ui.window import Window


def add(d, op, **values):
    return d.create(op, f"{op} {d.depth}", **values)


def body(d, shape):
    return add(d, "imported", brep=packed_shape(shape))


def plane(d, x=0, z=0):
    return body(d, Part.makePlane(10, 10, Vector(x, 0, z)))


class Walls(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def measure(self, uid, volume, count=1, doc=None):
        s = (doc or self.d).active.shapes[uid]
        self.assertTrue(s.isValid())
        s.check(True)
        self.assertEqual(len(s.Solids), count)
        self.assertAlmostEqual(s.Volume, volume, 5)
        return bounds(s)

    def invalid(self, uid, reason, **updates):
        before = self.d.state(), self.d.depth
        with self.assertRaisesRegex(ValueError, reason):
            self.d.revise(uid, **updates)
        self.assertEqual(before, (self.d.state(), self.d.depth))

    def test_signed_same_side_straddling_reverse_and_legacy(self):
        d = self.d
        sheet = plane(d)
        wall = add(d, "thicken", target=sheet, distance=4)
        self.assertAlmostEqual(self.measure(wall, 400).ZMin, 0)
        d.revise(wall, symmetric=True)
        self.assertAlmostEqual(self.measure(wall, 400).ZMin, -2)
        for a, b, reverse, lo, hi in [(4, 1, False, 1, 4), (1, -2, False, -2, 1),
                                      (-1, -4, False, -4, -1), (4, 1, True, -4, -1)]:
            d.revise(wall, distance=a, second_offset=b, symmetric=False, reverse=reverse)
            box = self.measure(wall, 300)
            self.assertAlmostEqual(box.ZMin, lo)
            self.assertAlmostEqual(box.ZMax, hi)
        self.invalid(wall, "distinct offsets", distance=1)
        self.invalid(wall, "positive", tolerance=-1)
        self.invalid(wall, "smaller", tolerance=3)
        self.invalid(wall, "switch", reverse="on")
        self.invalid(wall, "Symmetric", symmetric=True)

    def test_cylinder_two_radii_and_fold(self):
        d = self.d
        sheet = body(d, Part.makeCylinder(5, 10).Faces[0])
        wall = add(d, "thicken", target=sheet, distance=2, second_offset=-1)
        self.measure(wall, pi * (7**2 - 4**2) * 10)
        d.revise(wall, reverse=True)
        self.measure(wall, pi * (6**2 - 3**2) * 10)
        self.invalid(wall, "axis", distance=5)

    def test_connected_and_separate_sheets_shared_sets_reopen(self):
        d = self.d
        a, b, c = plane(d), plane(d, 10), plane(d, 40)
        d.parameter("Wall", "length", "3 mm")
        group = dict(faces=[[1, ""], [2, ""]], distance="Wall", second_offset=-1)
        wall = add(d, "thicken", target=a, tools=[b, c], distance=2, regions=[group])
        self.measure(wall, 1000, 2)
        self.assertEqual(set(d.active.parents[wall]), {a, b, c})
        self.assertEqual(consumed(d.active.outputs[wall]["args"]), {a, b, c})
        self.assertEqual(set(d.active.outputs), {wall})
        self.invalid(wall, "overlap", pierce=[[2, ""]])
        self.invalid(wall, "Missing source", pierce=[[3, ""]])
        self.invalid(wall, "more than once", tools=[a, c])
        with TemporaryDirectory() as folder:
            native = Path(folder) / "Two islands.FCStd"
            d.save(native)
            fresh = Document.open(native)
            try:
                self.measure(wall, 1000, 2, fresh)
                fresh.parameter("Wall", "length", "4 mm")
                self.measure(wall, 1200, 2, fresh)
                fresh.undo()
                self.measure(wall, 1000, 2, fresh)
                fresh.revise(c, brep=packed_shape(Part.makePlane(12, 10, Vector(40, 0, 0))))
                self.measure(wall, 1080, 2, fresh)
            finally:
                fresh.close()

    def test_face_owner_follows_resize_miter_and_boolean(self):
        d = self.d
        block = add(d, "block", length=10, width=10, height=10)
        w = add(d, "thicken", target=block, tools=[block], face_keys=["Top", "Right"], distance=2)
        self.measure(w, 440)
        self.assertEqual(consumed(d.active.outputs[w]["args"]), set())
        self.assertIn(block, d.active.outputs)
        self.invalid(w, "more than once", face_keys=["Right", "Right"])
        self.invalid(w, "Match each", face_keys=["Top"])
        self.invalid(w, "outside", pierce=[[0, "Right"]])
        d.revise(block, height=12)
        self.assertAlmostEqual(self.measure(w, 480).ZMax, 14)
        d.revise(w, boolean="Unite", tool=block)
        self.measure(w, 1680)
        d.undo()
        self.measure(w, 480)

    def test_closed_shell_and_piercing(self):
        d = self.d
        shell = body(d, Part.makeBox(10, 10, 10).Shells[0])
        w = add(d, "thicken", target=shell, distance=1, second_offset=0)
        self.measure(w, 12**3 - 10**3)
        d.revise(w, pierce=[[0, "Top"]])
        self.assertAlmostEqual(self.measure(w, 12*12*11 - 1000).ZMax, 10)
        d.revise(w, pierce=[[0, "Top"], [0, "Bottom"]])
        self.measure(w, 440)
        self.invalid(w, "leave at least", pierce=[[0, ""]])
        self.invalid(w, "overlap", pierce=[[0, "Top"], [0, "Top"]])

    def test_variable_miter_two_faces_and_three_way_corner(self):
        d = self.d
        block = body(d, Part.makeBox(10, 10, 10))
        regions = [dict(faces=[[1, ""]], distance=4, second_offset=0)]
        w = add(d, "thicken", target=block, tools=[block], face_keys=["Top", "Right"],
                distance=2, regions=regions)
        self.measure(w, 12 * 14 * 10 - 1000)
        d.revise(w, tools=[block, block], face_keys=["Top", "Right", "Front"])
        self.measure(w, 12 * 14 * 12 - 1000)
        self.invalid(w, "collapses", regions=[dict(faces=[[1, ""]], distance=-11)])

    def test_closed_curve_pierce_and_two_variable_boundary_sets(self):
        d = self.d
        sheet = plane(d)
        x = body(d, Part.makeCircle(1, Vector(3, 5, 0)))
        y = body(d, Part.makeCircle(2, Vector(7, 5, 0)))
        group = dict(faces=[["boundary", 1]], distance=4, second_offset=-1)
        w = add(d, "thicken", target=sheet, targets=[x, y], pierce=[["boundary", 0]],
                distance=2, regions=[group])
        self.measure(w, 200 - 2*pi + 12*pi)
        self.assertEqual(set(d.active.parents[w]), {sheet, x, y})
        self.assertEqual(consumed(d.active.outputs[w]["args"]), {sheet})
        self.invalid(x, "Close the region", brep=packed_shape(Part.makeLine(Vector(), Vector(3, 5, 0))))
        self.invalid(x, "exactly one", brep=packed_shape(Part.makeCircle(1, Vector(3, 5, 1))))
        self.invalid(x, "clear", brep=packed_shape(Part.makeCircle(2, Vector(1, 5, 0))))
        self.invalid(w, "one treatment", pierce=[["boundary", 1]])
        d.revise(w, pierce=[], regions=[group, dict(faces=[["boundary", 0]], distance=1)])
        self.measure(w, 200 - pi + 12*pi)
        d.revise(x, brep=packed_shape(Part.makeCircle(0.5, Vector(3, 5, 0))))
        self.measure(w, 200 - 0.25*pi + 12*pi)

    def test_boolean_independent_target_and_failed_edits(self):
        d = self.d
        sheet = plane(d, z=9)
        target = body(d, Part.makeBox(10, 10, 10))
        wall = add(d, "thicken", target=sheet, distance=3, boolean="Unite", tool=target)
        self.measure(wall, 1200)
        self.assertEqual(set(d.active.parents[wall]), {sheet, target})
        self.assertEqual(consumed(d.active.outputs[wall]["args"]), {sheet, target})
        self.assertEqual(set(d.active.outputs), {wall})
        d.revise(wall, boolean="Subtract")
        self.measure(wall, 900)
        d.revise(wall, boolean="Intersect")
        self.measure(wall, 100)
        self.invalid(wall, "solid Boolean", tool=sheet)
        self.invalid(wall, "solid Boolean", tool="")
        self.invalid(wall, "Boolean target", boolean="New")
        self.invalid(sheet, "valid solid", brep=packed_shape(Part.makePlane(10, 10, Vector(0, 0, 20))))

    def test_gap_budget_changes_geometry_without_mutating_sources(self):
        d = self.d
        a, b = plane(d), plane(d, 10.005)
        w = add(d, "thicken", target=a, tools=[b], distance=2, tolerance=0.01, heal_gaps=False)
        self.measure(w, 400, 2)
        d.revise(w, heal_gaps=True)
        self.measure(w, 400.1)
        self.assertAlmostEqual(bounds(d.active.shapes[b]).XMin, 10.005)
        d.revise(w, tolerance=0.001)
        self.measure(w, 400, 2)


class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.w.resize(1000, 760)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled())
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def start(self, selection):
        w = self.w
        w.sync()
        w.select(selection)
        w.tabs.setCurrentIndex(next(i for i in range(w.tabs.count()) if w.tabs.tabText(i) == "Surface"))
        self.app.processEvents()
        self.assertTrue(w.ribbon_buttons["thicken"].isVisible())
        self.click(w.ribbon_buttons["thicken"])
        self.assertEqual(w.editor.kind, "thicken")
        return w.editor

    def preview(self, p, volume):
        self.assertIsNotNone(p.change, p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[self.d.target].shapes[p.change.uid].Volume,
                               volume, 5)

    def hit(self, position, expected):
        view = self.w.view
        QTest.mouseClick(view, Qt.LeftButton, pos=view.project(position).toPoint())
        self.app.processEvents()
        popup = getattr(self.w, "popup", None)
        if popup and popup.isVisible():
            action = next(a for a in popup.actions() if a.data() == expected)
            QTest.mouseClick(popup, Qt.LeftButton, pos=popup.actionGeometry(action).center())
            self.app.processEvents()

    def test_viewport_face_and_sheet_picks(self):
        block = body(self.d, Part.makeBox(10, 10, 10))
        right = plane(self.d, x=15)
        p = self.start(block)
        self.w.view.orient(ABS)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.pick_face)
        self.hit((5, 5, 10), block + ":Face6")
        self.preview(p, 200)
        self.click(p.pick_sheet)
        self.hit((20, 5, 0), right)
        self.preview(p, 400)
        self.assertEqual(p.arguments()["face_keys"], ["Top", ""])
        self.assertEqual(p.arguments()["tools"], [right])
        self.click(p.cancel)

    def test_show_failure_data_identifies_axis_collapse(self):
        barrel = body(self.d, Part.makeCylinder(5, 10).Faces[0])
        p = self.start(barrel)
        p.set_value("distance", -6)
        self.app.processEvents()
        self.assertTrue(p.show_failure.isVisible())
        self.click(p.show_failure)
        self.assertIn("Face1", p.feedback.text())
        self.assertIn("axis", p.feedback.text())
        p.set_value("distance", 1)
        self.app.processEvents()
        self.assertFalse(p.show_failure.isVisible())
        self.preview(p, 110*pi)

    def test_reverse_one_set_independently_and_reopen_editor(self):
        a, b = plane(self.d), plane(self.d, 20)
        p = self.start(a)
        self.click(p.pick_sheet)
        self.w.select(b)
        self.click(next(x for x in p.findChildren(QToolButton) if x.text().startswith("Piercing")))
        s = p.wall_sets
        s.face.setCurrentIndex(1)
        self.click(s.add)
        s.first.setText("4")
        s.reverse.setChecked(True)
        self.preview(p, 600)
        uid = p.change.uid
        self.click(p.ok)
        box = bounds(self.d.active.shapes[uid])
        self.assertAlmostEqual(box.ZMin, -4)
        self.assertAlmostEqual(box.ZMax, 2)
        self.w.select(uid)
        self.w.command("edit")
        p = self.w.editor
        p.wall_sets.face.setCurrentIndex(1)
        self.assertTrue(p.wall_sets.reverse.isChecked())
        self.click(p.cancel)

    def test_region_pick_reorder_edit_and_cancel(self):
        w, d = self.w, self.d
        a, b = plane(d), plane(d, 10)
        before = d.state(), d.depth
        p = self.start(a)
        self.preview(p, 200)
        self.click(p.pick_sheet)
        w.select(b)
        self.preview(p, 400)
        section = next(x for x in p.findChildren(QToolButton) if x.text().startswith("Piercing"))
        self.click(section)
        s = p.wall_sets
        self.click(s.pick)
        w.select(b + ":Face1")
        self.assertEqual(s.face.currentData(), (b + ":", ""))
        self.click(s.add)
        s.first.setText("4 mm")
        s.second.setText("-1 mm")
        self.preview(p, 700)
        p.wall_sources.move_item(-1)
        self.assertEqual(p.arguments()["regions"][0]["faces"], [[0, ""]])
        self.preview(p, 700)
        s.role.setCurrentIndex(1)
        self.preview(p, 200)
        s.role.setCurrentIndex(2)
        self.preview(p, 700)
        self.assertEqual(p.scroll.horizontalScrollBar().maximum(), 0)
        self.assertEqual((d.state(), d.depth), before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertIsNone(w.editor)
        w.select(uid)
        w.command("edit")
        p = w.editor
        self.preview(p, 700)
        self.assertEqual(p.wall_sets.first.text(), "4 mm")
        self.click(p.wall_sets.remove)
        self.preview(p, 400)
        p.set_value("second_offset", "2")
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(p.change)
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 700)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)

    def test_face_picks_reverse_symmetric_and_target_filter_restore(self):
        w, d = self.w, self.d
        block = body(d, Part.makeBox(10, 10, 10))
        before = d.state(), d.depth
        initial = w.filter.currentData()
        p = self.start(block + ":Face6")
        self.preview(p, 200)
        self.click(p.pick_face)
        w.select(block + ":Face2")
        self.preview(p, 440)
        reverse = p.fields["reverse"]
        QTest.mouseClick(reverse, Qt.LeftButton, pos=QPoint(7, reverse.height() // 2))
        self.assertTrue(reverse.isChecked())
        self.preview(p, 360)
        p.set_value("boolean", "Subtract")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.pick_receiver)
        w.select(block)
        self.preview(p, 640)
        p.set_value("boolean", "New")
        p.set_value("symmetric", True)
        self.assertFalse(p.fields["second_offset"].isVisible())
        self.preview(p, 400)
        self.click(p.cancel)
        self.assertEqual(initial, w.filter.currentData())
        self.assertEqual((d.state(), d.depth), before)

    def test_pick_loop_pierce_reedit_as_variable_set(self):
        a = plane(self.d)
        loop = body(self.d, Part.makeCircle(2, Vector(5, 5, 0)))
        p = self.start(a)
        self.click(next(x for x in p.findChildren(QToolButton) if x.text().startswith("Piercing")))
        s = p.wall_sets
        self.click(s.pick_loop)
        self.assertEqual(self.w.filter.currentData(), "curve")
        self.w.select(loop)
        self.assertEqual(s.face.currentData(), ("boundary", loop))
        s.role.setCurrentIndex(s.role.findText("Pierce"))
        self.preview(p, 200 - 8*pi)
        uid = p.change.uid
        self.click(p.ok)
        self.w.select(uid)
        self.w.command("edit")
        p = self.w.editor
        self.preview(p, 200 - 8*pi)
        s = p.wall_sets
        self.click(s.pick_loop)
        self.w.select(loop)
        self.assertEqual(s.role.currentText(), "Pierce")
        self.click(s.add)
        s.first.setText("3")
        self.preview(p, 200 + 4*pi)
        self.click(p.ok)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 200 + 4*pi)
