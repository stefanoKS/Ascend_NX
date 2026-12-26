"""Independent checks for the extended datum settings.

The pivot is parallel to +Y through (10, -2, 20). A positive quarter-turn
therefore sends (x, y, z) to (10 + z - 20, y, 20 - x + 10).
"""

import math
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.model import Document
from ui.window import Window


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NZ = (-1, 0, 0), (0, 0, -1)


class PivotFixture(unittest.TestCase):
    def setUp(self):
        d = self.d = Document("mm")
        self.addCleanup(d.close)
        self.a = d.add("csys", "Source", mode="offset", parent="ABS", offset=(13, 4, 24))
        self.p = d.add("point", "Station", parent=self.a, xyz=(1, 2, 3))
        self.center = d.add("point", "Center", parent="ABS", xyz=(10, -2, 20))
        self.pivot = d.add("axis", "Pivot", mode="direction", first=self.center, direction=Y)

    def placed(self, frame, origin, direction=None):
        self.assertLessEqual(math.dist(frame.o, origin), 1e-6, (frame.o, origin))
        if direction is not None:
            self.assertLessEqual(math.dist(frame.z, direction), 1e-9, (frame.z, direction))

    def turned(self, frame, origin=(14, 4, 17)):
        self.placed(frame, origin, X)
        self.assertLessEqual(math.dist(frame.x, NZ), 1e-9)
        self.assertLessEqual(math.dist(frame.y, Y), 1e-9)


class DatumSettings(PivotFixture):
    def test_oblique_pivot_cyclic_permutation(self):
        # +120 degrees around (1,1,1) sends offsets (x,y,z) to (z,x,y).
        d = self.d
        d.edit(self.pivot, direction=(7, 7, 7))
        b = d.add("csys", "B", mode="rotate", parent=self.a, axis=self.pivot, angle=120)
        self.placed(d.ref(b), (14, 1, 26), X)
        self.assertLessEqual(math.dist(d.ref(b).x, Y), 1e-9)
        self.assertLessEqual(math.dist(d.ref(b).y, Z), 1e-9)

    def test_angled_support_lift_and_normal_are_independent(self):
        d = self.d
        s = d.add(
            "plane",
            "Tilt",
            mode="angle",
            plane=self.a + ".XY",
            axis=self.pivot,
            angle="90 deg",
            lift="0.2 cm",
        )
        self.turned(d.ref(s), (16, 4, 17))
        d.edit(s, reverse=True)
        self.placed(d.ref(s), (16, 4, 17), NX)
        d.edit(s, flip_angle=True)
        self.placed(d.ref(s), (4, 4, 23), X)
        d.edit(s, reverse=False, lift="-2 mm")
        self.placed(d.ref(s), (8, 4, 23), NX)

    def test_offset_arrow_and_reverse_normal(self):
        d = self.d
        s = d.add("plane", "Offset", mode="offset", plane=self.a + ".XY", distance=3)
        for flip, reverse, z, normal in [
            (False, False, 27, Z),
            (True, False, 21, Z),
            (True, True, 21, NZ),
            (False, True, 27, NZ),
        ]:
            with self.subTest(flip_distance=flip, reverse=reverse):
                d.edit(s, flip_distance=flip, reverse=reverse)
                self.placed(d.ref(s), (13, 4, z), normal)

    def test_negative_angle_and_reversed_axis(self):
        d = self.d
        options = dict(mode="rotate", angle=90, flip_angle=True)
        a = d.add("csys", "B", parent=self.a, axis=self.pivot, **options)
        p = d.add("point", "Turned", source=self.p, axis=self.pivot, **options)
        line = d.add("axis", "Line", axis=self.a + ".X", pivot=self.pivot, **options)
        self.placed(d.ref(a), (6, 4, 23), NX)
        self.placed(d.ref(p), (3, 6, 24))
        self.placed(d.ref(line), (6, 4, 23), Z)
        d.edit(line, reverse=True)
        self.placed(d.ref(line), (6, 4, 23), NZ)
        d.edit(line, flip_angle=False)
        self.placed(d.ref(line), (14, 4, 17), Z)

    def test_association_parent_edits_undo_and_native_reopen(self):
        d = self.d
        d.parameter("Turn", "angle", "90 deg")

        def group(link):
            opts = dict(associative=link, angle="Turn")
            name = "Linked " if link else "Fixed "
            frame = d.add(
                "csys", name + "CSYS", mode="rotate", parent=self.a, axis=self.pivot, **opts
            )
            point = d.add(
                "point", name + "point", mode="rotate", source=self.p, axis=self.pivot, **opts
            )
            line = d.add(
                "axis", name + "axis", mode="rotate", axis=self.a + ".X", pivot=self.pivot, **opts
            )
            plane = d.add(
                "plane",
                name + "plane",
                mode="angle",
                plane=self.a + ".XY",
                axis=self.pivot,
                lift=2,
                **opts,
            )
            return frame, point, line, plane

        linked = group(True)
        fixed = group(False)

        def check(doc, ids, dz):
            frame, point, line, plane = ids
            self.turned(doc.ref(frame), (14, 4, 17 + dz))
            self.placed(doc.ref(point), (17, 6, 16 + dz))
            self.placed(doc.ref(line), (14, 4, 17 + dz), NZ)
            self.placed(doc.ref(plane), (16, 4, 17 + dz), X)

        for uid in fixed:
            self.assertFalse(d.result.parents[uid])
            self.assertFalse(d.host.getObject(uid).DatumParents)
        check(d, linked, 0)
        check(d, fixed, 0)
        depth = d.depth
        d.edit(self.a, offset=(18, 4, 24))
        self.assertEqual(d.depth, depth + 1)
        check(d, linked, -5)
        check(d, fixed, 0)
        d.undo()
        check(d, linked, 0)
        d.redo()
        check(d, linked, -5)
        with TemporaryDirectory() as folder:
            path = Path(folder, "linked.FCStd")
            d.save(path)
            d.close()
            reopened = Document.open(path)
            try:
                check(reopened, linked, -5)
                check(reopened, fixed, 0)
                reopened.edit(self.center, xyz=(11, -2, 20))
                self.turned(reopened.ref(linked[0]), (15, 4, 13))
                check(reopened, fixed, 0)
                reopened.parameter("Turn", "angle", "180 deg")
                self.placed(reopened.ref(linked[0]), (4, 4, 16), NZ)
                self.placed(reopened.ref(linked[1]), (3, 6, 13))
                self.placed(reopened.ref(linked[2]), (4, 4, 16), NX)
                self.placed(reopened.ref(linked[3]), (4, 4, 14), NZ)
                check(reopened, fixed, 0)
            finally:
                reopened.close()

    def test_bad_preview_or_commit_preserves_geometry_and_redo(self):
        d = self.d
        s = d.add(
            "plane", "Tilt", mode="angle", plane=self.a + ".XY", axis=self.pivot, angle=90, lift=2
        )
        d.edit(s, lift=4)
        d.undo()
        before = d.state(), d.depth
        for method in (d.preview, d.edit):
            for fields in (
                dict(angle="1 in"),
                dict(lift="20 deg"),
                dict(axis=self.p),
                dict(plane=s),
                dict(axis="missing"),
            ):
                with self.subTest(action=method.__name__, fields=fields):
                    with self.assertRaises(ValueError):
                        method(s, **fields)
                    self.assertEqual((d.state(), d.depth), before)
                    self.turned(d.ref(s), (16, 4, 17))
        d.redo()
        self.turned(d.ref(s), (18, 4, 17))


