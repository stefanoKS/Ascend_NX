"""Finite medial sheets, varying offsets, control nets and sweep envelopes."""

from math import cos, pi, sin, sqrt
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part

from core.model import Document
from core.units import Quantities
from direct.seeds import face_seed
from modeling.curve.degree import bound
from modeling.kernel import build
from modeling.refine import report
from modeling.surface.surface_fit import fit_report
from modeling.surfaces import free_edges


def grid():
    return [[3 * i, 3 * j, 0.25 * (i * i + j * j)] for i in range(4) for j in range(4)]


class Advanced(unittest.TestCase):
    def setUp(self):
        self.q = Quantities("mm", {"Rise": ("length", "2 mm")})
        self.shapes = {"block": Part.makeBox(20, 15, 10)}
        self.patch = self.shapes["patch"] = self.make(
            "through_points", points=grid(), columns=4, poles=True
        )

    def make(self, op, **args):
        return build(op, args, self.q, {}, self.shapes)

    def test_midwall_uses_shared_footprint_and_thickness_from_first_face(self):
        middle = self.make("mid_surface", target="block")
        self.assertAlmostEqual(middle.Area, 300)
        self.assertAlmostEqual(middle.CenterOfMass.z, 5)
        self.shapes["other"] = Part.makeBox(20, 15, 10, Vector(10, 5, 14))
        pair = dict(target="block", base="other")
        mid = self.make("mid_surface", **pair)
        self.assertAlmostEqual(mid.Area, 100)
        self.assertAlmostEqual(mid.CenterOfMass.z, 12)
        changed = self.make("mid_surface", **pair, override_thickness=True, thickness="Rise")
        self.assertAlmostEqual(changed.CenterOfMass.z, 11)
        self.assertAlmostEqual(changed.Area, mid.Area)
        self.shapes["other"] = Part.makeBox(5, 5, 5, Vector(21, 0, 15))
        with self.assertRaisesRegex(ValueError, "shared|share"):
            self.make("mid_surface", **pair)
        with self.assertRaisesRegex(ValueError, "parallel"):
            self.make("mid_surface", target="block", face2="Right")

    def test_bisector_equal_normal_distances_and_cylindrical_seeds(self):
        bisector = self.make("bisector_surface", target="block")
        self.assertAlmostEqual(bisector.Area, 15 * 10 * sqrt(2))
        for p in [bisector.CenterOfMass] + [v.Point for v in bisector.Vertexes]:
            self.assertAlmostEqual(10 - p.z, 20 - p.x)
        tube = self.shapes["tube"] = Part.makeCylinder(6, 10).cut(Part.makeCylinder(4, 10))
        seeds = {
            f.Surface.Radius: face_seed(tube, f"Face{i}")
            for i, f in enumerate(tube.Faces, 1)
            if isinstance(f.Surface, Part.Cylinder)
        }
        pair = dict(target="tube", face=seeds[6], face2=seeds[4])
        for op in ("mid_surface", "bisector_surface"):
            middle = self.make(op, **pair)
            self.assertAlmostEqual(middle.Surface.Radius, 5)
            self.assertAlmostEqual(middle.Area, 100 * pi)
        modified = self.make("mid_surface", **pair, override_thickness=True, thickness=1)
        self.assertAlmostEqual(modified.Surface.Radius, 5.5)
        with self.assertRaisesRegex(ValueError, "axis"):
            self.make("mid_surface", **pair, override_thickness=True, thickness=12)

    def test_signed_quadratic_offset_preserves_all_wall_connections(self):
        source = self.shapes["block"]
        for face in ("Top", "Bottom", "Right"):
            for uv in ("U", "V"):
                result = self.make(
                    "variable_offset_face",
                    target="block",
                    face=face,
                    isoparameter=uv,
                    distance="Rise",
                    mid_distance=-1,
                    end_distance=3,
                )
                self.assertTrue(result.isClosed())
                self.assertEqual(len(result.Faces), len(source.Faces))
                self.assertEqual(free_edges(result), [])
                area = 150 if face == "Right" else 300
                self.assertAlmostEqual(result.Volume, 3000 + area * (2 - 4 + 3) / 6)
                self.assertEqual(sum(isinstance(f.Surface, Part.Plane) for f in result.Faces), 5)
        self.assertAlmostEqual(source.Volume, 3000)
        with self.assertRaisesRegex(ValueError, "cross a wall"):
            self.make("variable_offset_face", target="block", mid_distance=-12)
        with self.assertRaisesRegex(ValueError, "nonzero"):
            self.make(
                "variable_offset_face", target="block", distance=0, mid_distance=0, end_distance=0
            )

    def test_both_offset_laws_follow_oriented_normals(self):
        for uv, face in (("U", self.patch), ("V", self.patch.reversed())):
            self.shapes["source"] = face
            result = self.make(
                "variable_offset_surface",
                target="source",
                isoparameter=uv,
                distance=-1,
                mid_distance="Rise",
                end_distance=1,
                tolerance=".002 mm",
            )
            for i in range(17):
                t = i / 16
                u, v = (t, 0.35) if uv == "U" else (0.35, t)
                n = face.normalAt(u, v)
                expected = -1 + 10 * t - 8 * t * t
                self.assertLess(
                    (result.valueAt(u, v) - face.valueAt(u, v) - n * expected).Length, 0.002
                )
                self.assertGreater(result.normalAt(u, v).dot(n), 0)

    def test_fit_measures_grid_residual_and_rejects_underfit(self):
        data = grid()
        args = dict(columns=4, points=data, tolerance=".001 mm")
        fit = self.make("fit_surface", **args)
        for i, p in enumerate(data):
            self.assertLess((fit.valueAt((i // 4) / 3, (i % 4) / 3) - Vector(*p)).Length, 1e-8)
        info = fit_report(args, self.q, {}, fit)
        self.assertIn("16 stations", info)
        self.assertIn("RMS", info)
        data[5][2] += 1
        with self.assertRaisesRegex(ValueError, "Maximum point error"):
            self.make("fit_surface", **args)
        data.pop()
        with self.assertRaisesRegex(ValueError, "rectangular"):
            self.make("fit_surface", **args)

    def test_control_weights_and_interior_regularization_hold_boundaries(self):
        before = self.patch.Surface
        stiffness = self.make("change_stiffness", target="patch", stiffness=2)
        self.assertAlmostEqual(stiffness.Surface.getWeight(2, 2), 2)
        self.assertAlmostEqual(before.getWeight(2, 2), 1)
        smooth = self.make("regularize_poles", target="patch", strength=0.85, tolerance=".03 mm")
        self.assertLessEqual(bound(before, smooth.Surface), 0.03000001)
        self.assertIn("error bound", report("regularize_poles", self.patch, smooth))

        def roughness(s):
            return sum(
                (
                    s.getPole(i, j) * 4
                    - s.getPole(i + 1, j)
                    - s.getPole(i - 1, j)
                    - s.getPole(i, j + 1)
                    - s.getPole(i, j - 1)
                ).Length
                ** 2
                for i in (2, 3)
                for j in (2, 3)
            )

        self.assertLess(roughness(smooth.Surface), roughness(before))
        for sheet in (stiffness, smooth):
            for u, v in ((0, 0.3), (0.7, 0), (1, 0.8), (0.5, 1)):
                self.assertLess((sheet.valueAt(u, v) - before.value(u, v)).Length, 1e-8)
            self.assertGreater((sheet.valueAt(0.3, 0.3) - before.value(0.3, 0.3)).Length, 0.001)
        with self.assertRaises(ValueError):
            self.make("change_stiffness", target="patch", row=1)

    def test_refit_reduces_poles_with_proven_bound(self):
        result = self.make("refit_face", target="patch", tolerance=".00001 mm")
        self.assertEqual((result.Surface.NbUPoles, result.Surface.NbVPoles), (3, 3))
        self.assertLess(bound(self.patch.Surface, result.Surface), 1e-8)
        self.assertIn("3 × 3 poles", report("refit_face", self.patch, result))
        with self.assertRaisesRegex(ValueError, "reduce"):
            self.make("refit_face", target="patch", u_poles=4, v_poles=4)
        with self.assertRaisesRegex(ValueError, "error bound"):
            self.make("refit_face", target="patch", u_poles=2, v_poles=2, tolerance=".1 mm")

    def test_surface_enlargement_retains_original_locus_and_physical_lengths(self):
        result = self.make(
            "enlarge_surface", target="patch", u_before=2, u_after=3, v_before=1, v_after=6
        )
        s = result.Surface
        for i in range(11):
            for j in range(11):
                u, v = i / 10, j / 10
                self.assertLess((s.value(u, v) - self.patch.valueAt(u, v)).Length, 1e-7)
        lo, hi, bot, top = result.ParameterRange
        self.assertAlmostEqual(s.vIso(0.5).length(lo, 0), 2)
        self.assertAlmostEqual(s.vIso(0.5).length(1, hi), 3)
        self.assertAlmostEqual(s.uIso(0.5).length(bot, 0), 1)
        self.assertAlmostEqual(s.uIso(0.5).length(1, top), 6)
        self.shapes["tray"] = Part.makePlane(10, 20).cut(Part.makeCylinder(2, 10, Vector(4, 5, -3)))
        with self.assertRaisesRegex(ValueError, "Untrim"):
            self.make("enlarge_surface", target="tray")
        restored = self.make("untrim_extend", target="tray")
        self.assertAlmostEqual(restored.Area, 375)
        self.assertEqual(len(restored.Wires), 1)
        self.shapes["round"] = Part.makeCylinder(4, 6).Faces[0]
        with self.assertRaisesRegex(ValueError, "full turn"):
            self.make("enlarge_surface", target="round")

    def test_styled_strip_matches_support_and_guide_while_influence_changes(self):
        self.shapes["rail"] = Part.makeLine(Vector(18, 0, 5), Vector(18, 9, 6))
        args = dict(target="patch", edges=[["U max"]], guide="rail", continuity="G2")
        a = self.make("styled_sweep", **args, influence=1)
        b = self.make("styled_sweep", **args, influence=0.55)
        self.assertGreater((a.valueAt(0.5, 0.5) - b.valueAt(0.5, 0.5)).Length, 0.1)
        for strip in (a, b):
            for i in range(11):
                u = i / 10
                self.assertLess((strip.valueAt(u, 1) - Vector(18, 9 * u, 5 + u)).Length, 1e-7)
                self.assertLess((strip.valueAt(u, 0) - self.patch.valueAt(1, u)).Length, 1e-7)
                normal = self.patch.normalAt(1, u)
                self.assertAlmostEqual(normal.dot(strip.normalAt(u, 0)), 1)
                s, t = strip.Surface, self.patch.Surface
                self.assertAlmostEqual(
                    normal.dot(s.getDN(u, 0, 0, 2)) / s.getDN(u, 0, 0, 1).Length ** 2,
                    normal.dot(t.getDN(1, u, 2, 0)) / t.getDN(1, u, 1, 0).Length ** 2,
                )
        with self.assertRaisesRegex(ValueError, "positive"):
            self.make("styled_sweep", **args, influence=0)

    def test_section_crown_heights_and_order(self):
        self.shapes["bottom"] = Part.makeLine(Vector(), Vector(20, 0, 0))
        self.shapes["top"] = Part.makeLine(Vector(20, 10, 0), Vector(0, 10, 0))
        args = dict(section="bottom", second="top", height="Rise")
        with self.assertRaises(ValueError):
            self.make("section_surface", **args)
        result = self.make("section_surface", **args, reverse_second=True)
        for u in (0, 0.3, 0.6, 1):
            for v in (0, 0.25, 0.5, 1):
                expected = Vector(20 * u, 10 * v, 8 * v * (1 - v))
                self.assertLess((result.valueAt(u, v) - expected).Length, 1e-8)

    def test_variational_sweep_checks_three_rings_and_quadratic_volume(self):
        self.shapes["z"] = Part.makeLine(Vector(), Vector(0, 0, 30))
        self.shapes["bend"] = Part.makeCircle(30, Vector(), Vector(0, 0, 1), 0, 90)
        solid = self.make("variational_sweep", guide="z")
        # Radius is 4 + 9t - 10t². Integrate the disk areas along 30 mm.
        self.assertAlmostEqual(solid.Volume, 820 * pi, places=5)
        for guide in ("z", "bend"):
            sheet = self.make(
                "variational_sweep", guide=guide, output="Sheet", orientation="Frenet"
            )
            self.assertEqual(sheet.Solids, [])
            edge = self.shapes[guide]
            for t, r in ((0, 4), (0.5, 6), (1, 3)):
                u = edge.getParameterByLength(edge.Length * t)
                center = edge.valueAt(u)
                a = Vector(1, 0, 0) if guide == "z" else Vector(0, 0, 1)
                b = edge.tangentAt(u).cross(a)
                for i in range(8):
                    angle = i * pi / 4
                    vertex = Part.Vertex(center + (a * cos(angle) + b * sin(angle)) * r)
                    self.assertLess(sheet.distToShape(vertex)[0], 0.01)
        with self.assertRaisesRegex(ValueError, "bend radius"):
            self.make("variational_sweep", guide="bend", diameter=62)
        with self.assertRaisesRegex(ValueError, "collapse"):
            self.make(
                "variational_sweep", guide="z", diameter=10, mid_diameter=0.1, end_diameter=0.2
            )

    def test_translated_envelopes_for_box_sphere_and_axial_bore(self):
        self.shapes["diagonal"] = Part.makeLine(Vector(4, 6, 8), Vector(6, 9, 12))
        self.shapes["sphere"] = Part.makeSphere(3)
        self.shapes["tube"] = Part.makeCylinder(6, 10).cut(Part.makeCylinder(4, 10))
        self.shapes["axial"] = Part.makeLine(Vector(), Vector(0, 0, -4))
        for target, guide, volume in (
            ("block", "diagonal", 3000 + 15 * 10 * 2 + 20 * 10 * 3 + 20 * 15 * 4),
            ("sphere", "diagonal", pi * (36 + 9 * sqrt(29))),
            ("tube", "axial", pi * 20 * 14),
        ):
            result = self.make("swept_volume", target=target, guide=guide)
            self.assertTrue(result.isClosed())
            self.assertAlmostEqual(result.Volume, volume, places=6)
        with self.assertRaisesRegex(ValueError, "parallel"):
            self.make("swept_volume", target="tube", guide="diagonal")

    def test_preview_cancel_and_saved_regeneration_of_fitted_offset(self):
        d = Document()
        self.addCleanup(d.close)
        source = d.create(
            "fit_surface", "Measured grid", points=grid(), columns=4, tolerance=".01 mm"
        )
        before = d.state()
        plan = d.plan_feature("variable_offset_surface", "Clearance", dict(target=source))
        self.assertEqual(before, d.state())
        uid = d.commit(plan)
        d.undo()
        self.assertEqual(before, d.state())
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Skin.FCStd"
            d.save(path)
            loaded = Document.open(path)
            self.addCleanup(loaded.close)
            old = loaded.active.shapes[uid].valueAt(0.5, 0.5)
            loaded.revise(source, points=[[x, y, z + 2] for x, y, z in grid()])
            new = loaded.active.shapes[uid].valueAt(0.5, 0.5)
            self.assertLess((new - old - Vector(0, 0, 2)).Length, 1e-8)
            prior = loaded.depth, loaded.state()
            with self.assertRaisesRegex(ValueError, "Maximum point error"):
                loaded.revise(source, u_poles=2)
            self.assertEqual((loaded.depth, loaded.state()), prior)
