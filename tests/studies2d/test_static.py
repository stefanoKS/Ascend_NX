"""Independent patch, equilibrium and convergence checks."""

from math import dist
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from FreeCAD import Vector
import Part

from core.model import Document
from core.design import packed_shape
from studies2d.mechanics import Case, Mesh
from studies2d.native import plan, prepare


class Equilibrium(unittest.TestCase):
    def test_constant_stress_patch_and_poisson_contraction(self):
        for fixed, loaded in [("Left", "Right"), ("Bottom", "Top")]:
            x = fixed == "Left"
            c = Case(
                100,
                10,
                2,
                nx=20,
                ny=4,
                fixture="Guided",
                fixed=fixed,
                loaded=loaded,
                fx=100 if x else 0,
                fy=0 if x else 100,
                young=200000,
                poisson=0.3,
            )
            mesh = Mesh(c)
            response = mesh.solve()
            sigma = 100 / (c.thickness * (c.h if x else c.w))
            strain = np.array([1, -c.poisson] if x else [-c.poisson, 1]) * sigma / c.young
            np.testing.assert_allclose(response.u, mesh.points * strain, atol=1e-12)
            expected = [sigma, 0, 0] if x else [0, sigma, 0]
            np.testing.assert_allclose(
                response.stress, np.tile(expected, (c.nx * c.ny, 1)), atol=1e-9
            )
            np.testing.assert_allclose(response.equivalent, sigma, atol=1e-9)
            self.assertAlmostEqual(
                response.compliance, 100 * sigma / c.young * (c.w if x else c.h), 10
            )
            np.testing.assert_allclose(response.reaction.sum(axis=0), [-c.fx, -c.fy], atol=1e-8)

    def test_partial_edge_load_consistent_moment_and_pin_reactions(self):
        c = Case(100, 30, 3, fx=240, fy=-76, fixture="Pin and roller", start=0.13, end=0.72)
        mesh = Mesh(c)
        r = mesh.solve()
        f = r.reaction[mesh.support]
        moment = c.w * c.fy - c.h * (0.13 + 0.72) / 2 * c.fx
        self.assertAlmostEqual(f[-1, 0], moment / c.h, 7)
        self.assertAlmostEqual(f[0, 1], -c.fy, 7)
        self.assertAlmostEqual(f[0, 0], -c.fx - f[-1, 0], 7)
        self.assertLess(abs(r.moment_residual), 1e-6)
        np.testing.assert_allclose(mesh.weights @ mesh.points[mesh.loaded], [100, 12.75])
        np.testing.assert_allclose(f[1:-1], 0)

    def test_cantilever_convergence(self):
        # A thin rectangular cantilever. Euler-Bernoulli excludes shear
        # deformation and does not exactly match the 2D end constraint.
        c = Case(100, 10, 1, nx=20, ny=2, young=200000, fy=-10)
        estimate = c.fy * c.w**3 / (3 * c.young * (c.thickness * c.h**3 / 12))
        m = Mesh(c)
        results = []
        for i in range(4):
            if i:
                m = m.refined()
            results.append(m.solve().loaded_u[1])
        differences = np.abs(np.diff(results))
        self.assertTrue(np.all(differences[1:] < differences[:-1]))
        self.assertLess(differences[-1] / abs(results[-1]), 0.007)
        self.assertLess(abs(results[-1] / estimate - 1), 0.01)
        self.assertGreater(abs(results[0] / estimate - 1), 0.08)

    def test_invalid_inputs(self):
        for changes in [
            dict(young=-3),
            dict(poisson=0.5),
            dict(loaded="Left"),
            dict(start=0.4, end=0.1),
            dict(fx=0, fy=0),
            dict(ny=1),
            dict(nx=100, ny=100),
            dict(fixture="Free"),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                Mesh(Case(50, 20, 4, **changes))


class NativeStudy(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_recipe_edits_reopen_undo_and_delete(self):
        d = self.d
        base = d.create("block", "Base", length=100, width=10, height=1)
        before = d.state(), d.depth
        args = dict(source=base, columns=20, rows=2, fy=-10, young=200000)
        draft = plan(d, "plane_stress", "Load A", args)
        self.assertEqual((d.state(), d.depth), before)
        d.commit(draft)
        self.assertEqual(set(d.active.outputs), {base})
        self.assertFalse(d.model.study_issues)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Case.FCStd"
            d.save(path)
            copy = Document.open(path)
            self.addCleanup(copy.close)
            saved = copy.design["root"]["studies2d"][0]
            self.assertEqual(saved["args"], args)
            result = prepare(copy.active, copy.result.quantities, saved["mode"], saved["args"])
            self.assertAlmostEqual(result.case.thickness, 1)
            self.assertAlmostEqual(Mesh(result.case).solve().loaded_u[1], -0.179054644, 8)
            copy.revise(base, height=2)
            updated = prepare(copy.active, copy.result.quantities, saved["mode"], saved["args"])
            self.assertAlmostEqual(Mesh(updated.case).solve().loaded_u[1], -0.179054644 / 2, 8)
            copy.commit(plan(copy, "plane_stress", "Load B", dict(args, fy=-20), original="Load A"))
            copy.commit(plan(copy, "plane_stress", "", None, original="Load B"))
            self.assertNotIn("studies2d", copy.design["root"])

    def test_selected_rotated_sheet_reject_perforation_and_stale(self):
        d = self.d
        p = Part.makePlane(42, 16, Vector(10, 12, 15))
        p.rotate(Vector(), Vector(1, 0, 0), 25)
        key = d.create("imported", "Panel", brep=packed_shape(p))
        args = dict(source=key, face="Unique Plane", thickness="0.1 in")
        d.commit(plan(d, "plane_stress", "Web", args))
        result = prepare(d.active, d.result.quantities, "plane_stress", args)
        self.assertAlmostEqual(result.case.thickness, 2.54)
        self.assertAlmostEqual(result.case.w, 42)
        self.assertAlmostEqual(result.case.h, 16)
        self.assertLess(dist(result.frame.x, (1, 0, 0)), 1e-7)
        perforated = Part.makeBox(42, 16, 2).cut(Part.makeCylinder(2, 2, Vector(14, 6, 0)))
        d.revise(key, brep=packed_shape(perforated))
        self.assertTrue(d.model.study_issues)
        before = d.state(), d.depth
        with self.assertRaises(ValueError):
            plan(d, "plane_stress", "Broken", dict(args, face="Top"))
        self.assertEqual((d.state(), d.depth), before)
