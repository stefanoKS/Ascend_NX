"""Exercise constraint transfer on actual occurrence records, geometry and Qt panels."""

from math import dist
import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from assembly import actions as a
from core.frames import ABS
from assembly.configuration import arrangement
from assembly.motion import drive
from assembly.components.replacement import moved
from core.design import index
from core.display import assign_reference_set, reference_set
from tests.accept_assembly.trial import Trial, volume
from tests.mate_options.test_values import Panel
from tests.mate_options.test_step_refs import geometry, key, product
from tests.motion.test_motion import rig
from verification.actions import roundtrip, undo_redo


def mates(d):
    return index(d.design[d.target]["mates"])


def solid(d, cid):
    return next(iter(d.model.at(cid).outputs))


class Repair(Trial, Panel):
    def test_return_to_pattern_seed_after_an_invalid_member_selection(self):
        d = self.d
        seed = self.stock("Seed")
        last = d.commit(a.pattern(d, seed, "ABS.X", 4, 20, exclude=[3]))
        follower = self.add("Slide")
        mid = d.commit(
            a.constrain(d, "Align", follower, last, "ABS.XY", solid(d, seed) + ".Top", name="Seat")
        )
        new = self.stock("New", (0, 40, 0), height=11)
        before = d.state()
        self.show(d)
        p = self.panel("replace_component", seed, definition=d.model.owners[new])
        self.assertIn("policy_" + mid, p.fields)
        p.set_value("moving", last)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("seed", p.feedback.text())
        p.set_value("moving", seed)
        self.assertTrue(p.set_value("policy_" + mid, "Suppress"))
        self.assertAlmostEqual(p.change.model.world[follower].o[2], 8)
        self.click(p.ok)
        self.assertTrue(mates(d)[mid]["suppressed"])
        self.assertEqual(mates(d)[mid]["remote"], solid(d, new) + ".Top")
        self.assertEqual(d.model.owners[last], d.model.owners[new])
        undo_redo(d, before)
        roundtrip(d)

    def test_ambiguous_datum_roles_and_pure_rotation_are_reviewed(self):
        d = self.d
        old = self.stock("Base")
        new = self.stock("Flipped", (25, 0, 0))

        def datum(cid, face):
            d.make_work_part(cid)
            fid = d.create(
                "geometry_plane", "Seat", source=solid(d, cid), method="Planar face", face=face
            )
            d.make_work_part("")
            return fid

        plane = datum(old, "Bottom")
        other = datum(new, "Left")
        follower = self.add("Follower")
        mid = d.commit(a.constrain(d, "Align", follower, old, "ABS.XY", plane, name="Angle seat"))
        pid = d.model.owners[new]
        change = a.replace(d, old, pid)
        delta = list(moved(d, change, d.target))
        self.assertEqual(len(delta), 1)
        self.assertEqual(delta[0][0], follower)
        self.assertAlmostEqual(delta[0][1], 0)
        self.assertAlmostEqual(delta[0][2], 90)
        self.reject(lambda: a.replace(d, old, pid, keep_poses=True), "Follower")
        datum(new, "Right")
        self.reject(lambda: a.replace(d, old, pid), "Angle seat")
        self.reject(lambda: d.commit(change), "[Ss]tale")
        d.commit(a.replace(d, old, pid, {(mid, "remote"): other}))
        self.assertEqual(mates(d)[mid]["remote"], other)
        roundtrip(d)

    def test_nested_display_override_is_cleared_only_under_replaced_parent(self):
        d = self.d
        first = self.add("First")
        d.make_work_part(first)
        shoe = self.stock()
        child = first + "/" + shoe
        d.make_work_part(child)
        d.commit(reference_set(d, "Block", [solid(d, child)]))
        d.make_work_part("")
        second = self.add("Second", (25, 0, 0), shared=d.model.owners[first])
        nested = second + "/" + shoe
        for path in (child, nested):
            d.commit(assign_reference_set(d, path, "Block"))
        replacement = self.stock("Replacement")
        pid = d.model.owners[replacement]
        self.reject(lambda: a.replace(d, first, pid), "Nested display")
        before = d.state()
        self.show(d)
        p = self.panel("replace_component", first, definition=pid)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Full model", p.feedback.text())
        self.assertTrue(p.set_value("reference_set", "full"))
        self.click(p.ok)
        self.assertEqual(set(d.model.display["assignments"]), {nested})
        self.assertNotIn(child, d.model.owners)
        self.assertIn(nested, d.model.owners)
        undo_redo(d, before)
        roundtrip(d)

    def mounted(self):
        d = self.d
        shoe = self.stock("Short")
        follower = self.add("Follower")
        post = self.add("Post")
        block = solid(d, shoe)
        z = d.commit(a.constrain(d, "Align", follower, shoe, "ABS.XY", block + ".Top", name="Seat"))
        x = d.commit(a.constrain(d, "Align", post, shoe, "ABS.YZ", block + ".Right", name="Stop"))
        tall = self.stock("Tall", (40, 0, 0), 14)
        return shoe, follower, post, z, x, tall, d.model.owners[tall]

    def test_keep_matched_roles_and_reject_changes_to_neighbor_positions(self):
        d = self.d
        shoe, follower, post, z, x, tall, pid = self.mounted()
        self.assertEqual(d.model.world[follower].o, (0, 0, 8))
        self.reject(lambda: a.replace(d, shoe, pid, keep_poses=True), "Follower")
        self.reject(lambda: a.replace(d, shoe, pid, decisions={x: "Missing"}), "Keep")
        self.reject(lambda: a.replace(d, shoe, pid, decisions={"Stale": "Release"}), "Keep")
        self.reject(lambda: a.replace(d, shoe, pid, {(z, "remote"): "ABS.Z"}), "Seat")
        before = d.state()
        change = a.replace(d, shoe, pid)
        self.assertEqual(list(moved(d, change, d.target)), [(follower, 6, 0)])
        d.commit(change)
        self.assertEqual(mates(d)[z]["remote"], solid(d, tall) + ".Top")
        self.assertEqual(mates(d)[x]["remote"], solid(d, tall) + ".Right")
        self.assertEqual(d.model.world[follower].o, (0, 0, 14))
        self.assertAlmostEqual(abs(d.model.world[post].o[0]), 12)
        self.assertAlmostEqual(volume(d, shoe), 12 * 5 * 14)
        undo_redo(d, before)
        roundtrip(d)

    def test_selective_suppression_rebinds_and_can_resume_from_arrangement(self):
        d = self.d
        shoe, follower, post, z, x, tall, pid = self.mounted()
        d.commit(arrangement(d, "Built"))
        before = d.state()
        d.commit(a.replace(d, shoe, pid, decisions={z: "Suppress"}, keep_poses=True))
        self.assertEqual(d.model.world[follower].o, (0, 0, 8))
        self.assertEqual(d.active.freedom[follower], 6)
        self.assertTrue(mates(d)[z]["suppressed"])
        self.assertEqual(mates(d)[z]["remote"], solid(d, tall) + ".Top")
        self.assertFalse(mates(d)[x].get("suppressed"))
        undo_redo(d, before)
        roundtrip(d)
        d.commit(arrangement(d, "Built", "Restore"))
        self.assertEqual(d.model.world[follower].o, (0, 0, 14))
        self.assertEqual(d.active.freedom[follower], 3)

    def test_selective_release_with_arrangement_and_preview_controls(self):
        d = self.d
        shoe, follower, post, z, x, tall, pid = self.mounted()
        d.commit(arrangement(d, "Built"))
        self.reject(lambda: a.replace(d, shoe, pid, decisions={z: "Release"}), "Built")
        self.show(d)
        before = d.state()
        p = self.panel("replace_component", shoe, definition=pid, keep_poses=True)
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Follower", p.feedback.text())
        p.set_value("keep_poses", False)
        self.assertIn("Follower · 6 mm", p.transfer.solved.text())
        self.assertNotEqual(p.path_colors[follower], p.path_colors[shoe])
        self.assertEqual(p.value(z + "_remote"), solid(d, tall) + ".Top")
        p.set_value("policy_" + z, "Release")
        self.assertIn("Built", p.feedback.text())
        self.assertFalse(p.ok.isEnabled())
        p.set_value("update_arrangements", True)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("Release 1", p.feedback.text())
        self.assertEqual(p.change.model.world[follower].o, (0, 0, 8))
        self.click(p.cancel)
        self.assertEqual(before, d.state())
        p = self.panel("replace_component", shoe, definition=pid)
        p.set_value("policy_" + z, "Release")
        p.set_value("update_arrangements", True)
        p.set_value("policy_" + z, "Keep")
        p.set_value("policy_" + z, "Release")
        self.assertFalse(p.value("update_arrangements"))
        p.set_value("update_arrangements", True)
        self.click(p.ok)
        self.assertEqual(set(mates(d)), {x})
        self.assertEqual(mates(d)[x]["remote"], solid(d, tall) + ".Right")
        undo_redo(d, before)
        roundtrip(d)
        d.commit(arrangement(d, "Built", "Restore"))
        self.assertEqual(set(mates(d)), {x})

    def test_missing_references_can_be_released_individually(self):
        d = self.d
        shoe, follower, post, z, x, tall, pid = self.mounted()
        swap = self.add("Replacement")
        d.make_work_part(swap)
        latest = d.create("block", "Foot", length=17, width=5, height=8)
        d.make_work_part("")
        new = d.model.owners[swap]
        self.show(d)
        p = self.panel("replace_component", shoe, definition=new)
        self.assertIn("Seat", p.feedback.text())
        self.assertIn("Match 2 references", p.transfer.effects.text())
        p.set_value("policy_" + z, "Suppress")
        self.assertFalse(p.ok.isEnabled())
        p.set_value("policy_" + z, "Release")
        self.assertIn("Stop", p.feedback.text())
        self.assertNotIn("Seat", p.transfer.effects.text())
        p.set_value(x + "_remote", latest + ".Right")
        self.assertAlmostEqual(abs(p.change.model.world[post].o[0]), 17)
        p.set_value("definition", pid)
        self.assertEqual(p.value("policy_" + z), "Keep")
        p.set_value("definition", new)
        self.assertEqual(p.value(x + "_remote"), "")
        p.set_value("policy_" + z, "Release")
        p.set_value(x + "_remote", latest + ".Right")
        self.click(p.apply)
        self.assertEqual(set(mates(d)), {x})
        self.assertNotIn("policy_" + z, p.fields)
        self.assertFalse(p.apply.isEnabled())
        self.click(p.cancel)
        self.assertEqual(mates(d)[x]["remote"], latest + ".Right")
        roundtrip(d)

    def test_disconnect_dependent_gears_rack_and_cable_only_by_request(self):
        d = self.d
        cs, joints = rig(d)
        j, k, rack, end = joints
        d.commit(drive(d, j, value=30))
        d.commit(drive(d, k, "Gear", source=j, ratio="1 / 2"))
        d.commit(drive(d, rack, "Rack", source=k, radius=10))
        d.commit(drive(d, end, "Cable", source=rack, ratio=2))
        other = self.stock()
        pid = d.model.owners[other]
        self.reject(lambda: a.replace(d, cs[0], pid, decisions={j: "Release"}), "Joint 4")
        self.reject(lambda: a.replace(d, cs[0], pid, decisions={j: "Suppress"}), "Joint 3")
        before = d.state()
        previous = dict(d.active.poses)
        self.show(d)
        p = self.panel("replace_component", cs[0], definition=pid)
        p.set_value("policy_" + j, "Release")
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("Joint 4", p.transfer.effects.text())
        p.set_value("disconnect", True)
        self.click(p.ok)
        self.assertEqual(set(mates(d)), set(joints[1:]))
        self.assertEqual([d.active.freedom[k] for k in cs], [6, 1, 1, 1])
        for cid in cs:
            self.assertLess(dist(previous[cid].o, d.active.poses[cid].o), 1e-6)
            self.assertLess(dist(previous[cid].x, d.active.poses[cid].x), 1e-6)
        self.assertFalse(any("motion" in r for r in mates(d).values()))
        undo_redo(d, before)
        roundtrip(d)

    def test_display_set_transfer_reassign_and_explicit_full_model(self):
        d = self.d
        shoe, peer = self.pair()
        other = self.stock("Other")
        plain = self.stock("Plain")
        for cid in (shoe, other):
            d.make_work_part(cid)
            d.commit(reference_set(d, "Visible", [solid(d, cid)]))
            if cid == other:
                d.commit(reference_set(d, "Small", [solid(d, cid)]))
            d.make_work_part("")
        for cid in (shoe, peer):
            d.commit(assign_reference_set(d, cid, "Visible"))
        pid = d.model.owners[other]
        prior = d.model.owners[shoe]
        self.reject(lambda: a.replace(d, shoe, d.model.owners[plain]), "Visible")
        self.reject(lambda: a.replace(d, shoe, pid, reference_set="Gone"), "Gone")
        d.commit(a.replace(d, shoe, pid))
        sets = d.model.display["assignments"]
        self.assertEqual(sets[shoe], dict(owner=pid, name="Visible"))
        self.assertEqual(sets[peer], dict(owner=prior, name="Visible"))
        d.undo()
        before = d.state()
        self.show(d)
        p = self.panel("replace_component", shoe, definition=pid, matching=True)
        self.assertTrue(p.set_value("reference_set", "set:Small"))
        self.click(p.ok)
        self.assertEqual(
            d.model.display["assignments"], {k: dict(owner=pid, name="Small") for k in (shoe, peer)}
        )
        undo_redo(d, before)
        roundtrip(d)
        d.commit(a.replace(d, shoe, d.model.owners[plain], reference_set=""))
        self.assertEqual(set(d.model.display["assignments"]), {peer})

    def test_pick_actual_step_rim_and_refuse_other_or_wrong_geometry(self):
        d = self.d = product()
        self.addCleanup(d.close)
        (shaft, sfid, _, _, rim), (plate, pfid, shape, _, hole) = geometry(d)
        planar = next(
            f"Face{i}" for i, f in enumerate(shape.Faces, 1) if isinstance(f.Surface, Part.Plane)
        )
        old = self.add("Drum", (-42, 0, 0))
        d.make_work_part(old)
        barrel = d.create("cylinder", "Prior", diameter=9, height=8)
        d.make_work_part("")
        follower = self.add("Pin")
        mid = d.commit(
            a.constrain(d, "Coaxial", follower, old, "ABS.Z", barrel + ".Axis", name="Bore")
        )
        self.show(d)
        before = d.state()
        p = self.panel("replace_component", old)
        p.active = "definition"
        p.take(plate)
        field = mid + "_remote"
        self.assertIn("Bore", p.feedback.text())
        p.active = field
        p.take(key(shaft, sfid, rim))
        self.assertIn("occurrence of the replacement", p.feedback.text())
        self.assertEqual(p.value("moving"), old)
        p.take(key(plate, pfid, planar))
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("cylindrical", p.feedback.text())
        self.w.set_filter("edge")
        view = self.w.view
        view.orient(ABS.offset((0, 0, 0), (0.5, 0.2, 0)))
        view.fit()
        p.fields[field].setFocus()
        self.app.processEvents()
        self.assertEqual(p.active, field)
        view.repaint()
        circle = shape.getElement(hole)
        for fraction in (0.15, 0.21, 0.31, 0.4, 0.5, 0.7, 0.8):
            t = circle.FirstParameter + fraction * (circle.LastParameter - circle.FirstParameter)
            point = view.project(d.model.world[plate].point(tuple(circle.valueAt(t)))).toPoint()
            hits = view.candidates(point)
            if list(hits) == [key(plate, pfid, hole)]:
                break
        else:
            self.fail("No clear hit on the imported bore rim")
        QTest.mouseClick(view, Qt.LeftButton, pos=point)
        self.app.processEvents()
        self.assertEqual(self.w.view.selected, key(plate, pfid, hole))
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn(".Axis ", p.value(field))
        self.click(p.ok)
        self.assertEqual(d.model.owners[old], d.model.owners[plate])
        self.assertLess(dist(d.model.world[follower].o, (-38, 2, 0)), 1e-7)
        undo_redo(d, before)
        roundtrip(d)