class SettingsPanel(PivotFixture):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        super().setUp()
        self.w = Window(self.d)
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def click(self, button):
        self.assertTrue(button.isEnabled())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton, pos=QPoint(8, button.height() // 2))
        self.app.processEvents()

    def choose(self, box, value):
        index = box.findData(value)
        self.assertGreaterEqual(index, 0, value)
        box.setCurrentIndex(index)
        self.app.processEvents()

    def start(self, command, mode, **refs):
        self.click(self.w.ribbon_buttons[command])
        panel = self.w.editor
        self.choose(panel.mode, mode)
        for field, uid in refs.items():
            self.choose(panel.fields[field], uid)
        return panel

    def test_switch_to_fixed_placement_keeps_reverse_and_position_once(self):
        d, w = self.d, self.w
        uid = d.add(
            "plane",
            "Moved",
            mode="offset",
            plane=self.a + ".XY",
            distance=3,
            reverse=True,
            motions=[dict(type="translate", axis=self.pivot, distance=4)],
        )
        self.placed(d.ref(uid), (13, 8, 27), NZ)
        w.sync()
        w.select(uid)
        w.command("edit")
        editor = w.editor
        self.choose(editor.mode, "frozen")
        self.placed(w.view.result.frames[uid], (13, 8, 27), NZ)
        self.click(editor.ok)
        self.assertFalse(d.result.parents[uid])
        self.placed(d.ref(uid), (13, 8, 27), NZ)
        self.click(w.quick["undo"])
        self.assertIn(self.pivot, d.result.parents[uid])
        self.click(w.quick["redo"])
        d.edit(self.a, offset=(31, 0, 0))
        d.edit(self.pivot, direction=X)
        self.placed(d.ref(uid), (13, 8, 27), NZ)

    def test_preselected_axis_populates_vector_input(self):
        tree = self.w.tree
        item = self.w.items[self.pivot]
        tree.scrollToItem(item)
        self.app.processEvents()
        QTest.mouseClick(
            tree.viewport(), Qt.MouseButton.LeftButton, pos=tree.visualItemRect(item).center()
        )
        self.assertEqual(self.w.view.selected, self.pivot)
        editor = self.start("point", "vector", source=self.p)
        self.assertEqual(editor.fields["direction"][0].currentData(), self.pivot)
        editor.fields["distance"].setText("5")
        self.placed(self.w.view.result.frames[editor.change.uid], (14, 11, 27))
        self.click(editor.ok)
        self.placed(self.d.ref(self.w.view.selected), (14, 11, 27))

    def test_plane_settings_preview_apply_cancel_and_reedit(self):
        d, w = self.d, self.w
        depth = d.depth
        panel = self.start("plane", "angle", plane=self.a + ".XY", axis=self.pivot)
        panel.fields["angle"].setText("90")
        panel.fields["lift"].setText("1 deg")
        self.assertFalse(panel.ok.isEnabled())
        panel.fields["lift"].setText("2 mm")
        self.click(panel.fields["flip_angle"])
        self.click(panel.fields["reverse"])
        self.placed(w.view.result.frames[panel.change.uid], (4, 4, 23), X)
        self.assertEqual(d.depth, depth)
        self.click(panel.apply)
        uid = w.view.selected
        self.click(panel.cancel)
        self.assertEqual(d.depth, depth + 1)
        self.placed(d.ref(uid), (4, 4, 23), X)
        w.command("edit")
        panel = w.editor
        self.assertTrue(panel.fields["flip_angle"].isChecked())
        self.assertTrue(panel.fields["reverse"].isChecked())
        self.assertEqual(panel.fields["axis"].currentData(), self.pivot)
        self.assertEqual(panel.fields["lift"].text(), "2 mm")
        self.click(panel.fields["flip_angle"])
        self.placed(w.view.result.frames[uid], (16, 4, 17), NX)
        self.click(panel.cancel)
        self.placed(d.ref(uid), (4, 4, 23), X)
        self.click(w.quick["undo"])
        self.assertNotIn(uid, d.nodes)
        self.click(w.quick["redo"])
        self.placed(d.ref(uid), (4, 4, 23), X)

    def test_offset_flips_and_frozen_rotation_controls(self):
        d, w = self.d, self.w
        panel = self.start("plane", "offset", plane=self.a + ".XY")
        panel.fields["distance"].setText("3")
        self.click(panel.fields["flip_distance"])
        self.click(panel.fields["reverse"])
        self.click(panel.ok)
        self.placed(d.ref(w.view.selected), (13, 4, 21), NZ)
        for command, refs, origin, direction in [
            ("csys", dict(parent=self.a, axis=self.pivot), (6, 4, 23), NX),
            ("point", dict(source=self.p, axis=self.pivot), (3, 6, 24), None),
            ("axis", dict(axis=self.a + ".X", pivot=self.pivot), (6, 4, 23), NZ),
            ("plane", dict(plane=self.a + ".XY", axis=self.pivot), (6, 4, 23), NX),
        ]:
            with self.subTest(command=command):
                panel = self.start(command, "angle" if command == "plane" else "rotate", **refs)
                panel.fields["angle"].setText("90")
                self.click(panel.fields["flip_angle"])
                if command == "axis":
                    self.click(panel.fields["reverse"])
                self.assertTrue(panel.fields["associative"].isChecked())
                self.click(panel.fields["associative"])
                self.click(panel.ok)
                uid = w.view.selected
                self.assertFalse(d.result.parents[uid])
                self.placed(d.ref(uid), origin, direction)

    def test_wcs_external_axis_preview_cancel_then_confirm(self):
        d, w = self.d, self.w
        w.select(self.a)
        self.click(w.ribbon_buttons["align"])
        initial, depth = d.wcs, d.depth
        for commit in (False, True):
            panel = self.start("wcs", "rotate", axis=self.pivot)
            panel.fields["angle"].setText("90 deg")
            self.turned(w.view.wcs)
            self.assertEqual(d.wcs, initial)
            self.click(panel.ok if commit else panel.cancel)
            if commit:
                self.turned(d.wcs)
            else:
                self.assertEqual(w.view.wcs, initial)
                self.assertEqual(d.wcs, initial)
            self.assertEqual(d.depth, depth)
            self.assertEqual(d.ref(self.a), initial)
