"""Independent members for direct edits on mixed translated and native compounds."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtWidgets import QApplication

from core.design import index
from core.model import Document
from detailing.isolation import plan_isolation
from ui.window import Window
from verification.move_trials import fixture, measure


class Separate(unittest.TestCase):
    def test_mixed_stock_independence_and_native_group(self):
        d = fixture()
        self.addCleanup(d.close)
        source = d.design[d.target]["features"][-1]["id"]
        before = d.state()
        for label, values in (
            ("Input", dict(targets=[source, source])),
            ("Alone", dict(targets=[next(iter(d.active.outputs))])),
            ("Z" * 100, dict(targets=[source])),
        ):
            with self.assertRaises(ValueError):
                plan_isolation(d, label, separate=True, **values)
        result = plan_isolation(d, "Mixed", [source], False, separate=True, group_result=True)
        self.assertEqual(d.state(), before)
        d.commit(result)
        part = d.design[d.target]
        (group,) = part["groups"]
        self.assertEqual(group["name"], "Mixed")
        self.assertEqual(len(group["members"]), 6)
        self.assertEqual(len(d.active.outputs), 9)
        self.assertEqual(len(measure(d, "withpaths")), 9)
        records = index(part["features"])
        for i, f in enumerate(group["members"], 1):
            self.assertEqual(records[f]["name"], "Mixed " + str(i))
            self.assertEqual(d.active.parents[f], [])
        self.assertNotIn(source, d.active.outputs)
        d.undo()
        self.assertEqual(before, d.state())
        d.redo()
        d.parameter("Station", "length", "80 mm")
        self.assertEqual(len(measure(d, "withpaths")), 9)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Independent.FCStd"
            d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            self.assertEqual(fresh.state(), d.state())
            fresh.export_step(path.with_suffix(".step"), include_curves=True)
            again, _ = Document.from_step(path.with_suffix(".step"))
            self.addCleanup(again.close)
            self.assertEqual(len(measure(again, "withpaths")), 9)

    def test_reopen_step_separate_rename_and_edit_one_solid(self):
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Export.step"
            d = Document()
            self.addCleanup(d.close)
            source = d.create("block", "Small block", length=12, width=8, height=4)
            d.create(
                "move_body",
                "Tray",
                method="Distance",
                axis="ABS.X",
                distance=20,
                target=source,
                copy=True,
                count=3,
            )
            d.export_step(path)
            edited, _ = Document.from_step(path)
        w = Window(edited)
        w.show()
        app.processEvents()

        def close():
            w.cancel()
            w.doc.saved = w.doc.state()
            w.close()
            w.deleteLater()
            app.processEvents()

        self.addCleanup(close)
        source = next(k for k in edited.active.outputs if len(edited.active.shapes[k].Solids) == 3)
        initial = edited.state()
        w.select(source)
        w.search("separate bodies")
        p = w.editor
        self.assertEqual(p.value("targets"), [source])
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertIn("3 independent", p.feedback.text())
        p.cancel.click()
        self.assertEqual(initial, edited.state())
        w.select(source)
        w.search("separate bodies")
        p = w.editor
        p.name.setText("Inserts")
        p.ok.click()
        self.assertEqual(len(edited.active.outputs), 4)
        (group,) = edited.design[edited.target]["groups"]
        first, second, third = group["members"]
        w.select(second)
        w.command("rename")
        p = w.editor
        p.set_value("name", "Center insert")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.ok.click()
        w.select(second)
        w.command("move_face")
        p = w.editor
        p.set_value("target", second)
        p.set_value("face", "Top")
        p.set_value("distance", "Extra = 3 mm")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        moved = p.change.uid
        p.ok.click()
        self.assertEqual(
            index(edited.design[edited.target]["features"])[second]["name"], "Center insert"
        )
        for fid, height in ((first, 4), (moved, 7), (third, 4)):
            self.assertAlmostEqual(edited.active.shapes[fid].Volume, 12 * 8 * height)
        for _ in range(3):
            w.command("undo")
        self.assertEqual(initial, edited.state())
