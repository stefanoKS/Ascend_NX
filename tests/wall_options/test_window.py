"""Shared window, real face and edge picks, and live dimension transactions."""

from math import radians, tan
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.design import index
from core.model import Document
from ui.view import VIEWS
from ui.commands.surfaces.wall_tasks import WallTask
from ui.window import Window


class WallWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = w = Window()
        self.d = d = w.doc
        self.block = d.create("block", "Stock", length=40, width=30, height=10)
        w.sync()
        w.resize(1560, 860)
        w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def task(self, name):
        if name == "edit":
            self.w.command("edit")
        else:
            self.w.search(name)
        self.app.processEvents()
        t = self.w.editor
        self.assertIsInstance(t, WallTask)
        self.w.view.orient(VIEWS["Isometric"])
        self.w.view.fit()
        self.app.processEvents()
        return t

    def click(self, button):
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def point(self, xyz):
        w = self.w
        QTest.mouseClick(w.view, Qt.MouseButton.LeftButton, pos=w.view.project(xyz).toPoint())
        self.app.processEvents()
        if getattr(w, "popup", None) and w.popup.isVisible():
            w.popup.actions()[1].trigger()
            w.popup.close()
            self.app.processEvents()

    def type_callout(self, key, text):
        t = self.w.editor
        box = t.dimensions.boxes[key][1]
        self.assertTrue(box.isVisible(), key)
        box.setFocus()
        box.selectAll()
        QTest.keyClicks(box, text)
        self.app.processEvents()
        self.assertEqual(box.text(), text)
        self.assertTrue(box.hasFocus())

    def test_shell_picks_local_formula_apply_edit_cancel_and_undo(self):
        w, d = self.w, self.d
        original = w.filter.currentData()
        before = d.state(), d.depth
        t = self.task("Shell")
        self.click(t.pick_override)
        self.assertEqual(w.filter.currentData(), "face")
        self.assertFalse(t.ok.isEnabled())
        self.point((40, 12, 6))
        self.assertEqual(t.value("overrides")[0]["face"], "Right")
        self.assertEqual(w.filter.currentData(), original)
        self.click(t.pick_faces)
        self.point((16, 0, 6))
        self.assertEqual(t.value("face"), ["Top", "Front"])
        self.type_callout("thickness", "Wall = 2 mm")
        self.type_callout("wall1_thickness", "Wall = 3 mm")
        self.assertFalse(t.apply.isEnabled())
        self.assertIn("already exists", t.feedback.text())
        self.assertFalse(any(item["preview"] for item in w.scene_ids.values()))
        self.type_callout("wall1_thickness", "Rib = 1.5 * Wall")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertTrue(any(item["preview"] for item in w.scene_ids.values()))
        self.assertEqual((d.state(), d.depth), before)
        uid = t.change.uid
        self.click(t.apply)
        self.assertEqual(t.uid, uid)
        self.assertEqual(t.value("thickness"), "Wall")
        self.assertEqual(t.value("overrides"), [{"face": "Right", "thickness": "Rib"}])
        self.assertEqual(d.depth, before[1] + 1)
        self.assertAlmostEqual(d.active.shapes[uid].Volume, 12000 - 35 * 28 * 8)
        self.assertEqual(d.meta["parameters"]["Rib"], ["length", "1.5 * Wall"])
        t.set_value("centered", True)
        self.assertTrue(t.ok.isEnabled())
        self.assertEqual(t.change.uid, uid)
        self.click(t.cancel)
        self.assertIsNone(w.view.dimensions)
        saved = d.state(), d.depth
        w.select(uid)
        t = self.task("edit")
        self.assertEqual(t.uid, uid)
        self.assertFalse(t.value("centered"))
        self.click(t.pick_override)
        self.assertIn(self.block, w.scene_ids)
        self.assertNotIn(uid, w.scene_ids)
        self.point((40, 12, 6))
        self.assertIn("already", t.feedback.text())
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), saved)
        self.assertEqual(w.filter.currentData(), original)
        self.assertIn(uid, w.scene_ids)
        self.assertNotIn(self.block, w.scene_ids)
        d.undo()
        self.assertEqual(d.state(), before[0])
        self.assertNotIn("Wall", d.meta["parameters"])
        d.redo()
        self.assertEqual(d.state(), saved[0])

    def test_draft_pick_reference_edge_angles_and_named_reopen(self):
        w, d = self.w, self.d
        before = d.state(), d.depth
        t = self.task("Draft Faces")
        self.click(t.pick_station)
        self.point((10, 12, 10))
        self.assertEqual(t.value("plane"), self.block + ".Top")
        t.set_value("reference", "Edge")
        self.assertFalse(t.ok.isEnabled())
        self.click(t.pick_normal)
        self.point((18, 12, 10))
        self.assertEqual(t.value("direction"), self.block + ".Top")
        self.click(t.pick_station)
        self.assertEqual(w.filter.currentData(), "edge")
        self.point((40, 15, 10))
        self.assertIn("faces", t.value("edge_seed"))
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        t.set_value("reverse", True)
        self.type_callout("offset", "Depth = 5 mm")
        t.set_value("parting", True)
        t.set_value("symmetric", False)
        t.add_local("Left")
        self.type_callout("angle", "Tilt = 5 deg")
        self.type_callout("opposite_angle", "=Tilt / 2")
        self.type_callout("wall1_angle", "More = 2 * Tilt")
        self.type_callout("wall1_opposite_angle", "0")
        self.assertEqual((d.state(), d.depth), before)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        self.assertIsNone(w.editor)
        self.assertAlmostEqual(
            d.active.shapes[uid].Volume,
            12000 - 375 * sum(tan(radians(a)) for a in (5, 2.5, 10)),
            places=5,
        )
        self.assertEqual(d.depth, before[1] + 1)
        with TemporaryDirectory() as folder:
            path = Path(folder, "Pull.FCStd")
            d.save(path)
            fresh = Document.open(path)
            self.addCleanup(fresh.close)
            args = index(fresh.design[fresh.target]["features"])[uid]["args"]
            self.assertEqual(args["plane"], "")
            self.assertEqual(args["offset"], "Depth")
            self.assertEqual(args["angle"], "Tilt")
            self.assertEqual(args["opposite_angle"], "Tilt / 2")
            self.assertEqual(
                args["overrides"], [dict(face="Left", angle="More", opposite_angle="0")]
            )
            fresh.parameter("Tilt", "angle", "3 deg")
            self.assertAlmostEqual(
                fresh.active.shapes[uid].Volume,
                12000 - 375 * sum(tan(radians(a)) for a in (3, 1.5, 6)),
                places=5,
            )
        w.select(uid)
        t = self.task("edit")
        self.assertEqual(t.value("reference"), "Edge")
        self.assertEqual(t.value("overrides")[0]["angle"], "More")
        self.type_callout("wall1_angle", "=Tilt")
        self.click(t.ok)
        self.assertAlmostEqual(
            d.active.shapes[uid].Volume,
            12000 - 375 * sum(tan(radians(a)) for a in (5, 2.5, 5)),
            places=5,
        )

    def test_target_changes_clear_collectors_and_inactive_fields(self):
        w, d = self.w, self.d
        other = d.create("block", "Stock 2", length=30, width=20, height=10, x=50)
        w.sync()
        w.select(self.block + ":Face3")
        before = d.state(), d.depth
        t = self.task("Shell")
        self.assertEqual(t.value("face"), ["Front"])
        t.add_local("Left")
        t.set_value("target", other)
        self.assertEqual(t.value("overrides"), [])
        self.assertEqual(t.value("face"), [])
        self.assertFalse(t.ok.isEnabled())
        t.set_value("closed", True)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        t.set_value("outward", True)
        t.set_value("centered", True)
        self.assertFalse(t.value("outward"))
        t.set_value("thickness", "NewWall = 50 mm")
        self.assertFalse(t.ok.isEnabled())
        self.click(t.cancel)
        self.assertEqual((d.state(), d.depth), before)
        w.select(self.block)
        t = self.task("Draft Faces")
        t.set_value("all_walls", True)
        t.set_value("offset", 5)
        t.set_value("parting", True)
        t.set_value("symmetric", False)
        t.set_value("opposite_angle", "Hidden = 90 deg")
        self.assertFalse(t.ok.isEnabled())
        t.set_value("symmetric", True)
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        uid = t.change.uid
        self.click(t.ok)
        args = index(d.design[d.target]["features"])[uid]["args"]
        self.assertEqual(args["face"], [])
        self.assertNotIn("opposite_angle", args)
        self.assertNotIn("Hidden", d.meta["parameters"])

    def test_single_face_history_edit_and_incompatible_local_corners(self):
        d, w = self.d, self.w
        uid = d.create("shell", "Old", target=self.block, thickness=2, face="Top")
        w.sync()
        w.select(uid)
        t = self.task("edit")
        self.assertEqual(t.value("face"), ["Top"])
        t.add_local("Bottom")
        t.set_value("join", "Round")
        self.assertFalse(t.ok.isEnabled())
        self.assertIn("Intersection", t.feedback.text())
        t.local.remove("Bottom")
        self.assertTrue(t.ok.isEnabled(), t.feedback.text())
        self.assertNotIn("wall1_thickness", t.dimensions.boxes)
        t.set_value("outward", True)
        self.click(t.ok)
        self.assertLess(d.active.shapes[uid].Volume, 44 * 34 * 12 - 12000)
        self.assertEqual(len(d.active.outputs), 1)
