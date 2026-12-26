"""Gesture tests using real Qt mouse input, projected geometry and an isolated profile."""

import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QWheelEvent
from PySide6.QtTest import QSignalSpy, QTest
from PySide6.QtWidgets import QApplication

from core.guide import guide
from core.frames import ABS, dot
from ui.shell.interaction_options import DEFAULTS, read, validate
from ui.view import VIEWS
from ui.window import Window, NAMES

MODS = Qt.ControlModifier | Qt.ShiftModifier
MID = Qt.MiddleButton


class Navigation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "pointer-controls.json"
        patcher = patch("ui.viewport.navigation.path", return_value=self.path)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.w = Window()
        self.v = self.w.view
        self.nav = self.w.navigation
        self.d = self.w.doc
        self.key = self.d.create(
            "block", "Plate", x=-50, y=-20, z=0, length=100, width=40, height=12
        )
        self.w.sync()
        self.w.show()
        self.w.activateWindow()
        self.pump()

    def pump(self):
        self.app.processEvents()
        self.v.grab()
        self.app.processEvents()

    def tearDown(self):
        self.nav.abort()
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def test_radial_press_flick_click_keyboard_and_escape(self):
        v, w = self.v, self.w
        center = v.rect().center()
        before = w.doc.state()
        QTest.mousePress(v, Qt.LeftButton, MODS, center)
        self.pump()
        self.assertTrue(self.nav.wheel.isVisible())
        self.assertEqual(self.nav.wheel.bank, 0)
        QTest.mouseRelease(v, Qt.LeftButton, MODS, center + QPoint(-82, 0))
        self.assertEqual(w.editor.kind, "plane")
        self.assertFalse(self.nav.wheel.isVisible())
        QTest.mouseClick(v, MID, MODS, v.rect().center())
        self.assertEqual(self.nav.wheel.bank, 1)
        QTest.keyClick(v, Qt.Key_Escape)
        self.assertFalse(self.nav.wheel.isVisible())
        self.assertIsNotNone(w.editor)
        w.cancel()
        QTest.mouseClick(v, Qt.RightButton, MODS, v.rect().center())
        self.assertEqual(self.nav.wheel.bank, 2)
        QTest.keyClick(v, Qt.Key_Right)
        QTest.keyClick(v, Qt.Key_Return)
        self.assertEqual(v.camera, VIEWS["Right"])
        w.command("sketch")
        self.pump()
        QTest.mouseClick(v, Qt.LeftButton, MODS, v.rect().center())
        self.assertEqual(self.nav.wheel.bank, 3)
        QTest.keyClick(v, Qt.Key_Escape)
        self.assertEqual(w.editor.kind, "sketch")
        self.assertEqual(self.d.state(), before)

    def test_apply_click_protect_edit_and_undo(self):
        w, v, d = self.w, self.v, self.d
        before = d.state()
        w.command("sphere")
        self.pump()
        p = w.editor
        self.assertTrue(p.apply.isVisible())
        p.set_value("diameter", "40 mm")
        QTest.mouseClick(v, MID, Qt.ControlModifier, v.rect().center())
        self.assertIs(p, w.editor)
        self.assertEqual(len(d.active.shapes), 2)
        p.set_value("diameter", "Invalid")
        QTest.mouseClick(v, MID, pos=v.rect().center())
        self.assertIs(p, w.editor)
        p.set_value("diameter", "14")
        self.nav.data["click"] = "No action"
        QTest.mouseClick(v, MID, pos=v.rect().center())
        self.assertIs(p, w.editor)
        self.nav.data["click"] = "OK"
        QTest.mouseClick(v, MID, pos=v.rect().center())
        self.assertIsNone(w.editor)
        self.assertEqual(len(d.active.shapes), 3)
        w.command("undo")
        w.command("undo")
        self.assertEqual(d.state(), before)
        d.create("hole", "Bore", target=self.key, x=0, y=0, diameter=5)
        w.sync()
        before = d.state()
        w.select(self.key)
        w.command("suppress")
        self.assertIsNotNone(w.editor)
        QTest.mouseClick(v, MID, pos=v.rect().center())
        self.assertIsNotNone(w.editor)
        self.assertEqual(d.state(), before)

    def test_pan_wheel_zoom_callouts_and_previous_view(self):
        v, w = self.v, self.w
        w.command("block")
        self.pump()
        p = w.editor
        before = w.doc.state()
        start = self.nav.snapshot()
        center = v.rect().center()
        old = p.dimensions.boxes["length"][0].pos()
        QTest.mousePress(v, MID, Qt.ShiftModifier, center)
        QTest.mouseRelease(v, MID, Qt.ShiftModifier, center + QPoint(-18, 0))
        self.assertAlmostEqual(v.pan.x(), start[4].x() - 18)
        self.assertNotEqual(p.dimensions.boxes["length"][0].pos(), old)
        w.command("prior_view")
        self.assertEqual(self.nav.snapshot(), start)
        QTest.mousePress(v, MID, Qt.ControlModifier, center)
        QTest.mouseRelease(v, MID, Qt.ControlModifier, center - QPoint(0, 48))
        self.assertGreater(v.scale, start[5])
        self.assertEqual(w.doc.state(), before)
        self.assertIs(p, w.editor)
        pt = QPointF(62, 84)

        def scroll():
            event = QWheelEvent(
                pt,
                pt,
                QPoint(),
                QPoint(0, 120),
                Qt.NoButton,
                Qt.NoModifier,
                Qt.ScrollPhase.ScrollUpdate,
                False,
            )
            QApplication.sendEvent(v, event)

        old = v.scale
        scroll()
        self.assertAlmostEqual(v.scale, old * 1.16)
        self.nav.data["reverse"] = True
        scroll()
        self.assertAlmostEqual(v.scale, old)
        self.assertEqual(w.doc.state(), before)

    def test_held_rotation_pivot_on_frontmost_face_in_both_projections(self):
        v, w = self.v, self.w
        v.orient(ABS)
        for perspective in (False, True):
            v.orient(ABS)
            v.set_perspective(perspective)
            self.pump()
            at = (22.0, 7.0, 12.0)
            pt = v.project(at)
            witness = v.scene.rotation_center(v, pt)
            self.assertLess(math.dist(witness, at), 1e-5)
            self.nav.data["delay"] = 100
            # A busy renderer can take longer than the hold interval to paint.
            # Observe Qt dispatching the real hold event before testing its effects.
            held = QSignalSpy(self.nav.delay.timeout)
            QTest.mousePress(v, MID, pos=pt.toPoint())
            self.assertTrue(held.count() or held.wait(3000), "Pivot hold was cancelled")
            self.assertTrue(self.nav.pinned)
            self.assertTrue(self.nav.marker.isVisible())
            pivot = self.nav.pivot
            before = v.project(pivot)
            QTest.mouseRelease(v, MID, pos=pt.toPoint() + QPoint(17, 9))
            self.assertLess((v.project(pivot) - before).manhattanLength(), 1e-6)
            self.assertFalse(self.nav.marker.isVisible())
            self.assertNotEqual(v.camera, ABS)
        v.set_perspective(False)
        w.command("block")
        QTest.mousePress(v, MID, pos=v.rect().center())
        QTest.keyClick(v, Qt.Key_Escape)
        QTest.mouseRelease(v, MID, pos=v.rect().center())
        self.assertIsNotNone(w.editor)

    def test_face_orientation_assembly_transform_and_work_boundary(self):
        w, v, d = self.w, self.v, self.d
        w.select(self.key + ":Face6")
        QTest.keyClick(v, Qt.Key_F8)
        self.assertAlmostEqual(v.camera.z[2], 1)
        w.select("")
        v.orient(VIEWS["Back"])
        v.orbit(v.focus, 3, 5)
        w.command("snap_view")
        self.assertEqual(v.camera, VIEWS["Back"])
        cyl = d.create("cylinder", "Pin", diameter=3, height=5)
        w.sync()
        w.select(cyl + ":Face1")
        last = v.camera
        w.command("snap_view")
        self.assertIn("planar", w.prompt.text())
        self.assertEqual(v.camera, last)
        w.replace(guide())
        self.pump()
        sid, item = next(
            (key, value)
            for key, value in w.scene_ids.items()
            if w.doc.model.label(value["path"]).endswith("Left")
        )
        face = next(
            (i, face)
            for i, face in enumerate(item["shape"].Faces, 1)
            if abs(face.normalAt(0, 0).x) > 0.99 and face.Surface.__class__.__name__ == "Plane"
        )
        i, support = face
        normal = item["frame"].vector(tuple(support.normalAt(0, 0)))
        w.select(sid + f":Face{i}")
        w.command("snap_view")
        self.assertAlmostEqual(dot(v.camera.z, normal), 1.0)
        w.switch_work(item["path"])
        current = self.nav.snapshot()
        w.command("prior_view")
        self.assertEqual(self.nav.snapshot(), current)

    def test_preferences_cancel_commit_reopen_and_invalid_profile(self):
        w = self.w
        self.assertEqual(self.nav.data, DEFAULTS)
        w.command("pointer_controls")
        settings = self.nav.dialog
        settings.fields["reverse"].setChecked(True)
        settings.reject()
        self.assertFalse(self.path.exists())
        self.assertEqual(self.nav.data, DEFAULTS)
        w.search("radial menu")
        settings = self.nav.dialog
        settings.fields["reverse"].setChecked(True)
        settings.fields["click"].setCurrentIndex(2)
        settings.fields["delay"].setValue(400)
        settings.find.setText("Cone")
        item = next(
            settings.choices.item(i)
            for i in range(settings.choices.count())
            if settings.choices.item(i).data(Qt.UserRole) == "cone"
        )
        settings.choices.setCurrentItem(item)
        settings.assign()
        settings.accept()
        self.assertFalse(settings.isVisible())
        data = read(NAMES, self.path)
        self.assertEqual(data["commands"][0][0], "cone")
        self.assertTrue(data["reverse"])
        self.assertEqual(data["click"], "No action")
        self.assertEqual(data["delay"], 400)
        w2 = Window()
        self.assertEqual(w2.navigation.data, data)
        w2.close()
        w2.deleteLater()
        data["commands"][0][0] = "remove"
        with self.assertRaises(ValueError):
            validate(data, NAMES)
        self.path.write_text(json.dumps(dict(version=1, values=data)), encoding="utf8")
        w3 = Window()
        self.assertEqual(w3.navigation.data, DEFAULTS)
        w3.close()
        w3.deleteLater()

    def test_view_shortcut_menu_and_center_fit(self):
        w, v = self.w, self.v
        center = v.rect().center()
        selected = v.selected
        QTest.mouseClick(v, Qt.RightButton, Qt.ControlModifier, center)
        self.pump()
        menu = w.popup
        filters = next(a.menu() for a in menu.actions() if a.text() == "Selection filter")
        next(a for a in filters.actions() if a.text() == "Faces").trigger()
        self.assertEqual(v.pick_filter, "face")
        self.assertEqual(v.selected, selected)
        menu.hide()
        v.zoom(0.45, QPointF(center))
        before = v.scale
        QTest.mouseDClick(v, Qt.LeftButton, pos=QPoint(16, 43))
        self.assertGreater(v.scale, before)
        w.command("prior_view")
        self.assertAlmostEqual(v.scale, before)
