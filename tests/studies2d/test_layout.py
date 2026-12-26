"""Filtered material allocation and the independent binary reference check."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
from core.model import Document
from core.units import Quantities
from studies2d.layout import optimize, settings, FLOOR
from studies2d.native import plan, prepare
from studies2d.mechanics import Mesh, Case
from studies2d.snapshot import snapshot


class MaterialLayout(unittest.TestCase):
    def test_fraction_compliance_and_protected_cells(self):
        mesh = Mesh(Case(60, 20, 2, nx=24, ny=8, fy=-20, start=0.25, end=0.75))
        spec = settings(
            mesh.case, dict(protected=[[11, 3], [11, 4]], fraction=0.45), Quantities("mm", {})
        )
        result = optimize(mesh, spec)
        self.assertAlmostEqual(result.densities.mean(), 0.45, 8)
        np.testing.assert_allclose(result.densities[spec.protected], 1.0)
        self.assertEqual(spec.protected.sum(), 14)
        self.assertLess(result.solution.compliance, result.history[0] * 0.8)
        uniform = (0.45 * 192 - 14) / (192 - 14)
        estimate = mesh.solve(np.where(spec.protected, 1.0, FLOOR + (1 - FLOOR) * uniform**3))
        self.assertAlmostEqual(estimate.compliance, result.history[0], 7)
        self.assertAlmostEqual(result.solution.compliance, min(result.history), 7)
        np.testing.assert_allclose(result.solution.reaction.sum(axis=0), [0, 20], atol=1e-7)
        np.testing.assert_allclose(
            result.densities.reshape(8, 24), result.densities.reshape(8, 24)[::-1], atol=1e-6
        )

    def test_snapshot_reanalysis_and_native_persistence(self):
        d = Document()
        self.addCleanup(d.close)
        base = d.create("block", "Plate", length=60, width=20, height=2)
        mode = "material_layout"
        args = dict(source=base, fy=-20)
        prepared = prepare(d.active, d.result.quantities, mode, args)
        mesh = Mesh(prepared.case)
        design = optimize(mesh, prepared.layout)
        body, check = snapshot(mesh, prepared, design)
        body.check(True)
        nretained = np.count_nonzero(design.densities >= 0.35)
        self.assertAlmostEqual(body.Volume, nretained * mesh.dx * mesh.dy * 2, 6)
        self.assertLess(body.Volume, 2400)
        self.assertGreater(body.optimalBoundingBox(False).YMin, 20)
        np.testing.assert_allclose(check.reaction.sum(axis=0), [0, 20], atol=1e-7)
        self.assertNotAlmostEqual(check.compliance, design.solution.compliance)
        before = d.state(), d.depth
        preview = plan(d, mode, "Concept", args, reference=body)
        self.assertEqual((d.state(), d.depth), before)
        d.commit(preview)
        self.assertEqual(set(d.active.outputs) - {base}, {d.design["root"]["features"][-1]["id"]})
        self.assertEqual(len(d.model.products(d.design)["root"]["bodies"]), 1)
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
        d.redo()
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Layout.FCStd"
            d.save(path)
            copy = Document.open(path)
            self.addCleanup(copy.close)
            uid = copy.design["root"]["features"][-1]["id"]
            self.assertAlmostEqual(copy.active.shapes[uid].Volume, body.Volume, 5)
            self.assertEqual(copy.design["root"]["studies2d"][0]["name"], "Concept")
        disconnected = design.densities.copy()
        disconnected.reshape(8, 24)[:, 8:10] = 0
        with self.assertRaisesRegex(ValueError, "Disconnected"):
            snapshot(mesh, prepared, replace(design, densities=disconnected))

    def test_bad_volume_grid_filter_and_cutoff(self):
        q = Quantities("mm", {})
        c = Case(60, 20, 2, nx=24, ny=8)
        for args in [
            dict(fraction=0.05),
            dict(fraction=1),
            dict(protected=[[24, 0]]),
            dict(iterations=0),
            dict(filter_radius=1),
            dict(threshold=-1),
        ]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                settings(c, args, q)
        with self.assertRaises(ValueError):
            settings(replace(c, nx=70, ny=40), {}, q)
