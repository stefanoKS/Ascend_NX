"""Recheck the shipped STEP against the editable model and the recorded NX measurements."""

import json
from pathlib import Path
import unittest

from verification.machine_trials import SERIES, STAGE, build, check, measure_stack

ROOT = Path(__file__).resolve().parents[2]


class MechanicalTrials(unittest.TestCase):
    def results(self, cases, name=None):
        path = ROOT / "docs" / "evidence" / f"nx2406-{name or cases[0][-1]}.json"
        rows = json.loads(path.read_text(encoding="utf8"))["results"]
        self.assertEqual(len(rows), len(cases))
        for row, (protocol, unit, kind) in zip(rows, cases, strict=True):
            sent, back = row["sent"], row["received"]
            self.assertEqual((sent["schema"], sent["units"], row["case"]), (protocol, unit, kind))
            self.assertEqual((back["schema"], back["units"]), ("AP214", unit))
            self.assertNotEqual(row["input_sha256"], row["return_sha256"])
            self.assertAlmostEqual(sent["volume_mm3"], back["volume_mm3"], delta=1e-4)
            yield sent, back

    def test_shipped_stage_and_all_recorded_occurrences(self):
        source = build("stage")
        self.addCleanup(source.close)
        shipped = check(ROOT / "examples" / "LinearStage.step", "AP214", "mm", "stage", source)
        for pair in self.results(STAGE):
            for entry in pair:
                self.assertEqual(
                    (entry["definitions"], entry["occurrences"], entry["solids"]), (6, 7, 8)
                )
                self.assertAlmostEqual(entry["volume_mm3"], shipped["volume_mm3"], delta=1e-4)
                comp = entry["comparisons"]
                self.assertLess(comp["max_translation_error_mm"], 1e-5)
                self.assertLess(comp["max_axis_vector_error"], 1e-7)
                self.assertEqual(len(comp["solids"]), 8)
                for solid in comp["solids"]:
                    self.assertLess(solid["symmetric_difference_mm3"], 1e-4)

    def test_stack_shapes_after_nx_split_into_three_items(self):
        source = build("series")
        self.addCleanup(source.close)
        measured = measure_stack(source)
        for sent, back in self.results(SERIES):
            self.assertEqual((sent["items"], back["items"]), (1, 3))
            for entry in (sent, back):
                self.assertEqual(
                    (entry["definitions"], entry["occurrences"], entry["solids"]), (1, 0, 3)
                )
                for record, ref in zip(entry["comparisons"], measured, strict=True):
                    self.assertEqual(record["body"], ref["body"])
                    self.assertAlmostEqual(record["observed_mm3"], ref["expected_mm3"], delta=1e-4)
                    self.assertLess(record["symmetric_difference_mm3"], 1e-4)

    def test_mixed_index_set_shipped_step_and_six_returns(self):
        from hashlib import sha256
        from math import pi
        from verification.move_trials import MOVES

        path = ROOT / "examples" / "IndexSet.step"
        shipped = check(path, "AP242", "mm", "withpaths", None)
        record = json.loads((ROOT / "docs/evidence/nx2406-moves.json").read_text(encoding="utf8"))
        self.assertEqual(
            sha256(path.read_bytes()).hexdigest(), record["results"][0]["input_sha256"]
        )
        for (sent, back), (_, _, scope) in zip(self.results(MOVES, "moves"), MOVES, strict=True):
            with_arcs = scope == "withpaths"
            kinds = ["Solid", "Surface", "Arc"] if with_arcs else ["Solid", "Surface"]
            self.assertEqual((sent["items"], back["items"]), (4, 9) if with_arcs else (3, 6))
            for entry in (sent, back):
                self.assertEqual(
                    (entry["definitions"], entry["occurrences"], entry["solids"]), (1, 0, 3)
                )
                self.assertAlmostEqual(entry["volume_mm3"], shipped["volume_mm3"], delta=1e-4)
                self.assertEqual(
                    [(x["station"], x["kind"]) for x in entry["comparisons"]],
                    [(i, k) for i in range(3) for k in kinds],
                )
                for x in entry["comparisons"]:
                    self.assertLess(x["center_error_mm"], 1e-5)
                    if x["kind"] == "Solid":
                        self.assertLess(x["symmetric_difference_mm3"], 1e-4)
                        self.assertAlmostEqual(x["volume_mm3"], 8 * (72 * 32 - 50 * pi), delta=1e-4)
                    else:
                        self.assertLess(x["max_vertex_error_mm"], 1e-5)
                        if x["kind"] == "Arc":
                            self.assertAlmostEqual(x["length_mm"], 8 * pi, delta=1e-6)
                        else:
                            self.assertAlmostEqual(x["area_mm2"], 1152, delta=1e-5)
