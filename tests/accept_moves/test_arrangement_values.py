"""Save selective constraint values and restore solved assembly positions."""

from math import pi, dist
from assembly import actions as a
from assembly.components import insert
from assembly.motion import drive, placement_rule
from assembly.configuration import arrangement
from core.design import index
from core.frames import ABS, Frame
from core.model import Document
from tests.accept_assembly.trial import Trial
from tests.mate_options.test_values import Panel
from verification.actions import roundtrip, undo_redo


def constraint(d, shoe, value, mid=None):
    return d.commit(
        a.constrain(
            d,
            "Distance",
            shoe,
            uid=mid,
            local="ABS.XY",
            remote="ABS.XY",
            distance=value,
            name="Clearance",
        )
    )


class States(Trial, Panel):
    def test_values_shared_and_suppression_are_independent(self):
        d = self.d
        shoe, spare = self.pair()
        slide = self.stock("Stop", (56, 0, 0))
        lift = constraint(d, shoe, 3)
        along = constraint(d, spare, 8)
        hold = constraint(d, slide, 9)
        d.commit(arrangement(d, "First", policies={lift: "Values", along: "Shared"}))
        stored = index(d.design[d.target]["arrangements"][0]["mates"])
        self.assertEqual(set(stored), {lift, hold})
        self.assertNotIn("settings", stored[hold])
        self.assertEqual(stored[lift]["settings"]["distance"], 3)
        constraint(d, shoe, -7, lift)
        constraint(d, slide, 17, hold)
        data = d.design
        for mid in (lift, along, hold):
            index(data[d.target]["mates"])[mid]["suppressed"] = True
        d.commit(d.plan_design(data))
        before = d.state()
        d.commit(arrangement(d, "First", "Restore"))
        self.assertEqual(d.active.poses[shoe].o[2], 3)
        self.assertEqual(d.active.poses[slide].o[2], 17)
        self.assertEqual(d.active.freedom[spare], 6)
        self.assertEqual(d.active.freedom[slide], 3)
        undo_redo(d, before)
        roundtrip(d)
        self.reject(lambda: arrangement(d, "Unknown", policies={lift: "All"}), "Choose")
        self.reject(lambda: arrangement(d, "Unknown", policies={"gone": "Values"}), "existing")

    def test_shared_parent_rotated_axes_current_expression_and_make_unique(self):
        d = self.d
        d.parameter("Lift", "length", "3 mm")
        first = d.commit(a.add_component(d, "Head", frame=ABS.offset((10, 20, 30), (pi / 2, 0, 0))))
        d.make_work_part(first)
        slide = self.stock("Slide")
        mid = constraint(d, slide, "2*Lift")
        d.commit(arrangement(d, "Up", policies={mid: "Values"}))
        constraint(d, slide, 0, mid)
        d.make_work_part("")
        second = self.add("Other", (40, 4, 1), shared=d.model.owners[first])
        d.parameter("Lift", "length", "5 mm")
        d.make_work_part(first)
        self.reject(lambda: arrangement(d, "Up", "Restore", strict=True), "Slide")
        before = d.state()
        d.commit(arrangement(d, "Up", "Restore"))
        self.assertLess(dist(d.model.world[first + "/" + slide].o, (10, 10, 30)), 1e-6)
        self.assertLess(dist(d.model.world[second + "/" + slide].o, (40, 4, 11)), 1e-6)
        undo_redo(d, before)
        d.make_work_part("")
        step = self.folder / "Shared heads.step"
        d.export_step(step)
        copied_doc, _ = Document.from_step(step)
        self.addCleanup(copied_doc.close)
        paths = sorted(
            (p for p in copied_doc.model.owners if "/" in p),
            key=lambda p: copied_doc.model.world[p].o[0],
        )
        self.assertEqual(len(paths), 2)
        self.assertEqual(copied_doc.model.owners[paths[0]], copied_doc.model.owners[paths[1]])
        for path, point, axis in zip(
            paths, ((10, 10, 30), (40, 4, 11)), ((0, -1, 0), (0, 0, 1)), strict=True
        ):
            self.assertLess(dist(copied_doc.model.world[path].o, point), 1e-6)
            self.assertLess(dist(copied_doc.model.world[path].z, axis), 1e-6)
        d.commit(a.make_unique(d, second, "Detached"))
        d.make_work_part(second)
        (clone,) = d.active.poses
        copied = d.design[d.target]["mates"][0]
        constraint(d, clone, 0, copied["id"])
        d.parameter("Detached_Lift", "length", 8)
        d.commit(arrangement(d, "Up", "Restore"))
        self.assertEqual(d.active.poses[clone].o[2], 16)
        self.assertLess(dist(d.model.world[first + "/" + slide].o, (10, 10, 30)), 1e-6)
        roundtrip(d)

    def test_restore_keeps_repaired_faces_and_update_keeps_scope(self):
        d = self.d
        support = self.stock("Low")
        follower = self.stock("Slide")
        replacement = self.stock("High", (48, 0, 0), height=14)
        old = next(iter(d.model.at(support).outputs)) + ".Top"
        new = next(iter(d.model.at(replacement).outputs)) + ".Top"

        def seat(offset, key=None):
            return d.commit(
                a.constrain(
                    d,
                    "Distance",
                    follower,
                    support,
                    "ABS.XY",
                    old,
                    distance=offset,
                    name="Seat",
                    uid=key,
                )
            )

        mid = seat(3)
        d.commit(arrangement(d, "Ready", policies={mid: "Values"}))
        seat(-2, mid)
        d.commit(a.replace(d, support, d.model.owners[replacement]))
        self.assertAlmostEqual(d.active.poses[follower].o[2], 12)
        self.reject(lambda: arrangement(d, "Ready", "Restore", strict=True), "Slide")
        before = d.state()
        d.commit(arrangement(d, "Ready", "Restore"))
        self.assertAlmostEqual(d.active.poses[follower].o[2], 17)
        self.assertEqual(index(d.design[d.target]["mates"])[mid]["remote"], new)
        undo_redo(d, before)
        self.show(d)
        p = self.panel("arrangements", action="Update", arrangement="Ready")
        self.assertEqual(p.value("scope_" + mid), "Values")
        self.click(p.apply)
        p.set_value("action", "Restore")
        p.set_value("strict", True)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertFalse(p.capture.drift)
        self.click(p.cancel)
        roundtrip(d)

    def test_source_file_expression_collision_saved_only_value_and_invalid_data(self):
        d = self.d
        d.parameter("Stroke", "length", 4)
        shoe = self.stock()
        mid = constraint(d, shoe, "Stroke")
        d.commit(arrangement(d, "Gauge", policies={mid: "Values"}))
        constraint(d, shoe, 1, mid)
        self.reject(lambda: d.plan_design(d.design, parameters={}), "Gauge")
        for bad in (
            dict(distance="90 deg"),
            dict(driver=7),
            dict(lock=1),
            dict(references="anything"),
        ):
            data = d.design
            data[d.target]["arrangements"][0]["mates"][0]["settings"].update(bad)
            self.reject(lambda: d.plan_design(data), "Gauge")
        file = self.folder / "Subassembly.FCStd"
        d.save(file)
        host = self.new_doc()
        host.parameter("Stroke", "length", 80)
        parent = host.commit(insert.insert(host, insert.stage(file), "Mount", Frame((3, 0, 12))))
        host.make_work_part(parent)
        host.parameter("Stroke_2", "length", 13)
        host.commit(arrangement(host, "Gauge", "Restore"))
        self.assertEqual(host.design[host.target]["mates"][0]["distance"], "Stroke_2")
        (child,) = host.active.poses
        self.assertAlmostEqual(host.model.world[parent + "/" + child].o[2], 25)
        roundtrip(host)

    def test_screw_keeps_live_pitch_limits_and_rejects_removed_driver(self):
        d = self.d
        spindle = self.stock("Spindle")
        nut = self.stock("Nut")
        shaft = d.commit(a.constrain(d, "Hinge", spindle, name="Input"))
        slide = d.commit(a.constrain(d, "Slide", nut, name="Output"))
        d.commit(drive(d, shaft, value="810 deg"))
        d.commit(drive(d, slide, "Screw", source=shaft, pitch=2, starts=2))
        self.assertAlmostEqual(d.active.poses[nut].o[2], 9)
        d.commit(arrangement(d, "Extended", policies={shaft: "Values", slide: "Values"}))
        d.commit(drive(d, shaft, value=0))
        d.commit(drive(d, slide, "Screw", source=shaft, pitch=4, starts=2, maximum=12))
        self.reject(lambda: arrangement(d, "Extended", "Restore"), "travel limit")
        rollback = arrangement(d, "Extended", "Restore", restore_values=False)
        self.assertAlmostEqual(rollback.model.world[nut].o[2], 0)
        d.commit(drive(d, slide, "Screw", source=shaft, pitch=4, starts=2, maximum=18.5))
        self.reject(lambda: arrangement(d, "Extended", "Restore", strict=True), "Nut")
        before = d.state()
        d.commit(arrangement(d, "Extended", "Restore"))
        self.assertAlmostEqual(d.active.motion_values[shaft], 4.5 * pi)
        self.assertAlmostEqual(d.active.poses[nut].o[2], 18)
        self.assertAlmostEqual(d.active.poses[spindle].x[1], 1)
        undo_redo(d, before)
        roundtrip(d)
        d.commit(drive(d, slide, remove=True))
        d.commit(drive(d, shaft, remove=True))
        self.reject(lambda: arrangement(d, "Extended", "Restore"), "original driver")

    def test_pose_drivers_and_changed_constraint_type_block_invalid_restoration(self):
        d = self.d
        shoe = self.stock()
        mid = constraint(d, shoe, 3)
        d.commit(arrangement(d, "Home", policies={mid: "Values"}))
        constraint(d, shoe, -7, mid)
        d.commit(placement_rule(d, shoe, offset=(0, 0, -7)))
        self.reject(lambda: arrangement(d, "Home", "Restore"))
        change = arrangement(d, "Home", "Restore", restore_values=False)
        self.assertAlmostEqual(change.model.world[shoe].o[2], -7)
        d.commit(placement_rule(d, shoe, remove=True))
        d.commit(a.constrain(d, "Hinge", shoe, uid=mid, name="Pivot"))
        self.reject(lambda: arrangement(d, "Home", "Restore"), "changed type")
        d.commit(arrangement(d, "Home", "Update", policies={mid: "Suppression"}))
        self.assertNotIn("settings", d.design[d.target]["arrangements"][0]["mates"][0])

    def test_panel_directed_angle_and_distance_live_update_rollback(self):
        d = self.d
        slide = self.stock()
        hub = self.stock("Hub")
        mid = constraint(d, slide, 3)
        rotation = d.commit(
            a.constrain(
                d,
                "Angle",
                hub,
                local="ABS.X",
                remote="ABS.X",
                about="ABS.Z",
                angle="270 deg",
                name="Turn",
            )
        )
        self.show(d)
        p = self.panel("arrangements", action="Save", name="Engaged")
        self.click(p.capture.all_values)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("270 deg", p.capture.details.text())
        self.click(p.ok)
        constraint(d, slide, 8, mid)
        d.commit(
            a.constrain(
                d,
                "Angle",
                hub,
                local="ABS.X",
                remote="ABS.X",
                about="ABS.Z",
                angle=45,
                name="Turn",
                uid=rotation,
            )
        )
        self.w.sync()
        before = d.state()
        p = self.panel("arrangements", action="Restore", arrangement="Engaged")
        self.assertAlmostEqual(p.change.model.world[hub].x[1], -1)
        self.assertAlmostEqual(p.change.model.world[slide].o[2], 3)
        p.set_value("restore_values", False)
        self.assertIn("Shoe · 5 mm", p.capture.details.text())
        self.assertIn("Hub · 0 mm, 135°", p.capture.details.text())
        self.assertAlmostEqual(p.change.model.world[slide].o[2], 8)
        self.assertIn(slide, p.path_colors)
        p.set_value("strict", True)
        self.assertFalse(p.ok.isEnabled())
        self.click(p.cancel)
        self.assertEqual(before, d.state())
        p = self.panel("arrangements", action="Restore", arrangement="Engaged", strict=True)
        self.click(p.ok)
        self.assertAlmostEqual(d.active.poses[hub].x[1], -1)
        undo_redo(d, before)
        roundtrip(d)

    def test_default_keeps_the_current_offset_and_saved_suppression(self):
        d = self.d
        shoe = self.stock()
        mid = constraint(d, shoe, 3)
        d.commit(arrangement(d, "Original"))
        self.assertEqual(
            d.design[d.target]["arrangements"][0]["mates"], [dict(id=mid, suppressed=False)]
        )
        constraint(d, shoe, -7, mid)
        graph = d.design
        index(graph[d.target]["mates"])[mid]["suppressed"] = True
        d.commit(d.plan_design(graph))
        before = d.state()
        d.commit(arrangement(d, "Original", "Restore"))
        self.assertEqual(d.active.poses[shoe].o, (0, 0, -7))
        self.assertEqual(d.active.freedom[shoe], 3)
        undo_redo(d, before)
        roundtrip(d)
