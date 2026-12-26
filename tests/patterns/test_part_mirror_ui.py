"""Use the common part task for feature, group, sheet and body mirrors."""

from math import pi
import unittest

import Part
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from core.design import index, packed_shape
from core.organize import group
from verification.actions import roundtrip, undo_redo
from . import test_pattern_ui


class MirrorUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = test_pattern_ui.PatternUI.setUp
    tearDown = test_pattern_ui.PatternUI.tearDown
    click = test_pattern_ui.PatternUI.click
    task = test_pattern_ui.PatternUI.task
    commit = test_pattern_ui.PatternUI.commit

    def plate(self):
        return self.d.create("block", "Plate", x=-40, y=-20, length=80, width=40, height=10)

    def test_end_to_end_postselection_apply_and_receiver(self):
        d = self.d
        a = self.commit(self.task("block", "", x=-40, y=-20, length=80, width=40, height=10))
        h = self.commit(self.task("hole", a, target=a, x=-14, y=0, diameter=4))
        later = self.commit(self.task("hole", h, target=h, x=-22, y=0, diameter=4))
        p = self.task("mirror", a)
        self.assertEqual(p.value("method"), "Bodies")
        self.click(p.pick_seed)
        self.w.select(h)
        self.assertEqual(p.value("method"), "Features")
        self.assertEqual(p.value("source"), later)
        self.assertTrue(p.change, p.feedback.text())
        state = d.state()
        for tab in (2, 3, 1):
            self.w.tabs.setCurrentIndex(tab)
            self.app.processEvents()
            self.assertIs(p, self.w.editor)
            self.assertEqual(p.value("target"), h)
            self.assertEqual(d.state(), state)
        uid = p.change.uid
        self.click(p.apply)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 32000 - 120 * pi)
        self.assertEqual(d.active.anchors[uid + ".Axis"].o, (14, 0, 10))
        self.click(p.cancel)
        undo_redo(d, state)
        e = self.task("edit", uid)
        self.assertEqual(e.value("source"), later)
        e.set_value("offset", 2)
        self.assertEqual(self.commit(e), uid)
        self.assertEqual(d.active.anchors[uid + ".Axis"].o, (18, 0, 10))
        roundtrip(d)

    def test_group_pick_inline_offset_cancel_and_native_reopen(self):
        d = self.d
        a = self.plate()
        h = d.create("hole", "Left bore", target=a, x=-12, y=-10, diameter=4)
        b = d.create(
            "boss", "Left boss", plane=h + ".Top", target=h, x=-10, y=10, height=5, diameter=10
        )
        g = d.commit(group(d, "Fine details", [h, b]))
        state = d.state()
        p = self.task("mirror", g)
        self.assertEqual(p.value("method"), "Features")
        self.assertEqual(p.value("target"), b)
        self.assertEqual(p.value("targets"), [h])
        self.assertTrue(p.change, p.feedback.text())
        self.assertIn("offset", p.dimensions.segments)
        edit = p.dimensions.boxes["offset"][1]
        edit.selectAll()
        QTest.keyClicks(edit, "Shift = 1 mm")
        self.app.processEvents()
        self.assertEqual(p.proposed["offset"], "Shift")
        self.assertEqual(d.state(), state)
        uid = self.commit(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 32000 + 2 * pi * (125 - 40))
        self.assertEqual(d.active.anchors[uid + ".Axis9900101"].o, (14, -10, 10))
        undo_redo(d, state)
        again = d.state()
        e = self.task("edit", uid)
        self.assertEqual(e.value("targets"), [h])
        self.assertEqual(e.value("offset"), "Shift")
        e.set_value("offset", -10)
        self.assertFalse(e.ok.isEnabled())
        self.click(e.cancel)
        self.assertEqual(d.state(), again)
        roundtrip(d)

    def test_early_selection_and_extra_group_preserve_later_edits(self):
        d = self.d
        a = self.plate()
        h1 = d.create("hole", "A", target=a, x=-14, y=-12, diameter=4)
        h2 = d.create("hole", "B", target=h1, x=-14, y=12, diameter=4)
        h3 = d.create("hole", "C", target=h2, x=-24, y=0, diameter=4)
        h4 = d.create("hole", "Other", target=h3, x=-32, y=12, diameter=2)
        g = d.commit(group(d, "B and C", [h2, h3]))
        p = self.task("mirror/Features", h1)
        self.assertEqual(p.value("source"), h4)
        self.click(p.pick_extra)
        self.w.select(g)
        self.assertEqual(p.value("targets"), [h2, h3])
        self.click(p.pick_receiver)
        self.w.select(h3)
        self.assertFalse(p.ok.isEnabled())
        self.w.select(h4)
        uid = self.commit(p)
        self.assertEqual(set(d.active.outputs), {uid})
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 32000 - 250 * pi)
        self.assertEqual(index(d.design[d.target]["features"])[uid]["args"]["source"], h4)

    def test_pick_planar_face_and_optional_unite(self):
        d = self.d
        a = d.create("block", "Half", length=10, width=8, height=3)
        b = d.create("block", "Second", x=10, length=6, width=8, height=3)
        p = self.task("mirror/Bodies", b)
        self.click(p.pick_extra)
        self.w.select(a)
        self.assertEqual(p.value("targets"), [a])
        self.click(p.pick_plane)
        i = next(i for i, f in enumerate(d.active.shapes[a].Faces, 1) if f.normalAt(0, 0).x < -0.99)
        self.w.select(f"{a}:Face{i}")
        self.assertEqual(p.value("plane"), a + ".Left")
        p.set_value("join", "Unite")
        self.assertTrue(p.change, p.feedback.text())
        p.set_value("offset", 1)
        self.assertFalse(p.ok.isEnabled())
        p.set_value("offset", 0)
        uid = self.commit(p)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 16 * 8 * 3 * 2)
        p = self.task("edit", uid)
        self.assertEqual(p.value("join"), "Unite")
        p.set_value("join", "None")
        self.assertTrue(p.change, p.feedback.text())
        self.assertEqual(set(p.change.model.parts[d.target].outputs), {a, b, uid})
        self.click(p.cancel)
        self.assertEqual(set(d.active.outputs), {uid})

    def test_sheet_seed_then_legacy_hole_reedit(self):
        d = self.d
        s = d.create("imported", "Patch", brep=packed_shape(Part.makePlane(6, 5)))
        p = self.task("mirror", s, join="Sew")
        self.assertEqual(p.value("method"), "Bodies")
        self.assertTrue(p.form.isRowVisible(p.fields["tolerance"]))
        sew = self.commit(p)
        self.assertAlmostEqual(d.active.shapes[sew].Area, 60)
        a = self.plate()
        h = d.create("hole", "Drive", target=a, x=-8, diameter=4)
        m = d.create("mirror", "Legacy", target=h, base=a, plane="ABS.YZ")
        e = self.task("edit", m)
        self.assertEqual(e.value("method"), "Features")
        self.assertEqual(e.value("base"), a)
        e.set_value("offset", 1)
        self.assertEqual(self.commit(e), m)
        self.assertEqual(d.active.anchors[m + ".Axis"].o, (10, 0, 10))
        roundtrip(d)
