"""Round trips of a planar cubic cap with an analytic circular opening."""

import json
from pathlib import Path
from math import pi
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import Part

from core.model import Document
from exchange._trims import affine_plane, repair
from verification.extract_trials import fixture, CASES, measure


class SplineTrims(unittest.TestCase):
    def setUp(self):
        self.d = fixture()
        self.addCleanup(self.d.close)
        self.sheet = next(
            self.d.active.shapes[k]
            for k in self.d.active.outputs
            if len(self.d.active.shapes[k].Faces) == 1
        )
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.path = Path(td.name) / "Perforated.step"

    def test_keep_parameter_curves_and_restore_writer_after_rejected_output(self):
        self.path.write_bytes(b"keep")
        with patch(
            "exchange.step.Import.export", side_effect=RuntimeError("unavailable")
        ):
            with self.assertRaises(ValueError):
                self.d.export_step(self.path, schema="AP242", units="in")
        self.assertEqual(self.path.read_bytes(), b"keep")
        self.sheet.exportStep(str(self.path))
        self.assertNotIn(b"PCURVE(", self.path.read_bytes())
        for schema, units, _ in CASES:
            self.d.export_step(self.path, schema=schema, units=units)
            self.assertIn(b"PCURVE(", self.path.read_bytes())
            read, report = Document.from_step(self.path)
            try:
                self.assertFalse(
                    any("Rebuilt missing" in msg for msg in report["warnings"])
                )
                self.assertEqual(len(measure(read)), 8)
            finally:
                read.close()
        self.sheet.exportStep(str(self.path))
        self.assertNotIn(b"PCURVE(", self.path.read_bytes())

    def test_missing_trims_reconstructed_on_isolated_cap_only(self):
        self.sheet.exportStep(str(self.path))
        read, report = Document.from_step(self.path)
        try:
            self.assertTrue(any("Rebuilt missing" in msg for msg in report["warnings"]))
            self.assertAlmostEqual(report["area_mm2"], 600 - 9 * pi, delta=1e-6)
            (uid,) = read.active.outputs
            sheet = read.active.shapes[uid]
            self.assertIsInstance(sheet.Faces[0].Surface, Part.BSplineSurface)
            self.assertIsNone(repair(sheet))
            read.export_step(self.path.with_stem("Recovered"))
        finally:
            read.close()
        self.assertIsNone(repair(Part.makeBox(1, 2, 3)))
        self.assertIsNone(repair(Part.makeCompound([self.sheet, Part.makeSphere(1)])))
        self.assertFalse(affine_plane(Part.makeSphere(1).Faces[0].Surface))
        spline = self.sheet.Faces[0].Surface
        changed = spline.getPole(2, 2)
        changed.z += 0.001
        spline.setPole(2, 2, changed)
        self.assertFalse(affine_plane(spline))

    def test_three_external_sheet_checks(self):
        path = Path(__file__).resolve().parents[2] / "docs/evidence/nx2406-extract.json"
        rows = json.loads(path.read_text(encoding="utf8"))["results"]
        for row, (protocol, unit, kind) in zip(rows, CASES, strict=True):
            self.assertEqual(row["native_files"], 1)
            self.assertNotEqual(row["input_sha256"], row["return_sha256"])
            self.assertEqual(row["case"], kind)
            self.assertFalse(row["sent"]["trim_recovery"])
            self.assertEqual(len(row["received"]["trim_recovery"]), 1)
            for key, schema in (("sent", protocol), ("received", "AP214")):
                detail = row[key]
                self.assertEqual((detail["schema"], detail["units"]), (schema, unit))
                self.assertEqual((detail["solids"], detail["items"]), (0, 3))
                by_face = {f["face"]: f for f in detail["comparisons"]}
                self.assertEqual(len(by_face), 8)
                self.assertLess(
                    max(r["area_error_mm2"] for r in by_face.values()), 1e-5
                )
                self.assertLess(
                    max(r["center_error_mm"] for r in by_face.values()), 1e-6
                )
                self.assertEqual(by_face["Drilled cap"]["loops"], 2)
                self.assertAlmostEqual(
                    by_face["Drilled cap"]["hole_length_mm"], 6 * pi, delta=1e-6
                )
                self.assertAlmostEqual(by_face["Fillet"]["radius_mm"], 2)
