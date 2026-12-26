"""B0 shell followed by draft, preserving inner and outer material sides."""
from math import pi, radians, tan
import os
from pathlib import Path
from unittest import TestCase
from uuid import uuid4

import Part
from FreeCAD import Vector
from PySide6.QtWidgets import QApplication

from core.geometry_datums import face_token
from core.model import Document
from ui.window import Window


class BaseWalls(TestCase):
    def test_stationary_inner_tray_walls_after_shell(self):
        doc = Document()
        self.addCleanup(doc.close)
        block = doc.create("block", "Stock", length=40, width=30, height=10)
        shell = doc.create("shell", "Tray", target=block, face=["Top"], thickness=2)
        tray = doc.active.shapes[shell]
        self.assertAlmostEqual(tray.Volume, 12000 - 36 * 26 * 8)
        keys = [face_token(tray, f"Face{i}") for i, f in enumerate(tray.Faces, 1)
                if abs(f.normalAt(0, 0).z) < .1 and abs(f.CenterOfMass.z - 6) < 1e-7]
        self.assertEqual(len(keys), 4)
        before = doc.state(), doc.depth
        change = doc.plan_feature("draft", "Inner draft",
                                  dict(target=shell, face=keys, offset=2, angle=5))
        self.assertEqual(before, (doc.state(), doc.depth))
        uid = doc.commit(change)
        for degrees in (5, -4):
            if degrees < 0:
                doc.revise(uid, angle=degrees)
            body = doc.active.shapes[uid]
            slope = tan(radians(degrees))
            removed = 36 * 26 * 8 + 62 * 8**2 * slope + 4 * 8**3 * slope**2 / 3
            self.assertAlmostEqual(body.Volume, 12000 - removed, places=5)
            self.assertTrue(body.isInside(Vector(2 - slope * 4 - .02, 10, 6), 1e-7, False))
            self.assertFalse(body.isInside(Vector(2 - slope * 4 + .02, 10, 6), 1e-7, False))
            self.assertEqual(len(body.Faces), len(tray.Faces))
            body.check(True)
        saved = doc.state(), doc.depth
        with self.assertRaises(ValueError):
            doc.revise(uid, angle=19)  # breaks through the outside wall
        self.assertEqual(saved, (doc.state(), doc.depth))
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"wall-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        doc.host.saveCopy(str(path))
        reopened = Document.open(path)
        self.addCleanup(reopened.close)
        self.assertAlmostEqual(reopened.active.shapes[uid].Volume, body.Volume, places=5)
        reopened.revise(block, height=12)
        self.assertAlmostEqual(reopened.active.shapes[uid].Volume,
                               14400 - (36 * 26 * 10 + 62 * 10**2 * slope
                                        + 4 * 10**3 * slope**2 / 3), places=5)
        doc.undo()
        doc.undo()
        self.assertEqual(before[0], doc.state())

    def test_cylinder_shell_and_stationary_draft_from_body(self):
        app = QApplication.instance() or QApplication([])
        w = Window()
        doc = w.doc
        try:
            shaft = doc.create("cylinder", "Stock", diameter=24, height=10)
            w.sync()
            w.select(shaft)
            w.command("draft")
            app.processEvents()
            p = w.editor
            self.assertEqual(p.value("face"), ["Unique Cylinder"])
            p.set_value("angle", 5)
            self.assertTrue(p.change, p.feedback.text())
            top = 12 - 10 * tan(radians(5))
            shape = p.change.model.parts[doc.target].shapes[p.change.uid]
            self.assertAlmostEqual(shape.Volume, pi * 10 * (144 + 12 * top + top**2) / 3)
            w.cancel()
            w.select(shaft)
            w.command("shell")
            p = w.editor
            self.assertTrue(p.change, p.feedback.text())
            self.assertEqual(p.value("face"), ["Top"])
            self.assertAlmostEqual(p.change.model.parts[doc.target].shapes[p.change.uid].Volume,
                                   pi * (1440 - 100 * 8), places=5)
        finally:
            w.cancel()
            doc.saved = doc.state()
            w.close()
            w.deleteLater()
            app.processEvents()
