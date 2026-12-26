"""Mirror actions through a real offscreen Window and its normal edit lifecycle."""

from math import pi
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.cad_values import bounds, center_of_mass
from core.design import index
from core.organize import group
from verification.actions import undo_redo
from . import test_pattern_ui
from .test_nx_mirror import reopen


class MirrorPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_pattern_ui.PatternUI.setUp
    tearDown = test_pattern_ui.PatternUI.tearDown
    click = test_pattern_ui.PatternUI.click
    task = test_pattern_ui.PatternUI.task
    commit = test_pattern_ui.PatternUI.commit

    def preview(self, p):
        self.assertTrue(p.change, p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def block(self, x=8):
        return self.d.create("block", "Pad", x=x, length=8, width=4, height=3)

    def test_face_and_edge_in_view_expression_edit_cancel_reopen(self):
        d = self.d
        b = self.block()
        before = d.state()
        p = self.task("mirror/Geometry", b + ":Face1")
        self.assertEqual(p.value("method"), "Geometry")
        self.assertAlmostEqual(self.preview(p).Area, 12)
        self.click(p.geometry_buttons["edge"])
        self.assertEqual(self.w.filter.currentData(), "edge")
        self.w.select(b + ":Edge1")
        self.assertEqual(len(self.preview(p).childShapes()), 2)
        self.assertEqual(len(p.value("geometry")), 2)
        p.set_value("plane_method", "Point and normal")
        box = p.dimensions.boxes["x"][1]
        box.selectAll()
        QTest.keyClicks(box, "MirrorX = 2 mm")
        self.app.processEvents()
        self.assertEqual(p.proposed["x"], "MirrorX")
        self.assertAlmostEqual(bounds(self.preview(p)).XMin, -4)
        self.assertEqual(d.state(), before)
        uid = self.commit(p)
        undo_redo(d, before)
        before = d.state()
        p = self.task("edit", uid)
        self.assertEqual(len(p.value("geometry")), 2)
        p.set_value("nx", 0)
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(p.change)
        self.click(p.cancel)
        self.assertEqual(before, d.state())
        p = self.task("edit", uid, offset=1, reverse=True)
        self.assertAlmostEqual(bounds(self.preview(p)).XMin, -6)
        self.assertEqual(self.commit(p), uid)
        undo_redo(d, before)
        reopen(self, d, lambda other: self.assertAlmostEqual(bounds(other.active.shapes[uid]).XMin, -6))

    def test_cylindrical_face_pick_and_independent_apply(self):
        d = self.d
        pin = d.create("cylinder", "Pin", diameter=8, height=14)
        before = d.state()
        p = self.task("mirror/Geometry", "")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.geometry_buttons["face"])
        self.w.select(pin + ":Face1")
        self.assertAlmostEqual(self.preview(p).Area, 112 * pi)
        p.set_value("associative", False)
        self.assertAlmostEqual(self.preview(p).Area, 112 * pi)
        uid = p.change.uid
        self.click(p.apply)
        self.click(p.cancel)
        undo_redo(d, before)
        self.assertFalse(d.active.parents[uid])
        d.revise(pin, height=17)
        reopen(self, d, lambda doc: self.assertAlmostEqual(doc.active.shapes[uid].Area, 112 * pi))

    def test_receiver_survives_reselecting_source_body(self):
        d = self.d
        a = d.create("block", "Half", x=0, length=10, width=4, height=3)
        b = d.create("block", "First", x=0, length=5, width=4, height=3)
        c = d.create("block", "Second", x=0, length=3, width=4, height=3)
        p = self.task("mirror/Bodies", b, join="Unite")
        self.click(p.pick_receiver)
        self.w.select(a)
        self.assertAlmostEqual(self.preview(p).Volume, 180)
        self.click(p.pick_seed)
        self.w.select(c)
        self.assertEqual(p.value("source"), a)
        self.assertAlmostEqual(self.preview(p).Volume, 156)
        uid = self.commit(p)
        self.assertEqual(set(d.active.outputs), {uid, b, c})
        p = self.task("edit", uid)
        self.click(p.pick_seed)
        self.w.select(b)
        self.assertEqual(p.value("source"), a)
        self.assertAlmostEqual(self.preview(p).Volume, 180)
        self.click(p.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 156)

    def test_old_pair_edit_offset_and_receiver(self):
        d = self.d
        a = d.create("block", "Base", x=-25, y=-20, length=50, width=40, height=10)
        h = d.create("hole", "Bore", target=a, x=-12, y=0, diameter=4)
        m = d.create("mirror", "Opposite", target=h, base=a, plane="ABS.YZ")
        before = d.state()
        reopen(self, d, lambda other: self.assertAlmostEqual(other.active.shapes[m].Volume,
                                                             20000 - 80 * pi))
        p = self.task("edit", m)
        self.assertEqual(p.value("method"), "Features")
        p.set_value("offset", 1)
        self.assertEqual(self.commit(p), m)
        undo_redo(d, before)
        self.assertEqual(d.active.frames[m + ".Axis"].o, (14, 0, 10))
        reopen(self, d, lambda other: self.assertEqual(other.active.frames[m + ".Axis"].o,
                                                       (14, 0, 10)))

    def test_midplane_face_and_three_point_collectors(self):
        d = self.d
        b = self.block()
        pts = [d.add("point", f"P{i}", xyz=xyz)
               for i, xyz in enumerate(((3, 0, 0), (3, 1, 0), (3, 0, 1)))]
        before = d.state()
        p = self.task("mirror/Bodies", b, plane_method="Midplane")
        self.assertFalse(p.ok.isEnabled())
        self.click(p.pick_second)
        self.w.select(b + ":Face1")
        self.assertAlmostEqual(center_of_mass(self.preview(p)).x, -4)
        p.set_value("plane_method", "Three points")
        for key, uid in zip(("origin", "start_ref", "end_ref"), pts):
            self.click(p.plane_picks[key])
            self.w.select(uid)
            self.assertEqual(p.value(key), uid)
        self.assertAlmostEqual(center_of_mass(self.preview(p)).x, -6)
        self.click(p.cancel)
        self.assertEqual(before, d.state())

    def test_independent_receiver_parent_reuse_and_source_point(self):
        d = self.d
        a = d.create("block", "Base", x=-25, y=-20, length=50, width=40, height=10)
        h = d.create("boss", "Rim", target=a, plane=a + ".Top", x=-12, y=0, height=4, diameter=4)
        b = d.create("block", "Other", x=-25, y=-20, z=10, length=50, width=40, height=10)
        ref = d.add("point", "Guide", xyz=(-17, 0, 10))
        before = d.state()
        p = self.task("mirror/Features", h, plane="ABS.XY")
        self.click(p.pick_receiver)
        self.w.select(b)
        self.assertFalse(p.ok.isEnabled())
        p.set_value("reuse_plane", True)
        self.click(p.pick_reference)
        self.w.select(ref)
        self.assertAlmostEqual(self.preview(p).Volume, 20000 + 16 * pi)
        self.assertEqual(p.proposed["start_plane"], a + ".Top")
        uid = self.commit(p)
        undo_redo(d, before)
        self.assertEqual(d.active.frames[uid + ".Point1"].o, (-17, 0, 10))
        self.assertEqual(set(d.active.outputs), {uid, h})
        p = self.task("edit", uid)
        self.assertTrue(p.value("reuse_plane"))
        self.assertEqual(p.value("source"), b)
        p.set_value("plane_method", "Point and normal")
        p.set_value("nz", 1)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("parallel", p.feedback.text())
        self.click(p.cancel)
        reopen(self, d, lambda other: self.assertAlmostEqual(bounds(other.active.shapes[uid]).ZMin, 6))

    def test_csys_and_helix_controls_follow_selection(self):
        d = self.d
        csys = d.add("csys", "Local", offset=(15, 2, 1))
        helix = d.create("helix", "Spring", pitch=3, turns=2, radius=5)
        p = self.task("mirror/Geometry", csys)
        self.assertTrue(p.form.isRowVisible(p.fields["csys_method"]))
        self.assertFalse(p.form.isRowVisible(p.fields["associative"]))
        p.set_value("csys_method", "XY")
        self.click(p.geometry_buttons["all"])
        self.w.select(helix)
        self.assertTrue(p.form.isRowVisible(p.fields["maintain_helix"]))
        p.set_value("maintain_helix", True)
        self.assertEqual(len(self.preview(p).Edges), 1)
        uid = self.commit(p)
        self.assertEqual(d.active.frames[uid + ".CSYS"].z, (0, 0, -1))
        p = self.task("edit", uid)
        self.assertTrue(p.value("maintain_helix"))
        self.assertEqual(p.value("csys_method"), "XY")
        self.click(p.cancel)

    def test_finder_geometry_and_body(self):
        b = self.block()
        self.w.sync()
        self.w.select(b)
        for name, method in (("Mirror Geometry", "Geometry"), ("Mirror Body", "Bodies")):
            self.w.search(name)
            self.app.processEvents()
            p = self.w.editor
            self.assertTrue(p, self.w.prompt.text())
            self.assertEqual(p.kind, "mirror")
            self.assertEqual(p.value("method"), method)
            self.assertAlmostEqual(self.preview(p).Volume, 96)
            self.click(p.cancel)
            self.w.select(b)

    def test_extract_body_dispatch(self):
        b = self.block()
        before = self.d.state()
        p = self.task("extract_geometry", b)
        self.assertTrue(p.set_value("extract", "mirror/Bodies"))
        self.app.processEvents()
        p = self.w.editor
        self.assertEqual(p.kind, "mirror")
        self.assertEqual(p.value("method"), "Bodies")
        self.assertEqual(p.value("target"), b)
        self.assertAlmostEqual(self.preview(p).Volume, 96)
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def test_middle_click_and_plane_pick(self):
        b = self.block()
        p = self.task("mirror/Bodies", b)
        self.click(p.pick_seed)
        self.w.select(b)
        self.assertTrue(self.w.advance_selection())
        self.assertEqual(p.active, "plane")
        self.w.select("ABS.XY")
        self.assertEqual(p.value("plane"), "ABS.XY")
        self.assertFalse(self.w.advance_selection())
        self.assertAlmostEqual(bounds(self.preview(p)).ZMin, -3)
        self.click(p.cancel)

    def test_group_picks_and_independent_planner(self):
        d = self.d
        a, b = self.block(), self.block(18)
        g = d.commit(group(d, "Sources", [a, b]))
        before = d.state()
        p = self.task("mirror/Bodies", g)
        self.assertEqual(set([p.value("target"), *p.value("targets")]), {a, b})
        for key in ("separate", "group_result", "associative"):
            box = p.fields[key]
            self.assertTrue(box.isVisible(), key)
            QTest.mouseClick(box, Qt.LeftButton, pos=QPoint(9, box.height() // 2))
            self.app.processEvents()
            self.assertEqual(box.isChecked(), key != "associative")
        self.assertTrue(p.change, p.feedback.text())
        plan = p.change
        new = plan.model.parts[d.target].shapes.keys() - d.active.shapes.keys()
        self.assertEqual(len(new), 2)
        self.assertEqual(d.state(), before)
        uid = self.commit(p)
        self.assertIn(uid, new)
        undo_redo(d, before)
        self.assertEqual(set(d.design[d.target]["groups"][-1]["members"]), new)
        records = index(d.design[d.target]["features"])
        self.assertTrue(all(records[k]["op"] == "imported" for k in new))
        d.revise(b, x=40)
        self.assertAlmostEqual(bounds(d.active.shapes[uid]).XMax, -18)
