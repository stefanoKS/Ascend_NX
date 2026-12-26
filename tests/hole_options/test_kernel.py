"""Independent analytic checks, live history and product graph exchange."""

from math import dist, pi, radians, sqrt, tan
from pathlib import Path
from tempfile import TemporaryDirectory

from FreeCAD import Vector
import Part

from assembly.actions import add_component
from core.design import index
from core.frames import Frame
from core import history_edits
from exchange.step import read_step
from tests.accept_modeling.checks import Trial
from verification.actions import roundtrip, undo_redo


def inside(body, *point):
    return body.isInside(Vector(*point), 1e-7, False)


def cone(a, b, h):
    return pi * h * (a * a + a * b + b * b) / 3


class Profiles(Trial):
    def setUp(self):
        super().setUp()
        self.stock = self.d.create("block", "Stock", length=60, width=40, height=16)

    def cut(self, **kw):
        target = dict(target=self.stock, plane=self.stock + ".Top", x=20, y=12, diameter=6)
        return self.d.create("hole", "Bore", **(target | kw))

    def removed(self, u):
        return 38400 - self.d.active.shapes[u].Volume

    def test_nominal_drill_conversions_and_reverse(self):
        for drill, diameter in (("6.8 mm", 6.8), ("1/4 in", 6.35), ("7/16 in", 11.1125)):
            uid = self.cut(drill_size=drill, through=False, depth="0.5 in", reverse=True)
            self.assertAlmostEqual(self.removed(uid), pi * (diameter / 2) ** 2 * 12.7, 5)
            self.assertTrue(inside(self.d.active.shapes[uid], 20, 12, 12.71))
            self.assertFalse(inside(self.d.active.shapes[uid], 20, 12, 12.69))
        self.reject(self.cut, drill_size="unknown")
        self.reject(self.cut, drill_size="5 mm", fastener="M6")

    def test_tapered_pilot_with_full_tip_depth_and_multiple_axes(self):
        d = self.d
        a = tan(radians(5))
        tip = 9
        shoulder = (tip - 5) / (1 - a)
        bottom = 5 - a * shoulder
        u = self.cut(
            style="Tapered",
            diameter=10,
            taper=5,
            depth_to="Tip",
            tip_angle=90,
            bottom="Conical",
            through=False,
            depth=tip,
            centers=[[10, 12], [36, 22]],
        )
        self.assertAlmostEqual(
            self.removed(u), 2 * (cone(5, bottom, shoulder) + cone(bottom, 0, bottom)), 5
        )
        self.assertEqual(d.active.anchors[u + ".Axis2"].o, (36, 22, 16))
        self.assertTrue(inside(d.active.shapes[u], 36, 22, 6.99))
        self.assertFalse(inside(d.active.shapes[u], 36, 22, 7.01))
        self.reject(d.revise, u, taper=70)
        before = d.state()
        d.revise(u, taper=-3, depth_to="Shoulder", depth=6)
        undo_redo(d, before)
        r = 5 + 6 * tan(radians(3))
        self.assertAlmostEqual(self.removed(u), 2 * (cone(5, r, 6) + cone(r, 0, r)), 5)
        roundtrip(d)

    def test_chamfered_two_steps_and_retained_shoulder(self):
        d = self.d
        u = self.cut(
            style="Stepped",
            head_diameter=16,
            head_depth=3,
            step_diameter=12,
            step_depth=2,
            start_chamfer=1,
            end_chamfer=1,
            neck_chamfer=1,
            chamfer_angle=45,
        )
        expect = cone(9, 8, 1) + pi * (2 * 64 + 2 * 36 + 9 * 9) + 2 * cone(4, 3, 1)
        self.assertAlmostEqual(self.removed(u), expect, 5)
        shape = d.active.shapes[u]
        self.assertEqual(sum(isinstance(f.Surface, Part.Cone) for f in shape.Faces), 3)
        self.assertAlmostEqual(dist(d.active.anchors[u + ".Axis"].o, (20, 12, 10)), 0, 6)
        self.assertTrue(inside(shape, 27, 12, 12.99))
        self.assertFalse(inside(shape, 27, 12, 13.01))
        self.assertTrue(inside(shape, 25, 12, 10.99))
        self.assertFalse(inside(shape, 25, 12, 11.01))
        for bad in (
            dict(step_diameter=17),
            dict(step_depth=13),
            dict(neck_chamfer=3),
            dict(chamfer_angle=90),
            dict(end_chamfer=-1),
            dict(start_chamfer=3),
            dict(through=False, depth=12),
        ):
            self.reject(d.revise, u, **bad)
        roundtrip(d)

    def test_reference_start_counterbore_and_signed_side_offsets(self):
        d = self.d
        start = d.add("plane", "Origin", mode="offset", plane="ABS.XY", distance=17)
        end = d.add("plane", "Seat", mode="offset", plane="ABS.XY", distance=13)
        u = self.cut(
            style="Counterbore",
            head_limit="Offset from plane",
            head_plane=end,
            head_offset=1,
            head_diameter=10,
            start_mode="Selected plane",
            start_plane=start,
            start_offset=1,
            through=False,
            depth=10,
            x_plane=self.stock + ".Right",
            x=-10,
            y_plane=self.stock + ".Front",
            y=12,
        )
        self.assertAlmostEqual(self.removed(u), pi * (25 * 4 + 9 * 4), 6)
        self.assertEqual(d.active.anchors[u + ".Axis"].o, (50, 12, 12))
        d.edit(start, distance=18)
        self.assertAlmostEqual(self.removed(u), pi * (25 * 4 + 9 * 3), 6)
        before = d.state()
        d.edit(end, distance=14)
        self.assertAlmostEqual(self.removed(u), pi * (25 * 3 + 9 * 4), 6)
        undo_redo(d, before)
        rec = index(d.design[d.target]["features"])[u]
        for key in ("start_plane", "head_plane"):
            self.assertIn(self.stock + ".Top", history_edits.alternatives(d, rec, key))
            self.assertNotIn("ABS.X", history_edits.alternatives(d, rec, key))
        self.reject(d.revise, u, head_plane="ABS.YZ")
        self.reject(d.revise, u, x_plane=self.stock + ".Top")
        self.reject(d.edit, start, distance=11)
        self.reject(d.edit, end, distance=8)
        d.revise(self.stock, length=66)
        self.assertEqual(d.active.anchors[u + ".Axis"].o, (56, 12, 13))
        roundtrip(d)

    def test_linked_depth_symbolic_lead_twin_ends_and_recovery(self):
        d = self.d
        d.parameter("LeadPitch", "length", "1 mm")
        u = d.create(
            "threaded_hole",
            "Linked",
            target=self.stock,
            x=10,
            y=12,
            diameter=6,
            through=False,
            start_chamfer=0.5,
            pitch="LeadPitch",
            starts=2,
            thread_span="Turns",
            turns=2,
            pitch_multiplier=2,
            depth_from_thread=True,
            start=1,
            representation="Symbolic",
        )
        self.assertAlmostEqual(self.removed(u), cone(3.5, 3, 0.5) + pi * 9 * 7, 5)
        paths = d.active.decorations[u]
        self.assertEqual(len(paths.Edges), 2)
        for e in paths.Edges:
            self.assertAlmostEqual(e.Length, sqrt(4 * 4 + (2 * 2 * pi * 3) ** 2), 4)
            self.assertEqual(sorted(round(v.Point.z, 5) for v in e.Vertexes), [10.5, 14.5])
        self.reject(d.revise, u, pitch_multiplier=-1)
        self.reject(d.revise, u, thread_span="Full wall")
        self.reject(d.revise, u, both_ends=True)
        self.reject(d.revise, u, starts=1.5)
        self.reject(d.revise, u, style="Tapered")
        before = d.state()
        d.parameter("LeadPitch", "length", 1.25)
        undo_redo(d, before)
        self.assertAlmostEqual(self.removed(u), cone(3.5, 3, 0.5) + pi * 9 * 8.5, 5)
        d.revise(
            u,
            through=True,
            depth_from_thread=False,
            both_ends=True,
            start=0.5,
            end_chamfer=0.5,
            fastener="M6",
            starts=1,
            thread_span="1 × diameter",
        )
        self.assertEqual(len(d.active.decorations[u].Edges), 2)
        ends = sorted(round(v.Point.z, 6) for v in d.active.decorations[u].Vertexes)
        self.assertEqual(ends, [1, 7, 9, 15])
        self.reject(d.revise, u, thread_span="1.5 × diameter")
        roundtrip(d)

    def test_multistart_modeled_section_count_and_analytic_volume(self):
        # Each radial depth cuts a fraction of one pitch. The section has
        # total crest fraction .13 and widens linearly over .54 at the pilot.
        r, depth = 3, 0.4
        k = 0.73 / 1.35
        fraction = 0.13 + k
        grooves = 2 * pi * depth * 4 * (r * (fraction - k / 2) + depth * (fraction / 2 - k / 3))
        for starts in (2, 3, 4):
            with self.subTest(starts=starts):
                uid = self.d.create(
                    "threaded_hole",
                    "Starts",
                    target=self.stock,
                    x=10,
                    y=12,
                    diameter=6,
                    starts=starts,
                    pitch=1,
                    thread_depth=depth,
                    length=4,
                    start=1,
                    representation="Modeled",
                )
                result = self.d.active.shapes[uid]
                self.assertTrue(result.isValid())
                self.assertAlmostEqual(self.removed(uid), pi * 9 * 16 + grooves, delta=0.02)
                # The circular gauge crosses each helix twice in this section.
                gauge = Part.makeCircle(r + 0.2, Vector(10, 12, 13.707))
                self.assertEqual(len(result.section(gauge).Vertexes), 2 * starts)
                self.assertNotIn(uid, self.d.active.decorations)


