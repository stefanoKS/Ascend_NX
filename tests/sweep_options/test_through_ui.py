"""Both Through windows exercise the real plan, commit, edit and cancel path."""

from math import pi
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QToolButton

from tests.command_windows.test_host import WindowCase


class ThroughUI(WindowCase):
    def test_select_closed_section_origin_curve_and_restore(self):
        rows = [self.d.create("sketch", f"Loop {z}", plane_dz=z,
                              elements=[dict(type="rectangle",x=0,y=0,width=10,height=20)])
                for z in (0,20)]
        p = self.start("through_curves", sections=rows, section_match="Arc length", ruled=True)
        p.fields["sections"].list.setCurrentRow(1)
        origin = p.align_rows.origin
        self.assertTrue(origin.isVisible())
        self.assertEqual(origin.count(),5)
        before = self.preview(p).Area
        QTest.keyClick(origin, Qt.Key_Down)
        self.pump()
        self.assertAlmostEqual(float(p.proposed["seams"][rows[1]]),100/6)
        self.assertNotAlmostEqual(self.preview(p).Area,before)
        uid = p.change.uid
        self.click(p.ok)
        p = self.edit(uid)
        p.fields["sections"].list.setCurrentRow(1)
        self.assertEqual(p.align_rows.origin.currentIndex(),2)
        self.click(p.cancel)

    def test_apply_all_orders_preserves_each_support_and_clear(self):
        rows = [self.line((0,y,0),(20,y,0)) for y in (0,20)]
        cols = [self.line((x,0,0),(x,20,0)) for x in (0,20)]
        for op, options in (("through_curves", {}),
                            ("curve_mesh", dict(guides=cols, mesh_method="Fitted network"))):
            p = self.start(op, sections=rows, **options)
            self.click(p.fields["apply_all"])
            p.set_value("end_continuity", "G1")
            self.assertFalse(p.ok.isEnabled())
            for plane, _ in p.through_sides:
                self.assertEqual(p.value(plane.replace("_plane", "_continuity")), "G1")
                p.set_value(plane, "ABS.XY")
            self.assertAlmostEqual(self.preview(p).Area, 400)
            p.set_value("start_continuity", "G0")
            for plane, _ in p.through_sides:
                self.assertEqual(p.value(plane), "")
            p.set_value("construction", "Simple")
            self.assertFalse(p.form.isRowVisible(p.fields["u_rebuild"]))
            self.assertTrue(p.form.isRowVisible(p.fields["u_template"]))
            self.assertFalse(p.form.isRowVisible(p.fields["tangent_tolerance"]))
            self.assertAlmostEqual(self.preview(p).Area, 400)
            self.click(p.cancel)

    def line(self, a, b):
        return self.d.create("curve_line", f"Line {self.d.depth}",
                             x=a[0], y=a[1], z=a[2], x2=b[0], y2=b[1], z2=b[2])

    def start(self, op, **fields):
        self.w.sync()
        self.w.select("")
        p = self.open(op)
        for key, value in fields.items():
            self.assertTrue(p.set_value(key, value), key)
        self.pump()
        return p

    def preview(self, p):
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        return p.change.model.parts[self.d.target].shapes[p.change.uid]

    def fold(self, p, name):
        button = next(b for b in p.findChildren(QToolButton) if b.text() == name)
        self.click(button)

    def edit(self, uid):
        self.w.select(uid)
        return self.open("edit")

    def test_loft_point_pick_cancel_commit_undo(self):
        ring = self.d.create("curve_circle", "Ring", radius=10)
        point = self.d.add("point", "Tip", xyz=(0, 0, 30))
        before = self.d.state()
        p = self.start("through_curves", sections=[ring], output="Solid")
        self.assertFalse(p.ok.isEnabled())
        p.active = "first_point"
        self.w.select(point)
        self.assertEqual(p.value("first_point"), point)
        self.assertAlmostEqual(self.preview(p).Volume, 1000*pi, places=4)
        self.assert_footer(p)
        uid = p.change.uid
        self.click(p.ok)
        p = self.edit(uid)
        self.assertEqual(p.value("first_point"), point)
        p.set_value("last_point", point)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 1000*pi, places=4)
        self.d.undo()
        self.assertEqual(self.d.state(), before)

    def test_loft_alignment_points_follow_rows_and_folds(self):
        rows = [self.line((0,y,0),(20,y,0)) for y in (0,10)]
        p = self.start("through_curves", sections=rows, section_match="By points")
        self.assertFalse(p.ok.isEnabled())
        for i, value in enumerate(("25", "60")):
            p.fields["sections"].list.setCurrentRow(i)
            QTest.keyClicks(p.align_rows.edit, value)
        self.assertEqual(len(self.preview(p).Faces), 2)
        self.assertEqual(p.proposed["align_points"], dict(zip(rows, ("25","60"))))
        self.fold(p, "Alignment")
        self.assertFalse(p.align_rows.edit.isVisible())
        self.fold(p, "Alignment")
        self.assertTrue(p.align_rows.edit.isVisible())
        self.fold(p, "Rebuild sections")
        p.set_value("u_rebuild", "Manual")
        self.assertTrue(p.fields["u_segments"].isVisible())
        p.set_value("u_degree", "5")
        self.assertEqual(self.preview(p).Faces[0].Surface.UDegree, 5)
        uid = p.change.uid
        self.click(p.ok)
        p = self.edit(uid)
        self.assertEqual(p.value("section_match"), "By points")
        self.assertEqual(p.value("u_rebuild"), "Manual")
        self.assertEqual(p.proposed["align_points"], dict(zip(rows, ("25","60"))))
        self.assertEqual(self.preview(p).Faces[0].Surface.UDegree, 5)
        self.click(p.cancel)

    def test_mesh_switch_body_reedit_and_cancel(self):
        rings = [self.d.create("curve_circle", f"Ring {z}", radius=10, z=z) for z in (0,20)]
        rails = [self.line((x,y,0),(x,y,20)) for x,y in [(10,0),(0,10),(-10,0),(0,-10)]]
        before = self.d.state()
        p = self.start("curve_mesh", sections=rings, guides=rails, output="Solid")
        self.assertAlmostEqual(self.preview(p).Volume, 2000*pi, delta=.001)
        self.assertFalse(p.form.isRowVisible(p.fields["thickness"]))
        self.assertEqual(self.d.state(), before)
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)
        p = self.start("curve_mesh", sections=rings, guides=rails, output="Solid")
        uid = p.change.uid
        self.click(p.ok)
        p = self.edit(uid)
        self.assertEqual(p.value("output"), "Solid")
        p.set_value("output", "Sheet")
        p.set_value("wrap_rings", True)
        self.assertFalse(self.preview(p).Solids)
        self.click(p.ok)
        self.d.undo()
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 2000*pi, delta=.001)

    def test_mesh_continuity_and_restore_settings(self):
        rows = [self.line((0,y,0),(20,y,0)) for y in (0,10,20)]
        cols = [self.line((x,0,0),(x,20,0)) for x in (0,20)]
        before = self.d.state()
        p = self.start("curve_mesh", sections=rows, guides=cols, mesh_method="Fitted network")
        p.set_value("start_continuity", "G2")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("start_plane", "ABS.XY")
        self.assertAlmostEqual(self.preview(p).Area,400)
        p.set_value("construction","Spline points")
        self.assertNotIn("start_plane",p.proposed)
        self.assertEqual(len(self.preview(p).Faces), 2)
        p.set_value("construction","Normal")
        self.assertEqual(p.proposed["start_plane"], "ABS.XY")
        self.assertEqual(p.proposed["start_continuity"], "G2")
        self.assertAlmostEqual(self.preview(p).Area,400)
        self.click(p.cancel)
        self.assertEqual(self.d.state(), before)

    def test_two_edges_of_one_body_as_sections(self):
        block = self.d.create("block","Source",length=30,width=12,height=5)
        self.w.sync()
        def select(y):
            for i, edge in enumerate(self.d.active.shapes[block].Edges, 1):
                p = edge.valueAt(sum(edge.ParameterRange)/2)
                if abs(p.x-15)+abs(p.y-y)+abs(p.z-5) < 1e-6:
                    self.w.select(f"{block}:Edge{i}")
                    return
            self.fail("The top edge is missing")
        select(0)
        p = self.open("through_curves")
        self.assertEqual(len(p.value("sections")),1)
        self.click(p.pick_sections)
        select(12)
        self.assertEqual(p.proposed["sections"], [block,block])
        self.assertAlmostEqual(self.preview(p).Area,360)
        uid = p.change.uid
        self.click(p.ok)
        self.assertIn(block, self.d.active.outputs)
        self.d.revise(block,height=8)
        self.assertAlmostEqual(self.d.active.shapes[uid].BoundBox.ZMin,8,places=5)
        self.w.sync()
        p = self.edit(uid)
        self.assertEqual(len(p.value("sections")),2)
        self.assertAlmostEqual(self.preview(p).Area,360)
        self.click(p.cancel)
