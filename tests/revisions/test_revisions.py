"""Branch snapshots, exact assembly differences and guarded restores."""

import csv
from math import pi
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from assembly import actions
from core.frames import ABS, Frame
from core.model import Document
from core.organize import modify
from revisions import storage
from revisions.compare import compare, export


def fixture(d):
    a = d.commit(actions.add_component(d, "Plate", frame=Frame((5, 0, 0))))
    d.make_work_part(a)
    d.parameter("Depth", "length", "4 mm")
    stock = d.create("block", "Stock", length=30, width=15, height=10)
    hole = d.create(
        "hole", "Hole", target=stock, x=5, y=6, diameter=4, through=False, depth="Depth"
    )
    d.make_work_part("")
    b = d.commit(actions.add_component(d, "Plate", d.model.owners[a], frame=Frame((45, 0, 0))))
    return a, b, hole


class Revisions(TestCase):
    def doc(self, units="mm"):
        d = Document(units)
        self.addCleanup(d.close)
        return d

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "History"
        self.work = Path(temp.name) / "Design.FCStd"
        self.d = self.doc()
        self.a, self.b, self.hole = fixture(self.d)
        self.d.save(self.work)

    def baseline(self):
        return storage.snapshot(self.d, self.folder, "A", "First trial")

    def read(self, entry):
        d = storage.document(entry)
        self.addCleanup(d.close)
        return d

    def test_snapshots_dirty_edits_two_branches_restore_undo_and_no_overwrite(self):
        d = self.d
        a = self.baseline()
        disk = self.work.read_bytes()
        d.parameter("Depth", "length", "7 mm")
        state = d.state(), d.depth, d.revision, d.path, d.saved
        b = storage.snapshot(d, self.folder, "B", "Deeper bore", parent=a)
        self.assertEqual((d.state(), d.depth, d.revision, d.path, d.saved), state)
        self.assertTrue(d.dirty)
        self.assertEqual(self.read(b).state(), d.state())
        change = storage.restore(d, a)
        self.assertEqual(d.state(), state[0])
        d.commit(change)
        self.assertEqual(d.state(), self.read(a).state())
        d.undo()
        self.assertEqual(d.state(), state[0])
        d.redo()
        d.commit(actions.move(d, self.a, Frame((15, 9, 0))))
        c = storage.snapshot(d, self.folder, "C", "Alternative placement", parent=a)
        log = storage.catalog(self.folder)
        self.assertFalse(log.issues)
        self.assertEqual(log.entries, (c, b, a))
        self.assertEqual(c.parent, b.parent)
        self.assertEqual(self.work.read_bytes(), disk)
        fresh = Document.open(self.work)
        self.addCleanup(fresh.close)
        fresh.commit(storage.restore(fresh, c))
        self.assertEqual(fresh.state(), d.state())
        self.assertEqual(self.work.read_bytes(), disk)

    def test_equal_volume_shifted_bores_placement_rotation_bom_and_csv(self):
        d = self.d
        old = self.read(self.baseline())
        self.assertFalse(compare(old, d).rows)
        d.make_work_part(self.a)
        d.revise(self.hole, x=15)
        d.make_work_part("")
        d.commit(actions.move(d, self.b, ABS.offset((45, 12, 0), (0, 0, pi / 2))))
        report = compare(old, d)
        holes = [r for r in report.rows if r.kind == "Geometry"]
        self.assertEqual({r.path for r in holes}, {self.a, self.b})
        for row in holes:
            self.assertAlmostEqual(row.added, 16 * pi)
            self.assertAlmostEqual(row.removed, 16 * pi)
        self.assertAlmostEqual(report.after.volume, report.before.volume)
        (move,) = [r for r in report.rows if r.kind == "Placement"]
        self.assertIn("12 mm", move.detail)
        self.assertIn("90°", move.detail)
        d.commit(modify(d, self.b, suppressed=True))
        report = compare(old, d, "=Former", "Edited")
        (bom,) = [r for r in report.rows if r.kind == "BOM"]
        self.assertEqual((bom.before, bom.after), ("2", "1"))
        self.assertTrue(any(r.kind == "Removed" and r.path == self.b for r in report.rows))
        self.assertTrue(any(r.kind == "Suppression" and r.path == self.b for r in report.rows))
        path = self.folder.parent / "Changes.csv"
        export(report, path)
        with path.open(encoding="utf-8-sig", newline="") as stream:
            table = list(csv.DictReader(stream))
        self.assertEqual(table[0]["Baseline"], "'=Former")
        self.assertAlmostEqual(
            float(next(r["Removed mm3"] for r in table if r["Category"] == "Geometry")), 16 * pi
        )
        with self.assertRaises(FileExistsError):
            export(report, path)

    def test_reparent_suppression_replacement_and_reuse(self):
        d = self.d
        entry = self.baseline()
        old = self.read(entry)
        nested = d.commit(actions.regroup(d, [self.a, self.b], "Nested"))
        report = compare(old, d)
        self.assertEqual(len([r for r in report.rows if r.kind == "Reparented"]), 2)
        self.assertFalse([r for r in report.rows if r.kind in ("Placement", "Geometry")])
        d.make_work_part(nested)
        d.commit(actions.make_unique(d, self.a, "Distinct"))
        self.assertTrue(any(r.kind == "Replacement" for r in compare(old, d).rows))
        with self.assertRaisesRegex(ValueError, "root"):
            storage.restore(d, entry)
        d.make_work_part("")
        new = self.doc()
        oldstate = new.state()
        with self.assertRaisesRegex(ValueError, "different project"):
            storage.restore(new, entry)
        reuse = storage.reuse(new, entry, offset=("100 mm", 0, 0))
        self.assertEqual(new.state(), oldstate)
        parent = new.commit(reuse)
        parts = [k for k in new.model.occurrences if k.startswith(parent + "/")]
        self.assertEqual(len(parts), 2)
        self.assertEqual(len({new.model.owners[k] for k in parts}), 1)
        self.assertAlmostEqual(new.model.world[parts[0]].o[0], 105)
        new.undo()
        self.assertEqual(new.state(), oldstate)
        new.commit(storage.restore(new, entry, other_project=True))
        self.assertEqual(new.state(), old.state())
        with self.assertRaisesRegex(ValueError, "units"):
            storage.restore(self.doc("in"), entry, other_project=True)

    def test_invalid_or_changed_data_never_replaces_working_inputs(self):
        d = self.d
        entry = self.baseline()
        unchanged = d.state(), d.depth
        with self.assertRaisesRegex(ValueError, "different revision title"):
            storage.snapshot(d, self.folder, "a")
        with self.assertRaises(ValueError):
            storage.snapshot(d, self.folder, "", "x" * 4001)
        with (
            patch.object(d, "save", side_effect=OSError("Disk full")),
            self.assertRaisesRegex(OSError, "Disk full"),
        ):
            storage.snapshot(d, self.folder, "Failed")
        self.assertEqual(len(list(self.folder.iterdir())), 1)
        data = bytearray(entry.path.read_bytes())
        data[40] ^= 1
        entry.path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, "contents changed"):
            storage.restore(d, entry)
        self.assertEqual((d.state(), d.depth), unchanged)
        header = entry.path.parent / "revision.json"
        header.write_text('{"title":"one","title":"other"}', encoding="utf-8")
        self.assertTrue(storage.catalog(self.folder).issues)
        with self.assertRaisesRegex(ValueError, "traversal"):
            storage.catalog(self.folder / ".." / "History")

    def test_changed_sheet_parameters_constraints_and_native_datum_restore(self):
        d = self.d
        axis = d.add("csys", "Custom origin")
        line = d.create(
            "sketch",
            "Edge",
            plane=axis + ".XY",
            elements=[dict(type="line", x=0, y=0, x2=12, y2=0)],
        )
        sheet = d.create(
            "extrude", "Guard", section=line, plane=axis + ".XY", output="Sheet", end=3
        )
        joint = d.commit(
            actions.constrain(
                d, "Distance", self.a, local="ABS.XY", remote="ABS.XY", distance="3 mm"
            )
        )
        initial = self.baseline()
        before = self.read(initial)
        d.revise(sheet, end=7)
        d.add("csys", "Second")
        d.commit(
            actions.constrain(
                d, "Distance", self.a, local="ABS.XY", remote="ABS.XY", distance="7 mm", uid=joint
            )
        )
        report = compare(before, d)
        self.assertAlmostEqual(report.after.sheets - report.before.sheets, 48)
        self.assertTrue(
            any(r.kind == "Constraint" and "3 mm → 7 mm" in r.detail for r in report.rows)
        )
        self.assertTrue(any(r.kind == "Datum" and r.name == "Second" for r in report.rows))
        self.assertTrue(any(r.kind == "Sheet" and "48 mm²" in r.detail for r in report.rows))
        self.assertFalse(any(r.kind == "Geometry" for r in report.rows))
        d.commit(storage.restore(d, initial))
        self.assertEqual(d.state(), before.state())
