"""Exact regions, automatic midwalls, optional gap healing and controlled corner limits."""

from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.cad_values import bounds, center_of_mass
from core.design import packed_shape
from core.model import Document
from direct.seeds import face_seed
from exchange.step import read_step
from modeling.surfaces import free_edges


class Design(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def add(self, op, **values):
        return self.d.create(op, op + " " + str(self.d.depth), **values)

    def sheet(self, shape):
        return self.add("imported", brep=packed_shape(shape))

    def check(self, uid, area=None, edges=None):
        shape = self.d.active.shapes[uid]
        self.assertTrue(shape.isValid())
        shape.check(True)
        if area is not None:
            self.assertAlmostEqual(shape.Area, area, 5)
        if edges is not None:
            self.assertEqual(len(free_edges(shape)), edges)
        return shape

    def invalid(self, uid, **updates):
        before = self.d.state(), self.d.depth
        with self.assertRaises(ValueError):
            self.d.revise(uid, **updates)
        self.assertEqual((self.d.state(), self.d.depth), before)

    def test_combine_intersection_invalid_regions_and_associativity(self):
        a = self.sheet(Part.makePlane(10, 10))
        b = self.sheet(Part.makePlane(10, 10, Vector(5, 10, -5), Vector(1, 0, 0)))
        points = [[2, 5, 0], [5, 5, 2]]
        result = self.add("combine_sheets", tools=[a, b], regions=points)
        self.check(result, 100, 6)
        self.assertEqual(set(self.d.active.outputs), {result})
        self.invalid(result, regions=[[5, 5, 0]])
        self.invalid(result, regions=[[1, 1, 0], [2, 2, 0]])
        self.invalid(result, regions=[[1, 1, 0], [3, 3, 1]])
        self.invalid(result, action="All")
        self.invalid(result, tools=[a, a])
        self.d.revise(result, action="Discard", keep_inputs=True)
        reverse = self.check(result, 100, 6)
        self.assertAlmostEqual(bounds(reverse).XMin, 5)
        self.assertAlmostEqual(bounds(reverse).ZMax, 0)
        self.assertEqual(set(self.d.active.outputs), {a, b, result})
        self.d.undo()
        self.check(result, 100, 6)
        self.d.revise(a, brep=packed_shape(Part.makePlane(14, 10, Vector(-4, 0, 0))))
        self.check(result, 140, 6)
        self.invalid(
            b, brep=packed_shape(Part.makePlane(10, 10, Vector(6, 10, -5), Vector(1, 0, 0)))
        )
        self.assertEqual(set(self.d.active.parents[result]), {a, b})
        with TemporaryDirectory() as folder:
            native = Path(folder) / "Fold.FCStd"
            self.d.save(native)
            other = Document.open(native)
            self.addCleanup(other.close)
            self.assertAlmostEqual(other.active.shapes[result].Area, 140)
            path = native.with_suffix(".step")
            other.export_step(path)
            root, products, _ = read_step(path)
            self.assertAlmostEqual(
                sum(item["shape"].Area for item in products[root]["bodies"]), 140
            )
            other.revise(result, action="Discard")
            self.assertAlmostEqual(other.active.shapes[result].Area, 100)

    def test_coplanar_union_or_intersection_without_duplicate_area(self):
        a = self.sheet(Part.makePlane(10, 10))
        b = self.sheet(Part.makePlane(10, 10, Vector(4, 0, 0)))
        result = self.add("combine_sheets", tools=[a, b], action="All")
        self.assertEqual(len(self.check(result, 140).Faces), 3)
        self.d.revise(result, merge_faces=True)
        self.assertEqual(len(self.check(result, 140, 4).Faces), 1)
        self.d.revise(result, action="Keep", regions=[[8, 5, 0]])
        self.check(result, 60, 4)
        self.invalid(result, action="Discard")
        self.invalid(result, regions=[[20, 0, 0]])

    def test_trim_circular_projection_axis_and_multiple_cutters(self):
        source = self.sheet(Part.makePlane(10, 10))
        above = self.add("curve_circle", x=4, y=5, z=3, radius=2)
        disc = self.add("trim_sheet", target=source, tool=above, keep_point=[4, 5, 0])
        self.check(disc, 4 * pi, 1)
        self.invalid(disc, projection="On sheet")
        self.invalid(disc, projection="Along axis", axis="ABS.X")
        axis = self.d.add("axis", "Slope", mode="direction", first="ABS.O", direction=(1, 0, -3))
        self.d.revise(disc, projection="Along axis", axis=axis, retain_tool=True)
        s = self.check(disc, 4 * pi, 1)
        self.assertAlmostEqual(center_of_mass(s).x, 5)
        self.assertIn(above, self.d.active.outputs)
        self.d.revise(disc, action="Discard")
        self.check(disc, 100 - 4 * pi, 5)
        cuts = [self.add("curve_line", x=n, x2=n, y2=10, z2=0) for n in (3, 7)]
        part = self.add(
            "trim_sheet", target=source, tool=cuts[0], tools=cuts[1:], regions=[[5, 5, 0]]
        )
        self.check(part, 40, 4)
        self.invalid(part, regions=[[3, 5, 0]])
        self.invalid(part, action="Discard")
        self.d.revise(part, action="Discard", separate=True)
        self.check(part, 60, 8)
        self.d.revise(part, action="All", separate=False, keep_inputs=True)
        self.check(part, 100, 8)
        self.assertTrue(all(uid in self.d.active.outputs for uid in cuts))

    def test_sew_automatic_cube_gap_repair_and_diagnostics(self):
        faces = [self.sheet(f) for f in Part.makeBox(10, 10, 10).Faces]
        cube = self.add("sew", tools=faces, output="Automatic")
        self.assertAlmostEqual(self.check(cube, 600, 0).Volume, 1000)
        self.d.revise(cube, tools=faces[:-1])
        self.assertFalse(self.check(cube, 500, 4).Solids)
        self.invalid(cube, output="Solid")
        a = self.sheet(Part.makePlane(10, 10))
        b = self.sheet(Part.makePlane(10, 10, Vector(10.005, 0, 0)))
        seam = self.add("sew", tools=[a, b], tolerance=0.01, repair_gaps=True)
        self.check(seam, 200.05, 6)
        self.invalid(seam, tolerance=0.001)
        self.check(a, 100, 4)
        self.check(b, 100, 4)
        self.invalid(seam, output="Solid")

    def test_midwall_pair_automatic_fraction_and_face_offset(self):
        b = self.add("block", length=30, width=20, height=8)
        d = self.d
        d.parameter("Percent", "scalar", "25")
        mid = self.add("mid_surface", target=b, method="Automatic", ratio="Percent")
        self.assertIn(b, d.active.outputs)
        self.assertAlmostEqual(bounds(self.check(mid, 600)).ZMin, 6)
        d.revise(b, height=12)
        self.assertAlmostEqual(bounds(self.check(mid, 600)).ZMin, 9)
        d.revise(mid, method="Pair", override_thickness=True, thickness=4)
        self.assertAlmostEqual(bounds(self.check(mid, 600)).ZMin, 11)
        d.revise(mid, method="From face", reverse=True)
        self.assertAlmostEqual(bounds(self.check(mid, 600)).ZMin, 13)
        self.invalid(mid, ratio=0)
        self.invalid(mid, ratio=101)
        self.invalid(mid, method="Pair", face2="Right")
        self.invalid(mid, thickness=-1)
        # A stepped block has two allowed opposing footprints.
        shape = Part.makeBox(30, 20, 8).cut(Part.makeBox(6, 20, 4))
        stepped = self.sheet(shape)
        self.invalid(mid, target=stepped, method="Automatic", face="Top")

    def test_midwall_cylinder_direction_preserves_bore_sense(self):
        hollow = Part.makeCylinder(6, 10).cut(Part.makeCylinder(4, 10))
        source = self.sheet(hollow)
        s = self.check(source)
        for i, f in enumerate(s.Faces, 1):
            if not isinstance(f.Surface, Part.Cylinder):
                continue
            key = face_seed(s, "Face" + str(i))
            mid = self.add("mid_surface", target=source, face=key, method="Automatic")
            self.check(mid, 100 * pi, 2)
            self.d.revise(mid, method="From face", thickness=2)
            face = self.check(mid, 100 * pi, 2).Faces[0]
            self.assertAlmostEqual(face.Surface.Radius, 5)
            self.assertEqual(face.Orientation, f.Orientation)

    def test_corner_uncombined_one_sided_offset_and_signed_distance(self):
        a = self.sheet(Part.makePlane(8, 10))
        b = self.sheet(Part.makePlane(8, 10, Vector(10, 10, 2), Vector(1, 0, 0)))
        joint = self.add("trim_extend", target=a, tool=b, edges=[[8, 5, 0], [10, 5, 2]])
        self.assertEqual(len(self.check(joint, 200, 6).Shells), 1)
        self.invalid(joint, max_extension=1)
        self.d.revise(joint, combine=False)
        self.assertEqual(len(self.check(joint, 200, 6).Shells), 0)
        self.d.revise(joint, mode="Target only", limit_offset="1 mm")
        self.check(joint, 110, 4)
        self.assertIn(b, self.d.active.outputs)
        self.assertNotIn(a, self.d.active.outputs)
        self.d.revise(joint, mode="By distance", edges=[["U max"]], distance=-2)
        self.check(joint, 60, 4)
        self.invalid(joint, distance=-10)
        self.invalid(joint, distance=0)
        self.d.revise(joint, distance=2, keep_inputs=True)
        self.check(joint, 100, 4)
        self.assertIn(a, self.d.active.outputs)

    def test_corner_one_edge_already_at_plane_and_saved_explicit_inputs(self):
        a = self.sheet(Part.makePlane(10, 10))
        b = self.sheet(Part.makePlane(8, 10, Vector(10, 10, 2), Vector(1, 0, 0)))
        corner = self.add("trim_extend", target=a, tool=b, edges=[[10, 5, 0], [10, 5, 2]])
        self.check(corner, 200, 6)
        self.d.parameter("Bias", "scalar", "25")
        block = self.add("block", length=20, width=10, height=8)
        mid = self.add("mid_surface", target=block, method="Automatic", ratio="Bias")
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Walls.FCStd"
            self.d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            fresh.parameter("Bias", "scalar", "75")
            self.assertAlmostEqual(bounds(fresh.active.shapes[mid]).ZMin, 2)
            fresh.undo()
            self.assertAlmostEqual(bounds(fresh.active.shapes[mid]).ZMin, 6)
            self.assertAlmostEqual(fresh.active.shapes[corner].Area, 200)
            fresh.revise(corner, mode="Target only", limit_offset=-2)
            self.assertAlmostEqual(fresh.active.shapes[corner].Area, 80)

    def test_extension_seam_preservation_strip_and_plane_allowance(self):
        a = self.sheet(Part.makePlane(10, 10))
        args = dict(target=a, edges=[["U max"]])
        joined = self.add("extend_sheet", **args, distance=3)
        self.assertEqual(len(self.check(joined, 130, 6).Faces), 2)
        self.d.revise(joined, merge_faces=True)
        self.assertEqual(len(self.check(joined, 130, 4).Faces), 1)
        self.d.revise(joined, extension_output="Strip only")
        self.check(joined, 30, 4)
        self.assertIn(a, self.d.active.outputs)
        plane = self.d.add("plane", "End", mode="offset", plane="ABS.YZ", distance=13)
        self.d.revise(joined, end_plane=plane, limit_offset=2)
        self.check(joined, 50, 4)
        self.invalid(joined, limit_offset=-4)
        curved = self.add(
            "extend_surface",
            **args,
            distance=4,
            extension_mode="Tangent",
            extension_output="Strip only",
        )
        self.check(curved, 40, 4)

    def test_match_moving_side_join_and_gap_budget(self):
        a = self.sheet(Part.makePlane(10, 10))
        b = self.sheet(Part.makePlane(10, 10, Vector(12, 0, 0)))
        m = self.add("match_edge", target=a, tool=b, edges=[["U max"], ["U min"]], continuity="G2")
        self.check(m, 120, 4)
        self.invalid(m, limit_movement=True, max_extension=1)
        self.d.revise(m, swap=True)
        self.assertAlmostEqual(bounds(self.check(m, 120, 4)).XMin, 10, 5)
        self.assertIn(a, self.d.active.outputs)
        self.assertNotIn(b, self.d.active.outputs)
        self.d.revise(m, combine=True, limit_movement=True, max_extension=3)
        self.check(m, 220, 6)
        self.assertNotIn(a, self.d.active.outputs)
        self.assertNotIn(b, self.d.active.outputs)
        self.invalid(m, influence=0)
