"""Extrude directions for mixed open and closed profiles."""
from math import sqrt
import unittest

from core.model import Document
from core.templates import new_project
from modeling.limits import profile_source, transversal_axis
from tests.command_windows.test_host import WindowCase
from verification.actions import reopened


class StartLimits(WindowCase):
    def test_new_limit_uses_document_units_and_an_edit_keeps_the_saved_limit(self):
        for units, travel, scale in (("mm", 25, 1), ("in", 1, 25.4)):
            d = new_project(units=units)
            self.w.replace(d)
            self.d = d
            line = d.create("curve_line", "Path", x=0, y=0, z=0, x2=4, y2=0, z2=0)
            self.w.sync()
            self.w.select(line)
            p = self.open("extrude")
            self.assertEqual((float(p.value("start")), float(p.value("end"))), (0, travel))
            self.assertEqual(p.value("output"), "Inferred")
            self.assertTrue(p.change, p.feedback.text())
            shape = p.change.model.parts[d.target].shapes[p.change.uid]
            self.assertAlmostEqual(shape.Area, 4 * travel * scale**2)
            self.w.cancel()
            uid = d.create("extrude", "Saved sheet", section=line, output="Sheet", end=7)
            self.w.sync()
            self.w.select(uid)
            edit = self.open("edit")
            self.assertEqual((float(edit.value("end")), edit.value("output")), (7, "Sheet"))
            self.w.cancel()
            d.saved = d.state()


class AutomaticDirection(unittest.TestCase):
    def test_no_principal_axis_must_request_an_oblique_vector(self):
        d = Document()
        self.addCleanup(d.close)
        circle = d.create("curve_circle", "Ring", x=0, y=0, z=0, radius=10)
        line = d.create("curve_line", "Side", x=30, y=0, z=0, x2=30, y2=0, z2=10)
        frame = d.add("csys", "Oblique", mode="offset", angles=(45, 0, 0))
        args = dict(section=circle, sections=[line], output="Inferred", end=5)
        before = d.state(), d.depth
        section = profile_source(args, d.active.shapes, d.result.quantities)
        with self.assertRaisesRegex(ValueError, "oblique vector"):
            transversal_axis(section, "ABS.XY", d.active.frames)
        self.assertEqual((d.state(), d.depth), before)
        feature = d.create("extrude", "Two sheets", **args, direction=frame + ".Z")
        with reopened(d) as saved:
            sheets = saved.active.shapes[feature]
            sheets.check(True)
            self.assertEqual((len(sheets.Faces), len(sheets.Solids)), (2, 0))
            self.assertAlmostEqual(min(f.Area for f in sheets.Faces), 10*5/sqrt(2))
        d.undo()
        self.assertEqual((d.state(), d.depth), before)
