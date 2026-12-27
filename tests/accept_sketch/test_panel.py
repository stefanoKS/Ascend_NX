"""Desktop sketch actions with real pick, command and field events."""

from math import pi
import unittest

import Part
from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from sketching.references import reference
from ui.window import Window
from .checks import detail, evidence, line, rule, solved
from tests.sketch_workflow.placement import enter_sketch


class Panel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.w.resize(1560, 860)
        self.w.show()
        self.v, self.d = self.w.view, self.w.doc
        self.pump()

    def tearDown(self):
        while self.w.editor:
            self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def pump(self):
        self.app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def start(self, command):
        self.w.command(command)
        self.pump()
        self.assertIsNotNone(self.w.editor)
        v = self.v
        v.camera = ABS
        v.scale = 5
        v.focus = ABS.o
        v.pan = QPointF(v.width() % 2 / 2, v.height() % 2 / 2)
        v.setFocus()
        return self.w.editor

    def click(self, widget):
        self.assertTrue(widget.isEnabled(), self.w.editor.feedback.text())
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        self.pump()

    def pick(self, *points):
        for x, y in points:
            pos = self.v.project((x, y, 0)).toPoint()
            QTest.mouseMove(self.v, pos)
            self.pump()
            QTest.mouseClick(self.v, Qt.MouseButton.LeftButton, pos=pos)
            self.pump()

    def choose(self, combo, data):
        i = combo.findData(data)
        self.assertGreaterEqual(i, 0)
        combo.setCurrentIndex(i)
        self.pump()

    def finish(self):
        self.click(self.w.editor.ok)
        self.assertIsNone(self.w.editor)
        return self.v.selected

    def test_subordinate_section_return_preserves_depth(self):
        d = self.d
        before = d.state()
        caller = self.start("extrude")
        caller.set_value("end", "13 mm")
        self.click(caller.begin_section)
        enter_sketch(self, "rectangle", calibrated=True)
        self.pick((-20, -10), (20, 10))
        self.w.command("finish_sketch")
        self.pump()
        self.assertIs(self.w.editor, caller)
        self.click(caller.begin_section)
        self.w.editor.fields["height"].setText("-5")
        self.assertFalse(self.w.editor.ok.isEnabled())
        self.click(self.w.editor.cancel)
        self.assertIs(self.w.editor, caller)
        depth = caller.value("end")
        self.assertEqual((d.state(), d.depth), (before, 0))
        uid = self.finish()
        self.assertEqual(d.depth, 1)

        def result(doc):
            return [depth, len(doc.active.shapes), doc.active.shapes[uid].Volume]

        evidence(
            d,
            before,
            "K002",
            "Sketch 40 by 20 inside a 13 mm extrusion. Return, cancel a bad re-edit and measure the single-transaction result.",
            ["13 mm", 2, 10400],
            result,
            "Canceled a negative height and accepted the original provisional section.",
        )

    def test_standalone_cancel_then_finish(self):
        d = self.d
        before = d.state()
        t = self.start("circle")
        self.pick((0, 0), (10, 0))
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), (before, 0))
        self.assertIsNone(self.v.overlay)
        self.start("line")
        self.pick((-12, 0), (12, 0))
        uid = self.finish()
        self.assertIsNone(self.v.overlay)

        def result(doc):
            return [len(doc.active.shapes), len(doc.active.sketches), doc.active.shapes[uid].Length]

        evidence(
            d,
            before,
            "K004",
            "Cancel a standalone circle and finish a 24 mm segment. Count surviving shapes and sketches and measure its length.",
            [1, 1, 24],
            result,
            "Confirmed cancel removed the overlay without changing history and opened a fresh sketch.",
        )

    def test_inferred_triangle(self):
        d = self.d
        before = d.state()
        t = self.start("line")
        t.infer.setChecked(True)
        self.click(t.chain.enabled)
        a, b, c = (-20, -10), (20, -10), (-20, 10)
        self.pick(a, a)
        self.assertFalse(t.ok.isEnabled())
        self.pick(b, c, a)
        self.click(t.validate_profile)
        self.assertIn("Closed profile", t.feedback.text())
        uid = self.finish()

        def result(doc):
            args = doc.design[doc.target]["features"][-1]["args"]
            coincident = [
                r for r in args["relations"] if r["type"] == "coincident" and r.get("inferred")
            ]
            wire = doc.active.shapes[uid].Wires[0]
            return [len(coincident), wire.isClosed(), Part.Face(wire).Area]

        evidence(
            d,
            before,
            "K008",
            "Place three consecutive lines with Infer and snap the last to the first. Count inferred joins and inspect the closed triangle.",
            [3, True, 400],
            result,
            "Picked a distinct endpoint after an attempted zero-length line.",
        )

    def test_three_rectangles(self):
        d = self.d
        before = d.state()
        t = self.start("rectangle")
        self.choose(t.method, "corners")
        self.pick((-50, 0), (-35, 0))
        self.assertFalse(t.ok.isEnabled())
        self.pick((-35, 8))
        self.w.command("rectangle")
        self.choose(t.method, "center")
        self.pick((0, 0), (7, 5))
        self.w.command("rectangle")
        self.choose(t.method, "oriented")
        self.pick((30, 0), (40, 10), (30, 20))
        uid = self.finish()

        def result(doc):
            faces = [Part.Face(wire) for wire in doc.active.shapes[uid].Wires]
            return sorted([f.CenterOfMass.x, f.CenterOfMass.y, f.Area] for f in faces)

        evidence(
            d,
            before,
            "K009",
            "Pick opposite corners, center and corner, then three points at 45°. Compare rectangle centroids and areas.",
            [[-42.5, 4, 120], [0, 0, 140], [30, 10, 200]],
            result,
            "Picked a nonzero height after a flat rectangle was refused.",
        )

    def test_three_arc_methods(self):
        d = self.d
        before = d.state()
        t = self.start("arc")
        self.choose(t.method, "three")
        self.pick((-40, 0), (-30, 10), (-20, 20))
        self.assertFalse(t.ok.isEnabled())
        self.pick((-20, 0))
        self.w.command("arc")
        self.choose(t.method, "center")
        self.pick((0, 0), (6, 0), (0, 6))
        self.w.command("line")
        self.pick((20, 0), (30, 0))
        self.w.command("arc")
        self.choose(t.method, "tangent")
        self.pick((38, 8))
        uid = self.finish()

        def result(doc):
            return sorted(
                [e.Curve.Radius, e.Length]
                for e in doc.active.shapes[uid].Edges
                if isinstance(e.Curve, Part.Circle)
            )

        evidence(
            d,
            before,
            "K011",
            "Pick a semicircle through three points, a centered quarter arc and a tangent continuation. Measure radii and lengths.",
            [[6, 3 * pi], [8, 4 * pi], [10, 10 * pi]],
            result,
            "Replaced a collinear third pick without losing the first two.",
        )

    def test_quick_trim_keeps_surviving_rules(self):
        d = self.d
        uid = d.create(
            "sketch",
            "Trim",
            elements=[line(0, 0, 20, 0), line(11, 2, 11, 6, construction=True)],
            relations=[rule("fix", "1.start"), rule("horizontal", "1")],
            dimensions=[rule("length", "1", reference=True)],
        )
        before = d.state()
        self.w.sync()
        self.w.select(uid)
        t = self.start("edit")
        m = t.modify
        self.click(m.show_tools)
        self.choose(m.command, "trim")
        self.click(m.apply)
        self.assertEqual(t.solved[0]["x2"], 20)
        self.assertEqual(d.state(), before)
        t.selection.setCurrentIndex(1)
        t.fields["y"].setText("-4")
        t.selection.setCurrentIndex(0)
        self.choose(m.command, "trim")
        self.click(m.apply)
        self.assertEqual(t.solved[0]["x2"], 11)
        self.finish()

        def result(doc):
            item = detail(doc, uid)
            return [
                item["dof"],
                item["measurements"]["D1"],
                doc.active.shapes[uid].Length,
                [r["type"] for r in doc.design[doc.target]["features"][-1]["args"]["relations"]],
            ]

        evidence(
            d,
            before,
            "K018",
            "Trim a 20 mm line at a construction crossing. Check remaining freedom, reference length, edge length and preserved rules.",
            [5, 11, 11, ["fix", "horizontal"]],
            result,
            "Extended a missed construction boundary across the segment and reapplied Trim.",
        )

    def test_ignore_and_keep_suggestions(self):
        d = self.d
        before = d.state()
        t = self.start("line")
        t.infer.setChecked(False)
        self.pick((-15, 8), (15, 8))
        first = t.suggestions.currentData()["type"]
        self.click(t.skip_suggestion)
        self.assertEqual(t.relations, [])
        self.w.command("line")
        self.pick((0, 8), (7, 16))
        self.click(t.keep_suggestion)
        uid = self.finish()

        def result(doc):
            relations = doc.design[doc.target]["features"][-1]["args"]["relations"]
            return [first, [[r["type"], r["inferred"]] for r in relations], detail(doc, uid)["dof"]]

        evidence(
            d,
            before,
            "K034",
            "Ignore a horizontal suggestion, then keep an inferred midpoint. Check saved relation types and remaining freedom.",
            ["horizontal", [["midpoint", True]], 6],
            result,
            "Verified Ignore left no constraints before accepting a different suggestion.",
        )

    def test_navigator_conflict_and_reference(self):
        d = self.d
        base = d.create("curve_line", "Baseline", x=0, y=2, x2=25, y2=2)
        linked = reference(base, "project", d.active.shapes[base], ABS, d.result.quantities)
        uid = d.create(
            "sketch",
            "Ledger",
            elements=[linked, line(0, 8, 10, 8)],
            relations=[rule("horizontal", "2")],
            dimensions=[
                rule("length", "2", value=10),
                rule("distance", "2.start", "2.end", reference=True),
            ],
        )
        before = d.state()
        self.w.sync()
        self.w.select(uid)
        t = self.start("edit")
        self.w.command("sketch_navigator")
        nav = t.navigator
        self.pump()
        self.assertTrue(nav.isVisible())
        labels = [nav.entries[k].text(1) for k in ("E2", "R1", "D2")]
        groups = [nav.tree.topLevelItem(i).text(0) for i in range(nav.tree.topLevelItemCount())]
        self.assertIn("References", groups)
        self.click(t.rules.show_rules)
        self.click(t.rules.new)
        self.choose(t.rules.kind, "length")
        self.choose(t.rules.inputs[0], "2")
        t.rules.value.setText("15")
        self.click(t.rules.add)
        self.assertFalse(t.ok.isEnabled())
        error = nav.tree.topLevelItem(0)
        failed = [error.text(0), error.child(0).text(1), sorted(nav.failed)]
        nav.tree.setCurrentItem(nav.entries["D3"])
        self.click(nav.suppress)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.finish()

        def result(doc):
            return [
                labels,
                failed,
                doc.active.shapes[uid].Length,
                solved(doc, uid)[0]["link"]["source"] == base,
                doc.design[doc.target]["features"][-1]["args"]["dimensions"][-1]["suppressed"],
            ]

        evidence(
            d,
            before,
            "K035",
            "Inspect a linked reference, movable line, relation and measured distance. Find conflicting lengths in Sketch Navigator.",
            [["Movable", "Active", "Ref  10 mm"], ["Issues", "Conflict", [1]], 10, True, True],
            result,
            "Selected and suppressed the conflicting dimension in the navigator before finishing.",
        )
