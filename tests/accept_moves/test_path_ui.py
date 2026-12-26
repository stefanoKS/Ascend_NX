"""Move Component controls, real grip events, transient color marks and disposable solves."""

from math import dist, pi
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest

from assembly import actions
from core.frames import ABS, Frame
from tests.accept_assembly.trial import Trial
from tests.mate_options.test_values import Panel
from verification.actions import match, roundtrip, undo_redo


class PathUI(Trial, Panel):
    def corridor(self):
        d = self.d
        shoe = self.stock("Slide")
        stop = self.stock("Stop", (22, 0, 0))
        d.commit(actions.constrain(d, "Touch", shoe, "", "ABS.XY", "ABS.XY", name="Guide"))
        self.show(d)
        return shoe, stop

    def drag(self, panel, dx, dy=0):
        view = self.w.view
        panel.placement.snap.setChecked(False)
        view.orient(ABS)
        view.scale = 5
        view.focus = (21, 3, 3)
        self.app.processEvents()
        view.grab()
        start = view.triad.grips["origin"].toPoint()
        end = start + QPoint(dx, dy)
        QTest.mousePress(view, Qt.LeftButton, pos=start)
        QTest.mouseMove(view, end)
        QTest.mouseRelease(view, Qt.LeftButton, pos=end)
        self.app.processEvents()
        view.grab()

    def test_drag_to_clear_endpoint_crosses_blocker(self):
        d = self.d
        slide, wall = self.corridor()
        before = d.state(), d.depth
        p = self.panel(
            "move_component", slide, contact_rule="Stop before", minimum="1 mm", path_step="15 mm"
        )
        self.drag(p, 240)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertTrue(p.checks.path.stopped)
        self.assertEqual(p.ok.text(), "Accept stop")
        self.assertIn("Slide", p.feedback.text())
        self.assertIn("Stop", p.feedback.text())
        self.assertIn("Stopped", p.feedback.text())
        self.assertGreater(p.change.model.world[slide].o[0], 8.999)
        self.assertLessEqual(p.change.model.world[slide].o[0], 9)
        self.assertTrue(p.checks.witness.drawn)
        self.assertEqual(set(p.path_colors), {slide, wall})
        self.assertEqual(
            {tuple(i["color"]) for i in self.w.scene_ids.values()}, set(p.path_colors.values())
        )
        self.assertEqual((d.state(), d.depth), before)
        p.set_value("contact_rule", "Report path")
        self.assertEqual(p.change.model.world[slide].o, (48, 0, 0))
        self.assertIn("Path violation", p.feedback.text())
        self.assertEqual(p.ok.text(), "OK")
        self.assertIs(self.w.view.overlay, p.checks.witness)
        p.set_value("contact_rule", "Enforce")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("0 violations", p.feedback.text())
        p.set_value("contact_rule", "Off")
        self.assertIsNone(self.w.view.overlay)
        self.assertEqual(p.path_colors, {})
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)
        p = self.panel(
            "move_component", slide, x=48, z=5, follow_mates=True, contact_rule="Stop before"
        )
        self.assertIn("Following Guide", p.feedback.text())
        self.assertLess(dist(p.change.model.world[slide].o, (10, 0, 0)), 0.001)
        accepted = p.change.model.world[slide].o
        self.click(p.apply)
        self.assertEqual(d.model.world[slide].o, accepted)
        self.assertEqual(p.path_colors, {})
        self.assertIsNone(self.w.view.overlay)
        self.click(p.cancel)
        undo_redo(d, before[0])
        roundtrip(d, lambda r: self.assertEqual(r.model.world[slide].o, accepted))

    def test_blocked_start_invalid_step_and_copy(self):
        slide, wall = self.corridor()
        d = self.d
        before = d.state(), d.depth
        p = self.panel("move_component", slide, contact_rule="Stop before", x=50, minimum="12 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("No accepted movement", p.feedback.text())
        self.assertIn(wall, p.path_colors)
        p.set_value("path_step", "-1 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertIsNone(self.w.view.overlay)
        p.set_value("path_step", "2 mm")
        p.set_value("minimum", "1 mm")
        p.set_value("copy", True)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("copy", p.feedback.text())
        p.set_value("contact_rule", "Report")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_signed_rotation_around_remote_pole(self):
        d = self.d
        shoe = self.stock("Arm", (15, -2, 0))
        wall = self.stock("Post", (-6, 16, 0))
        self.show(d)
        p = self.panel(
            "move_component", shoe, pivot="ABS.O", contact_rule="Stop before", rz="360 deg"
        )
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        t = p.checks.path
        self.assertTrue(t.stopped)
        self.assertIn(wall, p.path_colors)
        self.assertGreater(t.fraction, 0.1)
        self.assertLess(t.fraction, 0.25)
        self.assertAlmostEqual(
            dist(t.change.model.world[shoe].o, (0, 0, 0)), dist((15, -2, 0), (0, 0, 0))
        )
        p.set_value("rz", "-90 deg")
        self.assertFalse(p.checks.path.stopped)
        match([-2, -15, 0], list(p.change.model.world[shoe].o))
        self.click(p.cancel)

    def test_grip_history_keeps_the_dogleg(self):
        slide, _ = self.corridor()
        p = self.panel("move_component", slide, contact_rule="Stop before")
        for axis, amount in (("Y", 9), ("X", 48), ("Y", -9)):
            p.placement.begin(axis)
            p.placement.set_values([amount])
            self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertFalse(p.checks.path.stopped)
        self.assertEqual(p.checks.path.segment, 3)
        self.assertEqual(p.change.model.world[slide].o, (48, 0, 0))
        self.click(p.cancel)

    def test_imported_shaft_through_clear_endpoints_and_rim(self):
        from tests.mate_options.test_step_refs import product, geometry, key
        from math import sqrt

        d = product()
        self.addCleanup(d.close)
        (shaft, *_), (plate, body, _, _, rim) = geometry(d)
        self.show(d)
        before = d.state(), d.depth
        p = self.panel("move_component", shaft, contact_rule="Stop before", minimum="2 mm", x=-68)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertTrue(p.checks.path.stopped)
        self.assertLess(dist(p.change.model.world[shaft].o, (26, 0, 0)), 0.001)
        self.assertEqual(set(p.path_colors), {shaft, plate})
        self.click(p.cancel)
        p = self.panel("move_component", shaft, motion="Radial Distance", radial_step="5 mm")
        p.active = "destination_ref"
        p.take(key(plate, body, rim))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        match([34 + 150 / sqrt(904), -10 / sqrt(904), 0], list(p.change.model.world[shaft].o))
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), before)

    def test_orient_radial_and_recovery(self):
        d = self.d
        hub = d.commit(
            actions.add_component(d, "Hub", frame=ABS.offset((10, 5, 2), (0, 0, pi / 2)))
        )
        slide = self.stock("Slide", (13, 9, 5))
        d.make_work_part(slide)
        marker = d.add("point", "Point", xyz=(2, -4, 0))
        d.make_work_part("")
        self.show(d)
        initial = d.state()
        p = self.panel(
            "move_component",
            slide,
            motion="Radial Distance",
            destination_part=hub,
            destination_ref="ABS.Z",
            radial_step="5 mm",
        )
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        match([16, 13, 5], list(p.change.model.world[slide].o))
        p.set_value("radial_step", "-6 mm")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("radial_step", "5 mm")
        p.set_value("origin_ref", marker)
        match([18, 9, 5], list(p.change.model.world[slide].o))
        self.click(p.apply)
        self.assertEqual(p.value("radial_step"), 0)
        self.click(p.cancel)
        undo_redo(d, initial)
        self.w.sync()
        before = d.state()
        p = self.panel("move_component", slide, motion="Orient", destination_part=hub)
        match([18, 9, 5], list(p.change.model.world[slide].o))
        match([0, 1, 0], list(p.change.model.world[slide].x))
        self.click(p.ok)
        undo_redo(d, before)
        roundtrip(d)

    def test_radial_direct_axis_pick_and_invalid_support(self):
        import Part

        d = self.d
        hub = d.commit(actions.add_component(d, "Bushing", frame=Frame((12, 0, 0))))
        d.make_work_part(hub)
        key = d.create("cylinder", "Axis", x=5, y=0, diameter=4, height=5)
        cylinder = d.active.shapes[key]
        d.make_work_part("")
        slide = self.stock("Radial slide", (20, 4, 0))
        self.show(d)
        p = self.panel("move_component", slide, motion="Radial Distance", radial_step=5)
        p.active = "destination_ref"
        edge = next(i for i, e in enumerate(cylinder.Edges, 1) if isinstance(e.Curve, Part.Circle))
        p.take(f"{hub}@{key}:Edge{edge}")
        self.assertEqual(p.value("destination_part"), hub)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        match([23, 8, 0], list(p.change.model.world[slide].o))
        plane = next(
            i for i, f in enumerate(cylinder.Faces, 1) if isinstance(f.Surface, Part.Plane)
        )
        p.take(f"{hub}@{key}:Face{plane}")
        self.assertFalse(p.ok.isEnabled())
        wall = next(
            i for i, f in enumerate(cylinder.Faces, 1) if isinstance(f.Surface, Part.Cylinder)
        )
        p.take(f"{hub}@{key}:Face{wall}")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        match([23, 8, 0], list(p.change.model.world[slide].o))
        self.click(p.cancel)
