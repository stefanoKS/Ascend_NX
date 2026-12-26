"""Analytic, editor, native round-trip and raster checks for datum grids."""

import json
import math
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QPointF, QRect
from PySide6.QtGui import QColor, QFontDatabase, QImage, QPainter
from PySide6.QtTest import QSignalSpy
from PySide6.QtWidgets import QApplication

from core.frames import ABS
from core.grid import validate
from core.model import Document
from core.units import Quantities
from ui.viewport.grid import GridOptions, _lines, draw_grid
from ui.style import STYLE


class Settings(unittest.TestCase):
    def test_defaults_units_expressions_and_bad_inputs(self):
        q = Quantities("in", {"gap": ("length", "2 mm")})
        self.assertEqual(validate(None, q), validate({}, q))
        self.assertEqual(validate({}, q)["planes"], ["XY", "YZ", "ZX"])
        raw = {"origin_x": "2 * gap", "origin_y": -1, "rotation": "45°", "planes": []}
        values = validate(raw, q)
        self.assertEqual((values["origin_x"], values["origin_y"]), (4, -25.4))
        self.assertAlmostEqual(values["rotation"], math.pi / 4)
        self.assertEqual(values["unit_scale"], 25.4)
        self.assertEqual(raw["origin_x"], "2 * gap")
        for bad in (
            [],
            {"planes": "XY"},
            {"planes": ["XY", "XY"]},
            {"planes": ["XZ"]},
            {"on_top": 1},
            {"extra": 1},
            {"subdivisions": 0},
            {"major_every": 1.5},
            {"major_color": "#123"},
            {"minor_style": []},
            {"major_width": float("nan")},
            {"minor_width": True},
            {"rotation": "gap"},
            {"origin_x": "10 deg"},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate(bad, q)

    def test_density_is_bounded_and_anchored(self):
        settings = validate({"major_every": 2, "subdivisions": 2}, Quantities("mm", {}))
        lines = list(_lines(-10, 10, 1, 10, 4, settings))
        self.assertEqual([p for p, _, major in lines if major], [-7, 1, 9])
        self.assertEqual([p for p, _, _ in lines], list(range(-9, 11, 2)))
        lines = list(_lines(-1e9, 1e9, 1, 1, 1e-12, settings))
        self.assertLessEqual(len(lines), 181)
        self.assertIn((1, 0, True), lines)

    def test_native_preview_undo_and_reload_preserve_geometry(self):
        d = Document()
        self.addCleanup(d.close)
        a = d.add("csys", "Base", grid=4, grid_options={"planes": ["YZ"]})
        for sub, pitch in (("XY", 0), ("YZ", 4), ("ZX", 0)):
            self.assertEqual(d.result.patches[a + "." + sub][2], pitch)
        uid = d.add("plane", "Patch", mode="principal", parent=a, grid=2)
        before = d.ref(uid)
        depth = d.depth
        raw = {"rotation": "0.5 rad", "origin_x": "1 in", "on_top": True}
        with self.assertRaises(ValueError):
            d.edit(uid, grid_options={"major_width": 0})
        preview = d.prepare("plane", "Patch", uid, grid_options=raw)
        self.assertTrue(preview.result.grids[uid]["on_top"])
        self.assertFalse(d.result.grids[uid]["on_top"])
        self.assertEqual(d.depth, depth)
        d.commit(preview)
        self.assertEqual(d.ref(uid), before)
        d.undo()
        self.assertFalse(d.result.grids[uid]["on_top"])
        d.redo()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "grid.FCStd"
            d.save(path)
            fresh = Document.open(path)
            try:
                self.assertEqual(fresh.ref(uid), before)
                self.assertEqual(fresh.nodes[uid]["grid_options"], raw)
                self.assertEqual(fresh.result.grids[uid]["origin_x"], 25.4)
                self.assertAlmostEqual(fresh.result.grids[uid]["rotation"], 0.5)
                self.assertEqual(fresh.result.grids[a]["planes"], ["YZ"])
            finally:
                fresh.close()


class GridUi(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        if not QFontDatabase.families():
            for font in ("segoeui.ttf", "segoeuib.ttf", "seguisb.ttf"):
                QFontDatabase.addApplicationFont(str(Path(os.environ["WINDIR"]) / "Fonts" / font))

    def test_collapsed_editor_round_trip_and_signals(self):
        editor = GridOptions({"planes": ["XY", "ZX"]}, csys=True)
        editor.setStyleSheet(STYLE)
        editor.resize(285, 440)
        editor.show()
        self.addCleanup(editor.close)
        signals = QSignalSpy(editor.changed)
        self.assertTrue(editor.panel.isHidden())
        editor.toggle.click()
        self.app.processEvents()
        self.assertFalse(editor.panel.isHidden())
        self.assertLessEqual(editor.minimumSizeHint().width(), 285)
        self.assertEqual(signals.count(), 0)
        editor.planes["ZX"].click()
        editor.fields["origin_x"].setText("2 in")
        editor.fields["rotation"].setText("10 deg")
        editor.fields["major_every"].setValue(3)
        editor.fields["major_color"].setText("#ee4a12")
        editor.fields["minor_style"].setCurrentIndex(2)
        editor.fields["major_width"].setValue(2.25)
        editor.fields["on_top"].click()
        self.assertEqual(signals.count(), 8)
        raw = json.loads(json.dumps(editor.value()))
        self.assertEqual(raw["planes"], ["XY"])
        self.assertEqual(validate(raw, Quantities("mm", {}))["origin_x"], 50.8)
        self.assertEqual(GridOptions(raw, csys=True).value(), raw)
        self.assertNotIn("planes", GridOptions({}).value())

    def render(self, options, *, center=(0, 0), spacing=5):
        image = QImage(320, 240, QImage.Format.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        try:
            painter.setClipRect(QRect(0, 0, 245, 240))
            painter.setPen(QColor("green"))
            view = SimpleNamespace(
                p=painter,
                scale=10,
                project=lambda p: QPointF(160 + 10 * p[0], 120 - 10 * p[1]),
            )
            draw_grid(
                view,
                ABS,
                20,
                12,
                spacing,
                validate(options, Quantities("mm", {})),
                "#223344",
                center_xy=center,
            )
            self.assertEqual(painter.pen().color(), QColor("green"))
            self.assertEqual(painter.clipBoundingRect().toRect(), QRect(0, 0, 245, 240))
        finally:
            painter.end()
        return image

    def test_line_attributes_origin_rotation_and_clipping(self):
        raw = dict(
            major_color="#ff0000",
            minor_color="#0000ff",
            minor_style="solid",
            major_width=2,
            minor_width=2,
            subdivisions=2,
        )
        image = self.render(raw)
        self.assertEqual(image.pixelColor(160, 108), QColor("#ff0000"))
        self.assertEqual(image.pixelColor(185, 108), QColor("#0000ff"))
        self.assertEqual(image.pixelColor(248, 120).alpha(), 0)
        shifted = self.render(raw, center=(2, 0))
        self.assertEqual(shifted.pixelColor(160, 108), QColor("#ff0000"))
        self.assertEqual(shifted.pixelColor(70, 120).alpha(), 0)
        rotated = self.render(raw | {"rotation": 45, "origin_x": 1, "origin_y": 2})
        self.assertEqual(rotated.pixelColor(180, 90), QColor("#ff0000"))
        self.assertEqual(rotated.pixelColor(200, 70), QColor("#ff0000"))
        self.assertEqual(rotated.pixelColor(220, 50).alpha(), 0)
        self.assertEqual(rotated.pixelColor(50, 120).alpha(), 0)
        self.assertNotEqual(image, self.render(raw | {"show_origin": True}))
        self.assertNotEqual(image, self.render(raw | {"show_major": False}))
        self.assertNotEqual(image, self.render(raw | {"show_labels": True}))
        self.assertEqual(self.render(raw, spacing=0).pixelColor(160, 120).alpha(), 0)
