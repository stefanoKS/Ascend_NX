"""Edited and reused mirrors, linked nested positions and native data recovery."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import Part
from assembly import actions
from assembly.components import insert, package
from assembly.configuration import edit_pattern
from assembly.motion import drive
from core.design import index
from core.frames import ABS, Frame, cross, dot
from core.model import Document, placement
from core.organize import modify
from core.rigid import compose, mirrored, pose


def keyed(d):
    parent = d.commit(
        actions.add_component(d, "Bracket", frame=ABS.offset((48, -10, 7), (0.1, 0.3, 0.2)))
    )
    d.make_work_part(parent)
    pin = d.commit(actions.add_component(d, "Lug", frame=Frame((1, 2, 3))))
    d.make_work_part(parent + "/" + pin)
    stock = d.create("block", "Blank", length=10, width=8, height=6)
    d.make_work_part(parent)
    last = d.commit(actions.pattern(d, pin, "ABS.X", 3, 18))
    d.make_work_part("")
    return parent, pin, stock, last


def uses(d, parent):
    return [key for key in d.model.world if key.startswith(parent + "/")]


def shape(d, path):
    state = d.model.at(path)
    (key,) = state.outputs
    solid = state.shapes[key].copy()
    solid.Placement = placement(d.model.world[path]).multiply(solid.Placement)
    return solid


def refs(d):
    source = d.commit(actions.add_component(d, "Left", frame=Frame((-32, 3, 0))))
    d.make_work_part(source)
    a = d.create("block", "Pad", length=8, width=6, height=5)
    d.make_work_part("")
    spare = d.commit(actions.add_component(d, "Right stock", frame=Frame((90, 3, 0))))
    d.make_work_part(spare)
    b = d.create("block", "Plate", x=2, length=7, width=6, height=9)
    d.make_work_part("")
    return source, spare, a + ".Top", b + ".Top"


class Hands(TestCase):
    def doc(self):
        d = Document()
        self.addCleanup(d.close)
        return d

    def setUp(self):
        self.d = self.doc()

    def equal_pose(self, a, b):
        self.assertAlmostEqual(dot(cross(a.x, a.y), a.z), 1)
        for u, v in zip(pose(a), pose(b)):
            self.assertLess(dist(u, v), 1e-6)

    def reflection(self, d, left, right):
        a, b = shape(d, left), shape(d, right)
        self.assertAlmostEqual(a.Volume, b.Volume)
        x, y, z = a.CenterOfMass
        self.assertLess(dist((-x, y, z), tuple(b.CenterOfMass)), 1e-6)
        self.equal_pose(
            d.model.world[right], mirrored(d.model.world[left], d.active.frames["ABS.YZ"])
        )

    def test_nested_count_suppression_feature_addition_and_replacement(self):
        d = self.d
        parent, pin, stock, last = keyed(d)
        target = d.commit(actions.mirror(d, parent, "ABS.YZ", "Right", "Linked hand", follow=True))
        previous = uses(d, target)
        self.assertEqual(len(previous), 3)
        d.make_work_part(parent)
        d.commit(edit_pattern(d, last, count=5, exclude=[2]))
        d.make_work_part("")
        visible = uses(d, target)
        self.assertEqual(len(visible), 4)
        self.assertEqual(visible[:2], [previous[0], previous[2]])
        d.make_work_part(parent)
        d.commit(edit_pattern(d, last, exclude=[]))
        d.make_work_part(parent + "/" + pin)
        d.create("hole", "Key", target=stock, x=3, y=4, diameter=3, depth=4, through=False)
        d.make_work_part("")
        active = uses(d, target)
        self.assertEqual(len(active), 5)
        self.assertTrue(set(previous) <= set(active))
        self.assertEqual(len({d.model.owners[k] for k in active}), 1)
        self.reflection(d, parent + "/" + pin, active[0])
        self.assertTrue(
            any(isinstance(f.Surface, Part.Cylinder) for f in shape(d, active[0]).Faces)
        )
        replacement = d.commit(actions.add_component(d, "Dowel"))
        d.make_work_part(replacement)
        d.create("cylinder", "Rod", diameter=8, height=30)
        d.make_work_part(parent)
        old = d.state()
        d.commit(actions.replace(d, pin, d.model.owners[replacement]))
        self.assertEqual(uses(d, target), active)
        self.assertAlmostEqual(shape(d, active[0]).Volume, 480 * pi)
        d.undo()
        self.assertEqual(d.state(), old)
        d.redo()
        d.make_work_part("")
        self.reflection(d, parent + "/" + pin, active[0])

    def test_late_feature_driven_station_count_materializes_both_sides(self):
        from tests.component_arrays.test_reference import fixture, array

        d = self.d
        plate, feature, bolt = fixture(d)
        array(d, plate, feature, bolt)
        bracket = d.commit(actions.regroup(d, [plate, bolt], "Mount"))
        other = d.commit(actions.mirror(d, bracket, "ABS.YZ", "Paired mount", "Linked hand"))
        originals = uses(d, other)
        self.assertEqual(len(originals), 5)
        d.make_work_part(bracket + "/" + plate)
        d.revise(feature, count=6)
        d.make_work_part("")
        self.assertEqual(len(uses(d, other)), 7)
        self.assertTrue(set(originals) <= set(uses(d, other)))
        for a, b in zip(uses(d, bracket), uses(d, other), strict=True):
            self.reflection(d, a, b)

    def test_follow_existing_frames_reedit_and_failure_are_atomic(self):
        d = self.d
        a, b, ka, kb = refs(d)
        pid = d.model.owners[b]
        target = d.commit(
            actions.mirror(
                d,
                a,
                "ABS.YZ",
                "Selected",
                "Existing hand",
                existing=pid,
                source_frame=ka,
                target_frame=kb,
                follow=True,
            )
        )
        self.assertEqual(pid, d.model.owners[target])
        self.assertEqual(d.active.freedom[target], 0)
        d.commit(actions.move(d, a, ABS.offset((-20, 14, 9), (0.3, 0.6, 0.1))))
        x = compose(d.model.world[a], d.model.at(a).frames[ka])
        y = compose(d.model.world[target], d.model.at(target).frames[kb])
        self.equal_pose(y, mirrored(x, d.active.frames["ABS.YZ"]))
        old = d.state(), d.depth
        for args in (
            dict(existing="gone"),
            dict(existing=pid, target_frame="missing"),
            dict(existing=pid, normal="A"),
        ):
            with self.assertRaises(ValueError):
                actions.mirror(
                    d, a, "ABS.YZ", "Bad", "Existing hand", uid=target, follow=True, **args
                )
        with self.assertRaisesRegex(ValueError, "opposite component"):
            actions.replace(d, target, d.model.owners[a])
        with self.assertRaisesRegex(ValueError, "mirror placement"):
            actions.move(d, target, ABS)
        self.assertEqual((d.state(), d.depth), old)
        d.commit(
            actions.mirror(
                d,
                a,
                "ABS.XY",
                "New",
                "Existing hand",
                existing=pid,
                normal="Z",
                uid=target,
                follow=True,
            )
        )
        self.assertEqual(len(d.model.occurrences), 3)
        self.assertLess(dist(d.model.world[target].o, (-20, 14, -9)), 1e-7)
        d.commit(modify(d, a, suppressed=True))
        self.assertNotIn(target, d.model.world)
        d.undo()
        d.commit(
            actions.mirror(
                d, a, "ABS.XY", "Released", "Existing hand", existing=pid, normal="Z", uid=target
            )
        )
        old = d.model.world[target]
        d.commit(actions.move(d, a, ABS))
        self.assertEqual(old, d.model.world[target])
        self.assertEqual(d.active.freedom[target], 6)

    def test_internal_bond_and_multi_selection_reuse_without_duplicate_definitions(self):
        d = self.d
        a, b, _, _ = refs(d)
        c = d.commit(actions.add_component(d, "Same", d.model.owners[a], frame=Frame((-12, 0, 0))))
        d.commit(actions.constrain(d, "Bond", c, a, name="Together"))
        d.commit(
            actions.mirror(
                d,
                a,
                "ABS.YZ",
                "Reflected",
                "Linked hand",
                additional={c: "Linked hand", b: "Reuse"},
                mapping={},
            )
        )
        root = d.design["root"]
        u, v, w = [r["id"] for r in root["components"][-3:]]
        self.assertEqual(d.model.owners[u], d.model.owners[v])
        self.assertEqual(d.model.owners[b], d.model.owners[w])
        self.reflection(d, a, u)
        self.reflection(d, c, v)
        link = root["mates"][-1]
        self.assertEqual((link["moving"], link["reference"]), (v, u))
        self.assertEqual(d.active.freedom[v], 0)
        d.commit(actions.move(d, u, Frame((40, 0, 8))))
        self.assertEqual(d.model.world[v].o, (20, -3, 8))

    def test_independent_mechanism_copies_drivers_signed_turns_and_limits(self):
        d = self.d
        parent = d.commit(actions.add_component(d, "Unit"))
        d.make_work_part(parent)
        one = d.commit(actions.add_component(d, "Driver"))
        d.make_work_part(parent + "/" + one)
        d.create("block", "Key", length=10, width=4, height=1)
        d.make_work_part(parent)
        two = d.commit(actions.add_component(d, "Driven", d.model.owners[parent + "/" + one]))
        three = d.commit(actions.add_component(d, "Lever", d.model.owners[parent + "/" + one]))
        j = d.commit(actions.constrain(d, "Hinge", one))
        k = d.commit(actions.constrain(d, "Hinge", two))
        d.parameter("Turn", "angle", "36 deg")
        d.commit(drive(d, j, value="Turn", minimum=-18, maximum=90))
        d.commit(drive(d, k, "Gear", source=j, ratio=0.5, phase=20))
        d.commit(
            actions.constrain(
                d, "Angle", three, local="ABS.X", remote="ABS.X", about="ABS.Z", angle=201
            )
        )
        d.make_work_part("")
        linked = d.commit(actions.mirror(d, parent, "ABS.YZ", "Follows", "Linked hand"))
        other = d.commit(actions.mirror(d, parent, "ABS.YZ", "Separate", "Independent hand"))
        for source, target in zip(uses(d, parent), uses(d, other), strict=True):
            self.reflection(d, source, target)
        m, n, s = d.design[d.model.owners[other]]["mates"]
        self.assertEqual(n["motion"]["source"], m["id"])
        self.assertNotEqual(n["motion"]["source"], j)
        self.assertEqual(m["motion"]["minimum"], -90)
        self.assertEqual(m["motion"]["maximum"], 18)
        initial = d.model.world[uses(d, other)[0]]
        d.make_work_part(parent)
        d.parameter("Turn", "angle", "55 deg")
        d.make_work_part("")
        for source, target in zip(uses(d, parent), uses(d, linked), strict=True):
            self.reflection(d, source, target)
        self.equal_pose(d.model.world[uses(d, other)[0]], initial)
        self.assertIn("Separate_Turn", d.meta["parameters"])

    def test_source_make_unique_keeps_its_own_link_and_missing_target_blocks(self):
        d = self.d
        a, spare, ka, kb = refs(d)
        also = d.commit(
            actions.add_component(d, "Other source", d.model.owners[a], frame=Frame((36, 14, 0)))
        )
        target = d.commit(actions.mirror(d, a, "ABS.YZ", "Right side", "Linked hand", follow=True))
        b = d.commit(actions.add_component(d, "Other right", d.model.owners[target]))
        d.commit(actions.make_unique(d, a, "Separate source"))
        d.make_work_part(a)
        base = d.design[d.target]["features"][0]["id"]
        d.revise(base, length=14)
        d.make_work_part("")
        self.assertAlmostEqual(shape(d, target).Volume, 420)
        self.assertAlmostEqual(shape(d, also).Volume, 240)
        self.assertAlmostEqual(shape(d, b).Volume, 240)
        graph = d.design
        graph.pop(d.model.owners[target])
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            d.plan_design(graph)
        self.assertEqual((d.state(), d.depth), before)

    def test_unique_and_package_native_embed_preserve_live_links_and_shared_step(self):
        d = self.d
        parent, pin, _, last = keyed(d)
        target = d.commit(actions.mirror(d, parent, "ABS.YZ", "Live", "Linked hand", follow=True))
        d.commit(actions.make_unique(d, target, "Custom"))
        self.reflection(d, parent + "/" + pin, uses(d, target)[0])
        with TemporaryDirectory() as directory:
            native = Path(directory, "Source.FCStd")
            step = Path(directory, "Source.step")
            root = Path(directory, "Set")
            d.save(native)
            package.export(d, root)
            d.export_step(step)
            verify, _ = Document.from_step(step)
            self.addCleanup(verify.close)
            leaves = [p for p in verify.model.occurrences if verify.model.at(p).outputs]
            self.assertEqual(len(leaves), 6)
            self.assertEqual(len({verify.model.owners[k] for k in leaves}), 2)
            host = self.doc()
            for data in (insert.stage(native), package.load(root / "manifest.json").stage()):
                container = host.commit(insert.insert(host, data, "Installed", ABS))
                host.make_work_part(container)
                a, b = list(host.active.poses)
                owner = host.design[host.target]
                self.assertEqual(index(owner["components"])[b]["mirror_rule"]["source"], a)
                host.commit(actions.move(host, a, Frame((35, 1, 2))))
                self.assertEqual(host.active.poses[b].o, (-35, 1, 2))
                host.make_work_part(container + "/" + a)
                pattern = host.design[host.target]["patterns"][0]
                host.commit(edit_pattern(host, pattern["id"], count=4))
                self.assertEqual(len(uses(host, container + "/" + b)), 4)
                host.make_work_part("")
