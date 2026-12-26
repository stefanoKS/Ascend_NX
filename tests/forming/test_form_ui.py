"""Real PartTask and viewport interactions for advanced surface controls."""

import unittest
from FreeCAD import Vector
import Part
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from forming.fields import DEFAULTS
from ui.window import Window
from ui.part import PartTask
from ui.view import VIEWS
from .test_surfaces import add, arc, line, pair


class FormUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = Document()
        self.a, self.b = pair(self.d)
        self.c = line(self.d, 30, 1)
        self.w = Window(self.d)
        self.addCleanup(self.finish)
        self.w.resize(1450, 850)
        self.w.show()
        self.v = self.w.view
        self.v.orient(VIEWS["Top"])
        self.pump()

    def pump(self):
        self.app.processEvents()
        self.v.repaint()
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
        self.pump()

    def task(self, command, **inputs):
        self.w.select(self.a)
        self.w.command(command)
        p = self.w.editor
        self.assertIsInstance(p, PartTask, self.w.prompt.text())
        for k, value in inputs.items():
            self.assertTrue(p.set_value(k, value), k)
        self.pump()
        self.assertTrue(p.change, p.feedback.text())
        return p

    def test_normal_pick_and_drag_preview_then_undo(self):
        d, v = self.d, self.v
        before = d.state(), d.depth
        p = self.task("interactive_form", height=1.25, u_radius=0.2, v_radius=0.22)
        v.fit()
        self.pump()
        self.click(p.center_button)
        pt = v.project((8, 12, 0)).toPoint()
        QTest.mouseClick(v, Qt.LeftButton, pos=pt)
        self.pump()
        self.assertFalse(p.pick_form, self.w.prompt.text())
        self.assertAlmostEqual(float(p.value("u_center")), 0.4, delta=0.01)
        self.assertAlmostEqual(float(p.value("v_center")), 0.6, delta=0.01)
        self.assertIsNotNone(v.handle)
        pos = v.handle.knob.toPoint()
        QTest.mousePress(v, Qt.LeftButton, pos=pos)
        QTest.mouseMove(v, pos - QPoint(0, 20), 20)
        QTest.mouseRelease(v, Qt.LeftButton, pos=pos - QPoint(0, 20))
        self.pump()
        self.assertGreater(float(p.value("height")), 1.25)
        self.assertEqual((d.state(), d.depth), before)
        uid = p.change.uid
        self.click(p.ok)
        self.assertEqual(d.depth, before[1] + 1)
        self.assertIn(uid, d.active.outputs)
        self.assertIsNone(v.handle)
        self.w.command("undo")
        self.assertEqual((d.state(), d.depth), before)

    def test_paired_side_pick_section_history_and_repair(self):
        d, w = self.d, self.w
        p = self.task("studio_surface", sections=[self.c], target=self.a, tool=self.b)
        for key in (self.a, self.b):
            i = next(
                i
                for i, e in enumerate(d.active.shapes[key].Edges, 1)
                if abs(e.CenterOfMass.x - 30) == 10
            )
            p.take(key + f":Edge{i}")
        self.assertEqual(p.value("edges"), [["U max"], ["U min"]])
        self.assertIn("G2", p.feedback.text())
        self.assertIn("curvature", p.feedback.text())
        uid = p.change.uid
        self.click(p.ok)
        w.select(uid)
        w.command("edit")
        t = w.editor
        self.assertEqual(t.value("sections"), [self.c])
        self.assertEqual(t.value("tool"), self.b)
        t.set_value("influence", -1)
        self.assertFalse(t.ok.isEnabled())
        t.set_value("influence", 0.75)
        self.assertTrue(t.ok.isEnabled())
        self.click(t.cancel)
        self.assertEqual(d.active.outputs[uid]["args"]["influence"], 1)

    def test_all_remaining_panels_on_one_work_part(self):
        d = self.d
        guide = arc(d)
        hole = d.create("curve_circle", "Inset", x=4, y=4, radius=2)
        g = add(d, "Middle", Part.makePlane(20, 20, Vector(20, 0, 0)))
        self.w.sync()
        settings = dict(
            advanced_face_blend=dict(tool=self.b),
            styled_blend=dict(tool=self.b),
            change_edge=dict(guide=guide),
            snip_surface=dict(guide=hole),
            quilt=dict(tools=[self.a, g]),
            flatten_form=dict(form_action="Roll"),
        )
        before = d.state(), d.depth
        for op in sorted(DEFAULTS.keys() - {"interactive_form", "studio_surface"}):
            with self.subTest(op=op):
                try:
                    t = self.task(op, **settings.get(op, {}))
                    shape = t.change.model.parts[d.target].shapes[t.change.uid]
                    self.assertTrue(shape.isValid())
                    self.assertTrue(shape.Faces)
                    self.assertFalse(shape.Solids)
                    if op == "flatten_form":
                        self.assertIn("stretch", t.feedback.text())
                    if op == "edge_symmetry":
                        self.assertEqual(t.value("plane"), "ABS.YZ")
                finally:
                    self.w.cancel()
                self.assertEqual((d.state(), d.depth), before)
