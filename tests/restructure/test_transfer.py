"""A099 transfer, repair and pattern tests in translated and rotated frames."""

from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from assembly import actions, links
from assembly.kinematics import studies
from assembly.configuration import arrangement, edit_pattern
from assembly.motion import drive
from assembly.components.structure import reparent, transfer_impact
from core import display
from core.frames import ABS, Frame
from core.model import Document
from core.rigid import pose
from tests.component_arrays.test_reference import fixture, array
from .test_removal import pair


def external(d, kind="Bond"):
    a, b = pair(d)
    dest = d.commit(actions.add_component(d, "Housing", frame=Frame((45, 6, 3))))
    d.make_work_part(dest)
    peer = d.commit(actions.add_component(d, "Mount", d.model.owners[a], frame=Frame((-43, 0, 0))))
    d.make_work_part("")
    mid = d.commit(actions.constrain(d, kind, b, a, name="Retain pin"))
    return a, b, dest, peer, mid


class TransferCases(TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def close_pose(self, a, b):
        for u, v in zip(pose(a), pose(b)):
            self.assertLess(dist(u, v), 1e-6)

    def test_explicit_equivalent_occurrence_remap_and_follow(self):
        d = self.d
        a, b, dest, peer, mid = external(d)
        current = d.model.world[b]
        plan = transfer_impact(d, [b], dest)
        self.assertEqual(plan.options[mid], [(peer, "Mount")])
        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Retain pin"):
            reparent(d, [b], dest)
        with self.assertRaisesRegex(ValueError, "matching"):
            reparent(d, [b], dest, mapping={mid: a})
        self.assertEqual((d.state(), d.depth), before)
        d.commit(reparent(d, [b], dest, mapping={mid: peer}))
        self.close_pose(current, d.model.world[dest + "/" + b])
        d.make_work_part(dest)
        self.assertEqual(d.design[d.target]["mates"][0]["reference"], peer)
        d.commit(actions.move(d, peer, Frame((0, 0, 0))))
        self.assertEqual(d.model.world[dest + "/" + b].o, (60, 6, 3))
        d.undo()
        d.undo()
        d.make_work_part("")
        self.assertEqual(d.state(), before[0])

    def test_displaced_rigid_reference_cannot_move_the_component_silently(self):
        d = self.d
        _, b, dest, peer, mid = external(d, "Rigid")
        d.make_work_part(dest)
        d.commit(actions.move(d, peer, Frame((10, 8, 6))))
        d.make_work_part("")
        before = d.state()
        with self.assertRaisesRegex(ValueError, "retain the location"):
            reparent(d, [b], dest, mapping={mid: peer})
        self.assertEqual(d.state(), before)
        d.commit(reparent(d, [b], dest, copy=True, detach=[mid]))
        self.assertIn(b, d.model.world)
        self.assertEqual(d.design["root"]["mates"][0]["id"], mid)
        self.assertEqual(len(d.design[d.model.owners[dest]]["mates"]), 0)

    def test_rewire_relation_that_stays_with_source(self):
        d = self.d
        a, b, dest, _, mid = external(d)
        replacement = d.commit(
            actions.add_component(d, "Other", d.model.owners[a], frame=Frame((9, 2, 5)))
        )
        old = d.model.world[b]
        d.commit(reparent(d, [a], dest, mapping={mid: replacement}))
        self.close_pose(old, d.model.world[b])
        self.assertEqual(d.design["root"]["mates"][0]["reference"], replacement)
        d.commit(actions.move(d, replacement, Frame((9, 2, 8))))
        self.assertEqual(d.model.world[b].o, (17, 6, 6))

    def test_copy_pattern_rekeys_exclusions_and_preserves_arrangement(self):
        d = self.d
        a, b = pair(d)
        last = d.commit(actions.pattern(d, a, "ABS.Y", 4, 10, exclude=[3]))
        mid = d.commit(actions.constrain(d, "Bond", b, last, name="Follower"))
        d.commit(arrangement(d, "Stowed"))
        d.commit(actions.move(d, a, Frame((10, 9, 20))))
        dest = d.commit(
            actions.add_component(d, "Case", frame=ABS.offset((33, 0, 7), (0.2, 0.3, 0.4)))
        )
        expected = d.model.world[last]
        d.commit(reparent(d, [a, b], dest, copy=True, arrangements=True))
        src = d.design["root"]
        dst = d.design[d.model.owners[dest]]
        old = src["patterns"][0]
        new = dst["patterns"][0]
        self.assertNotEqual(old["id"], new["id"])
        self.assertFalse(set(old["members"]) & set(new["members"]))
        self.assertEqual(new["exclude"], [3])
        self.assertEqual(new["retired"][0]["id"], new["members"][1])
        self.assertNotEqual(dst["mates"][0]["id"], mid)
        self.assertEqual(dst["mates"][0]["reference"], new["members"][-1])
        tail = dest + "/" + new["members"][-1]
        self.close_pose(d.model.world[tail], expected)
        d.make_work_part(dest)
        d.commit(arrangement(d, "Stowed", "Restore"))
        self.close_pose(d.model.world[tail], Frame((2, 36, 3)))
        self.close_pose(d.model.world[last], expected)
        d.commit(edit_pattern(d, new["id"], exclude=[]))
        self.assertIn(new["members"][1], d.active.poses)
        self.assertNotIn(old["members"][1], {c["id"] for c in d.design["root"]["components"]})

    def test_moving_assembly_feature_pattern_and_exact_product_round_trip(self):
        d = self.d
        plate, holes, bolt = fixture(d)
        last = array(d, plate, holes, bolt, exclude=[2])
        d.commit(arrangement(d, "Installed"))
        dest = d.commit(
            actions.add_component(d, "Carriage", frame=ABS.offset((10, 3, 8), (0.2, 0.3, 0.5)))
        )
        before = d.state()
        with self.assertRaisesRegex(ValueError, "Installed"):
            reparent(d, [bolt, plate], dest)
        self.assertEqual(d.state(), before)
        d.commit(reparent(d, [bolt, plate], dest, arrangements=True))
        self.assertEqual(d.design["root"]["patterns"], [])
        self.assertEqual(d.design["root"]["arrangements"][0]["components"], [])
        self.assertEqual(len(d.design[d.model.owners[dest]]["arrangements"][0]["components"]), 5)
        self.close_pose(d.model.world[dest + "/" + last], Frame((48, 0, 8)))
        d.undo()
        self.assertEqual(d.state(), before)
        d.redo()
        with TemporaryDirectory() as folder:
            native = Path(folder, "Carriage.FCStd")
            step = Path(folder, "Carriage.step")
            d.save(native)
            other = Document.open(native)
            self.addCleanup(other.close)
            other.parameter("Pitch", "length", "21 mm")
            self.close_pose(other.model.world[dest + "/" + last], Frame((63, 0, 8)))
            other.export_step(step)
            exchange, _ = Document.from_step(step)
            self.addCleanup(exchange.close)
            paths = next(
                exchange.model.uses(k)
                for k in set(exchange.model.owners.values())
                if len(exchange.model.uses(k)) == 3
            )
            self.assertEqual({p.count("/") for p in paths}, {1})
            self.assertEqual(
                {tuple(round(v, 5) for v in exchange.model.world[p].o) for p in paths},
                {(0, 0, 8), (42, 0, 8), (63, 0, 8)},
            )

    def test_appearance_study_and_context_geometry_move_with_the_explicit_path(self):
        d = self.d
        a, b = pair(d)
        src = d.commit(actions.regroup(d, [a], "Tray"))
        old = src + "/" + a
        body = d.design[d.model.owners[old]]["features"][0]["id"]
        dest = d.commit(actions.add_component(d, "Second tray", frame=Frame((1, 2, 4))))
        follower = d.commit(actions.add_component(d, "Linked copy"))
        d.make_work_part(follower)
        linked = d.commit(links.link(d, "Driven", old, body))
        d.make_work_part("")
        d.commit(display.appearance(d, old, [0.2, 0.3, 0.4], 30))
        study = d.commit(studies.plan(d, studies.draft(d, "Gap", [old, b])))
        d.commit(studies.run(d, study))
        d.commit(reparent(d, [a], dest, source=src))
        new = dest + "/" + a
        self.assertIn(new, d.design["root"]["display"]["appearance"])
        saved = studies.find(d, study)
        self.assertIn(new, saved["paths"])
        self.assertEqual(studies.status(d, saved), "Stale")
        self.assertEqual(
            d.design[d.model.owners[follower]]["features"][0]["args"]["context"]["origin"],
            [dest, a],
        )
        d.commit(actions.move(d, dest, Frame((6, 2, 4))))
        self.assertLess(
            dist(tuple(d.model.at(follower).shapes[linked].CenterOfMass), (10, 8, 9)), 1e-6
        )

    def test_copy_internally_coupled_joint_pair_rekeys_drivers(self):
        d = self.d
        base = d.commit(actions.add_component(d, "Support"))
        first = d.commit(actions.add_component(d, "Driver"))
        second = d.commit(actions.add_component(d, "Wheel"))
        a = d.commit(actions.constrain(d, "Hinge", first, base))
        b = d.commit(actions.constrain(d, "Hinge", second, base))
        d.commit(drive(d, a, value=35))
        d.commit(drive(d, b, "Gear", source=a, ratio=2))
        dest = d.commit(actions.add_component(d, "Case"))
        d.commit(reparent(d, [base, first, second], dest, copy=True))
        mates = d.design[d.model.owners[dest]]["mates"]
        self.assertNotEqual(a, mates[0]["id"])
        self.assertEqual(mates[1]["motion"]["source"], mates[0]["id"])

    def test_group_preserves_external_link_and_local_arrangement(self):
        d = self.d
        a, b = pair(d)
        body = d.design[d.model.owners[a]]["features"][0]["id"]
        follower = d.commit(actions.add_component(d, "Dependent"))
        d.make_work_part(follower)
        feature = d.commit(links.link(d, "Track", a, body))
        d.make_work_part("")
        d.commit(arrangement(d, "Before"))
        d.commit(actions.move(d, a, Frame((12, 6, 3))))
        before = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Before"):
            actions.regroup(d, [a], "Tray")
        self.assertEqual((d.state(), d.depth), before)
        frame = ABS.offset((20, 10, 5), (0.2, 0.3, 0.4))
        tray = d.commit(actions.regroup(d, [a], "Tray", frame, arrangements=True))
        self.close_pose(d.model.world[tray + "/" + a], Frame((12, 6, 3)))
        d.make_work_part(tray)
        d.commit(arrangement(d, "Before", "Restore"))
        self.close_pose(d.model.world[tray + "/" + a], Frame((2, 6, 3)))
        self.assertLess(
            dist(tuple(d.model.at(follower).shapes[feature].CenterOfMass), (5, 8, 9)), 1e-6
        )
        self.assertIn(b, d.model.world)

    def test_shared_destination_and_stale_preview(self):
        d = self.d
        a, b = pair(d)
        destination = d.commit(actions.add_component(d, "Box"))
        other = d.commit(
            actions.add_component(d, "Box", d.model.owners[destination], frame=Frame((0, 90, 0)))
        )
        with self.assertRaisesRegex(ValueError, "shared"):
            reparent(d, [a], destination)
        stale = reparent(d, [a], destination, shared=True)
        d.commit(actions.move(d, b, Frame((4, 9, 0))))
        current = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Stale"):
            d.commit(stale)
        self.assertEqual((d.state(), d.depth), current)
        d.commit(reparent(d, [a], destination, shared=True))
        self.assertEqual(d.model.world[destination + "/" + a].o, (2, 6, 3))
        self.assertEqual(d.model.world[other + "/" + a].o, (2, 96, 3))
