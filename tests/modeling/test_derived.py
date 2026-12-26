"""Associative curves, sheet repair and exact control-net manipulations."""

from math import pi, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.frames import ABS, Frame
from core.model import Document
from core.units import Quantities
from direct.seeds import face_seed
from modeling.kernel import build
from modeling.surfaces import free_edges


class DerivedChecks(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Gap": ("length", "2 mm")})
        self.frames = {}
        self.shapes = {}

    def make(self, key, op, **args):
        result = build(op, args, self.q, self.frames, self.shapes)
        self.assertTrue(result.isValid())
        self.shapes[key] = result
        return result

    def close(self, actual, expected):
        self.assertLess((actual - Vector(*expected)).Length, 1e-6)

    def test_parabola_hyperbola_and_weighted_conic(self):
        self.frames["oblique"] = base = ABS.offset((3, 4, 5), (0.2, 0.3, 0.4))
        parabola = self.make("p", "parabola", focal="2*Gap", plane="oblique")
        self.assertIsInstance(parabola.Curve, Part.Parabola)
        focus = Vector(*base.point((4, 0, 0)))
        for u in (-20, -3, 0, 12, 20):
            point = parabola.valueAt(u)
            x, y, z = base.local_point(tuple(point))
            self.assertAlmostEqual(y, u)
            self.assertAlmostEqual(z, 0)
            self.assertAlmostEqual((point - focus).Length, x + 4)
        for reverse in [True, False]:
            hyperbola = self.make("h", "hyperbola", major=3, minor=4, reverse=reverse)
            self.assertIsInstance(hyperbola.Curve, Part.Hyperbola)
            for u in (-1, -0.5, 0, 0.7, 1):
                point = hyperbola.valueAt(u)
                delta = (point - Vector(-5, 0, 0)).Length - (point - Vector(5, 0, 0)).Length
                self.assertAlmostEqual(delta, -6 if reverse else 6)
        # A rational quadratic with these poles and weight is a unit quarter circle.
        conic = self.make(
            "q", "conic", points=[[1, 0, 0], [1, 1, 0], [0, 1, 0]], weight=1 / sqrt(2)
        )
        self.assertAlmostEqual(conic.Length, pi / 2, places=6)
        self.close(conic.tangentAt(0), (0, 1, 0))
        self.close(conic.tangentAt(1), (-1, 0, 0))
        with self.assertRaisesRegex(ValueError, "unitless"):
            self.make("bad", "hyperbola", start="2 mm")
        with self.assertRaisesRegex(ValueError, "noncollinear"):
            self.make("bad", "conic", points=[[0, 0, 0], [1, 1, 1], [2, 2, 2]])
        with self.assertRaisesRegex(ValueError, "weight"):
            self.make("bad", "conic", weight=0)

    def test_tangent_arc_directed_length_and_stations(self):
        self.make("a", "curve_line", x2=10, z2=0)
        self.make("b", "curve_line", x=10, x2=10, y2=6, z2=0)
        arc = self.make("arc", "blend_curve", source="a", second="b", radius="Gap")
        self.assertAlmostEqual(arc.Curve.Radius, 2)
        self.assertAlmostEqual(arc.Length, pi)
        self.close(arc.firstVertex(True).Point, (8, 0, 0))
        self.close(arc.lastVertex(True).Point, (10, 2, 0))
        self.close(arc.tangentAt(arc.FirstParameter), (1, 0, 0))
        self.close(arc.tangentAt(arc.LastParameter), (0, 1, 0))
        changed = self.make("arc2", "arc_length", source="arc", length=2 * pi, reverse=True)
        self.close(changed.firstVertex(True).Point, (10, 2, 0))
        self.close(changed.lastVertex(True).Point, (6, 2, 0))
        self.make("path", "composite", sections=["a", "b"])
        point = self.make("p", "curve_point", source="path", parameter=0.25, reverse=True)
        self.close(point.Point, (10, 2, 0))
        with self.assertRaisesRegex(ValueError, "outside"):
            self.make("bad", "blend_curve", source="a", second="b", radius=7)
        with self.assertRaisesRegex(ValueError, "circumference"):
            self.make("bad", "arc_length", source="arc", length=13)
        with self.assertRaisesRegex(ValueError, "0 to 1"):
            self.make("bad", "curve_point", source="path", parameter=1.1)

    def test_fixed_and_moving_offsets_scale_and_mirror(self):
        self.frames["base"] = ABS.offset((3, 0, 0), (0, pi / 2, 0))
        self.make("a", "curve_line", x=5, x2=10, z2=0)
        scale = self.make("scale", "scale_curve", source="a", frame="base", factor=2)
        self.assertAlmostEqual(scale.Length, 10)
        self.close(scale.CenterOfMass, (12, 0, 0))
        shift = self.make("shift", "offset_3d", source="scale", frame="base", z="Gap")
        self.close(shift.CenterOfMass, (14, 0, 0))
        mirrored = self.make("mirror", "mirror_curve", source="shift", plane="base")
        self.close(mirrored.CenterOfMass, (-8, 0, 0))
        path = self.make("path", "studio_spline")
        offset = self.make("offset", "offset_3d", source="path", along_path=True, distance=-2)
        edge = offset.Edges[0]
        self.assertIsInstance(edge.Curve, Part.OffsetCurve)
        for i in range(11):
            u = path.FirstParameter + (path.LastParameter - path.FirstParameter) * i / 10
            delta = edge.valueAt(u) - path.valueAt(u)
            tangent = path.tangentAt(u)
            self.close(delta, Vector(0, 0, 1).cross(tangent).normalize() * -2)
        with self.assertRaisesRegex(ValueError, "parallel"):
            self.make("bad", "offset_3d", source="a", along_path=True, frame="base")
        with self.assertRaisesRegex(ValueError, "unitless"):
            self.make("bad", "scale_curve", source="a", factor="2 mm")
        self.make("circle", "curve_circle", radius=2)
        for distance in (2, 3):
            with self.assertRaisesRegex(ValueError, "collapses"):
                self.make("bad", "offset_3d", source="circle", along_path=True, distance=distance)

    def test_seeded_projection_iso_clipping_and_section_pitch(self):
        body = self.make("body", "cylinder", diameter=10, height=20)
        side = next(i for i, f in enumerate(body.Faces, 1) if isinstance(f.Surface, Part.Cylinder))
        seed = face_seed(body, f"Face{side}")
        self.make("line", "curve_line", x=9, y=0, z=2, x2=9, y2=0, z2=8)
        trace = self.make("trace", "project_curve", source="line", tool="body", face=seed)
        self.close(trace.CenterOfMass, (5, 0, 5))
        ring = self.make(
            "ring", "iso_curve", target="body", face=seed, isoparameter="V", parameter=0.25
        )
        self.assertAlmostEqual(ring.Length, 10 * pi)
        self.close(ring.CenterOfMass, (0, 0, 5))
        cuts = self.make("cuts", "section_curve", target="body", start=15, pitch=-5, count=3)
        self.assertEqual(sorted(round(w.CenterOfMass.z, 6) for w in cuts.Wires), [5, 10, 15])
        self.assertAlmostEqual(cuts.Length, 30 * pi)
        plate = Part.makePlane(10, 10)
        self.shapes["plate"] = plate.cut(Part.makeCylinder(2, 2, Vector(5, 5, -1)))
        iso = self.make("iso", "iso_curve", target="plate")
        self.assertAlmostEqual(iso.Length, 6)
        self.assertEqual(len(iso.Wires), 2)
        with self.assertRaisesRegex(ValueError, "Section 3"):
            self.make("bad", "section_curve", target="body", start=5, pitch=8, count=3)
        with self.assertRaisesRegex(ValueError, "face"):
            self.make("bad", "iso_curve", target="body")

    def test_support_ambiguity_and_edge_extraction(self):
        box = self.make("box", "block")
        edge = self.make("edge", "extract_edge", target="box", edges=[[20, 0, 10]])
        self.assertAlmostEqual(edge.Length, 120)
        with self.assertRaisesRegex(ValueError, "exactly one edge"):
            self.make("bad", "extract_edge", target="box", edges=[[0, 0, 10]])
        with self.assertRaisesRegex(ValueError, "share exactly"):
            self.make("bad", "extract_edge", target="box", face=["Top", "Bottom"])
        self.shapes["pair"] = Part.makeCompound([box, box.translated(Vector(200, 0, 0))])
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.make("bad", "extract_edge", target="pair", face=["Top", "Front"])
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.make("bad", "sheet_faces", target="box", face=["Missing"])

    def test_native_moving_support_edit_undo_and_reopen(self):
        d = Document()
        self.addCleanup(d.close)
        block = d.create("block", "Plate", length=20, width=10, height=6)
        edge = d.create("extract_edge", "Lip", target=block, face=["Top", "Front"])
        wall = d.create("sheet_faces", "Cap", target=block, face=["Top", "Right"])
        mirror = d.create("mirror_curve", "Other", source=edge, plane="ABS.XY")
        d.revise(block, height=12, length=30)
        self.close(d.active.shapes[edge].CenterOfMass, (15, 0, 12))
        self.assertAlmostEqual(d.active.shapes[wall].Area, 420)
        self.assertEqual(len(d.active.shapes[wall].Edges), 7)
        d.undo()
        self.close(d.active.shapes[mirror].CenterOfMass, (10, 0, -6))
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder, "Supports.FCStd")
            d.save(path)
            reopened = Document.open(path)
            self.addCleanup(reopened.close)
            self.assertEqual(reopened.active.parents[edge], [block])
            self.close(reopened.active.shapes[mirror].CenterOfMass, (15, 0, -12))
            self.assertAlmostEqual(reopened.active.shapes[wall].Area, 420)

    def test_open_shell_to_solid_and_selective_planar_repair(self):
        box = self.make("box", "block", length=20, width=10, height=12)
        sides = ["Bottom", "Front", "Back", "Left", "Right"]
        sheet = self.make("sheet", "sheet_faces", target="box", face=sides)
        self.assertEqual(len(free_edges(sheet)), 4)
        solid = self.make("solid", "patch_openings", target="sheet", output="Solid")
        self.assertEqual(len(free_edges(solid)), 0)
        self.assertEqual(len(solid.Solids), 1)
        self.assertAlmostEqual(solid.Volume, box.Volume)
        self.assertEqual(len(free_edges(sheet)), 4)
        plate = Part.makePlane(20, 10)
        for x in (5, 15):
            plate = plate.cut(Part.makeCylinder(2, 2, Vector(x, 5, -1)))
        self.shapes["plate"] = plate
        repair = self.make("one", "patch_openings", target="plate", edges=[[7, 5, 0]])
        self.assertAlmostEqual(repair.Area, 200 - 4 * pi)
        self.assertEqual(len(free_edges(repair)), 5)
        remaining = self.make("remaining", "patch_openings", target="one")
        self.assertAlmostEqual(remaining.Area, 200)
        self.assertEqual(len(free_edges(remaining)), 4)
        self.assertAlmostEqual(repair.distToShape(Part.Vertex(Vector(5, 5, 0)))[0], 0)
        self.assertAlmostEqual(repair.distToShape(Part.Vertex(Vector(15, 5, 0)))[0], 2)
        restored = self.make("all", "untrim", target="plate")
        self.assertAlmostEqual(restored.Area, 200)
        with self.assertRaisesRegex(ValueError, "opening"):
            self.make("bad", "patch_openings", target="plate", edges=[[5, 0, 0]])
        with self.assertRaisesRegex(ValueError, "Open shell"):
            self.make("bad", "patch_openings", target="plate", output="Solid")

    def test_tangent_extend_to_inclined_limit_and_merge(self):
        self.shapes["sheet"] = Part.makePlane(10, 10).reversed()
        self.frames["limit"] = Frame(
            (18, 0, 0), (1 / sqrt(2), -1 / sqrt(2), 0), (0, 0, -1), (1 / sqrt(2), 1 / sqrt(2), 0)
        )
        args = dict(target="sheet", edges=[[10, 5, 0]])
        basic = self.make("extended", "extend_sheet", distance="2*Gap", **args)
        self.assertAlmostEqual(basic.Area, 140)
        self.assertEqual(len(basic.Faces), 2)
        merged = self.make("merged", "delete_edge", target="extended")
        self.assertEqual(len(merged.Faces), 1)
        self.assertAlmostEqual(merged.Area, 140)
        with self.assertRaisesRegex(ValueError, "beyond"):
            self.make("bad", "extend_sheet", end_plane="limit", **args)
        self.frames["limit"] = Frame(
            (24, 0, 0), **{k: getattr(self.frames["limit"], k) for k in ("x", "y", "z")}
        )
        inclined = self.make("inclined", "extend_sheet", end_plane="limit", **args)
        self.assertAlmostEqual(inclined.Area, 190)
        for point in ((24, 0, 0), (14, 10, 0)):
            self.assertAlmostEqual(inclined.distToShape(Part.Vertex(Vector(*point)))[0], 0)
        with self.assertRaisesRegex(ValueError, "parallel"):
            self.make("bad", "extend_sheet", end_plane="ABS.XY", **args)
        with self.assertRaisesRegex(ValueError, "free boundary"):
            self.make("bad", "extend_sheet", target="extended", edges=[[10, 5, 0]])

    def test_bridge_surface_continuity_and_tangent_influence(self):
        self.shapes["a"] = Part.makePlane(10, 10)
        self.shapes["b"] = Part.makePlane(10, 10, Vector(20, 0, 2))
        args = dict(target="a", tool="b")
        direct = self.make("g0", "bridge_surface", continuity="G0", **args)
        self.assertAlmostEqual(direct.Area, 10 * sqrt(104))
        tangent = self.make("g1", "bridge_surface", **args)
        varied = self.make("varied", "bridge_surface", influence=0.5, **args)
        self.assertNotAlmostEqual(tangent.valueAt(0.5, 0.25).x, varied.valueAt(0.5, 0.25).x)
        picks = [[10, 5, 0], [20, 5, 2]]
        curved = self.make("g2", "bridge_surface", continuity="G2", edges=picks, **args)
        for u in (0, 0.2, 0.75, 1):
            self.close(curved.valueAt(u, 0), (10, 10 * u, 0))
            self.close(curved.valueAt(u, 1), (20, 10 * u, 2))
            for v in (0, 1):
                self.close(tangent.normalAt(u, v), (0, 0, 1))
                self.close(curved.normalAt(u, v), (0, 0, 1))
                self.assertAlmostEqual(curved.Surface.uIso(u).curvature(v), 0)
        with self.assertRaisesRegex(ValueError, "twist"):
            self.make("bad", "bridge_surface", reverse_second=True, **args)
        with self.assertRaisesRegex(ValueError, "influence"):
            self.make("bad", "bridge_surface", influence=10, **args)

    def test_surface_pole_swap_reversal_and_isoparameter(self):
        grid = [[10 * i, 10 * j, i * i + j] for i in range(3) for j in range(4)]
        original = self.make("grid", "through_points", points=grid, poles=True, columns=4)
        iso = self.make("iso", "iso_curve", target="grid", parameter=0.25)
        for i in range(11):
            vertex = Part.Vertex(original.valueAt(0.25, i / 10))
            self.assertLess(iso.distToShape(vertex)[0], 1e-6)
        moved = self.make("new", "surface_pole", target="grid", row=2, column=2, z="Gap")
        self.close(original.Surface.getPole(2, 2), (10, 10, 2))
        self.close(moved.Surface.getPole(2, 2), (10, 10, 4))
        # Tensor-product Bernstein weights at the center are 1/2 and 3/8.
        self.assertAlmostEqual(moved.valueAt(0.5, 0.5).z - original.valueAt(0.5, 0.5).z, 3 / 8)
        for action, (u, v) in {
            "Swap": (0.7, 0.2),
            "Reverse U": (0.8, 0.7),
            "Reverse V": (0.2, 0.3),
        }.items():
            edited = self.make("uv", "change_uv", target="grid", uv_action=action)
            self.close(edited.valueAt(u, v), original.valueAt(0.2, 0.7))
            self.close(edited.normalAt(u, v), original.normalAt(0.2, 0.7))
            self.assertAlmostEqual(edited.Area, original.Area, places=6)
        with self.assertRaisesRegex(ValueError, "row"):
            self.make("bad", "surface_pole", target="grid", row=4)
        self.shapes["trimmed"] = Part.makePlane(10, 10).cut(
            Part.makeCylinder(1, 2, Vector(5, 5, -1))
        )
        with self.assertRaisesRegex(ValueError, "Untrim"):
            self.make("bad", "surface_pole", target="trimmed")
