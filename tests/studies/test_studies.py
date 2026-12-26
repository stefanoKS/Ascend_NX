"""T10 occurrence checks, native history and clearance exports."""

import csv
from math import dist, pi
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from assembly import actions
from assembly.kinematics import studies
from core.frames import Frame
from core.guide import guide
from core.model import Document
from core.organize import modify


class StudyChecks(unittest.TestCase):
    def fixture(self, doc):
        self.addCleanup(doc.close)
        return doc

    def test_nested_contacts_and_displaced_stop_penetration(self):
        doc = self.fixture(guide())
        paths = {name: p for p, name in studies.options(doc).items()}
        before = doc.state()
        settings = studies.draft(doc, "Fit", list(paths.values()), tolerance=5)
        study = studies.measure(doc, settings)
        self.assertEqual(before, doc.state())
        counts = study["result"]["counts"]
        self.assertEqual(
            counts,
            dict(total=10, excluded=0, tested=10, penetration=0, contact=4, clearance=6, below=2),
        )
        rows = study["result"]["rows"]
        a, b = paths["Pin-L"], paths["Pin-R"]
        self.assertEqual(doc.model.owners[a], doc.model.owners[b])
        pin = next(r for r in rows if (r["a"], r["b"]) == (a, b))
        self.assertAlmostEqual(pin["gap_mm"], 54)
        self.assertAlmostEqual(dist(*pin["points_mm"]), 54)
        self.assertEqual([round(p[0], 5) for p in pin["points_mm"]], [-27, 27])
        uid = doc.commit(studies.plan(doc, study))
        parent, _, right = paths["Stops-1 / Right"].rpartition("/")
        doc.make_work_part(parent)
        self.assertEqual(studies.status(doc, study), "Current")
        doc.commit(actions.fix(doc, right, False))
        goal = actions.displacement(doc.active.poses[right], (0, 80, 0), (0, 0, 0))
        doc.commit(actions.move(doc, right, goal))
        self.assertEqual(studies.status(doc, study), "Stale")
        doc.commit(studies.run(doc, uid))
        changed = studies.find(doc, uid)
        self.assertEqual(studies.status(doc, changed), "Current")
        clashes = [r for r in changed["result"]["rows"] if r["kind"] == "Penetration"]
        self.assertEqual(len(clashes), 1)
        self.assertAlmostEqual(clashes[0]["volume_mm3"], 3072 - 24 * pi)
        self.assertEqual(clashes[0]["gap_mm"], 0)
        self.assertEqual(doc.work, parent)
        self.assertNotIn("studies", doc.design[doc.target])
        doc.undo()
        self.assertEqual(studies.status(doc, studies.find(doc, uid)), "Stale")
        doc.undo()
        self.assertEqual(studies.status(doc, studies.find(doc, uid)), "Current")

    def test_native_study_rename_tolerance_suppression_reopen_and_delete(self):
        doc = self.fixture(guide())
        paths = list(studies.options(doc))
        settings = studies.draft(doc, "Fit", paths, excluded=[(paths[2], paths[1])])
        uid = doc.commit(studies.plan(doc, settings))
        self.assertEqual(studies.status(doc, studies.find(doc, uid)), "Not run")
        doc.commit(studies.run(doc, uid))
        original = studies.find(doc, uid)
        self.assertEqual(original["result"]["counts"]["tested"], 9)
        renamed = {**original, "name": "Assembly fit"}
        doc.commit(studies.plan(doc, renamed))
        self.assertEqual(studies.status(doc, renamed), "Current")
        self.assertEqual(studies.find(doc, uid)["result"], original["result"])
        with TemporaryDirectory() as folder:
            path = Path(folder, "Check.FCStd")
            doc.save(path)
            fresh = self.fixture(Document.open(path))
            self.assertEqual(studies.find(fresh, uid), renamed)
            self.assertEqual(studies.status(fresh, renamed), "Current")
            fresh.parameter("HeadHeight", "length", 5)
            self.assertEqual(studies.status(fresh, renamed), "Stale")
        doc.commit(studies.plan(doc, {**renamed, "tolerance": "8 mm"}))
        changed = studies.find(doc, uid)
        self.assertEqual(studies.status(doc, changed), "Stale")
        with self.assertRaisesRegex(ValueError, "Run"):
            studies.export_csv(doc, changed, "unused.csv")
        doc.undo()
        doc.commit(modify(doc, paths[1], hidden=True))
        self.assertEqual(studies.status(doc, renamed), "Current")
        self.assertIn(paths[1], studies.options(doc))
        doc.commit(modify(doc, paths[1], suppressed=True))
        self.assertEqual(studies.status(doc, renamed), "Stale")
        with self.assertRaisesRegex(ValueError, "suppressed"):
            studies.run(doc, uid)
        prior = doc.design
        doc.commit(studies.delete(doc, uid))
        self.assertFalse(studies.records(doc))
        del prior["root"]["studies"]
        self.assertEqual(doc.design, prior)
        doc.undo()
        self.assertEqual(studies.find(doc, uid), renamed)

    def test_inch_csv_exclusions_formula_text_and_failure_rollback(self):
        doc = self.fixture(Document("in"))
        first = doc.commit(actions.add_component(doc, "Box, A"))
        doc.make_work_part(first)
        doc.create("block", "Box", length=1, width=1, height=1)
        owner = doc.target
        doc.make_work_part("")
        second = doc.commit(actions.add_component(doc, "=Meter", owner, frame=Frame((12.7, 0, 0))))
        third = doc.commit(actions.add_component(doc, "Box C", owner, frame=Frame((50.8, 0, 0))))
        settings = studies.draft(
            doc, "Boxes", [first, second, third], tolerance="0.6 in", excluded=[(third, first)]
        )
        result = studies.measure(doc, settings)
        counts = result["result"]["counts"]
        self.assertEqual(
            counts,
            dict(total=3, tested=2, excluded=1, clearance=1, below=1, penetration=1, contact=0),
        )
        with TemporaryDirectory() as folder:
            path = studies.export_csv(doc, result, Path(folder, "Boxes"))
            with path.open(encoding="utf-8-sig", newline="") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 3)
            tested, skipped, gap = rows
            self.assertEqual(tested["First path"], "Box, A")
            self.assertEqual(tested["Second path"], "'=Meter")
            self.assertEqual(tested["Second ID"], second)
            self.assertAlmostEqual(float(tested["Overlap (in^3)"]), 0.5)
            self.assertEqual(skipped["Status"], "Excluded")
            self.assertEqual(skipped["Minimum gap (in)"], "")
            self.assertAlmostEqual(float(gap["Minimum gap (in)"]), 0.5)
            self.assertEqual(gap["Below tolerance"], "Yes")
            saved = path.read_bytes()
            with patch("assembly.kinematics.studies.os.replace", side_effect=PermissionError("locked")):
                with self.assertRaises(PermissionError):
                    studies.export_csv(doc, result, path)
            self.assertEqual(path.read_bytes(), saved)
            self.assertEqual(list(Path(folder).iterdir()), [path])

    def test_containment_overlapping_solids_and_an_excluded_pair(self):
        doc = self.fixture(Document())
        doc.create("block", "Outer", length=10, width=10, height=10)
        doc.create("block", "Same", length=10, width=10, height=10)
        child = doc.commit(actions.add_component(doc, "Inner", frame=Frame((3, 3, 3))))
        doc.make_work_part(child)
        doc.create("block", "Inside", length=2, width=2, height=2)
        result = studies.measure(doc, studies.draft(doc, "Check", ["", child]))
        pair = result["result"]["rows"][0]
        self.assertEqual(pair["kind"], "Penetration")
        self.assertAlmostEqual(pair["volume_mm3"], 8)
        skipped = studies.draft(doc, "Except", ["", child], excluded=[("", child)])
        with patch("assembly.kinematics.studies._compare", side_effect=AssertionError("Should skip")):
            self.assertEqual(studies.measure(doc, skipped)["result"]["counts"]["tested"], 0)

    def test_bad_inputs_stale_plan_and_canceled_measurement_are_atomic(self):
        doc = self.fixture(guide(False))
        paths = list(studies.options(doc))
        a, b, _ = paths
        initial = doc.state()
        for kwargs in [
            dict(paths=[a]),
            dict(paths=[a, a]),
            dict(paths=[a, b], tolerance=-1),
            dict(paths=[a, b], tolerance="1 deg"),
            dict(paths=[a, "missing"]),
            dict(paths=paths, excluded=[(a, b), (b, a)]),
        ]:
            with self.assertRaises(ValueError):
                studies.draft(doc, "Bad", **kwargs)
        valid = studies.draft(doc, "OK", paths)
        with self.assertRaisesRegex(ValueError, "canceled"):
            studies.measure(doc, valid, lambda i, n: i == 0)
        self.assertEqual(doc.state(), initial)
        stale = studies.plan(doc, valid)
        doc.parameter("HeadHeight", "length", 6)
        with self.assertRaisesRegex(ValueError, "Stale"):
            doc.commit(stale)
        self.assertEqual(studies.records(doc), [])
