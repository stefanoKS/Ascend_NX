"""One viewport, including temporary nested sections, editable bends and stock."""

import unittest
from math import pi
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.model import Document
from exchange.scope import visible_items, products
from ui.window import Window
from ui.commands.applications.sheet_tasks import SheetTask


class SheetUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.show()
        self.app.processEvents()

    def finish(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(button, Qt.LeftButton)
        self.app.processEvents()

    def panel(self, command, **inputs):
        self.w.command(command)
        self.app.processEvents()
        task = self.w.editor
        self.assertIsInstance(task, SheetTask, self.w.prompt.text())
        for k, v in inputs.items():
            self.assertTrue(task.set_value(k, v), k)
        self.assertTrue(task.change, task.feedback.text())
        return task

    def accept(self, task):
        uid = task.change.uid
        self.click(task.ok)
        return uid

    def test_nested_section_bend_edit_and_developed_view(self):
        w, d = self.w, self.d
        self.accept(self.panel("sheet_preferences", thickness=2, radius=3))
        before = d.depth
        tab = self.panel("sheet_tab")
        self.click(tab.begin_section)
        self.click(w.editor.cancel)
        self.assertIs(tab, w.editor)
        self.click(tab.begin_section)
        w.editor.set_element("rectangle", x=0, y=0, width=80, height=40)
        self.click(w.editor.ok)
        self.assertIs(tab, w.editor)
        self.assertEqual(d.depth, before)
        self.assertEqual(tab.value("section"), tab.nested["id"])
        a = self.accept(tab)
        self.assertEqual(d.depth, before + 1)
        self.assertAlmostEqual(d.active.shapes[a].Volume, 6400)
        w.select(a)
        task = self.panel("sheet_flange")
        self.assertEqual(task.value("target"), a)
        i = next(
            i
            for i, e in enumerate(d.active.shapes[a].Edges, 1)
            if abs(e.CenterOfMass.y - 40) < 1e-6 and abs(e.Length - 80) < 1e-6
        )
        task.take(f"{a}:Edge{i}")
        self.assertEqual(task.value("edge"), "Back")
        task.set_value("angle", 180)
        self.assertFalse(task.ok.isEnabled())
        task.set_value("angle", 90)
        b = self.accept(task)
        w.select(b)
        stock = self.panel("flat_pattern")
        self.assertIn("71.2832", stock.feedback.text())
        blank = self.accept(stock)
        self.assertTrue({b, blank} <= {i["feature"] for i in w.scene_ids.values()})
        visible = visible_items(w)
        root, parts, _ = products(d, visible_only=True, visible=visible)
        self.assertEqual([i["name"] for i in parts[root]["bodies"]], ["Flange 1"])
        w.select(b)
        edit = self.panel("edit", length=20)
        self.assertEqual(edit.uid, b)
        self.assertAlmostEqual(
            edit.change.model.parts[d.target].sheets[blank].flat_size[1], 60 + 2 * pi
        )
        self.click(edit.cancel)
        self.assertAlmostEqual(d.active.sheets[blank].flat_size[1], 65 + 2 * pi)
        table = self.panel("bend_table", table=[[2, 3, 90, 6.5]])
        self.assertIn("1 measured", table.feedback.text())
        self.accept(table)
        self.assertAlmostEqual(d.active.sheets[blank].flat_size[1], 71.5)
        d.undo()
        self.assertAlmostEqual(d.active.sheets[blank].flat_size[1], 65 + 2 * pi)

    def test_profile_to_flat_cut_and_rebend(self):
        w, d = self.w, self.d
        a = self.accept(self.panel("contour_flange"))
        w.select(a)
        unbend = self.accept(self.panel("sheet_unbend"))
        w.select(unbend)
        cut = self.panel("sheet_cutout", panel="Right 1", diameter=4)
        c = self.accept(cut)
        w.select(c)
        final = self.accept(self.panel("sheet_rebend"))
        self.assertAlmostEqual(d.active.shapes[a].Volume - d.active.shapes[final].Volume, 6 * pi)
        self.assertEqual(set(d.active.outputs), {final})

    def test_other_task_previews_are_disposable(self):
        w, d = self.w, self.d
        a = self.accept(self.panel("sheet_tab"))
        w.select(a)
        b = self.accept(self.panel("sheet_flange"))
        before = d.state(), d.depth
        for cmd in (
            "sheet_bend",
            "sheet_hem",
            "sheet_jog",
            "variable_flange",
            "sheet_form",
            "sheet_convert",
            "sheet_rip",
            "sheet_relief",
        ):
            with self.subTest(cmd=cmd):
                w.select(b if cmd in ("sheet_rip", "sheet_relief") else a)
                task = self.panel(cmd)
                self.click(task.cancel)
                self.assertEqual((d.state(), d.depth), before)
