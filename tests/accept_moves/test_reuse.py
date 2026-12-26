"""Independent solid membership, mass and orientation checks on synthetic parts."""

from math import pi, sqrt

from FreeCAD import Vector
import Part

from direct.kernel import face_options
from tests.accept_assembly.trial import Trial
from verification.actions import match, record, roundtrip, undo_redo


def contains(s, x, y, z):
    return s.isInside(Vector(x, y, z), 1e-7, False)


class Reuse(Trial):
    def test_edit_bore_pattern(self):
        d = self.d
        stock = d.create("block", "Blank", x=-40, y=-40, length=80, width=80, height=5)
        hole = d.create("hole", "Seed", target=stock, x=10, y=0, diameter=2)
        path = d.create("curve_arc", "Track", radius=10, start=0, end=180)
        before = d.state()
        pattern = d.create("pattern", "Ports", target=hole, count=3, pitch="6 mm")
        undo_redo(d, before)

        def measure(r):
            s = r.active.shapes[pattern]
            self.assertTrue(s.isValid())
            # Cylinder locations are read from the actual bore walls, independently of pattern axes.
            xy = sorted(
                [round(f.Surface.Center.x, 8), round(f.Surface.Center.y, 8)]
                for f in s.Faces
                if isinstance(f.Surface, Part.Cylinder)
            )
            self.assertEqual(len(xy), 3)
            for x, y in xy:
                self.assertFalse(contains(s, x, y, 2))
                self.assertTrue(contains(s, x + 1.5, y, 2))
            return xy

        seen = [measure(d)]
        self.reject(lambda: d.revise(pattern, skip="1"))
        for updates in [
            dict(count=4, pitch="7 mm", skip="3"),
            dict(layout="Circular", axis="ABS.Z", count=4, angle="90 deg", skip="2"),
            dict(layout="Along Curve", path=path, spacing="Fill", count=5, skip="2,4"),
            dict(spacing="Pitch", pitch=f"{5 * pi / 2:.15g} mm", count=4, skip="3"),
        ]:
            before = d.state()
            d.revise(pattern, **updates)
            seen.append(measure(d))
            self.assertAlmostEqual(d.active.shapes[pattern].Volume, 32000 - 15 * pi)
            undo_redo(d, before)
            self.assertEqual(measure(d), seen[-1])
            roundtrip(d, lambda r: self.assertEqual(measure(r), seen[-1]))
        self.reject(lambda: d.revise(pattern, pitch=15))
        h = sqrt(50)
        record(
            "M022",
            "Edit one Ø2 mm bore pattern from 6 to 7 mm pitch, to 90° circular, then to filled and pitched arc stations.",
            [
                [[10, 0], [16, 0], [22, 0]],
                [[10, 0], [17, 0], [31, 0]],
                [[-10, 0], [0, -10], [10, 0]],
                [[-10, 0], [0, 10], [10, 0]],
                [[-h, h], [h, h], [10, 0]],
            ],
            seen,
            "The seed cannot be skipped and a pitch extending beyond the arc was rejected.",
            "Undid creation and each layout change, then redid and measured the bore centers.",
            "Each edited layout regenerated three openings at the expected coordinates on reopen.",
        )

    def test_lines_and_bodies(self):
        d = self.d
        stock = d.create("block", "Tooth", x=3, y=-1, length=4, width=2, height=2)
        edge = d.create("curve_line", "Marker", x=1, y=0, z=4, x2=8, y2=0, z2=4)
        frame = d.add("csys", "Rack", angles=(0, 0, 90))

        def plan(targets):
            return d.plan_feature(
                "geometry_pattern",
                "Rack teeth",
                dict(targets=targets, axis=frame + ".X", count=4, pitch=9, skip="2"),
            )

        def inspect(r, key):
            solid = r.active.shapes[key]
            marks = [e for e in solid.Edges if abs(e.Length - 7) < 1e-7]
            return [
                sorted([round(s.CenterOfMass.y, 7), s.Volume] for s in solid.Solids),
                sorted(
                    [round(e.CenterOfMass.y, 7), e.CenterOfMass.x, e.CenterOfMass.z] for e in marks
                ),
            ]

        self.check(
            "M070",
            "Repeat a solid and a 7 mm marker line along rotated Rack X, skipping station two.",
            lambda: plan([stock, edge]),
            inspect,
            [[[0, 16], [18, 16], [27, 16]], [[0, 4.5, 4], [18, 4.5, 4], [27, 4.5, 4]]],
            lambda: plan([stock, edge, stock]),
            "A duplicate seed was rejected before patterning.",
        )

    def test_separation_until_united(self):
        d = self.d
        first = d.create("block", "Foot", length=4, width=3, height=2)
        rail = d.create("block", "Tie", length=18, width=1, height=2)
        before = d.state()
        feet = d.create("body_pattern", "Feet", target=first, count=3, pitch=7)

        def separate(r):
            s = r.active.shapes[feet]
            return [len(s.Solids), s.Volume, sorted(piece.CenterOfMass.x for piece in s.Solids)]

        initial = separate(d)
        undo_redo(d, before)
        roundtrip(d, lambda r: self.assertEqual(separate(r), initial))
        self.check(
            "M072",
            "Place three separate feet at 7 mm pitch, then explicitly unite them with a tie.",
            lambda: d.plan_feature(
                "boolean", "Joined", dict(target=feet, tool=rail, boolean="Unite")
            ),
            lambda r, k: [
                separate(r),
                len(r.active.shapes[k].Solids),
                r.active.shapes[k].Volume,
                len(r.active.outputs),
            ],
            [[3, 72, [2, 9, 16]], 1, 84, 1],
            lambda: d.revise(feet, pitch=0),
            "Zero pitch was refused and the three distinct feet remained available.",
        )

    def test_frame_transfer(self):
        d = self.d
        stock = d.create("block", "Locator", x=2, y=3, z=1, length=6, width=4, height=2)
        base = d.add("csys", "Seat", offset=(2, 2, 0))
        goal = d.add("csys", "Receiver", offset=(10, 12, 7), angles=(0, 0, 90))
        before = d.state()
        uid = d.create(
            "move_body", "Transfer", frame=base, destination=goal, target=stock, copy=True
        )

        def measure(r):
            old = r.active.shapes[stock]
            s = r.active.shapes[uid]
            box = s.BoundBox
            return [
                len(r.active.outputs),
                list(old.CenterOfMass),
                list(s.CenterOfMass),
                [box.XLength, box.YLength, box.ZLength],
                s.Volume,
            ]

        copied = measure(d)
        undo_redo(d, before)
        roundtrip(d, lambda r: match(copied, measure(r)))
        self.reject(lambda: d.revise(uid, destination="Missing"))
        before = d.state()
        d.revise(uid, copy=False)
        moved = measure(d)
        undo_redo(d, before)
        roundtrip(d, lambda r: match(moved, measure(r)))
        reference = [[5, 5, 2], [7, 15, 9], [4, 6, 2], 48]
        record(
            "M073",
            "Transfer a locator between offset frames with a quarter turn. Change Copy to Move.",
            [[2, *reference], [1, *reference]],
            [copied, moved],
            "An absent destination frame left both copy outputs intact.",
            "Undo and redo checked the initial copy and the replacement move.",
            "Reopened both modes and compared output counts, centroids, extents and volume.",
        )

    def test_mirror_two_face_details(self):
        d = self.d
        blank = d.create("block", "Plate", x=-35, y=-15, length=70, width=30, height=6)
        h1 = d.create("hole", "Top", target=blank, x=-18, y=7, diameter=4)
        h2 = d.create("hole", "Bottom", target=h1, x=-14, y=-7, diameter=6)
        keys = [seed for seed, title in face_options(d.active.shapes[h2], "copy_face")]
        self.assertEqual(len(keys), 2)

        def plan(plane):
            return d.plan_feature(
                "mirror_face", "Other end", dict(target=h2, face=keys, plane=plane)
            )

        def inspect(r, k):
            s = r.active.shapes[k]
            self.assertTrue(s.isValid())
            s.check(True)
            return [
                len(s.Solids),
                len(s.Shells),
                s.Shells[0].isClosed(),
                s.Volume,
                [
                    contains(s, x, y, 3)
                    for sign in [-1, 1]
                    for x, y in [(18 * sign, 7), (14 * sign, -7), (8 * sign, 0)]
                ],
            ]

        self.check(
            "M074",
            "Mirror two selected hole walls across YZ and check the healed plate.",
            lambda: plan("ABS.YZ"),
            inspect,
            [1, 1, True, 12600 - 156 * pi, [False, False, True] * 2],
            lambda: plan("ABS.XY"),
            "A reflection outside the stock was refused, preserving both seed holes.",
        )

    def test_opposite_hand_and_material_side(self):
        d = self.d
        block = d.create("block", "Stop", x=3, y=-6, length=18, width=12, height=7)
        blind = d.create(
            "hole", "Socket", target=block, x=8, y=-2, diameter=4, through=False, depth=3
        )

        def inspect(r, key):
            s = r.active.shapes[key]
            self.assertTrue(s.isValid())
            outward = 0
            # Each of these eight faces contains the midpoint of its UV bounds.
            for face in s.Faces:
                u0, u1, v0, v1 = face.ParameterRange
                u, v = (u0 + u1) / 2, (v0 + v1) / 2
                p = face.valueAt(u, v)
                delta = face.normalAt(u, v) * 0.01
                self.assertTrue(s.isInside(p - delta, 1e-7, False))
                self.assertFalse(s.isInside(p + delta, 1e-7, False))
                outward += 1
            return [
                len(r.active.outputs),
                outward,
                s.Volume,
                s.BoundBox.XMin,
                s.BoundBox.XMax,
                [contains(s, -8, -2, z) for z in (3.99, 4.01)],
                contains(s, -8, 2, 6),
                contains(r.active.shapes[blind], 8, -2, 6),
            ]

        self.check(
            "M153",
            "Mirror an off-center blind socket and probe inside and outside every boundary normal.",
            lambda: d.plan_feature(
                "mirror", "Handed stop", dict(target=blind, plane="ABS.YZ", base="")
            ),
            inspect,
            [2, 8, 1512 - 12 * pi, -21, -3, [True, False], True, False],
            lambda: d.plan_feature("mirror", "Bad", dict(target=blind, plane="Missing", base="")),
            "A missing mirror plane left the original socket unchanged.",
        )