def plates(d):
    top = d.create("block", "Top", length=60, width=40, height=8, z=20)
    mid = d.create("block", "Spacer", length=60, width=40, height=6, z=14)
    last = d.create("block", "Base", length=60, width=40, height=12, z=0)
    return top, mid, last


class Series(Trial):
    def test_stack_native_and_step_in_two_shared_occurrences(self):
        d = self.d
        first = d.commit(add_component(d, "Stack 1", new_name="Stack", fixed=True))
        d.make_work_part(first)
        part = d.target
        top, mid, last = plates(d)
        before = d.state()
        u = d.create(
            "threaded_hole",
            "Series",
            target=top,
            targets=[mid, last],
            series="Series",
            plane=top + ".Top",
            centers=[[14, 18], [42, 18]],
            style="Counterbore",
            head_diameter=12,
            head_depth=2,
            entry_diameter=8,
            middle_diameter=7,
            fastener="M6",
            through=False,
            depth=9,
            thread_span="1 × diameter",
            start=1,
            representation="Symbolic",
        )
        expected = [
            19200 - 2 * pi * (36 * 2 + 16 * 6),
            14400 - 2 * pi * (3.5**2 * 6),
            28800 - 2 * pi * (2.5**2 * 9),
        ]

        def check(solids):
            self.assertEqual(len(solids), 3)
            for s, v, z in zip(
                sorted(solids, key=lambda s: -s.BoundBox.ZMax), expected, (28, 20, 12)
            ):
                self.assertAlmostEqual(s.Volume, v, 5)
                self.assertAlmostEqual(s.BoundBox.ZMax, z, 5)
                self.assertTrue(s.isValid() and s.isClosed())

        self.assertEqual(list(d.active.outputs), [u])
        self.assertEqual(d.active.anchors[u + ".Axis2"].o, (42, 18, 26))
        check(d.active.shapes[u].Solids)
        self.assertTrue(inside(d.active.shapes[u].Solids[-1], 14, 18, 2.99))
        self.assertFalse(inside(d.active.shapes[u].Solids[-1], 14, 18, 3.01))
        undo_redo(d, before)
        self.reject(d.revise, u, targets=[last, mid])
        self.reject(d.revise, u, targets=[top, last])
        self.reject(d.revise, mid, z=18)
        self.reject(d.revise, last, x=55)
        d.make_work_part("")
        d.commit(add_component(d, "Stack 2", definition=part, frame=Frame((80, 0, 0)), fixed=True))
        roundtrip(d, lambda doc: check(doc.model.parts[part].shapes[u].Solids))
        with TemporaryDirectory() as td:
            path = Path(td) / "stack.step"
            d.export_step(path)
            root, models, _ = read_step(path)
            nodes = models[root]["children"]
            self.assertEqual(len(nodes), 2)
            self.assertEqual(nodes[0]["definition"], nodes[1]["definition"])
            self.assertEqual(sorted(round(c["frame"].o[0], 5) for c in nodes), [0, 80])
            bodies = models[nodes[0]["definition"]]["bodies"]
            check([s for b in bodies for s in b["shape"].Solids])

    def test_uniform_all_members_reverse_and_resize(self):
        d = self.d
        top, mid, last = plates(d)
        u = d.create(
            "hole",
            "Uniform",
            target=last,
            targets=[mid, top],
            series="Uniform",
            reverse=True,
            diameter=6,
            x=15,
            y=10,
        )
        self.assertAlmostEqual(d.active.shapes[u].Volume, 26 * (2400 - 9 * pi), 5)
        self.reject(d.revise, u, style="Tapered")
        self.reject(d.revise, u, targets=[])
        self.reject(d.revise, u, termination="Symmetric")
        self.reject(
            d.create, "hole", "Overlapping", target=last, targets=[top], series="Uniform", x=5, y=5
        )
        before = d.state()
        d.revise(top, height=11)
        self.assertAlmostEqual(d.active.shapes[u].Volume, 29 * (2400 - 9 * pi), 5)
        undo_redo(d, before)
        roundtrip(d)
