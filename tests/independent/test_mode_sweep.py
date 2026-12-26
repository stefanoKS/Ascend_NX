"""Exercise every registered datum method through the same Qt workspace."""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from core.options import MODES, WCS_MODES
from ui.window import Window


class ModeSweep(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.w = Window()
        self.addCleanup(self.close_window)
        self.d = self.w.doc
        self.a = self.d.add("csys", "Fixture frame", offset=(3, 4, 5))
        p = self.d.add("point", "P", xyz=(1, 2, 3))
        q = self.d.add("point", "Q", xyz=(5, 2, 3))
        r = self.d.add("point", "R", xyz=(3, 2, 4))
        self.parallel = self.d.add("plane", "Upper", mode="offset", plane="ABS.XY", distance=4)
        self.refs = dict(
            first=p,
            second=q,
            third=r,
            origin=p,
            x=q,
            xy=r,
            source=p,
            parent=self.a,
            relative=self.a,
            axis="ABS.X",
            line="ABS.Y",
            pivot="ABS.Z",
            plane="ABS.XY",
            other="ABS.YZ",
            last="ABS.ZX",
        )
        self.w.sync()
        self.w.show()
        self.app.processEvents()

    def close_window(self):
        self.w.cancel()
        self.w.doc.saved = self.w.doc.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)

    def choose(self, box, key):
        index = box.findData(key)
        self.assertGreaterEqual(index, 0, key)
        box.setCurrentIndex(index)

    def open_panel(self, kind, mode):
        self.w.cancel()
        self.w.select("")
        self.click(self.w.ribbon_buttons[kind])
        editor = self.w.editor
        self.choose(editor.mode, mode)
        refs = self.refs.copy()
        if mode in ("mid", "series"):
            refs["other"] = self.parallel
        if mode == "axis_plane" or kind == "wcs":
            refs["axis"] = "ABS.Z"
        for field, uid in refs.items():
            if field in editor.fields:
                self.choose(editor.fields[field], uid)
        return editor

    def test_all_datum_previews_commit_reedit_and_reopen(self):
        w, d = self.w, self.d
        original = set(d.nodes)
        created = {}
        for kind, methods in MODES.items():
            for mode in methods:
                with self.subTest(kind=kind, mode=mode):
                    depth = d.depth
                    e = self.open_panel(kind, mode)
                    self.app.processEvents()
                    self.assertTrue(e.ok.isEnabled(), e.feedback.text())
                    uid = e.change.uid
                    self.assertNotIn(uid, d.nodes)
                    self.assertEqual(d.depth, depth)
                    preview = w.view.result.frames[uid]
                    self.click(e.ok)
                    self.assertEqual(w.view.selected, uid)
                    self.assertEqual(d.nodes[uid]["mode"], mode)
                    self.assertEqual(d.ref(uid), preview)
                    created[uid] = preview
                    w.command("edit")
                    self.assertEqual(w.editor.mode.currentData(), mode)
                    self.assertTrue(w.editor.ok.isEnabled(), w.editor.feedback.text())
                    self.assertEqual(w.view.result.frames[uid], preview)
                    self.click(w.editor.cancel)
                    self.assertEqual(d.ref(uid), preview)
        self.assertEqual(len(created), sum(map(len, MODES.values())))
        self.assertEqual(set(d.nodes), original | set(created))
        with TemporaryDirectory() as folder:
            path = Path(folder, "all-datums.FCStd")
            d.save(path)
            nodes, frames = d.nodes, d.result.frames
            w.replace(Document.open(path))
            self.app.processEvents()
            self.assertEqual(w.doc.nodes, nodes)
            self.assertEqual(w.doc.result.frames, frames)
            self.assertTrue(set(created).issubset(w.items))

    def test_all_wcs_previews_and_confirmations(self):
        d, w = self.d, self.w
        state, depth = d.state(), d.depth
        x, y, z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
        h = math.sqrt(0.5)
        home = (3, 4, 5)
        # Each method starts at the same translated, unrotated frame.
        expected = {
            "move": ((4, 6, 8), x, z),
            "align": ((0, 0, 0), x, z),
            "plane": (home, y, x),
            "reset": ((0, 0, 0), x, z),
            "rotate": ((-4, 3, 5), y, z),
            "origin": ((1, 2, 3), x, z),
            "direction": (home, (h, h, 0), z),
            "three": ((1, 2, 3), x, (0, -1, 0)),
            "orient": ((1, 2, 3), x, z),
            "view": (home, w.view.camera.x, w.view.camera.z),
            "local": (home, y, z),
            "vector": ((3, 4, 11), x, z),
        }
        self.assertEqual(expected.keys(), WCS_MODES.keys())
        for mode, (origin, x_axis, z_axis) in expected.items():
            with self.subTest(mode=mode):
                d.align(self.a)
                w.display()
                e = self.open_panel("wcs", mode)
                if mode == "align":
                    self.choose(e.fields["parent"], "ABS")
                elif mode == "plane":
                    self.choose(e.fields["plane"], self.a + ".YZ")
                elif mode == "move":
                    for field, value in zip(e.fields["offset"], ("1", "2", "3")):
                        field.setText(value)
                elif mode in ("local", "rotate"):
                    if mode == "local":
                        self.choose(e.fields["principal"], "Z")
                    e.fields["angle"].setText("90 deg")
                elif mode == "direction":
                    self.choose(e.fields["side"], "x")
                    for field, value in zip(e.fields["direction"][1], ("1", "1", "0")):
                        field.setText(value)
                elif mode == "vector":
                    self.choose(e.fields["direction"][0], "ABS.Z")
                    e.fields["distance"].setText("6 mm")
                self.app.processEvents()
                self.assertTrue(e.ok.isEnabled(), e.feedback.text())
                self.assertEqual(d.wcs, d.ref(self.a))
                preview = w.view.wcs
                self.assertLessEqual(math.dist(preview.o, origin), 1e-6)
                self.assertLessEqual(math.dist(preview.x, x_axis), 1e-9)
                self.assertLessEqual(math.dist(preview.z, z_axis), 1e-9)
                self.click(e.ok)
                self.assertEqual(d.wcs, preview)
                self.assertEqual((d.state(), d.depth), (state, depth))
