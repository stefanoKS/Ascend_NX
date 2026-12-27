"""Exercise section channels, grip motion, snapshots and reversible edits offscreen."""

from math import pi, tan, radians
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

from core.cad_values import bounds
from tests.extents import test_extent_ui as existing
from tests.extents.test_options import circle, rectangle


class ExtentChannels(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = existing.ExtentUI.setUp
    tearDown = existing.ExtentUI.tearDown
    click = existing.ExtentUI.click
    start = existing.ExtentUI.start
    accept = existing.ExtentUI.accept
    preview = existing.ExtentUI.preview

    def profile(self, element, plane="ABS.XY"):
        uid = self.d.create("sketch", "Profile", plane=plane, elements=[element])
        self.w.sync()
        self.w.select(uid)
        return uid

    def pick(self, e, field, ref):
        row = e.extent_rows[field]
        self.click(row.select)
        self.assertEqual(e.active, field)
        self.assertTrue(row.property("collecting"))
        self.w.select(ref)
        self.app.processEvents()

    def test_separate_stop_channel_snap_and_nonassociativity(self):
        d = self.d
        base = d.create("block", "Target", x=-5, y=-5, z=0, length=10, width=10, height=10)
        stop = d.create("block", "Stop", x=-5, y=-5, z=4, length=10, width=10, height=2)
        point = d.add("point", "Depth", xyz=(1, 1, 7))
        source = self.profile(circle(2))
        e = self.start("extrude", section=source, limit="Until Next", boolean="Subtract")
        self.pick(e, "tools", stop)
        self.pick(e, "target", base + ":Face1")
        self.assertEqual(e.value("tools"), [stop])
        self.assertAlmostEqual(self.preview(e).Volume, 1000 - 16*pi)
        e.set_value("limit", "Offset from Selected")
        self.pick(e, "end_plane", stop)
        e.set_value("limit_offset", "Reach = 1 mm")
        self.assertAlmostEqual(self.preview(e).Volume, 1000 - 20*pi)
        e.set_value("limit", "Value")
        self.click(e.snap_end)
        self.w.select(point)
        self.assertAlmostEqual(self.preview(e).Volume, 1000 - 28*pi)
        uid = self.accept(e)
        self.assertNotIn(point, d.active.parents[uid])
        self.assertNotIn(stop, d.active.parents[uid])
        d.edit(point, xyz=(0, 0, 3))
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 1000 - 28*pi)

    def test_taper_default_and_multiple_angle_edit_cancel_undo(self):
        c = self.profile(rectangle())
        before = self.d.state()
        e = self.start("extrude", section=c, end=5, draft_angle="5 deg")
        self.assertLess(self.preview(e).Volume, 120)
        e.set_value("angle_option", "Multiple")
        self.assertFalse(e.ok.isEnabled())
        e.set_value("chain_angles", [[10], [0], [0], [0]])
        expected = 30 * (4 - 2.5 * tan(radians(10)))
        self.assertAlmostEqual(self.preview(e).Volume, expected)
        uid = self.accept(e)
        self.w.select(uid)
        edit = self.start("edit")
        self.assertEqual(edit.value("angle_option"), "Multiple")
        self.assertAlmostEqual(self.preview(edit).Volume, expected)
        edit.set_value("chain_angles", [[0], [0], [0], [0]])
        self.assertAlmostEqual(self.preview(edit).Volume, 120)
        self.click(edit.cancel)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, expected)
        self.w.command("undo")
        self.assertEqual(before, self.d.state())

    def test_tolerance_and_start_symmetric_with_open_profile(self):
        c = self.profile(dict(type="polyline", closed=False,
                              points=[[0, 0], [6, 0], [6, 4], [0, 4], [0, .005]]))
        e = self.start("extrude", section=c, end=8, output="Solid", start_limit="Symmetric")
        self.assertEqual(e.value("limit"), "Symmetric")
        self.assertFalse(e.ok.isEnabled())
        e.set_value("tolerance", "Gap = .006 mm")
        self.assertAlmostEqual(self.preview(e).Volume, 192)
        self.assertAlmostEqual(bounds(self.preview(e)).ZMin, -4)
        self.assertTrue(e.set_value("tolerance", "Gap = .001 mm"))
        self.assertFalse(e.ok.isEnabled())
        self.click(e.cancel)
        self.assertNotIn("Gap", self.d.result.quantities.values)

    def test_select_axis_point_snap_angle_and_wall(self):
        pivot = self.d.add("point", "Pivot", xyz=(1, 0, 0))
        stop = self.d.add("point", "Stop", xyz=(1, -3, 0))
        line = self.profile(dict(type="line", x=0, y=5, x2=4, y2=5), "ABS.ZX")
        e = self.start("revolve", section=line, axis="ABS.Z", offset_mode="Two-Sided",
                       first_offset=0, second_offset=2)
        self.pick(e, "origin", pivot)
        self.assertAlmostEqual(self.preview(e).Volume, 80*pi)
        self.click(e.snap_end)
        self.w.select(stop)
        self.assertAlmostEqual(self.preview(e).Volume, 60*pi)
        self.assertEqual(self.w.view.handle.axis.o, (1, 0, 0))
        e.set_value("reverse_section", True)
        self.assertAlmostEqual(self.preview(e).Volume, 36*pi)
        uid = self.accept(e)
        self.assertNotIn(stop, self.d.active.parents[uid])
        self.assertIn(pivot, self.d.active.parents[uid])
        self.w.select(uid)
        e = self.start("edit")
        self.assertEqual(e.value("origin"), pivot)
        self.assertAlmostEqual(self.preview(e).Volume, 36*pi)

    def test_infer_unite_and_subtract_from_real_contacts(self):
        base = self.d.create("block", "Plate", x=-8, y=-6, z=0, length=16, width=12, height=3)
        c = self.profile(circle(2))
        e = self.start("extrude", section=c, start=3, end=6)
        self.click(e.infer_boolean)
        self.assertEqual(e.value("boolean"), "Unite", self.w.prompt.text())
        self.assertAlmostEqual(self.preview(e).Volume, 576 + 12*pi)
        e.set_value("boolean", "New")
        e.set_value("start", 0)
        self.click(e.infer_boolean)
        self.assertEqual(e.value("boolean"), "Subtract")
        self.assertEqual(e.value("target"), base)
        self.assertAlmostEqual(self.preview(e).Volume, 576 - 12*pi)

    def test_physical_start_drag_and_reverse_shortcut(self):
        c = self.profile(circle(2))
        e = self.start("extrude", section=c, start=1, end=7)
        view = self.w.view
        view.orient(self.d.active.frames["ABS.ZX"])
        view.scale = 10
        QTest.mouseClick(e.fields["start"], Qt.LeftButton)
        self.app.processEvents()
        view.repaint()
        grip = view.handle
        self.assertEqual(grip.extent_key, "start")
        pos = grip.knob.toPoint()
        QTest.mousePress(view, Qt.LeftButton, pos=pos)
        QTest.mouseMove(view, pos + QPoint(20, 0))
        QTest.mouseRelease(view, Qt.LeftButton, pos=pos + QPoint(20, 0))
        self.app.processEvents()
        self.assertAlmostEqual(float(e.value("start")), 3)
        self.assertEqual(str(e.value("end")), "7")
        self.assertAlmostEqual(self.preview(e).Volume, 16*pi)
        view.repaint()
        QTest.mouseClick(view, Qt.RightButton, pos=view.handle.knob.toPoint())
        self.app.processEvents()
        menu = next(m for m in e.findChildren(QMenu) if m.isVisible())
        action = next(a for a in menu.actions() if a.text() == "Reverse Direction")
        action.trigger()
        menu.close()
        self.assertAlmostEqual(bounds(self.preview(e)).ZMax, -3)

    def test_pick_face_edges_and_use_same_body_as_target(self):
        d = self.d
        plate = d.create("block", "Stock", x=0, y=0, z=0, length=8, width=5, height=3)
        self.w.sync()
        index = next(i for i, f in enumerate(d.active.shapes[plate].Faces, 1)
                     if f.normalAt(0, 0).z > .99)
        e = self.start("extrude", end=2, boolean="Unite", target=plate, extent_rule="Face edges")
        self.pick(e, "section_keys", f"{plate}:Face{index}")
        self.assertEqual(e.edge_hover.count, 4, self.w.prompt.text())
        self.assertEqual(len(e.proposed["section_intents"][0]["boundary"]), 4)
        self.assertEqual(len(e.value("section_keys")), 1)
        self.assertAlmostEqual(self.preview(e).Volume, 200)
        uid = self.accept(e)
        d.revise(plate, length=10)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 250)
        self.w.sync()
        self.w.select(uid)
        edit = self.start("edit")
        self.assertEqual(edit.edge_hover.count, 4)
        self.assertEqual(edit.proposed["section_intents"][0]["rule"], "Face edges")
        self.assertEqual(len(edit.value("section_keys")), 1)
        self.assertAlmostEqual(self.preview(edit).Volume, 250)
        self.click(edit.extent_rows["section_keys"].clear)
        self.assertFalse(edit.ok.isEnabled())
        self.click(edit.cancel)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 250)

    def test_multiple_section_features_and_missing_edge_rejected(self):
        first = self.d.create("curve_circle", "First", x=-5, radius=2)
        second = self.d.create("curve_circle", "Second", x=5, radius=1)
        self.w.sync()
        e = self.start("extrude", section=first, end=4)
        self.pick(e, "sections", second)
        self.assertAlmostEqual(self.preview(e).Volume, 20*pi)
        self.assertEqual(len(self.preview(e).Solids), 2)
        self.pick(e, "section_keys", first + ":Edge999")
        self.assertFalse(e.value("section_keys"))
        self.assertFalse(e.change or e.ok.isEnabled() or e.apply.isEnabled())
        e.collector.choose_rule("section")
        self.assertAlmostEqual(self.preview(e).Volume, 20*pi)
        uid = self.accept(e)
        self.d.revise(second, radius=3)
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 52*pi)

    def test_associative_two_point_vector_then_plane_normal(self):
        a = self.d.add("point", "From", xyz=(0, 0, 0))
        b = self.d.add("point", "To", xyz=(3, 0, 4))
        section = self.profile(rectangle())
        e = self.start("extrude", section=section, vector_method="Two Points", end=10)
        self.pick(e, "point_refs", a)
        self.assertFalse(e.ok.isEnabled())
        self.pick(e, "point_refs", b)
        self.assertAlmostEqual(self.preview(e).Volume, 192)
        self.assertAlmostEqual(self.w.view.handle.axis.z[0], .6)
        uid = self.accept(e)
        self.d.edit(b, xyz=(0, 0, 4))
        self.assertAlmostEqual(self.d.active.shapes[uid].Volume, 240)
        self.w.sync()
        self.w.select(uid)
        edit = self.start("edit")
        self.assertEqual(edit.value("point_refs"), [a, b])
        edit.set_value("vector_method", "Vector")
        self.pick(edit, "direction", "ABS.XY")
        self.assertNotIn("point_refs", edit.proposed)
        self.assertAlmostEqual(self.preview(edit).Volume, 240)

    def test_revolve_tolerance_uses_last_committed_distance(self):
        path = self.profile(rectangle(0, 3, 4, 2), "ABS.ZX")
        e = self.start("revolve", section=path, tolerance="Clearance = .005 mm")
        self.accept(e)
        e = self.start("revolve", section=path)
        self.assertEqual(e.value("tolerance"), "0.005 mm")
        e.set_value("tolerance", ".02 mm")
        self.click(e.cancel)
        e = self.start("revolve", section=path)
        self.assertEqual(e.value("tolerance"), "0.005 mm")

    def test_capture_visible_limits_and_reject_ambiguous_inference(self):
        a = self.d.create("block", "Near", x=-4, y=-4, z=1, length=8, width=8, height=2)
        b = self.d.create("block", "Far", x=-4, y=-4, z=6, length=8, width=8, height=2)
        c = self.profile(circle(2))
        e = self.start("extrude", section=c, limit="Through All")
        self.click(e.all_limits)
        self.assertEqual(set(e.value("tools")), {a, b})
        self.assertAlmostEqual(bounds(self.preview(e)).ZMax, 8.0001)
        self.click(e.infer_boolean)
        self.assertEqual(e.value("boolean"), "New")
        self.assertIn("Several contacts", self.w.prompt.text())

    def test_viewport_plane_pick_and_symmetric_grip(self):
        d, view = self.d, self.w.view
        stop = d.create("block", "Stop", x=-6, y=-6, z=4, length=12, width=12, height=2)
        c = self.profile(circle(2))
        e = self.start("extrude", section=c, limit="Until Selected")
        self.click(e.extent_rows["end_plane"].select)
        self.w.set_filter("face")
        view.orient(d.active.frames["ABS.XY"])
        view.scale = 10
        self.app.processEvents()
        QTest.mouseClick(view, Qt.LeftButton, pos=view.project((4, 4, 6)).toPoint())
        self.app.processEvents()
        popup = getattr(self.w, "popup", None)
        if popup and popup.isVisible():
            face = next(a for a in popup.actions() if a.data() and
                        self.w.face_support(a.data()) == stop + ".Top")
            QTest.mouseClick(popup, Qt.LeftButton, pos=popup.actionGeometry(face).center())
            self.app.processEvents()
        self.assertEqual(e.value("end_plane"), stop + ".Top", self.w.prompt.text())
        self.assertAlmostEqual(self.preview(e).Volume, 24*pi)
        e.set_value("limit", "Symmetric")
        e.set_value("end", 6)
        view.orient(d.active.frames["ABS.ZX"])
        view.scale = 10
        view.repaint()
        pos = view.handle.knob.toPoint()
        QTest.mousePress(view, Qt.LeftButton, pos=pos)
        QTest.mouseMove(view, pos + QPoint(10, 0))
        QTest.mouseRelease(view, Qt.LeftButton, pos=pos + QPoint(10, 0))
        self.app.processEvents()
        self.assertAlmostEqual(float(e.value("end")), 8)
        self.assertAlmostEqual(self.preview(e).Volume, 32*pi)
