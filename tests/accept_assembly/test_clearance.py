"""Independently count and measure four translated copies of a rectangular slide."""

from csv import DictReader
from math import dist
from assembly import actions
from assembly.kinematics import studies as s
from core.frames import Frame
from verification.actions import record, roundtrip

from .trial import Trial


class Clearance(Trial):
    def test_slide_pairs(self):
        d = self.d
        first = self.stock("A")
        owner = d.model.owners[first]
        second = self.add("B", (12, 0, 0), owner)
        third = self.add("C", (21, 0, 0), owner)
        frame = self.add("Rack", (30, 0, 0))
        d.make_work_part(frame)
        last = frame + "/" + self.add("D", (6, 0, 0), owner)
        d.make_work_part("")
        selected = [first, second, third, last]

        def settings(name="Slide travel"):
            return s.draft(d, name, selected, tolerance="4 mm", excluded=[[first, last]])

        uid = self.check(
            "A069",
            "Select four slides, excluding the outermost pair, with a 4 mm tolerance.",
            lambda: s.plan(d, settings()),
            lambda r, k: [
                set(s.find(r, k)["paths"]) == set(selected),
                set(s.find(r, k)["excluded"][0]) == {first, last},
                s.find(r, k)["tolerance"],
                s.status(r, s.find(r, k)),
            ],
            [True, True, "4 mm", "Not run"],
            lambda: s.draft(d, "Bad", selected, excluded=[[first, first]]),
            "A self-pair was rejected before creating the study.",
        )

        def cases(r, k):
            saved = s.find(r, k)
            result = saved["result"]
            values = {}
            for row in result["rows"]:
                pair = " + ".join(sorted(result["labels"][row[p]] for p in ("a", "b")))
                if row["kind"] == "Excluded":
                    values[pair] = ["Excluded"]
                else:
                    self.assertAlmostEqual(dist(*row["points_mm"]), row["gap_mm"])
                    values[pair] = [row["kind"], row["gap_mm"], row["volume_mm3"], row["below"]]
            return values

        # Each 12 × 5 × 8 mm solid is translated along X without rotation.
        expected = {
            "A + B": ["Contact", 0, 0, False],
            "A + C": ["Clearance", 9, 0, False],
            "A + Rack / D": ["Excluded"],
            "B + C": ["Penetration", 0, 120, False],
            "B + Rack / D": ["Clearance", 12, 0, False],
            "C + Rack / D": ["Clearance", 3, 0, True],
        }
        self.check(
            "A071",
            "Measure slides covering X = [0,12], [12,24], [21,33], [36,48] mm.",
            lambda: s.run(d, uid),
            cases,
            expected,
            lambda: s.run(d, uid, lambda i, n: i < 3),
            "Cancel at the fourth pair discarded the partial result.",
            error="canceled",
        )
        self.check(
            "A070",
            "Rename Slide travel to Stroke without losing the measured pairs.",
            lambda: s.plan(
                d,
                s.draft(d, "Stroke", selected, tolerance="4 mm", excluded=[[first, last]], uid=uid),
            ),
            lambda r, k: [k == uid, s.find(r, k)["name"], s.status(r, s.find(r, k)), cases(r, k)],
            [True, "Stroke", "Current", expected],
            lambda: settings("slide TRAVEL"),
            "A case-insensitive duplicate study name was rejected.",
            error="already exists",
        )

        path = self.folder / "Stroke.csv"

        def inspect(r):
            study = s.find(r, uid)
            count = study["result"]["counts"]
            self.assertEqual(count["excluded"] + count["tested"], count["total"])
            self.assertEqual(
                count["tested"], sum(count[k] for k in ("contact", "clearance", "penetration"))
            )
            with s.export_csv(r, study, path).open(encoding="utf-8-sig", newline="") as stream:
                rows = list(DictReader(stream))
            self.assertEqual(len(rows), 6)
            exported = {}
            labels = dict(zip(selected, ["A", "B", "C", "Rack / D"]))
            for row in rows:
                self.assertEqual(row["Study"], "Stroke")
                self.assertEqual(row["Tolerance (mm)"], "4")
                for side in ("First", "Second"):
                    self.assertEqual(labels[row[side + " ID"]], row[side + " path"])
                pair = " + ".join(sorted([row["First path"], row["Second path"]]))
                if row["Status"] == "Excluded":
                    self.assertEqual(row["Overlap (mm^3)"] + row["Minimum gap (mm)"], "")
                    exported[pair] = ["Excluded"]
                else:
                    exported[pair] = [
                        row["Status"],
                        float(row["Minimum gap (mm)"]),
                        float(row["Overlap (mm^3)"]),
                        row["Below tolerance"] == "Yes",
                    ]
            return cases(r, uid), count, exported

        initial = d.state(), d.depth
        rows, counts, exported = inspect(d)
        self.assertEqual((d.state(), d.depth), initial)
        saved = path.read_bytes()
        d.commit(actions.move(d, frame, Frame((44, 0, 0))))
        self.assertEqual(s.status(d, s.find(d, uid)), "Stale")
        self.reject(lambda: s.export_csv(d, s.find(d, uid), path), "Run this study")
        self.assertEqual(path.read_bytes(), saved)
        d.undo()
        self.assertEqual((d.state(), d.depth), initial)
        self.assertEqual(s.status(d, s.find(d, uid)), "Current")
        self.reject(lambda: s.run(d, uid, lambda i, n: i < 2), "canceled")
        roundtrip(d, lambda r: self.assertEqual(inspect(r), (rows, counts, exported)))
        undo = "Report and export left history unchanged. Undoing the rack move restored Current status."
        persistence = (
            "Repeated all six pair checks and parsed the regenerated CSV after native reopen."
        )
        rejected = "Cancel kept the previous result. Moving the rack marked it stale."
        record(
            "A072",
            "Read both occurrence paths, witness separations and overlaps for a nested rack.",
            expected,
            rows,
            rejected,
            undo,
            persistence,
        )
        record(
            "A078",
            "Reconcile all six unordered pairs against the tested and excluded counts.",
            dict(total=6, tested=5, excluded=1, contact=1, penetration=1, clearance=3, below=1),
            counts,
            rejected,
            undo,
            persistence,
        )
        record(
            "A076",
            "Parse the CSV and match path IDs, units, excluded pair and 4 mm tolerance.",
            expected,
            exported,
            "Stale export was rejected without overwriting the previous CSV.",
            undo,
            persistence,
        )
