from unittest import TestCase

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from assembly import actions
from core.frames import Frame
from core.model import Document
from ui.window import Window


class DeformPanels(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def open(self):
        self.w = Window(self.d)
        self.addCleanup(self.close)
        self.w.show()
        self.app.processEvents()

    def close(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def panel(self, kind, selected=""):
        self.w.select(selected)
        self.w.command(kind)
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        return self.w.editor

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_spring_preview_reset_reuse_and_cancel(self):
        self.d = d = Document()
        self.open()
        initial = d.state()
        task = self.panel("deform_component")
        self.assertEqual(d.state(), initial)
        self.assertEqual(len(self.w.scene_ids), 2)
        self.click(task.ok)
        first, second = d.active.poses
        nominal = d.model.owners[first]
        self.assertEqual(d.model.owners[second], nominal)
        self.assertEqual(len(self.w.scene_ids), 2)
        for item in self.w.scene_ids.values():
            length = 30 if item["path"] == first else 40
            self.assertAlmostEqual(
                item["shape"].optimalBoundingBox(False).ZLength, length, delta=1e-4
            )
        current = d.state()
        task = self.panel("deform_component", first)
        self.assertEqual(task.value("action"), "Set installed size")
        task.set_value("installed", "4 mm")
        self.assertFalse(task.ok.isEnabled())
        self.click(task.cancel)
        self.assertEqual(d.state(), current)
        task = self.panel("deform_component", first)
        task.set_value("action", "Reset size")
        self.click(task.ok)
        self.assertIs(d.model.at(first), d.model.parts[nominal])
        d.undo()
        self.assertEqual(d.state(), current)

    def fixture(self):
        self.d = d = Document()
        first = d.commit(actions.add_component(d, "Pin", frame=Frame((0.04, 0, 0))))
        second = d.commit(actions.add_component(d, "Reference", fixed=True))
        d.make_work_part(first)
        shaft = d.create("cylinder", "Shank", diameter=8, height=30)
        d.make_work_part(second)
        stock = d.create("block", "Stock", x=-15, y=-10, length=30, width=20, height=6)
        hole = d.create(
            "hole", "Hole", target=stock, plane=stock + ".Top", x=0, y=0, diameter=8, through=True
        )
        d.make_work_part("")
        self.open()
        return first, second, shaft, hole

    def test_fit_face_picks_edit_and_undo(self):
        first, second, shaft, hole = self.fixture()
        import Part

        d = self.d
        task = self.panel("fit_constraint")
        for cid, fid in [(first, shaft), (second, hole)]:
            shape = d.model.at(cid).shapes[fid]
            face = next(
                i for i, f in enumerate(shape.Faces, 1) if isinstance(f.Surface, Part.Cylinder)
            )
            self.w.select(f"{cid}@{fid}:Face{face}")
        self.assertEqual(task.value("local"), shaft + ".Axis")
        self.assertEqual(task.value("remote"), hole + ".Axis")
        self.click(task.ok)
        (mate,) = d.design["root"]["mates"]
        self.assertEqual(mate["kind"], "Fit")
        self.assertAlmostEqual(d.active.poses[first].o[0], 0)
        task = self.panel("fit_constraint", mate["id"])
        self.assertEqual(task.value("relation"), mate["id"])
        task.set_value("lock", True)
        self.click(task.ok)
        self.assertEqual(d.active.freedom[first], 1)
        d.undo()
        self.assertEqual(d.active.freedom[first], 2)

    def test_relation_filters_and_explicit_candidate(self):
        first, second, shaft, hole = self.fixture()
        d = self.d
        task = self.panel("relation_settings", first)
        task.set_value("reference", second)
        for kind in ("Fit", "Touch", "Align"):
            task.set_value("use_" + kind, False)
        self.assertEqual(len(task.matches), 1)
        task.set_value("linear", "0.01 mm")
        self.assertFalse(task.matches)
        task.set_value("linear", "0.1 mm")
        self.assertTrue(task.set_value("pair", "1"))
        self.assertIn("0.1 mm", task.feedback.text())
        self.assertFalse(d.design["root"]["mates"])
        self.click(task.ok)
        self.assertEqual(d.design["root"]["mates"][0]["kind"], "Coaxial")
        self.assertEqual(d.design["root"]["relation_search"]["kinds"], ["Coaxial"])
