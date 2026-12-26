"""Operator-level checks for extended placement and construction controls."""

import json
import math
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.example import example
from core.frames import ABS
from core.model import Document
from core.options import CHOICES
from ui.view import VIEWS
from ui.window import Window

LEFT = Qt.MouseButton.LeftButton


class ExtendedDatum(unittest.TestCase):
    def setUp(self):
        self.d = example()
        self.addCleanup(self.d.close)
        self.a, self.pl, self.p, self.m, self.line = self.d.nodes

    def test_series_atomic_pitch_and_all(self):
        d = self.d
        depth = d.depth
        first = d.add(
            "plane",
            "Stack",
            mode="offset",
            plane=self.a + ".XY",
            distance="Rise",
            count=4,
            flip_distance=True,
            reverse=True,
        )
        stack = list(d.nodes)[-4:]
        self.assertEqual(stack[0], first)
        self.assertEqual([d.ref(i).o[2] for i in stack], [-7, -19, -31, -43])
        self.assertEqual(d.depth, depth + 1)
        d.undo()
        self.assertFalse(set(stack).intersection(d.nodes))
        d.redo()
        d.edit(first, distance=8)
        self.assertEqual([d.ref(i).o[2] for i in stack], [-3, -11, -19, -27])
        self.assertTrue(all(d.ref(i).z == (0, 0, -1) for i in stack))
        d.add("plane", "Principal", mode="principal", parent=self.a, which="All")
        self.assertEqual(
            [d.ref(u) for u in list(d.nodes)[-3:]],
            [d.ref(self.a + "." + k) for k in ("XY", "YZ", "ZX")],
        )
        d.align(self.a)
        d.add("axis", "Axis", mode="work", principal="All")
        d.reset_wcs()
        self.assertEqual(
            [d.ref(u) for u in list(d.nodes)[-3:]], [d.ref(self.a + "." + k) for k in "XYZ"]
        )
        old = d.state()
        for count in (0, -1, 1.5, 101, "12 mm"):
            with self.assertRaises(ValueError):
                d.add("plane", "bad", mode="offset", count=count)
        self.assertEqual(d.state(), old)

    def test_point_offsets_and_parent_frame(self):
        d = self.d
        for method, values, target in [
            ("cylindrical", dict(radius=10, longitude=90, rise=2), (86, 30, 19)),
            ("spherical", dict(radius=10, longitude=0, polar=90), (96, 40, 17)),
            ("spherical", dict(radius=10, longitude=120, polar=0), (96, 30, 27)),
            ("offset", dict(offset=(1, 2, 3)), (94, 31, 20)),
        ]:
            uid = d.add("point", method, mode=method, source=self.p, relative=self.a, **values)
            self.assertLess(math.dist(d.ref(uid).o, target), 1e-8)
        u = d.add("point", "Beyond", mode="between", first=self.p, second=self.m, fraction=150)
        self.assertEqual(d.ref(u).o, (96, 0, 17))
        d.align(self.a)
        u = d.add("plane", "Eq", mode="coefficients", reference="WCS", coeff=(0, 0, 2), constant=6)
        d.reset_wcs()
        self.assertEqual(d.ref(u).o, (100, 20, 8))

    def test_order_sequence_and_angle_relations(self):
        d = self.d
        u = d.add("csys", "B", offset=(1, 0, 0), angles=(0, 0, 90))
        self.assertEqual(d.ref(u).o, (1, 0, 0))
        d.edit(u, order="rotate")
        self.assertLess(math.dist(d.ref(u).o, (0, 1, 0)), 1e-8)
        for seq in CHOICES["sequence"]:
            d.edit(u, sequence=seq, angles=(90, 0, 0))
            self.assertLess(
                math.dist(d.ref(u).o, {"X": (1, 0, 0), "Y": (0, 0, -1), "Z": (0, 1, 0)}[seq[0]]),
                1e-8,
            )
        plane = d.add(
            "plane",
            "Aligned",
            mode="angle",
            plane=self.pl,
            axis=self.a + ".X",
            angle_type="parallel",
        )
        self.assertEqual(d.ref(plane).o, (100, 20, 5))
        d.edit(plane, angle_type="perpendicular")
        self.assertAlmostEqual(d.measure(plane, self.pl)[1], 90)
        with self.assertRaisesRegex(ValueError, "parallel"):
            d.edit(plane, axis=self.a + ".Z")

    def test_v1_native_data_preserves_placement_until_explicit_save(self):
        d = self.d
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "v1.FCStd"
            d.save(path)
            with ZipFile(path) as z:
                xml = ET.fromstring(z.read("Document.xml"))
            for prop in xml.findall("./ObjectData/Object/Properties/Property"):
                if prop.get("name") not in ("DatumProject", "DatumInputs"):
                    continue
                tag = prop.find("String")
                data = json.loads(tag.get("value"))
                if "schema" in data:
                    data["schema"] = "GPT_NX/M0/1"
                else:
                    for k in (
                        "scale",
                        "sequence",
                        "order",
                        "flip_distance",
                        "start",
                        "extent",
                        "center_x",
                        "center_y",
                    ):
                        data.pop(k, None)
                    if data["kind"] == "csys":
                        data.pop("grid")
                    if data["kind"] == "axis":
                        data.pop("reverse")
                tag.set("value", json.dumps(data))
            with ZipFile(path, "w") as f:
                f.writestr("Document.xml", ET.tostring(xml))
            before = path.read_bytes()
            other = Document.open(path)
            try:
                self.assertEqual(other.result.frames, d.result.frames)
                self.assertEqual(other.nodes, d.nodes)
                self.assertFalse(other.dirty)
                other.save(Path(folder) / "v2.FCStd")
            finally:
                other.close()
            self.assertEqual(path.read_bytes(), before)


