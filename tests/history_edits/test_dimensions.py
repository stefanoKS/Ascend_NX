"""Editing a set of related driving dimensions can require one atomic rebuild."""

import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core import organize
from core.design import index
from core.dimension_set import DimensionSet
from core.guide import guide
from core.model import Document
from ui.window import Window


def bracket(d):
    a = d.create("block", "Mounting plate", length=90, width=42, height=12)
    b = d.create("hole", "Bolt bore", target=a, x=65, y=22, diameter=12)
    return a, b


class Dimensions(unittest.TestCase):
    def setUp(self):
        self.d = Document()
        self.addCleanup(self.d.close)

    def test_atomic_recovery_undo_and_reopen(self):
        d = self.d
        a, b = bracket(d)
        group = d.commit(organize.group(d, "Bracket", [a, b]))
        state = d.state()
        s = DimensionSet(d, [group, b])
        self.assertEqual(len(s.entries), 9)
        for edits in (
            {(a, "length"): "56 mm"},
            {(b, "x"): "12 deg"},
            {(a, "length"): "A = B", (b, "x"): "B = A"},
            {(a, "length"): "A = 45 mm", (b, "x"): "A = 22 mm"},
            {(b, "target"): "Missing"},
        ):
            with self.assertRaises(ValueError):
                s.stage(edits)
            self.assertEqual(d.state(), state)
        c, edits = s.stage({(b, "x"): "Span / 2", (a, "length"): "Span = 56 mm"})
        self.assertEqual(edits[(a, "length")], "Span")
        self.assertEqual(d.state(), state)
        expected = (56 * 42 - 36 * math.pi) * 12
        self.assertAlmostEqual(c.model.parts[d.target].shapes[b].Volume, expected, 6)
        d.commit(c)
        after = d.state()
        self.assertEqual(d.meta["parameters"]["Span"], ["length", "56 mm"])
        with self.assertRaises(ValueError):
            s.stage({})
        d.undo()
        self.assertEqual(d.state(), state)
        d.redo()
        self.assertEqual(d.state(), after)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "Bracket.FCStd"
            d.save(path)
            saved = Document.open(path)
            try:
                self.assertAlmostEqual(saved.active.shapes[b].Volume, expected, 6)
                self.assertEqual(DimensionSet(saved, [group]).entries[b, "x"].value, "Span / 2")
                saved.parameter("Span", "length", "60 mm")
                self.assertAlmostEqual(saved.active.anchors[b + ".Axis"].o[0], 30)
            finally:
                saved.close()

    def test_offset_sketch_and_extrude_in_one_evaluation(self):
        d = self.d
        cs = d.add("csys", "Fixture", offset=(10, 5, 0))
        plane = d.add("plane", "Floor", mode="offset", plane=cs + ".XY", distance=2)
        sketch = d.create(
            "sketch",
            "Ring",
            plane=plane,
            elements=[dict(type="circle", x=0, y=0, diameter=8)],
            dimensions=[
                dict(type="diameter", refs=["1"], value=8),
                dict(type="radius", refs=["1"], reference=True),
            ],
        )
        pad = d.create("extrude", "Stock", section=sketch, end=12)
        profile = d.commit(organize.group(d, "Profile", [plane, sketch]))
        group = d.commit(organize.group(d, "All", [cs, profile, pad]))
        before = d.state()
        s = DimensionSet(d, [group])
        self.assertNotIn((sketch, "dimensions", 1, "value"), s.entries)
        self.assertNotIn((sketch, "elements", 0, "diameter"), s.entries)
        self.assertNotIn((cs, "scale"), s.entries)
        c, edits = s.stage(
            {
                (cs, "offset", 1): "1 in",
                (cs, "angles", 2): "Turn = 45 deg",
                (plane, "distance"): "Dia / 4",
                (sketch, "dimensions", 0, "value"): "Dia = 16 mm",
                (pad, "end"): "Dia - 6 mm",
            }
        )
        d.commit(c)
        self.assertAlmostEqual(d.active.shapes[pad].Volume, 640 * math.pi, 6)
        self.assertAlmostEqual(d.active.shapes[pad].BoundBox.ZMin, 4, 5)
        self.assertAlmostEqual(d.active.shapes[pad].BoundBox.Center.y, 25.4, 5)
        self.assertAlmostEqual(d.ref(cs).x[0], 2**-0.5, 6)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_other_units_and_inactive_values(self):
        d = Document("in")
        self.addCleanup(d.close)
        pad = d.create("block", "Pad", length=3, width=2, height=1)
        hole = d.create(
            "hole",
            "Clearance",
            target=pad,
            through=True,
            x=1,
            y=1,
            diameter=".4 in",
            angle=90,
            depth=23,
        )
        s = DimensionSet(d)
        self.assertNotIn((hole, "depth"), s.entries)
        self.assertNotIn((hole, "angle"), s.entries)
        self.assertNotIn((pad, "reverse"), s.entries)
        c, _ = s.stage({(pad, "width"): "50.8 mm", (hole, "diameter"): "Dia = 0.5"})
        d.commit(c)
        self.assertAlmostEqual(d.active.shapes[hole].Volume, (6 - math.pi / 16) * 25.4**3, 5)
        d.commit(organize.modify(d, hole, suppressed=True))
        newer = DimensionSet(d)
        self.assertEqual(newer.skipped, ["Clearance"])
        with self.assertRaises(ValueError):
            DimensionSet(d, [hole])

    def test_shared_pin_context_and_stale_work(self):
        d = guide(False)
        self.addCleanup(d.close)
        uses = [p for p in d.model.owners if p and d.model.label(p).startswith("Pin-")]
        self.assertEqual(len(uses), 2)
        d.make_work_part(uses[0])
        scoped = DimensionSet(d)
        sketch, pad = scoped.names
        entry = (sketch, "elements", 0, "points", 4, 0)
        self.assertEqual(scoped.entries[entry].value, "HeadHeight")
        self.assertNotIn((pad, "limit_offset"), scoped.entries)
        d.make_work_part(uses[1])
        with self.assertRaises(ValueError):
            scoped.stage({entry: "7"})
        scoped = DimensionSet(d)
        params = d.meta["parameters"]
        params["HeadHeight"] = ["length", "7 mm"]
        c, _ = scoped.stage({}, params)
        self.assertAlmostEqual(d.active.shapes[pad].Volume, (250 + 64 * 4) * math.pi, 6)
        for path in uses:
            self.assertAlmostEqual(c.model.at(path).shapes[pad].Volume, (250 + 64 * 7) * math.pi, 6)


class DimPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.d = self.w.doc
        self.a, self.b = bracket(self.d)
        self.w.sync()
        self.w.show()
        self.w.view.fit()
        self.pump()

    def pump(self):
        self.app.processEvents()
        self.w.view.grab()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def launch(self):
        self.w.command("dimension")
        self.pump()
        self.assertIsNotNone(self.w.editor, self.w.prompt.text())
        p = self.w.editor
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        return p

    def test_ctrl_select_edit_callouts_and_accept_or_cancel(self):
        w, d, a, b = self.w, self.d, self.a, self.b
        w.tree.clearSelection()
        for key, mods in ((a, Qt.NoModifier), (b, Qt.ControlModifier)):
            item = w.items[key]
            w.tree.scrollToItem(item)
            QTest.mouseClick(
                w.tree.viewport(), Qt.LeftButton, mods, w.tree.visualItemRect(item).center()
            )
        self.assertEqual(set(w.selected_ids()), {a, b})
        before = d.state()
        p = self.launch()
        self.assertEqual(list(p.scope.names), [a, b])
        k = p.keys[a, "length"]
        edit = p.dimensions.boxes[k][1]
        QTest.mouseClick(edit, Qt.LeftButton)
        edit.selectAll()
        QTest.keyClicks(edit, "Span = 56 mm")
        self.assertFalse(p.ok.isEnabled())
        self.assertEqual(before, d.state())
        other = p.dimensions.boxes[p.keys[b, "x"]][1]
        QTest.mouseClick(other, Qt.LeftButton)
        other.selectAll()
        QTest.keyClicks(other, "Span/2")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(before, d.state())
        p.apply.click()
        self.pump()
        self.assertEqual(p.value(k), "Span")
        self.assertAlmostEqual(d.active.anchors[b + ".Axis"].o[0], 28)
        self.assertFalse(p.apply.isEnabled())
        field = p.fields[k]
        field.setFocus()
        QTest.keyClick(field, Qt.Key_F2)
        self.assertIsNotNone(p.linked_values.popup)
        formula = p.linked_values.popup.formula
        formula.setText("60 mm")
        QTest.keyClick(formula, Qt.Key_Return)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertAlmostEqual(p.change.model.parts[d.target].anchors[b + ".Axis"].o[0], 30)
        self.assertAlmostEqual(d.active.anchors[b + ".Axis"].o[0], 28)
        w.cancel()
        self.assertIsNone(w.view.dimensions)
        d.undo()
        self.assertEqual(d.state(), before)

    def test_group_search_reset_and_show_values(self):
        w, d = self.w, self.d
        uid = d.commit(organize.group(d, "Bracket", [self.a, self.b]))
        w.sync()
        w.select(uid)
        before = d.state()
        p = self.launch()
        self.assertEqual(p.scope.selection, (uid,))
        p.set_value(p.keys[self.a, "length"], "Short = 56 mm")
        p.search.setText("Bore x")
        self.assertEqual(len(p.fields), 1)
        self.assertFalse(p.apply.isEnabled())
        QTest.keyClick(p.search, Qt.Key_Return)
        self.assertIs(w.editor, p)
        p.set_value(p.keys[self.b, "x"], "Short/2")
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        p.search.setText("impossible")
        self.assertEqual(p.dimensions.segments, {})
        p.search.clear()
        p.show_dims.click()
        self.assertEqual(p.dimensions.segments, {})
        p.show_dims.click()
        self.assertTrue(p.dimensions.segments)
        p.reset.click()
        self.assertEqual(p.pending, {})
        self.assertEqual(d.state(), before)
        p.set_value(p.keys[self.a, "length"], "85 mm")
        p.ok.click()
        self.assertEqual(d.active.shapes[self.b].BoundBox.XLength, 85)
        w.command("undo")
        self.assertEqual(d.state(), before)

    def test_paging_preserves_changes_body_pick_and_single_edit(self):
        w, d = self.w, self.d
        for i in range(7):
            key = d.create("block", f"Block {i}", x=100 + 20 * i, length=8, width=10, height=5)
        w.sync()
        w.select("")
        before = d.state()
        p = self.launch()
        self.assertEqual(len(p.fields), 24)
        p.set_value(p.keys[self.b, "diameter"], "D = 9 mm")
        p.next.click()
        self.assertEqual(p.page, 1)
        w.select(key + ":Face1")
        self.pump()
        self.assertIn(key, p.sections)
        p.set_value(p.keys[key, "height"], "D + 2 mm")
        p.search.setText("D + 2")
        self.assertEqual(len(p.fields), 1)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual(len(p.pending), 2)
        p.ok.click()
        self.assertAlmostEqual(d.active.shapes[key].Volume, 880)
        self.assertEqual(index(d.design[d.target]["features"])[self.b]["args"]["diameter"], "D")
        w.command("undo")
        self.assertEqual(d.state(), before)
        w.select(self.a)
        single = self.launch()
        self.assertEqual(single.kind, "block")
        self.assertIn("height", single.dimensions.boxes)
