"""Reflection-band display and sampled inward-normal wall checks."""

import math
import unittest

from FreeCAD import Vector
import Part
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QApplication

from analysis_tools import evaluate
from analysis_tools.quality import reflection_lines, wall_thickness
from analysis_tools.results import PINK
from analysis_tools.selection import Pick
from assembly.actions import add_component
from core.design import packed_shape
from core.frames import ABS, Frame
from core.model import Document
from modeling.surfaces import _sew
from ui.window import Window


def chosen(shape):
    return Pick("fixture", "Fixture", shape)


def box():
    outer = Part.makeBox(30, 20, 12)
    return outer.cut(Part.makeBox(26, 16, 12, Vector(2, 2, 0.8)))


class QualityChecks(unittest.TestCase):
    def test_pink_reflection_break_at_join_not_at_flat_continuation(self):
        left = Part.makePlane(10, 10)
        right = Part.makePlane(10, 10, Vector(10, 0, 0))
        for degrees in (0, 25):
            side = right.copy()
            side.rotate(Vector(10, 0, 0), Vector(0, 1, 0), degrees)
            sheet = _sew([left, side])
            out = reflection_lines(chosen(sheet), 9, 8, math.radians(20))
            self.assertEqual(out.values["Shared boundaries"], 1)
            self.assertAlmostEqual(out.values["Peak tangent-plane angle"], degrees)
            self.assertEqual(out.values["Above 0.1°"], int(degrees > 0))
            if degrees:
                [(points, color)] = out.paths
                self.assertEqual(color, PINK)
                self.assertTrue(all(abs(x - 10) < 1e-6 for x, y, z in points))
            else:
                self.assertEqual(out.paths, [])

    def test_thin_floor_and_clearance_through_a_void(self):
        shape = box()
        before = shape.Volume
        result = wall_thickness(chosen(shape), 7, 1.5)
        self.assertAlmostEqual(result.values["Sampled minimum"], 0.8)
        self.assertGreater(result.values["Below threshold"], 0)
        self.assertEqual(result.values["Skipped rays"], 0)
        top, bottom = result.values["From"], result.values["To"]
        self.assertAlmostEqual(math.dist(top, bottom), 0.8)
        self.assertEqual(sorted(round(z, 4) for z in (top[2], bottom[2])), [0, 0.8])
        self.assertTrue(any(color == PINK for _, _, color in result.markers))
        self.assertAlmostEqual(shape.Volume, before)
        tube = Part.makeCylinder(10, 20).cut(Part.makeCylinder(8.75, 20))
        out = wall_thickness(chosen(tube), 5, 1)
        self.assertAlmostEqual(out.values["Sampled minimum"], 1.25)
        self.assertEqual(out.values["Below threshold"], 0)

    def test_occurrence_face_location_units_and_non_mutation(self):
        d = Document()
        self.addCleanup(d.close)
        pose = Frame((12, 24, 50)).offset((0, 0, 0), (0, math.pi / 2, 0))
        path = d.commit(add_component(d, "Cup", new_name="Container", frame=pose))
        d.make_work_part(path)
        uid = d.create("imported", "Tray", brep=packed_shape(box()))
        face = next(
            i for i, f in enumerate(d.active.shapes[uid].Faces, 1) if abs(f.CenterOfMass.z) < 1e-7
        )
        d.make_work_part("")
        before = d.depth, d.state()
        sub = path + "@" + uid + f":Face{face}"
        result = evaluate(d, "wall_thickness", sub, samples=7, threshold=".05 in")
        self.assertAlmostEqual(result.values["Threshold"], 1.27)
        self.assertEqual(result.values["Faces sampled"], "1 of 11")
        self.assertAlmostEqual(result.values["Sampled minimum"], 0.8)
        self.assertAlmostEqual(result.values["From"][0], 12)
        self.assertAlmostEqual(result.values["To"][0], 12.8)
        self.assertEqual((d.depth, d.state()), before)
        for op, kwargs in (
            ("wall_thickness", dict(threshold="5 deg")),
            ("wall_thickness", dict(threshold=0)),
            ("reflection_lines", dict(bands=1)),
            ("reflection_lines", dict(rotation="3 mm")),
        ):
            with self.subTest(kind=op), self.assertRaises(ValueError):
                evaluate(d, op, sub, **kwargs)
        with self.assertRaisesRegex(ValueError, "closed solid"):
            wall_thickness(chosen(Part.makePlane(4, 5)), 5, 1)


class QualityWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = w = Window()
        w.resize(1430, 830)
        w.show()
        self.app.processEvents()

    def tearDown(self):
        w = self.window
        w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        self.app.processEvents()

    def test_stripes_respond_to_orbit_rotation_and_occlusion(self):
        w = self.window
        v, d = w.view, w.doc
        plate = d.create("block", "Plate", x=-20, y=-12, length=40, width=24, height=3)
        d.create("block", "Occluder", x=-3, y=-6, z=5, length=6, width=12, height=2)
        w.sync()
        v.camera = ABS
        v.pan = QPointF()
        v.focus = (0, 0, 0)
        v.scale = 8
        w.select(plate)
        before = d.depth, d.state()
        w.command("reflection_lines")
        self.app.processEvents()
        panel = w.editor
        self.assertIsNotNone(panel.result, panel.feedback.text())
        image = panel.overlay.reflections(v, panel.result.reflection)
        self.assertEqual(image.pixelColor(v.project((0, 0, 3)).toPoint()).alpha(), 0)
        colors = [
            image.pixelColor(v.project((x / 8, 2, 3)).toPoint()).red() for x in range(32, 152)
        ]
        self.assertGreater(max(colors) - min(colors), 175)
        panel.set_value("rotation", "90 deg")
        self.app.processEvents()
        tilted = panel.overlay.reflections(v, panel.result.reflection)
        self.assertNotEqual(image, tilted)
        v.orbit(v.focus, 16, 25)
        self.app.processEvents()
        self.assertNotEqual(tilted, panel.overlay.reflections(v, panel.result.reflection))
        panel.set_value("bands", 1000)
        self.assertIsNone(panel.result)
        w.cancel()
        self.assertIsNone(v.overlay)
        self.assertEqual((d.depth, d.state()), before)

    def test_wall_panel_shows_ray_and_threshold(self):
        w = self.window
        uid = w.doc.create("imported", "Tray", brep=packed_shape(box()))
        w.sync()
        w.select(uid)
        w.command("wall_thickness")
        self.app.processEvents()
        panel = w.editor
        self.assertIn("Sampled minimum", panel.report)
        self.assertIn("0.8 mm", panel.report)
        self.assertGreater(len(panel.result.markers), 5)
        self.assertEqual(len(panel.result.paths), 1)
        panel.set_value("samples", 5)
        panel.set_value("threshold", "0.7 mm")
        self.assertEqual(panel.result.values["Below threshold"], 0)
        panel.set_value("threshold", "1.2 mm")
        self.assertGreater(panel.result.values["Below threshold"], 0)
        panel.set_value("samples", 1)
        self.assertIsNone(panel.result)