class Gestures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.d = example()
        self.a, self.pl, self.p, self.m, self.line = self.d.nodes
        self.w = Window(self.d)
        self.v = self.w.view
        self.w.show()
        self.app.processEvents()

    def tearDown(self):
        self.w.cancel()
        self.d.saved = self.d.state()
        self.w.close()
        self.w.deleteLater()
        self.app.processEvents()

    def drag(self, start, end):
        QTest.mousePress(self.v, LEFT, pos=start)
        QTest.mouseMove(self.v, end)
        QTest.mouseRelease(self.v, LEFT, pos=end)
        self.app.processEvents()

    def test_no_change_on_confirm_is_clean(self):
        for uid in self.d.nodes:
            self.w.select(uid)
            self.w.command("edit")
            self.w.editor.ok.click()
            self.assertEqual(self.d.depth, 0)
            self.assertFalse(self.d.dirty)

    def test_infer_two_planes_and_use_picks(self):
        self.w.select(self.pl)
        self.w.command("axis")
        panel = self.w.editor
        panel.infer.click()
        self.w.select(self.a + ".YZ")
        options = panel.infer_methods
        found = next(i for i in range(options.count()) if options.itemData(i)[0] == "intersection")
        options.setCurrentIndex(found)
        self.assertFalse(panel.ok.isEnabled())
        panel.use_inferred.click()
        self.assertEqual(panel.mode.currentData(), "intersection")
        self.assertEqual(panel.fields["plane"].currentData(), self.pl)
        self.assertEqual(panel.fields["other"].currentData(), self.a + ".YZ")
        panel.ok.click()
        self.assertEqual(self.d.depth, 1)
        self.assertLess(math.dist(self.d.ref(self.v.selected).o, (100, 20, 17)), 1e-8)

    def test_xy_cursor_preserves_z(self):
        self.w.select(self.a)
        self.w.command("point")
        panel = self.w.editor
        panel.fields["xyz"][2].setText("7")
        panel.cursor_pick.click()
        self.app.processEvents()
        self.v.orient(VIEWS["Top"])
        click = self.v.project(self.d.ref(self.a).point((6, 4, 7))).toPoint()
        QTest.mouseClick(self.v, LEFT, pos=click)
        self.assertFalse(panel.cursor_pick.isChecked())
        panel.ok.click()
        xyz = self.d.coords(self.v.selected, self.a)
        self.assertAlmostEqual(xyz[2], 7)
        self.assertLess(math.dist(xyz, (6, 4, 7)), 1.0 / self.v.scale)

    def test_plane_resize_handle_and_restore(self):
        self.w.select(self.pl)
        self.w.command("resize")
        panel = self.w.editor
        self.app.processEvents()
        self.v.orient(ABS)
        self.v.grab()
        self.assertEqual(len(self.v.handles), 8)
        pos = next(p for p, i, j in self.v.handles if (i, j) == (1, 0))
        panel.symmetric.setChecked(False)
        self.drag(pos.toPoint(), pos.toPoint() + QPoint(0, -32))
        amount = 32 / self.v.scale
        self.assertAlmostEqual(self.v.result.patches[self.pl][0], 64 + amount)
        self.assertAlmostEqual(self.v.result.centers[self.pl][0], amount / 2)
        self.assertEqual(self.d.result.patches[self.pl][0], 64)
        panel.ok.click()
        self.assertEqual(self.d.ref(self.pl).o, (100, 20, 17))
        self.d.undo()
        self.assertEqual(self.d.result.centers[self.pl], (0, 0))

    def test_dial_and_offset_motion_direct_edit(self):
        d, w, v = self.d, self.w, self.v
        w.select(self.pl)
        w.command("rotate")
        panel = w.editor
        box = panel.motion_rows[0][1]
        box.setCurrentIndex(box.findData("ABS.Z"))
        self.app.processEvents()
        v.orient(ABS)
        v.grab()
        grip = v.handle
        self.assertEqual(grip.kind, "rotate")
        self.drag(grip.knob.toPoint(), grip.pivot.toPoint() + QPoint(0, -52))
        self.assertLess(math.dist(v.result.frames[self.pl].o, (-20, 100, 17)), 1.5)
        self.assertEqual(d.ref(self.pl).o, (100, 20, 17))
        panel.motion_rows[0][2].setText("90")
        panel.add_motion("translate")
        panel.motion_rows[-1][2].setText("5 mm")
        panel.ok.click()
        self.assertLess(math.dist(d.ref(self.pl).o, (-20, 100, 22)), 1e-8)
        self.assertEqual(d.depth, 1)
        w.command("edit")
        self.assertEqual(len(w.editor.motion_rows), 2)
        w.editor.remove_motion(w.editor.motion_rows[0][-1])
        self.assertEqual(v.result.frames[self.pl].o, (100, 20, 22))
        w.cancel()
        d.undo()
        self.assertEqual(d.ref(self.pl).o, (100, 20, 17))

    def test_drag_offset_preview_and_cancel(self):
        self.w.select(self.pl)
        self.w.command("offsetplane")
        self.app.processEvents()
        self.v.orient(VIEWS["Front"])
        self.v.grab()
        grip = self.v.handle
        self.assertEqual(grip.kind, "translate")
        start = grip.knob.toPoint()
        self.drag(start, start + QPoint(0, -20))
        panel = self.w.editor
        point = self.v.result.frames[panel.change.uid].o
        self.assertAlmostEqual(point[2], 27 + 20 / self.v.scale)
        panel.cancel.click()
        self.assertEqual(self.d.depth, 0)
        self.assertIsNone(self.v.handle)
