"""Measure real material, ownership, STEP topology and supported downstream references."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory

import Part
from FreeCAD import Vector
from assembly.actions import add_component, constrain
from core.cad_values import bounds, center_of_mass
from core.design import index
from core.model import Document, encoded
from exchange.step import read_step
from tests.accept_curves.actions import NativeCase
from verification.actions import roundtrip, undo_redo


def inside(shape, *xyz):
    return shape.isInside(Vector(*xyz), 1e-7, False)


class PartMirror(NativeCase):
    def plate(self):
        return self.new("block", x=-40, y=-20, length=80, width=40, height=10)

    def fail(self, uid=None, **fields):
        state = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            if uid:
                self.d.revise(uid, **fields)
            else:
                self.new("mirror", **fields)
        self.assertEqual((self.d.state(), self.d.depth), state)

    def step(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Result.step"
            self.d.export_step(path)
            root, tree, _ = read_step(path)
            shapes = [b["shape"] for b in tree[root]["bodies"]]
            self.assertTrue(shapes)
            for s in shapes:
                self.assertTrue(s.isValid())
            return shapes

    def test_boss_with_deep_bore_adds_and_cuts_material(self):
        d = self.d
        plate = self.plate()
        boss = self.new(
            "boss",
            target=plate,
            plane=plate + ".Top",
            x=-12,
            diameter=10,
            height=5,
            bore=4,
            bore_depth=7,
        )
        result = self.new("mirror", method="Features", target=boss, plane="ABS.YZ")
        self.assertEqual(set(d.active.outputs), {result})

        def measure(s):
            self.assertAlmostEqual(s.Volume, 32000 + 2 * pi * (125 - 28), 5)
            for x in (-12, 12):
                self.assertTrue(inside(s, x + 3, 0, 14))
                self.assertFalse(inside(s, x, 0, 9))
                self.assertTrue(inside(s, x, 0, 7))

        measure(self.shape(result))
        undo_redo(d, self.before)
        roundtrip(d, lambda doc: measure(doc.active.shapes[result]))
        returned = self.step()
        self.assertEqual(len(returned), 1)
        measure(returned[0])
        self.fail(result, offset=-12)
        self.fail(result, plane="missing.XY")
        self.change(boss, bore_depth=8)
        self.assertAlmostEqual(self.shape(result).Volume, 32000 + 2 * pi * (125 - 32))

    def test_nonconsecutive_seed_history_and_receiver(self):
        d = self.d
        plate = self.plate()
        boss = self.new("boss", target=plate, plane=plate + ".Top", diameter=12, height=5, x=-18)
        skipped = self.new("hole", target=boss, x=-10, y=12, diameter=4)
        bore = self.new("hole", target=skipped, x=-18, y=0, diameter=4)
        last = self.new("hole", target=bore, x=-8, y=-10, diameter=2)
        self.fail(method="Features", target=bore, targets=[boss])
        m = self.new("mirror", method="Features", target=bore, targets=[boss], source=last)
        s = self.shape(m)
        self.assertEqual(set(d.active.outputs), {m})
        self.assertAlmostEqual(s.Volume, 32000 + pi * (360 - 120 - 40 - 10))
        self.assertTrue(inside(s, 10, 12, 2))
        self.assertTrue(inside(s, 8, -10, 2))
        self.assertFalse(inside(s, 18, 0, 13))
        self.assertTrue(inside(s, 22, 0, 13))
        self.fail(m, targets=[bore])
        self.fail(m, targets=[plate])
        self.fail(m, base=plate)
        self.fail(m, source="not-a-receiver")
        self.fail(m, targets=[])
        self.change(boss, height=8)
        self.assertAlmostEqual(self.shape(m).Volume, 32000 + pi * (576 - 144 - 40 - 10))
        undo_redo(d, self.before)
        roundtrip(d)

    def test_driven_plane_blind_body_and_step_handedness(self):
        d = self.d
        a = self.new("block", x=5, y=-6, length=10, width=12, height=7)
        h = self.new("hole", target=a, x=8, y=1, diameter=4, depth=4, through=False)
        p = d.add("plane", "Origin", mode="offset", plane="ABS.YZ", distance=1)
        d.parameter("Adjust", "length", "-2 mm")
        u = self.new("mirror", method="Bodies", target=h, plane=p, offset="Adjust")
        self.assertEqual(set(d.active.outputs), {h, u})
        self.assertEqual(d.active.anchors[u + ".Axis"].o, (-10, 1, 7))
        self.change(p, distance=2)
        self.assertEqual(d.active.anchors[u + ".Axis"].o, (-8, 1, 7))
        undo_redo(d, self.before)
        d.parameter("Adjust", "length", "-1 mm")
        self.assertEqual(d.active.anchors[u + ".Axis"].o, (-6, 1, 7))
        roundtrip(d)
        self.fail(u, plane=a + ".Missing")
        copies = sorted(self.step(), key=lambda s: center_of_mass(s).x)
        self.assertEqual(len(copies), 2)
        for s, x in zip(copies, (-6, 8)):
            self.assertAlmostEqual(s.Volume, 840 - 16 * pi, 5)
            self.assertTrue(inside(s, x, 1, 2))
            self.assertFalse(inside(s, x, 1, 5))
            face = max(s.Faces, key=lambda f: center_of_mass(f).z)
            self.assertAlmostEqual(face.normalAt(0, 0).z, 1)

    def test_unite_body_sew_sheet_and_mixed_copies(self):
        d = self.d
        a = self.new("block", length=12, width=6, height=3)
        b = self.new("block", x=12, length=4, width=6, height=3)
        u = self.new("mirror", method="Bodies", target=a, targets=[b], join="Unite")
        self.assertEqual(set(d.active.outputs), {u})
        self.assertEqual(len(self.shape(u).Solids), 1)
        self.assertAlmostEqual(self.shape(u).Volume, 576)
        self.fail(u, offset=-1)
        self.fail(u, join="Sew")
        top = self.fixture(Part.makePlane(8, 4, Vector(0, 10, 8)))
        sew = self.new("mirror", method="Bodies", target=top, join="Sew", tolerance="0.001 mm")
        self.assertAlmostEqual(self.shape(sew).Area, 64)
        self.assertEqual(len(self.shape(sew).Shells), 1)
        self.fail(sew, tolerance=-1)
        self.fail(sew, offset=-2)
        self.fail(sew, join="Unite")
        self.assertNotIn(top, d.active.outputs)
        copy = self.new(
            "mirror", method="Bodies", target=u, targets=[sew], plane="ABS.YZ", offset=35
        )
        self.assertEqual(set(d.active.outputs), {u, sew, copy})
        self.assertAlmostEqual(bounds(self.shape(copy)).XMin, 54, 5)
        self.assertAlmostEqual(self.shape(copy).Area, self.shape(u).Area + 64)
        undo_redo(d, self.before)
        roundtrip(d)

    def test_thread_axes_cache_and_legacy(self):
        d = self.d
        b = self.plate()
        h = self.new(
            "threaded_hole",
            target=b,
            centers=[[-20, 10], [-20, -10]],
            length=6,
            fastener="M6",
            representation="Symbolic",
        )
        m = self.new("mirror", target=h, base=b, plane="ABS.YZ")
        self.assertNotIn("method", index(d.design[d.target]["features"])[m]["args"])
        volume = self.shape(m).Volume
        self.change(m, method="Features", copy_threads=False)
        self.assertAlmostEqual(self.shape(m).Volume, volume)
        self.assertEqual(len(d.active.decorations[m].Edges), 2)
        self.assertEqual(d.active.anchors[m + ".Axis2"].o, (20, -10, 10))
        self.change(m, copy_threads=True)
        old = d.active.versions[m]
        d.parameter("NoChange", "length", "2 mm")
        self.assertIs(old, d.active.versions[m])
        self.assertEqual(len(d.active.decorations[m].Edges), 4)
        self.assertEqual(d.active.anchors[m + ".Axis"].o, (20, 10, 10))
        roundtrip(d)

    def test_mate_survives_reordered_seeds_and_rejects_lost_owner(self):
        d = self.d
        carrier = d.commit(add_component(d, "Carrier", new_name="Plate", fixed=True))
        d.make_work_part(carrier)
        plate = self.plate()
        h1 = self.new("hole", target=plate, x=-18, y=-8, diameter=4)
        h2 = self.new("hole", target=h1, x=-18, y=8, diameter=4)
        h3 = self.new("hole", target=h2, x=-28, y=0, diameter=4)
        m = self.new("mirror", method="Features", target=h3, targets=[h1, h2])
        axis = m + ".Axis9900101"
        self.assertEqual(d.active.anchors[axis].o, (18, -8, 10))
        d.make_work_part("")
        pin = d.commit(add_component(d, "Pin", new_name="Dowel"))
        d.make_work_part(pin)
        self.new("cylinder", diameter=4, height=10)
        d.make_work_part("")
        d.commit(constrain(d, "Coaxial", pin, carrier, "ABS.Z", axis))
        d.make_work_part(carrier)
        self.change(m, targets=[h2, h1], offset=1)
        self.assertEqual(d.model.parts["root"].poses[pin].o[:2], (20, -8))
        self.fail(m, targets=[h2])
        self.fail(m, offset=-18, allow_partial=True)
        undo_redo(d, self.before)
        roundtrip(d)

    def test_consumed_receiver_rejected_even_on_cache_hit(self):
        d = self.d
        a = self.plate()
        h = self.new("hole", target=a, x=-15, diameter=4)
        copy = self.new("move_body", target=h, x=100, copy=True)
        m = self.new("mirror", target=h, method="Features")
        previous = d.active.versions[m]
        self.change(copy, x=120)
        self.assertIs(previous, d.active.versions[m])
        state = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "Receiving body"):
            d.revise(copy, copy=False)
        self.assertEqual(state, (d.state(), d.depth))
        self.assertEqual(set(d.active.outputs), {copy, m})
        roundtrip(d)

    def test_native_missing_seed_plane_and_damaged_axis_table(self):
        d = self.d
        a = self.plate()
        m = self.new("mirror", method="Bodies", target=a, offset=50)
        self.fail(m, plane="ABS.X")
        state = d.state()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Missing.FCStd"
            prop = d.host.getObject("Project")
            original = prop.DatumProject
            for fields in (dict(target="missing"), dict(plane=a + ".Gone"), dict(axis_slots=[-1])):
                meta = d.meta
                rec = index(meta["design"][d.target]["features"])[m]
                rec["args"].update(fields)
                try:
                    prop.DatumProject = encoded(meta)
                    d.host.saveCopy(str(path))
                finally:
                    prop.DatumProject = original
                with self.assertRaises(ValueError):
                    Document.open(path)
        self.assertEqual(d.state(), state)
        roundtrip(d)

    def test_explicit_pair_and_separate_receiving_body(self):
        d = self.d
        a = self.plate()
        h = self.new("hole", target=a, x=-12, y=0, diameter=4)
        h2 = self.new("hole", target=h, x=-20, y=0, diameter=4)
        # Keep both original holes and repeat their combined change on a second stock.
        stock = self.new("block", x=49, y=-20, length=30, width=40, height=10)
        m = self.new(
            "mirror",
            method="Features",
            target=h2,
            base=a,
            before_after=True,
            offset=20,
            source=stock,
        )
        self.assertEqual(set(d.active.outputs), {h2, m})
        self.assertAlmostEqual(self.shape(m).Volume, 12000 - 80 * pi)
        self.assertFalse(inside(self.shape(m), 52, 0, 2))
        self.assertFalse(inside(self.shape(m), 60, 0, 2))
        self.fail(m, before_after=False)
        self.fail(m, targets=[h])
        self.fail(m, offset=19, allow_partial=True)
        roundtrip(d)
