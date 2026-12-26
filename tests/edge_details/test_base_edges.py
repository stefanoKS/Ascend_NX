"""Selection intent for new Edge Blend features and edits of older records."""

from math import pi, radians, tan
import os
from pathlib import Path
from unittest import TestCase
from uuid import uuid4

import Part
from PySide6.QtWidgets import QApplication

from core.design import index
from core.model import Document
from modeling.detail.edge_selections import midpoint
from ui.window import Window


class BaseEdges(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.doc = self.w.doc
        self.stock = self.doc.create("block", "Stock", length=30, width=20, height=10)
        self.w.resize(1450, 900)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.doc.saved = self.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self, operation, key):
        self.w.sync()
        self.w.select(key)
        self.w.command(operation)
        self.app.processEvents()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        return self.w.editor

    def rounded(self):
        corners = [[x, y, 5] for x in (0, 30) for y in (0, 20)]
        body = self.doc.create("fillet", "Corners", target=self.stock, edges=corners, radius=3)
        edges = self.doc.active.shapes[body].Edges
        seed = next(i for i, e in enumerate(edges, 1)
                    if (midpoint(e) - Part.Vertex(15, 0, 10).Point).Length < 1e-7)
        return body, f"{body}:Edge{seed}"

    def test_new_blend_defaults_to_tangent_one_seed_eight_edges(self):
        body, seed = self.rounded()
        before = self.doc.state(), self.doc.depth
        p = self.task("fillet", seed)
        self.assertEqual(p.edge_rule.currentData(), "Tangent")
        self.assertEqual(self.w.intent.rule.currentData(), "Tangent")
        p.set_value("radius", .5)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.value("edges")), 1)
        self.assertEqual(len(p.collector.result), 8)
        self.assertEqual((self.doc.state(), self.doc.depth), before)
        uid = p.change.uid
        p.ok.click()
        args = index(self.doc.design[self.doc.target]["features"])[uid]["args"]
        self.assertEqual((args["edge_rule"], args["target"]), ("Tangent", body))
        self.assertEqual(len(args["edges"]), 1)
        self.doc.revise(self.stock, length=38)
        shape = self.doc.active.shapes[uid]
        radii = [f.Surface.MinorRadius for f in shape.Faces if isinstance(f.Surface, Part.Toroid)]
        self.assertEqual(len(radii), 4)
        self.assertTrue(all(abs(r - .5) < 1e-7 for r in radii))
        p = self.task("edit", uid)
        self.assertEqual(p.edge_rule.currentData(), "Tangent")
        self.assertEqual(len(p.collector.result), 8)

    def test_missing_or_explicit_single_rule_is_preserved_on_edit(self):
        for label, kwargs in (("Old", {}), ("Explicit", {"edge_rule": "Single"})):
            with self.subTest(label=label):
                uid = self.doc.create("fillet", label, target=self.stock,
                                      edges=[[0, 0, 5]], radius=1, **kwargs)
                p = self.task("edit", uid)
                self.assertEqual(p.edge_rule.currentData(), "Single")
                self.assertEqual(self.w.intent.rule.currentData(), "Single")
                p.set_value("radius", 2)
                self.assertTrue(p.change, p.feedback.text())
                p.ok.click()
                p = self.task("edit", uid)
                self.assertEqual(p.edge_rule.currentData(), "Single")
                self.w.cancel()

    def test_chamfer_single_default_and_tangent_symmetric_rim(self):
        body, seed = self.rounded()
        p = self.task("chamfer", seed)
        self.assertEqual(p.edge_rule.currentData(), "Single")
        p.collector.choose_rule("Tangent")
        p.set_value("distance", 1)
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(len(p.collector.result), 8)
        shape = p.change.model.parts[self.doc.target].shapes[p.change.uid]
        # The perimeter at planar inset t is P - 2*pi*t.
        perimeter = 2 * (24 + 14) + 6 * pi
        self.assertAlmostEqual(self.doc.active.shapes[body].Volume - shape.Volume,
                               perimeter / 2 - pi / 3, places=5)
        self.assertEqual(sum(isinstance(f.Surface, Part.Cone) for f in shape.Faces), 4)

    def test_two_distances_and_angle_follow_tangent_arcs_after_resize(self):
        body, seed = self.rounded()
        p = self.task("chamfer", seed)
        p.collector.choose_rule("Tangent")
        p.set_value("chamfer_type", "Two distances")
        p.set_value("distance", 1)
        p.set_value("distance2", 2)
        self.assertTrue(p.change, p.feedback.text())
        uid = p.change.uid
        p.ok.click()

        def check(length, inset, depth):
            perimeter = 2 * (length - 6 + 14) + 6 * pi
            expected = depth * (perimeter * inset / 2 - pi * inset**2 / 3)
            shape = self.doc.active.shapes[uid]
            shape.check(True)
            loss = self.doc.active.shapes[body].Volume - shape.Volume
            self.assertAlmostEqual(loss, expected, places=5)
            self.assertEqual(sum(isinstance(f.Surface, Part.Cone) for f in shape.Faces), 4)

        check(30, 1, 2)
        self.doc.revise(uid, reverse=True)
        check(30, 2, 1)
        self.doc.revise(self.stock, length=36)
        self.doc.revise(uid, reverse=False, chamfer_type="Distance and angle", angle=30)
        check(36, 1, tan(radians(30)))
        before = self.doc.state(), self.doc.depth
        with self.assertRaises(ValueError):
            self.doc.revise(uid, distance=4)
        self.assertEqual(before, (self.doc.state(), self.doc.depth))
        path = Path(os.environ["FREECAD_USER_HOME"]) / f"rim-{uuid4().hex}.FCStd"
        self.addCleanup(path.unlink, missing_ok=True)
        self.doc.host.saveCopy(str(path))
        fresh = Document.open(path)
        self.addCleanup(fresh.close)
        self.assertAlmostEqual(fresh.active.shapes[uid].Volume, self.doc.active.shapes[uid].Volume)
        fresh.revise(uid, angle=45)
        self.assertLess(fresh.active.shapes[uid].Volume, self.doc.active.shapes[uid].Volume)
