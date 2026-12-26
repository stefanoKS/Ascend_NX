"""Renewals stay explicit and must preserve dependent geometry."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from PySide6.QtWidgets import QApplication
from FreeCAD import Vector
import Part

from core.design import index
from core.model import Document
from core.organize import modify, rollback
from core.renew import available, compare, renew
from ui.window import Window


class Renew(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = d = Document()
        self.addCleanup(d.close)
        d.parameter("PadDepth", "length", "5 mm")
        self.sk = d.create(
            "sketch",
            "Compact profile",
            elements=[dict(type="rectangle", x=0, y=0, width=20, height=10)],
        )
        self.pad = d.create("extrude", "Base pad", section=self.sk, end="PadDepth")

    def open_panel(self):
        w = Window(self.d)

        def close():
            if w.editor:
                w.cancel()
            w.doc.saved = w.doc.state()
            w.close()
            w.deleteLater()
            self.app.processEvents()

        self.addCleanup(close)
        w.show()
        self.app.processEvents()
        w.select(self.pad)
        w.command("renew_feature")
        return w, w.editor

    def test_sort_preview_select_apply_then_cancel(self):
        d = self.d
        start = d.state(), d.depth
        w, p = self.open_panel()
        self.assertEqual(p.selected(), self.pad)
        p.set_value("sort", "Feature type")
        self.assertIn("Start limit", p.message.text())
        self.assertEqual(p.candidates.currentRow(), 0)
        p.set_value("sort", "Name")
        p.take(self.sk)
        self.assertEqual(p.selected(), self.sk)
        self.assertTrue(p.ok.isEnabled(), p.feedback.text())
        self.assertEqual((d.state(), d.depth), start)
        p.apply.click()
        self.assertEqual(p.selected(), self.pad)
        self.assertEqual(d.depth, start[1] + 1)
        w.cancel()
        self.assertEqual([r["id"] for r in available(d)], [self.pad])
        d.undo()
        self.assertEqual(d.state(), start[0])

    def test_current_preserves_previous_suppression_and_named_limits_on_disk(self):
        d = self.d
        other = d.create("sphere", "Spare", diameter=2)
        d.commit(modify(d, other, suppressed=True))
        before = d.state()
        change, count = renew(d, self.sk, current=True)
        self.assertGreaterEqual(count, 2)
        self.assertEqual(d.state(), before)
        d.commit(change)
        self.assertNotIn(self.pad, d.active.shapes)
        self.assertFalse(available(d))
        with TemporaryDirectory() as td:
            file = Path(td) / "Renewed.FCStd"
            d.save(file)
            reopened = Document.open(file)
            try:
                reopened.commit(rollback(reopened))
                self.assertNotIn(other, reopened.active.shapes)
                reopened.commit(renew(reopened, self.pad)[0])
                self.assertFalse(available(reopened))
                args = index(reopened.design[reopened.target]["features"])[self.pad]["args"]
                self.assertEqual(args["end"], "PadDepth")
                reopened.parameter("PadDepth", "length", "8 mm")
                self.assertAlmostEqual(reopened.active.shapes[self.pad].Volume, 1600)
            finally:
                reopened.close()
        d.undo()
        self.assertEqual(before, d.state())

    def test_edited_bounds_or_failed_comparison_block_renewal(self):
        d = self.d
        before = d.state(), d.depth
        with patch("core.renew.compare", return_value=False):
            w, p = self.open_panel()
            self.assertFalse(p.ok.isEnabled())
            self.assertIn("changes the geometry", p.feedback.text())
            w.cancel()
        self.assertEqual((d.state(), d.depth), before)
        with self.assertRaisesRegex(ValueError, "renewable"):
            renew(d, "missing")
        self.assertEqual((d.state(), d.depth), before)

    def test_face_displacement_detected_even_if_bounds_volume_and_area_agree(self):
        stock = Part.makeBox(30, 25, 6)

        def part(x):
            return stock.cut(Part.makeCylinder(2, 6, Vector(x, 12, 0)))

        first = part(5)
        self.assertTrue(compare(first, part(5)))
        self.assertFalse(compare(first, part(6)))
        self.assertFalse(compare(first, stock))

    def test_reordered_large_edge_set(self):
        edges = [Part.makeLine((0, i, 0), (1, i, 0)) for i in range(2010)]
        self.assertTrue(compare(Part.makeCompound(edges), Part.makeCompound(edges[::-1])))

    def test_revolve_blend_and_chamfer_preserve_selected_inputs(self):
        d = self.d
        sk = d.create(
            "sketch", "Radial", elements=[dict(type="line", x=0, y=5, x2=8, y2=5)], plane="ABS.ZX"
        )
        rev = d.create("revolve", "Shell", section=sk, end=90, output="Sheet")
        stock = d.create("block", "Stock", length=20, width=10, height=10)
        edge = [[0, 0, 5]]
        bevel = d.create("chamfer", "Bevel", target=stock, edges=edge, distance=2)
        blend = d.create("fillet", "Blend", target=stock, edges=edge, radius=2)
        for uid in (rev, bevel, blend):
            shape = d.active.shapes[uid]
            d.commit(renew(d, uid)[0])
            self.assertTrue(compare(shape, d.active.shapes[uid]))
            with self.assertRaisesRegex(ValueError, "renewable"):
                renew(d, uid)
