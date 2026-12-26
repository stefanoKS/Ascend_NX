"""Repeat U18 overlap and member edits. Reopen the native file in a new process."""

# FreeCAD initializes the embedded interpreter namespace on first import.
import FreeCAD
import json
from pathlib import Path
import subprocess
import sys
import unittest

import Part
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from core.design import index, packed_shape
from core.model import Document
from tests.curve_inputs.test_composite_members import CompositeMembers, END, LEAD, TURN
from tests.selection_rules.test_sweep_regions import args
from verification.snapshot import fingerprint


class Overlap(CompositeMembers):
    def choose_rail(self):
        menu = self.press(TURN)
        self.assertEqual(len(menu.candidates), 3)
        rail = next(a for a, _ in menu.candidates if a.data() == self.rail + ":Edge2")
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(rail).center())
        self.pump()

    def capture(self):
        w, d = self.w, self.d
        base, axis = FreeCAD.Vector(10, 0, -5), FreeCAD.Vector(0, 1, 0)
        half = Part.makeCylinder(4, 6, base, axis, 180)
        other = half.copy()
        other.rotate(base, axis, 180)
        d.create("imported", "Seam", brep=packed_shape(half.fuse(other)))
        self.line("Fork", 10, 0, 16, 0)
        p = self.start("Connected")
        self.choose_rail()
        self.assertFalse(p.change)
        self.assertIn("Branch", w.prompt.text())
        self.click(p.cancel)
        self.assertEqual((d.state(), d.depth), self.before)
        w.select("")
        w.set_filter("edge")
        self.choose_rail()
        self.assertEqual(self.v.selected, self.rail + ":Edge2")
        p = self.open("composite")
        single = self.preview(p, 1, 6).Length
        menu, submenu, action = self.action(TURN, "replace_Feature")
        for _ in menu.actions():
            if menu.activeAction() is submenu.menuAction():
                break
            QTest.keyClick(menu, Qt.Key_Down)
        QTest.keyClick(menu, Qt.Key_Right)
        self.pump()
        self.assertTrue(submenu.isVisible())
        point = submenu.actionGeometry(action).center()
        QTest.mouseMove(submenu, point)
        QTest.mouseClick(submenu, Qt.LeftButton, pos=point)
        self.pump()
        whole = self.preview(p, 3, 20).Length
        self.press(END, mod=Qt.ShiftModifier)
        partial = self.preview(p, 2, 14).Length
        self.assertEqual(p.proposed["section_keys"], self.keys[:2])
        self.check_labels(p, 1, 2)
        self.click(w.intent.result)
        self.press(LEAD, mod=Qt.ShiftModifier)
        self.assertTrue(p.collector.show_result)
        self.preview(p, 2, 14)
        uid = p.change.uid
        self.click(p.ok)
        accepted = d.state(), d.depth
        self.assertEqual(d.depth, self.before[1] + 1)
        d.undo()
        self.assertEqual((d.state(), d.depth), self.before)
        d.redo()
        self.assertEqual((d.state(), d.depth), accepted)
        d.save(self.folder / "rail.FCStd")
        self.record = dict(rail=self.rail, feature=uid, accepted_args=args(d, uid),
                           lengths_mm=[single, whole, partial])


def reopen(folder):
    record = json.loads((folder / "rail.json").read_text(encoding="utf8"))
    d = Document.open(folder / "rail.FCStd")
    try:
        uid, rail = record["feature"], record["rail"]
        features = index(d.design[d.target]["features"])
        saved = features[uid]["args"]
        assert saved == record["accepted_args"] and saved["sections"] == [rail, rail]
        shape = d.active.shapes[uid]
        shape.check(True)
        assert shape.isValid() and len(shape.Edges) == 2 and abs(shape.Length - 14) < 1e-7
        initial = features[rail]["args"]["elements"]
        d.revise(rail, elements=[dict(initial[0], x=1), *initial[1:]])
        changed = d.active.shapes[uid]
        assert abs(changed.Length - 15) < 1e-7 and changed.isValid()
        before = d.state(), d.depth
        try:
            d.revise(rail, elements=[dict(initial[0], x=7), *initial[1:]])
        except ValueError as exc:
            assert "missing or ambiguous edge" in str(exc)
        else:
            raise AssertionError("Missing source witness accepted")
        assert before == (d.state(), d.depth)
        checks = dict(lengths_mm=record["lengths_mm"], reopened_mm=shape.Length,
                      revised_mm=changed.Length, unchanged_on_rejection=True,
                      section_keys=saved["section_keys"])
        result = dict(source_sha256=fingerprint(ROOT), checks=checks)
        (folder / "measurements.json").write_text(json.dumps(result, indent=2), encoding="utf8")
    finally:
        d.close()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    output = Path(sys.argv[1]).resolve()
    if sys.argv[2:] == ["--reopen"]:
        reopen(output)
    else:
        output.mkdir(parents=True)
        source = fingerprint(ROOT)
        case = Overlap("capture")
        case.folder = output
        if not unittest.TextTestRunner().run(unittest.TestSuite([case])).wasSuccessful():
            sys.exit(1)
        (output / "rail.json").write_text(json.dumps(case.record), encoding="utf8")
        subprocess.run([sys.executable, "-IB", "-X", "utf8", __file__, str(output), "--reopen"],
                       check=True)
        if source != fingerprint(ROOT):
            raise RuntimeError("Source changed while reopening the rail")
