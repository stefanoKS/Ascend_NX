"""G4 integration tests. Drive the real Qt panel, viewport and FreeCAD transactions."""

import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QMessageBox

from core.frames import ABS, ZERO
from core.templates import TEMPLATES
from ui.shell.new_part import NewPart
from ui.view import VIEWS
from ui.window import TABS, Window

LEFT = Qt.MouseButton.LeftButton
MID = Qt.MouseButton.MiddleButton


def setv(boxes, values):
    for b, v in zip(boxes, values):
        b.setText(str(v))


def choice(box, key):
    i = box.findData(key)
    if i < 0:
        raise AssertionError(f"Missing choice {key}")
    box.setCurrentIndex(i)


class Workspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if not QFontDatabase.families():
            for ttf in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
                QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / ttf))

    def setUp(self):
        self.w = Window()
        self.v = self.w.view
        self.d = self.w.doc
        self.w.show()
        self.pump()

    def pump(self):
        self.app.processEvents()
        self.app.processEvents()

    def tearDown(self):
        if hasattr(self.w, "popup"):
            self.w.popup.close()
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.pump()

    def click(self, b):
        self.assertTrue(b.isEnabled(), self.w.editor.feedback.text() if self.w.editor else "")
        QTest.mouseClick(b, LEFT)
        self.pump()

    def enter(self, kind, mode=None):
        if kind in self.w.ribbon_buttons:
            self.click(self.w.ribbon_buttons[kind])
        else:
            self.w.command(kind)
        panel = self.w.editor
        self.assertEqual(panel.kind, kind)
        if mode:
            choice(panel.mode, mode)
        self.pump()
        return panel

    def tree_pick(self, ref):
        tree = self.w.tree
        item = self.w.items[ref]
        tree.scrollToItem(item)
        self.pump()
        QTest.mouseClick(tree.viewport(), LEFT, pos=tree.visualItemRect(item).center())
        self.pump()
        self.assertEqual(self.v.selected, ref)

    def make_a(self):
        self.w.command("search")
        self.w.finder.setText("coordinate system")
        QTest.keyClick(self.w.finder, Qt.Key.Key_Return)
        self.pump()
        panel = self.w.editor
        self.assertEqual(panel.kind, "csys")
        panel.name.setText("A")
        setv(panel.fields["offset"], [100, 20, 5])
        setv(panel.fields["angles"], [0, 0, 90])
        self.assertEqual(self.d.depth, 0)
        self.assertEqual(panel.change.result.frames[panel.change.uid].o, (100, 20, 5))
        self.click(panel.ok)
        self.assertEqual(self.d.depth, 1)
        self.v.fit()
        self.pump()
        return self.v.selected

    def test_t00_7_tab_continuity_apply_cancel_undo_and_reopen(self):
        w, v, d = self.w, self.v, self.d
        a = self.make_a()
        panel = self.enter("point")
        self.assertEqual(panel.fields["parent"].currentData(), a)
        setv(panel.fields["xyz"], (10, 4, 12))
        owner = panel.change.owner
        p = panel.change.uid
        before = (v.camera, v.pan, v.scale, v.selected)
        for tab in ("Modeling", "Curve", "Surface", "Assembly"):
            i = list(TABS).index(tab)
            QTest.mouseClick(w.tabs, LEFT, pos=w.tabs.tabRect(i).center())
            self.pump()
            self.assertEqual(w.tabs.currentIndex(), i)
            self.assertIs(panel, w.editor)
            self.assertEqual(panel.change.owner, owner)
            self.assertEqual([b.text() for b in panel.fields["xyz"]], ["10", "4", "12"])
            self.assertEqual(panel.fields["parent"].currentData(), a)
            self.assertEqual(before, (v.camera, v.pan, v.scale, v.selected))
            self.assertEqual(v.result.frames[p].o, (96, 30, 17))
            self.assertNotIn(p, d.nodes)
        self.click(panel.cancel)
        self.assertNotIn(p, v.result.frames)
        self.assertEqual(d.depth, 1)
        panel = self.enter("point")
        setv(panel.fields["xyz"], (10, 4, 12))
        self.click(panel.apply)
        p = v.selected
        self.assertEqual(d.depth, 2)
        self.assertEqual(d.ref(p).o, (96, 30, 17))
        setv(panel.fields["xyz"], (15, 18, 1))
        self.click(panel.cancel)
        self.assertEqual(len(d.nodes), 2)
        self.click(w.quick["undo"])
        self.assertNotIn(p, w.items)
        self.click(w.quick["redo"])
        self.assertIn(p, w.items)
        self.tree_pick(a)
        w.command("edit")
        setv(w.editor.fields["offset"], (125, 20, 5))
        self.assertEqual(v.result.frames[p].o, (121, 30, 17))
        self.assertEqual(d.ref(p).o, (96, 30, 17))
        self.click(w.editor.apply)
        self.click(w.editor.ok)
        self.assertEqual(d.depth, 3)
        self.assertEqual(d.ref(p).o, (121, 30, 17))
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "linked.FCStd")
            with patch.object(QFileDialog, "getSaveFileName", return_value=(path, "")):
                self.click(w.quick["save"])
            with patch.object(QFileDialog, "getOpenFileName", return_value=(path, "")):
                self.click(w.quick["open"])
            self.assertIn(a + ".XY", w.items)
            self.assertEqual(w.doc.ref(p).o, (121, 30, 17))
            self.assertEqual(w.doc.depth, 0)

    def test_wcs_local_point_snapshot_conversion_and_readout(self):
        a = self.make_a()
        self.click(self.w.ribbon_buttons["align"])
        self.assertEqual(self.d.wcs, self.d.ref(a))
        panel = self.enter("point", "wcs")
        setv(panel.fields["xyz"], (10, 4, 2))
        self.click(panel.ok)
        p = self.v.selected
        self.assertEqual(self.d.ref(p).o, (96, 30, 7))
        choice(self.w.report, a)
        self.assertIn("10   4   2", self.w.info.text())
        self.assertIn("96   30   7", self.w.info.text())
        panel = self.enter("convert")
        setv(panel.fields["xyz"], (10, 4, 2))
        self.assertIn("96   30   7", panel.feedback.text())
        choice(panel.mode, "vector")
        setv(panel.fields["direction"][1], (1, 0, 0))
        self.assertIn("0   1   0", panel.feedback.text())
        self.click(panel.cancel)
        panel = self.enter("csys", "snapshot")
        self.click(panel.ok)
        snap = self.v.selected
        panel = self.enter("wcs")
        setv(panel.fields["offset"], (8, 2, 3))
        setv(panel.fields["angles"], (90, 0, 0))
        self.assertEqual(self.v.wcs.o, (98, 28, 8))
        self.assertEqual(self.d.wcs.o, (100, 20, 5))
        self.click(panel.ok)
        self.assertEqual(self.d.wcs.o, (98, 28, 8))
        self.click(self.w.ribbon_buttons["reset"])
        self.assertEqual(self.d.wcs, ABS)
        self.assertEqual(self.d.ref(snap).o, (100, 20, 5))
        self.assertEqual(self.d.ref(p).o, (96, 30, 7))
        self.assertEqual(self.d.ref("ABS"), ABS)

    def test_selection_filter_quick_pick_and_visibility(self):
        w, v, d = self.w, self.v, self.d
        a = self.make_a()
        self.tree_pick(a + ".XY")
        self.assertEqual(v.selected, a + ".XY")
        self.assertIn(a + ".XY", [h[1] for h in v.hits])
        pos = v.project(d.ref(a).o)
        self.assertTrue({a, a + ".O", a + ".X", a + ".XY"} <= set(v.candidates(pos)))
        before = (v.camera, v.pan, v.scale)
        QTest.mouseClick(v, LEFT, pos=pos.toPoint())
        self.pump()
        actions = [x for x in w.popup.actions() if "Origin" in x.text()]
        self.assertTrue(actions)
        actions[0].trigger()
        w.popup.close()
        self.assertEqual(v.selected, a + ".O")
        self.assertEqual(w.tree.currentItem(), w.items[a + ".O"])
        self.assertEqual(before, (v.camera, v.pan, v.scale))
        for filter_name, kind in [
            ("csys", "csys"),
            ("point", "point"),
            ("direction", "axis"),
            ("plane", "plane"),
            ("axis", "axis"),
        ]:
            choice(w.filter, filter_name)
            hits = v.candidates(pos)
            self.assertTrue(hits)
            from core.features import reference_type

            self.assertTrue(all(reference_type(d.nodes, r) == kind for r in hits))
        choice(w.filter, "point")
        QTest.mouseClick(v, LEFT, pos=v.project(ZERO).toPoint())
        self.assertEqual(v.selected, "ABS.O")
        w.visibility("toggle")
        self.pump()
        self.assertFalse(v.visible("ABS.O"))
        w.select(a)
        w.visibility("isolate")
        self.assertFalse(v.visible("ABS.X"))
        w.visibility("restore")
        self.assertFalse(v.visible("ABS.O"))
        self.assertTrue(v.visible("ABS.X"))
        w.visibility("all")
        self.assertTrue(v.visible("ABS.O"))
        for k in v.flags:
            w.toggle(k)
        self.pump()
        self.assertFalse(any(h[1].endswith((".X", ".XY")) for h in v.hits))
        self.assertEqual(d.ref(a + ".XY").o, (100, 20, 5))
        self.assertEqual(d.depth, 1)

    def test_fit_orbit_pan_zoom_and_orient(self):
        a = self.make_a()
        self.w.command("align")
        f = self.d.wcs
        v = self.v
        for cam in VIEWS.values():
            v.orient(cam)
            self.assertEqual(cam, v.camera)
            for uid in self.d.result.frames:
                self.assertTrue(v.rect().contains(v.project(self.d.ref(uid).o).toPoint()))
        p = v.project(f.o)
        v.orbit(v.pivot(), 25, -50)
        self.assertLess((p - v.project(f.o)).manhattanLength(), 1e-7)
        v.zoom(1.25, p)
        self.assertLess((p - v.project(f.o)).manhattanLength(), 1e-7)
        pos = QPoint(190, 170)
        QTest.mousePress(v, MID, Qt.KeyboardModifier.ShiftModifier, pos)
        QTest.keyPress(v, Qt.Key.Key_Shift)
        QTest.mouseMove(v, pos + QPoint(30, 20))
        QTest.keyRelease(v, Qt.Key.Key_Shift)
        QTest.mouseRelease(v, MID, Qt.KeyboardModifier.ShiftModifier, pos + QPoint(30, 20))
        self.assertAlmostEqual(v.project(f.o).x() - p.x(), 30)
        self.w.select(a + ".YZ")
        self.w.command("orient")
        self.assertEqual(v.camera.z, self.d.ref(a).x)
        self.assertEqual(self.d.wcs, f)
        self.assertEqual(self.d.depth, 1)

    def test_plane_controls_resize_reverse_measure_and_units(self):
        def new_inches(dialog):
            dialog.templates.setCurrentRow(TEMPLATES.index("Blank"))
            choice(dialog.units, "in")
            QTimer.singleShot(0, dialog, dialog.accept)
            return QDialog.exec(dialog)

        with patch.object(NewPart, "exec", new_inches):
            self.click(self.w.quick["new"])
        d, w = self.w.doc, self.w
        self.assertEqual(d.units, "in")
        self.assertFalse(d.local_nodes)
        panel = self.enter("plane", "offset")
        panel.fields["distance"].setText("1")
        panel.fields["grid"].setText("0.125")
        self.click(panel.ok)
        p = self.v.selected
        self.assertEqual(d.ref(p).o, (0, 0, 25.4))
        w.command("edit")
        e = w.editor
        e.fields["width"].setText("6")
        e.fields["height"].setText("2")
        e.fields["reverse"].setChecked(True)
        self.click(e.ok)
        self.assertEqual(d.ref(p).o, (0, 0, 25.4))
        self.assertEqual(d.ref(p).z, (0, 0, -1))
        self.assertAlmostEqual(d.result.patches[p][0], 152.4)
        self.assertAlmostEqual(d.result.patches[p][2], 3.175)
        e = self.enter("measure")
        self.assertEqual(e.fields["plane"].currentData(), p)
        choice(e.fields["other"], "ABS.XY")
        self.assertIn("1 in", e.feedback.text())
        self.assertIn("180", e.feedback.text())
        self.click(e.cancel)
        w.visibility("toggle")
        self.pump()
        self.assertNotIn(p, [h[1] for h in self.v.hits])
        w.visibility("toggle")
        self.pump()
        self.assertIn(p, [h[1] for h in self.v.hits])

    def test_invalid_construction_then_three_points_and_axis(self):
        d = self.d
        panel = self.enter("csys", "directions")
        setv(panel.fields["vxy"][1], (1, 1e-12, 0))
        self.assertFalse(panel.ok.isEnabled())
        self.assertIn("parallel", panel.feedback.text())
        self.assertEqual(d.depth, 0)
        self.click(panel.cancel)
        picks = ["ABS.O"]
        for pos in ((1, 0, 0), (0, 2, 0)):
            panel = self.enter("point")
            setv(panel.fields["xyz"], pos)
            self.click(panel.ok)
            picks.append(self.v.selected)
        panel = self.enter("csys", "three")
        for uid in picks:
            self.tree_pick(uid)
        self.click(panel.ok)
        a = self.v.selected
        self.assertEqual(d.ref(a), ABS)
        panel = self.enter("axis")
        for uid in picks[:2]:
            self.tree_pick(uid)
        self.click(panel.ok)
        self.assertEqual(d.ref(self.v.selected).z, (1, 0, 0))
        panel = self.enter("plane", "three")
        for uid in picks:
            self.tree_pick(uid)
        self.click(panel.ok)
        self.assertEqual(d.ref(self.v.selected), ABS)
        panel = self.enter("axis", "direction")
        choice(panel.fields["direction"][0], a + ".Y")
        self.click(panel.ok)
        self.assertEqual(d.ref(self.v.selected).z, (0, 1, 0))

    def test_parameter_edit_cancel_recovery_and_failed_open(self):
        w, d = self.w, self.d
        p = self.enter("expressions")
        p.fields["name"].setText("Pitch")
        p.fields["formula"].setText("1 in")
        self.click(p.ok)
        panel = self.enter("csys")
        panel.fields["offset"][0].setText("Pitch")
        self.click(panel.ok)
        a = self.v.selected
        self.assertAlmostEqual(d.ref(a).o[0], 25.4)
        p = self.enter("expressions")
        choice(p.mode, "Pitch")
        p.fields["formula"].setText("Pitch")
        self.assertFalse(p.ok.isEnabled())
        p.fields["formula"].setText("35 mm")
        self.assertEqual(self.v.result.frames[a].o[0], 35)
        self.click(p.cancel)
        self.assertAlmostEqual(d.ref(a).o[0], 25.4)
        p = self.enter("expressions")
        choice(p.mode, "Pitch")
        p.fields["formula"].setText("40 mm")
        self.click(p.ok)
        self.assertEqual(d.ref(a).o[0], 40)
        with TemporaryDirectory() as folder, patch.dict(os.environ, FREECAD_USER_HOME=folder):
            w.backup()
            self.assertIsNone(d.path)
            self.assertTrue(w.recovery.is_file())
            invalid = Path(folder) / "broken.FCStd"
            invalid.write_bytes(b"broken")
            with (
                patch.object(QFileDialog, "getOpenFileName", return_value=(str(invalid), "")),
                patch.object(QMessageBox, "warning") as warn,
                patch.object(w, "allow_replace", return_value=True),
            ):
                w.command("open")
                warn.assert_called_once()
                self.assertIs(w.doc, d)
                w.recover()
            self.assertTrue(w.doc.dirty)
            self.assertIsNone(w.doc.path)
            self.assertEqual(w.doc.ref(a).o[0], 40)
