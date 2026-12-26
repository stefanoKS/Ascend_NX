"""B0 M023. Exact work-part mirrors on synthetic native fixtures."""

import os
from pathlib import Path
from uuid import uuid4

import Part

from core.cad_values import bounds, center_of_mass, point
from core.design import index
from core.frames import cross, dot
from core.model import Document
from modeling.detail.part_mirror_geometry import collection, pick
from modeling.detail.part_mirror_plan import plan_mirror
from tests.accept_curves.actions import NativeCase
from verification.actions import undo_redo


def reopen(case, doc, check):
    """Exercise the native host writer and full project reader in the isolated test profile."""
    path = Path(os.environ["FREECAD_USER_HOME"]) / ("mirror-" + uuid4().hex + ".FCStd")
    before = doc.state()
    try:
        doc.host.saveCopy(str(path))
        other = Document.open(path)
        try:
            case.assertEqual(before, other.state())
            check(other)
        finally:
            other.close()
    finally:
        path.unlink(missing_ok=True)
    case.assertEqual(before, doc.state())


class MirrorOptions(NativeCase):
    def rejected(self, action, reason):
        before = self.d.state(), self.d.depth
        with self.assertRaisesRegex(ValueError, reason):
            action()
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_planar_face_stable_edge_and_vertex(self):
        d = self.d
        b = self.new("block", x=8, length=6, width=3, height=2)
        shapes = d.active.shapes
        i = next(i for i, f in enumerate(shapes[b].Faces, 1) if f.normalAt(0, 0).z > .99)
        face = pick(shapes, f"{b}:Face{i}")
        edge = pick(shapes, b + ":Edge1")
        vertex = pick(shapes, b + ":Vertex1")
        args = collection([face, edge, vertex])
        m = self.new("mirror", method="Geometry", plane="ABS.YZ", **args)
        undo_redo(d, self.before)

        def check(doc):
            copied = doc.active.shapes[m].childShapes()
            self.assertEqual(len(copied), 3)
            self.assertAlmostEqual(copied[0].Area, 18)
            self.assertAlmostEqual(center_of_mass(copied[0]).x, -11)
            self.assertAlmostEqual(copied[1].Length, doc.active.shapes[b].Edges[0].Length)
            self.assertAlmostEqual(point(copied[2].Vertexes[0]).x, -vertex[2][0])

        check(d)
        reopen(self, d, check)
        self.rejected(lambda: d.revise(b, x=55), "Vertex|edge|Edge")
        self.rejected(lambda: d.revise(m, geometry=[face, face]), "once")
        self.change(m, **collection([face]))
        self.change(b, length=10)
        self.assertAlmostEqual(self.shape(m).Area, 30)
        self.assertAlmostEqual(center_of_mass(self.shape(m)).x, -13)

    def test_coordinate_system_methods_and_point_axis_plane(self):
        d = self.d
        ref = d.add("csys", "Local", offset=(4, 3, 2))
        m = self.new("mirror", method="Geometry", plane="ABS.YZ", **collection([
            [ref, "csys", ""], [ref + ".O", "point", ""], [ref + ".X", "axis", ""],
            [ref + ".XY", "plane", ""],
        ]))
        for mode, signs in (("XY", (-1, 1, -1)), ("YZ", (1, 1, 1)), ("ZX", (-1, -1, 1))):
            self.change(m, csys_method=mode)
            f = d.active.frames[m + ".CSYS"]
            self.assertEqual(f.o, (-4, 3, 2))
            self.assertEqual((f.x[0], f.y[1], f.z[2]), signs)
            self.assertAlmostEqual(dot(cross(f.x, f.y), f.z), 1)
        self.assertEqual(d.active.frames[m + ".Point2"].o, (-4, 3, 2))
        self.assertEqual(d.active.frames[m + ".Axis983"].z, (-1, 0, 0))
        self.assertEqual(d.active.frames[m + ".Datum4"].z, (0, 0, 1))
        self.assertEqual(len(d.active.decorations[m].Edges), 8)
        self.change(ref, offset=(7, 8, 9))
        reopen(self, d, lambda other: self.assertEqual(other.active.frames[m + ".CSYS"].o, (-7, 8, 9)))
        self.rejected(lambda: d.revise(m, csys_method="YX"), "two coordinate axes")

    def test_offset_reversed_midplane_and_points(self):
        d = self.d
        a = d.add("point", "Start", xyz=(3, 0, 0))
        b = d.add("point", "Up", xyz=(3, 1, 0))
        c = d.add("point", "Back", xyz=(3, 0, 1))
        block = self.new("block", x=7, length=4, width=3, height=2)
        m = self.new("mirror", method="Bodies", target=block, plane_method="Three points",
                     origin=a, start_ref=b, end_ref=c, offset="1 mm")
        self.assertAlmostEqual(center_of_mass(self.shape(m)).x, -1)
        self.change(m, reverse=True)
        self.assertAlmostEqual(center_of_mass(self.shape(m)).x, -5)
        self.assertEqual(d.active.frames[m + ".MirrorPlane"].o, (2, 0, 0))
        follow = self.new("mirror", method="Bodies", plane=m + ".MirrorPlane", target=block)
        self.assertAlmostEqual(center_of_mass(self.shape(follow)).x, -5)
        self.rejected(lambda: d.edit(c, xyz=(3, 2, 0)), "parallel|zero")
        self.change(m, plane_method="Midplane", plane="ABS.YZ", end_plane=block + ".Left", offset=0)
        self.assertAlmostEqual(center_of_mass(self.shape(m)).x, -2)
        self.rejected(lambda: d.revise(m, end_plane="ABS.XY"), "parallel")
        self.rejected(lambda: d.revise(m, end_plane="ABS.YZ"), "coincide")
        self.change(block, x=5)
        self.assertAlmostEqual(center_of_mass(self.shape(m)).x, -2)
        self.change(m, plane_method="Point and normal", origin="", x=1, y=0, z=0,
                    nx=1, ny=1, nz=0)
        self.assertAlmostEqual(center_of_mass(self.shape(m)).x, -.5)
        self.assertAlmostEqual(center_of_mass(self.shape(m)).y, -6)
        self.assertAlmostEqual(center_of_mass(self.shape(follow)).y, -6)
        self.rejected(lambda: d.revise(m, nx=0, ny=0), "zero")
        self.rejected(lambda: d.revise(m, nx="1 mm"), "nx")
        reopen(self, d, lambda other: self.assertAlmostEqual(other.active.shapes[m].Volume, 24))

    def test_separate_group_color_density_and_independent(self):
        d = self.d
        a = d.commit(d.plan_feature("block", "First", dict(x=6, length=2, width=3, height=4),
                                   color=[.2, .3, .5], density=7.85))
        b = self.new("block", x=18, length=4, width=3, height=4)
        args = dict(method="Bodies", target=a, targets=[b], separate=True, group_result=True,
                    inherit_color=True, inherit_material=True)
        before = d.state()
        proposed = plan_mirror(d, "Opposite", args)
        self.assertEqual(d.state(), before)
        uid = d.commit(proposed)
        undo_redo(d, before)
        group = d.design[d.target]["groups"][-1]
        self.assertEqual(group["members"][0], uid)
        self.assertEqual(len(group["members"]), 2)
        rec = index(d.design[d.target]["features"])[uid]
        self.assertEqual(rec["color"], [.2, .3, .5])
        self.assertEqual(rec["density"], 7.85)
        copy = d.commit(plan_mirror(d, "Fixed", dict(args, associative=False)))
        self.change(a, x=10)
        self.assertAlmostEqual(bounds(self.shape(uid)).XMax, -10)
        self.assertAlmostEqual(bounds(self.shape(copy)).XMax, -6)
        self.assertFalse(d.active.parents[copy])
        reopen(self, d, lambda other: self.assertAlmostEqual(bounds(other.active.shapes[copy]).XMax, -6))
        self.rejected(lambda: plan_mirror(d, "Invalid", dict(args, join="Unite")), "unjoined")

    def test_mixed_curve_and_sheet_detach(self):
        d = self.d
        line = self.line((4, 1, 0), (4, 2, 0))
        sheet = self.fixture(Part.makePlane(4, 5))
        items = [pick(d.active.shapes, line), pick(d.active.shapes, sheet)]
        args = dict(method="Geometry", **collection(items))
        m = self.new("mirror", **args)
        self.assertAlmostEqual(self.shape(m).Area, 20)
        self.assertAlmostEqual(self.shape(m).Length, 19)
        fixed = d.commit(plan_mirror(d, "Free", dict(args, associative=False, group_result=True)))
        self.assertEqual(len(d.design[d.target]["groups"][-1]["members"]), 2)
        self.change(line, x2=7)
        self.assertAlmostEqual(bounds(self.shape(m)).XMin, -7)
        self.assertAlmostEqual(bounds(self.shape(fixed)).XMin, -4)

    def test_helix_hand_and_pitch(self):
        d = self.d
        h = self.new("helix", pitch=3, turns=2, radius=4, left=False)
        m = self.new("mirror", method="Geometry", target=h, plane="ABS.YZ")
        def hand(s):
            edge = s.Edges[0]
            p = edge.valueAt(edge.FirstParameter)
            t = edge.tangentAt(edge.FirstParameter)
            return (p.x * t.y - p.y * t.x) * t.z
        self.assertLess(hand(self.shape(h)) * hand(self.shape(m)), 0)
        self.change(m, maintain_helix=True)
        self.assertGreater(hand(self.shape(h)) * hand(self.shape(m)), 0)
        self.change(h, pitch=4)
        self.assertAlmostEqual(bounds(self.shape(m)).ZLength, 8, places=5)
        reopen(self, d, lambda other: self.assertGreater(hand(other.active.shapes[m]), 0))

    @staticmethod
    def thread_sense(edge, x):
        sample = edge.valueAt(edge.FirstParameter)
        t = edge.tangentAt(edge.FirstParameter)
        return ((sample.x - x) * t.y - sample.y * t.x) * t.z

    def test_modeled_thread_helix_sense_and_full_volume(self):
        a = self.new("block", x=-40, y=-20, length=80, width=40, height=10)
        h = self.new("threaded_hole", target=a, x=-20, y=0, diameter=6,
                     length=3, thread_depth=.3, pitch=1, representation="Modeled")
        m = self.new("mirror", method="Features", target=h, maintain_thread=True)
        s = self.shape(m)
        self.assertAlmostEqual(s.Volume, 2 * self.shape(h).Volume - 32000, delta=.002)
        for x in (-20, 20):
            values = [self.thread_sense(e, x) for e in s.Edges if e.Length > 6
                      and abs(e.valueAt(e.FirstParameter).x - x) < 4]
            self.assertGreater(max(values), .1)
            self.assertGreater(min(values), -.01)
        self.change(m, maintain_thread=False)
        edges = [e for e in self.shape(m).Edges if e.Length > 6 and
                 abs(e.valueAt(e.FirstParameter).x - 20) < 4]
        self.assertLess(min(self.thread_sense(e, 20) for e in edges), -.1)

    def test_thread_symbol_and_reference_point(self):
        d = self.d
        a = self.new("block", x=-40, y=-20, length=80, width=40, height=10)
        h = self.new("threaded_hole", target=a, centers=[[-20, 0]], length=6, fastener="M6",
                     representation="Symbolic")
        ref = d.add("point", "Guide", xyz=(-18, 0, 5))
        m = self.new("mirror", method="Features", target=h, position=ref, reference_point=True)
        self.assertEqual(d.active.frames[m + ".Point1"].o, (18, 0, 5))
        self.assertEqual(len(d.active.decorations[m].Edges), 2)
        edge = d.active.decorations[m].Edges[0]
        normal = self.thread_sense(edge, 20)
        self.assertLess(normal, -0.1)
        self.change(m, maintain_thread=True)
        edge = d.active.decorations[m].Edges[0]
        self.assertGreater(self.thread_sense(edge, 20), 0.1)
        self.change(ref, xyz=(-19, 4, 5))
        self.assertEqual(d.active.frames[m + ".Point1"].o, (19, 4, 5))
        self.change(m, copy_threads=False)
        self.assertEqual(len(d.active.decorations[m].Edges), 1)
        self.assertAlmostEqual(self.shape(m).Volume, 2 * self.shape(h).Volume - 32000, places=5)
