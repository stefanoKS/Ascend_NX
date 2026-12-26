"""Check the two-stage measurements without a dependency on a local NX installation."""

import json
from math import dist, pi
from pathlib import Path
import unittest


class SeatEvidence(unittest.TestCase):
    def test_real_return_used_as_input_to_each_edit_and_second_transfer(self):
        folder = Path(__file__).resolve().parents[2] / "docs" / "evidence"

        def read(name):
            rows = json.loads(
                (folder / f"nx2406-{name}.json").read_text(encoding="utf8")
            )["results"]
            self.assertEqual(len(rows), 6)
            self.assertEqual(
                {(r["schema"], r["units"]) for r in rows},
                {(s, u) for s in ("AP203", "AP214", "AP242") for u in ("mm", "in")},
            )
            return {(r["schema"], r["units"]): r for r in rows}

        original = read("output")
        for case, result in read("seat").items():
            with self.subTest(case=case):
                self.assertEqual(
                    result["first_nx_sha256"], original[case]["return_sha256"]
                )
                hashes = {
                    result[name + "_sha256"] for name in ("first_nx", "input", "return")
                }
                self.assertEqual(len(hashes), 3)
                for value in hashes:
                    self.assertRegex(value, r"^[0-9a-f]{64}$")
                self.assertEqual(result["native_files"], 6)
                checks = result["checks"]
                self.assertEqual(checks["new_constraints"], 4)
                self.assertEqual(checks["freedom_after_seating"], [1, 1])
                self.assertEqual(len(checks["contact_areas_mm2"]), 2)
                for contact in checks["contact_areas_mm2"]:
                    self.assertAlmostEqual(contact, 39 * pi, delta=1e-5)
                for step, x, z in (
                    ("original", -35, 10),
                    ("moved", -40, 12),
                    ("reopened", -40, 12),
                    ("final", -43, 12),
                ):
                    left, right = checks[step + "_positions_mm"]
                    self.assertLess(dist(left, (x, 0, z)), 1e-6)
                    self.assertLess(dist(right, (35, 0, z)), 1e-6)
                self.assertEqual(checks["rejected_pitch_mm"], 4)
                plate = 12 * (7200 - 2 * pi * 5.1**2)
                self.assertAlmostEqual(checks["volume_mm3"], plate, delta=1e-4)
                for side in ("sent", "received"):
                    row = result[side]
                    self.assertEqual(
                        (row["definitions"], row["occurrences"], row["solids"]),
                        (6, 6, 5),
                    )
                    self.assertEqual(row["repeated_product_uses"], 2)
                    self.assertEqual(len(row["geometry"]), 5)
                    for solid in row["geometry"]:
                        self.assertLess(abs(solid["center_error_mm"]), 1e-6)
                        self.assertLess(abs(solid["symmetric_difference_mm3"]), 1e-5)
                self.assertAlmostEqual(
                    result["sent"]["volume_mm3"],
                    result["received"]["volume_mm3"],
                    delta=1e-4,
                )
