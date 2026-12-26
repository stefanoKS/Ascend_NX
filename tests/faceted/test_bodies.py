"""Native faceted modeling, solid conversion and shared product export."""

from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from FreeCAD import Vector
import Part
import numpy as np

from core.design import component, feature, part, token
from core.frames import ABS
from core.model import Document
from core.units import Quantities
from faceted.fields import CAGE
from faceted.kernel import build
from faceted.repair import load_stl
from neutral_io import facets, stl, three_mf
from neutral_io.transfer import export, plan_conversion


class Bodies(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.q = Quantities("mm", {})
        self.local = ABS.offset((10, 20, -30), (0.4, 0.7, -0.6))
        self.shapes = {}

    def make(self, op, **kwargs):
        return build(op, kwargs, self.q, {"local": self.local}, self.shapes)

    def document(self):
        d = Document()
        self.addCleanup(d.close)
        return d

    def test_sampled_sphere_convergence_and_signed_operations(self):
        measured = {}
        for operation in ("Sphere", "Union", "Intersection", "Difference", "Torus"):
            with self.subTest(field=operation):
                shell, report = self.make("implicit_geometry", field=operation)
                self.assertEqual(len(shell.Faces), report["triangles"])
                self.assertTrue(shell.isClosed())
                self.assertFalse(shell.Solids)
                self.assertGreater(report["volume"], 0)
                measured[operation] = report["volume"]
        self.assertGreater(measured["Union"], measured["Sphere"])
        self.assertGreater(measured["Sphere"], measured["Difference"])
        self.assertGreater(measured["Difference"], measured["Intersection"])
        _, coarse = self.make("implicit_geometry", cells=8)
        shell, fine = self.make("implicit_geometry", cells=16, frame="local")
        expected = 4 * pi * 8**3 / 3
        self.assertGreater(fine["triangles"], coarse["triangles"])
        self.assertLess(fine["maximum"], 0.3 * coarse["maximum"])
        self.assertLess(abs(fine["volume"] - expected), 0.04 * expected)
        self.assertLess(dist(shell.BoundBox.Center, self.local.o), 1e-5)
        for args in (
            dict(extent=8),
            dict(cells=60),
            dict(field="Torus", secondary=12),
            dict(field="Intersection", separation=50),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.make("implicit_geometry", **args)

    def test_equation_part_units_named_length_and_grammar(self):
        self.q = Quantities("in", {"radial": ("length", "25.4 mm")})
        shell, report = self.make(
            "facet_equation", equation="x**2+y**2+z**2-radial**2", extent=2, cells=12
        )
        self.assertAlmostEqual(shell.BoundBox.XLength, 50.8, places=4)
        self.assertIn("field_peak", report)
        self.assertLess(report["maximum"], 2)
        for equation in (
            "__import__('os')",
            "x.__class__",
            "x[0]",
            "open('file')",
            "sin(x,y)",
            "1/(x-x)",
            "x**900",
            "x" * 300,
            "(x-y",
            "min(x,bad)",
        ):
            with self.subTest(equation=equation), self.assertRaises(ValueError):
                self.make("facet_equation", equation=equation)

    def test_generated_reference_conversion_history_and_exchange(self):
        d = self.document()
        with self.assertRaises(ValueError):
            d.create("facet_equation", "Unmarked mesh")
        uid = d.commit(d.plan_feature("facet_equation", "Ball", dict(cells=9), construction=True))
        self.assertIn(uid, d.active.facets)
        before = d.state()
        with self.assertRaises(ValueError):
            d.create("extract_geometry", "Unconverted reference", target=uid)
        with self.assertRaises(ValueError):
            export(d, self.folder / "Ball.igs", uid)
        with self.assertRaisesRegex(ValueError, "boundary"):
            d.revise(uid, extent=4)
        self.assertEqual(d.state(), before)
        converted = d.commit(plan_conversion(d, uid)[0])
        self.assertAlmostEqual(
            d.active.shapes[converted].Volume, d.active.facet_reports[uid]["volume"]
        )
        d.undo()
        self.assertEqual(d.state(), before)
        path = self.folder / "Ball.stl"
        export(d, path, uid, unit="in")
        _, info = stl.read(path, "in")
        self.assertEqual(info["triangles"], d.active.facet_reports[uid]["triangles"])
        self.assertAlmostEqual(info["volume_mm3"], d.active.facet_reports[uid]["volume"], places=3)
        path = self.folder / "Ball.FCStd"
        d.save(path)
        restored = Document.open(path)
        self.addCleanup(restored.close)
        self.assertIn(uid, restored.active.facets)
        restored.revise(uid, cells=11)
        self.assertGreater(restored.active.facet_reports[uid]["triangles"], info["triangles"])

    def test_generated_mesh_3mf_shared_definitions_and_placement(self):
        d = self.document()
        design = d.design
        uid = token("P")
        design[uid] = part("Field")
        design[uid]["features"] = [
            feature("implicit_geometry", "Implicit", dict(cells=9), construction=True)
        ]
        design["root"]["components"] = [
            component(uid, "First"),
            component(uid, "Second", self.local),
        ]
        d.commit(d.plan_design(design))
        path = self.folder / "Pair.3mf"
        info = export(d, path, "@display", unit="in")
        self.assertEqual(info["definitions"], 2)
        parts, roots, _ = three_mf.read(path)
        (a, _), (b, position) = parts[roots[0][0]].children
        self.assertEqual(a, b)
        self.assertLess(dist(position.o, self.local.o), 1e-7)
        self.assertLess(dist(position.z, self.local.z), 1e-7)
        self.assertEqual(len(parts[a].mesh[1]), info["triangles"])

    def test_lattice_exact_volume_clipping_and_limits(self):
        self.shapes["block"] = Part.makeBox(20, 20, 20)
        block, report = self.make("lattice", target="block", thickness=2)
        self.assertEqual((report["cells"], report["bars"]), (8, 27))
        self.assertAlmostEqual(block.Volume, 832)
        self.assertAlmostEqual(report["density"], 0.104)
        self.shapes["round"] = Part.makeCylinder(10, 20, Vector())
        curved, _ = self.make("lattice", target="round", thickness=2)
        self.assertTrue(curved.isClosed())
        self.assertFalse(curved.cut(self.shapes["round"]).Solids)
        self.assertTrue(any(isinstance(f.Surface, Part.Cylinder) for f in curved.Faces))
        for args in (dict(x_cells=5), dict(y_cells=0), dict(thickness=10)):
            with self.assertRaises(ValueError):
                self.make("lattice", target="block", **args)

    def test_cage_refinement_edit_and_invalid_rollback(self):
        d = self.document()
        uid = d.create("subdivision_shape", "Form")
        stats = d.active.facet_reports[uid]
        self.assertEqual((stats["quads"], stats["triangles"]), (24, 48))
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 1600)
        before = d.state()
        displaced = [*CAGE[:-1], [-11, 10, 9]]
        d.revise(uid, points=displaced, iterations=2)
        self.assertEqual(d.active.facet_reports[uid]["quads"], 96)
        self.assertTrue(d.active.shapes[uid].isClosed())
        updated = d.state()
        for args in (dict(points=CAGE[:-1]), dict(iterations=4), dict(points=[CAGE[0]] * 8)):
            with self.assertRaises(ValueError):
                d.revise(uid, **args)
        self.assertEqual(updated, d.state())
        d.undo()
        self.assertEqual(before, d.state())

    def test_weld_orient_fill_and_nonmanifold_diagnostic(self):
        p, t = facets.tessellate(Part.makeBox(4, 5, 6), 0.1, 0.35)
        triangles = p[t]

        def raw(data):
            return dict(triangles=data.tolist(), units="mm")

        damaged = triangles[:-2].copy()
        damaged[2] = damaged[2, ::-1]
        damaged[0, 0] += 0.000001
        damaged = np.concatenate([damaged, damaged[-1:]])
        shape, info = self.make("mesh_repair", raw_mesh=raw(damaged))
        self.assertEqual(
            (info["removed"], info["welded"], info["holes"], info["flipped"]), (1, 1, 1, 1)
        )
        self.assertAlmostEqual(shape.Volume, 120)
        self.assertLess(info["maximum"], 0.000002)
        for args, error in ((dict(fill_holes=False), "open loops"), (dict(max_gap=1), "span")):
            with self.assertRaisesRegex(ValueError, error):
                self.make("mesh_repair", raw_mesh=raw(damaged), **args)
        extra = triangles[:1].copy()
        extra[0, 2] = [10, 11, 12]
        with self.assertRaisesRegex(ValueError, "nonmanifold"):
            self.make("mesh_repair", raw_mesh=raw(np.concatenate([triangles, extra])))

    def test_stl_embedded_repair_source_survives_file_deletion(self):
        path = self.folder / "Input.stl"
        mesh = facets.tessellate(Part.makeBox(25.4, 12.7, 6.35), 0.1, 0.35)
        stl.write(path, mesh, "in")
        with self.assertRaisesRegex(ValueError, "unit"):
            load_stl(path, "")
        d = self.document()
        uid = d.create("mesh_repair", "Scanned body", raw_mesh=load_stl(path, "in"))
        path.unlink()
        saved = self.folder / "Repair.FCStd"
        d.save(saved)
        opened = Document.open(saved)
        self.addCleanup(opened.close)
        self.assertAlmostEqual(opened.active.shapes[uid].Volume, 25.4 * 12.7 * 6.35)
        opened.revise(uid, weld=".001 mm")
        self.assertEqual(opened.active.facet_reports[uid]["faces"], 6)
