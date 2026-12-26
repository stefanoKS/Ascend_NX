"""A deferred choice belongs to the same input, rule and part as its pointer."""
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from tests.selection_rules import test_sweep_regions as base


class QuickPickTarget(base.Panel):
    open_project = base.RegionPicks.open_project
    camera = base.RegionPicks.camera
    pick = base.RegionPicks.pick
    preview = base.RegionPicks.preview

    def block(self):
        d = self.open_project()
        owner = d.create("block", "Stock", length=40, width=24, height=4)
        self.w.sync()
        p = self.panel("extrude", end=5)
        self.camera(scale=9)
        p.collector.choose_rule("section_face")
        self.pick((31, 9, 4))
        popup = self.w.popup
        self.assertEqual(len(popup.candidates), 2)
        top = next(i for i, face in enumerate(d.active.shapes[owner].Faces, 1)
                   if face.normalAt(0, 0).z > .999)
        action = next(a for a, _ in popup.candidates if a.data() == f"{owner}:Face{top}")
        QTest.keyClick(popup, Qt.Key_Escape)
        self.app.processEvents()
        return p, popup, action

    def test_face_offered_for_section_cannot_set_direction(self):
        p, popup, top = self.block()
        self.click(p.extent_rows["direction"].select)
        before = self.d.state(), self.d.depth, p.active, p.value("direction")
        popup.hover_candidate(top)
        self.assertFalse(popup.hover_uid)
        top.trigger()
        self.app.processEvents()
        self.assertEqual((self.d.state(), self.d.depth, p.active, p.value("direction")), before)
        self.assertFalse(p.value("section"))
        self.assertFalse(p.ok.isEnabled())
        self.assertIn("changed", self.w.prompt.text().lower())
        self.click(p.cancel)

    def test_different_rule_on_same_row_does_not_reuse_an_old_list(self):
        p, _, _ = self.block()
        p.collector.choose_rule("Face edges")
        v = self.w.view
        key = next(iter(self.d.active.shapes))
        self.w.selection.quick_pick([key + ":Face1", key + ":Face2"])
        pick = self.w.popup.candidates[0][0]
        self.w.popup.close()
        p.collector.choose_rule("Perimeter")
        self.assertEqual(v.pick_filter, "face")
        self.assertEqual(p.active, "section_keys")
        pick.trigger()
        self.app.processEvents()
        self.assertEqual(p.value("section_keys"), [])
        self.assertIn("changed", self.w.prompt.text().lower())
        self.click(p.cancel)

    def test_unchanged_target_accepts_once(self):
        p, _, top = self.block()
        before = self.d.state(), self.d.depth
        top.trigger()
        self.app.processEvents()
        self.assertTrue(p.value("section").endswith(".Top"))
        self.assertAlmostEqual(self.preview(p).Volume, 4800.)
        self.assertEqual((self.d.state(), self.d.depth), before)
        self.click(p.cancel)
        self.assertEqual((self.d.state(), self.d.depth), before)
