"""Cross-check geometry picking against pixels produced by both renderers."""

import math
from types import SimpleNamespace
import unittest

from FreeCAD import Vector
import Part
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from core.frames import ABS, Frame, children
from core.rigid import compose
from ui.rendering.software import Renderer as Software
from ui.view import View
from ui.window import Window

YZ = children(ABS)["YZ"]


class Rendering(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.v = View()
        self.v.resize(480, 340)
        self.v.scale = 8
        self.v.camera = ABS
        self.scene = self.v.scene
        self.addCleanup(self.v.close)
        self.addCleanup(self.scene.close)

    def renderers(self, items):
        for backend in ("default", "software"):
            self.scene.close()
            if backend == "software":
                self.scene._renderer = Software()
            self.scene.set_items(items)
            yield backend

    def draw(self):
        v = self.v
        image = QImage(v.size(), QImage.Format.Format_ARGB32)
        image.fill(0)
        v.p = QPainter(image)
        try:
            self.scene.draw(v)
        finally:
            v.p.end()
        return image

    def pixel(self, image, point):
        return image.pixelColor(self.v.project(point).toPoint())

    def pick(self, point, mode="body"):
        return self.scene.hits(self.v, self.v.project(point), mode)

    def test_perspective_projection_and_restore_at_fixed_target(self):
        v = self.v
        cube = Part.makeBox(2, 2, 2, Vector(-1, -1, -1))
        entries = [
            dict(id="front", shape=cube, frame=Frame((13, 2, 15))),
            dict(id="rear", shape=cube, frame=Frame((-7, -6, -15))),
        ]
        v.focus = (3, -2, 0)
        v.pan = QPointF(28, -21)
        target = v.project(v.focus)
        for backend in self.renderers(entries):
            with self.subTest(backend=backend):
                self.assertFalse(v.perspective)
                flat = self.draw()
                self.assertEqual(self.pick((13, 2, 16)), ["front"])
                camera = v.focus, v.camera, v.scale, QPointF(v.pan)
                v.set_perspective(True)
                self.assertEqual(v.project(v.focus), target)
                zoom = 1 / (1 - 16 / v.eye_distance)
                expected = target + QPointF(80, -32) * zoom
                self.assertLess((v.project((13, 2, 16)) - expected).manhattanLength(), 1e-8)
                perspective = self.draw()
                self.assertEqual(flat.pixelColor(expected.toPoint()).alpha(), 0)
                self.assertGreater(perspective.pixelColor(expected.toPoint()).alpha(), 240)
                self.assertEqual(self.pick((13, 2, 16)), ["front"])
                self.assertEqual(self.pick((-7, -6, -14)), ["rear"])
                self.assertGreater(self.pixel(perspective, (-7, -6, -14)).alpha(), 240)
                edge = self.pick((14, 2, 16), "edge")[0]
                self.assertTrue(edge.startswith("front:Edge"))
                id_ = int(edge.partition(":Edge")[2])
                self.assertEqual(tuple(cube.Edges[id_ - 1].CenterOfMass), (1, 0, 1))
                v.set_perspective(False)
                self.assertEqual((v.focus, v.camera, v.scale, v.pan), camera)
                self.assertEqual(flat, self.draw())

    def test_depth_interpolation_on_steep_solid_and_crossing_edges(self):
        # Incorrect interpolation of world z would put the sloped part in front
        # at the screen center, where the true intersections are at z=0 and z=1.
        loop = [(-12, -8, -15), (12, -8, 15), (12, 8, 15), (-12, 8, -15)]
        slope = Part.Face(Part.makePolygon(loop + loop[:1])).extrude(Vector(0, 0, -1))
        items = [
            dict(id="slope", shape=slope, color=(0.9, 0.1, 0.1)),
            dict(
                id="level",
                shape=Part.makeBox(10, 12, 0.3, Vector(-5, -6, 0.7)),
                color=(0.1, 0.1, 0.95),
            ),
            dict(id="tilt", shape=Part.makeLine((-12, 0, -15), (12, 0, 15))),
            dict(id="rail", shape=Part.makeLine((-5, 0, 1), (5, 0, 1))),
        ]
        self.v.set_perspective(True)
        for backend in self.renderers(items):
            with self.subTest(backend=backend):
                self.assertEqual(self.pick((0, 3, 1), "solid"), ["level", "slope"])
                self.assertEqual(self.pick((0, 0, 1), "curve"), ["rail", "tilt"])
                self.assertEqual(self.pick((3, 0, 3.75), "curve"), ["tilt", "rail"])
                image = self.draw()
                level = self.pixel(image, (0, 3, 1))
                front = self.pixel(image, (3, 3, 3.75))
                self.assertGreater(level.blue(), level.red())
                self.assertGreater(front.red(), front.blue())

    def test_clip_plate_with_hole_and_temporary_caps(self):
        plate = Part.makeBox(32, 24, 10, Vector(-16, -12, -5))
        plate = plate.cut(Part.makeCylinder(4, 10, Vector(0, 0, -5)))
        source = plate.Volume, plate.Placement, len(plate.Faces)
        v = self.v
        for backend in self.renderers([dict(id="plate", shape=plate)]):
            for perspective in (False, True):
                with self.subTest(backend=backend, perspective=perspective):
                    v.set_perspective(perspective)
                    v.set_clip()
                    original = self.draw()
                    corners = self.scene.points()
                    top = self.pick((8, 0, 5), "face")[0]
                    v.set_clip(ABS, 0)
                    clipped = self.draw()
                    self.assertEqual(self.pixel(clipped, (0, 0, 0)).alpha(), 0)
                    self.assertEqual(self.pick((0, 0, 0)), [])
                    cut = self.pixel(clipped, (8, 0, 0))
                    self.assertGreater(cut.red(), cut.blue())
                    self.assertEqual(self.pick((8, 0, 0)), ["plate"])
                    remaining = self.pick((8, 0, 0), "face")
                    self.assertNotIn(top, remaining)
                    self.assertNotIn("plate:Face0", remaining)
                    self.assertNotIn("plate:Edge0", self.pick((16, 0, 0), "edge"))
                    self.assertEqual(len(remaining), 1)
                    v.set_clip(ABS, 0, True)
                    self.assertEqual(self.pick((8, 0, 5), "face"), [top])
                    v.set_clip(ABS, -6)
                    self.assertEqual(self.pick((8, 0, 0)), [])
                    self.assertEqual(self.pixel(self.draw(), (8, 0, 0)).alpha(), 0)
                    self.assertEqual(self.scene.points(), corners)
                    v.set_clip()
                    self.assertEqual(self.draw(), original)
        self.assertEqual(source, (plate.Volume, plate.Placement, len(plate.Faces)))

    def test_clipped_occurrences_and_all_geometry_kinds(self):
        line = Part.makeLine((-15, 0, 5), (15, 0, 5))
        sheet = Part.makePlane(28, 12, Vector(-14, -6, 0))
        marker = Part.Vertex(Vector(0, 0, 6))
        items = [
            dict(id="sheet", shape=sheet, opacity=0.6),
            dict(id="rail", shape=line),
            dict(id="nested/a", shape=marker, frame=Frame((-10, 4, 0))),
            dict(id="nested/b", shape=marker, frame=Frame((10, 4, 0))),
        ]
        v = self.v
        v.set_perspective(True)
        for backend in self.renderers(items):
            for sign in (1, -1):
                with self.subTest(backend=backend, side=sign):
                    v.set_clip(YZ, flip=sign > 0)
                    image = self.draw()
                    self.assertEqual(self.pick((sign * 10, 0, 5), "edge"), ["rail:Edge1"])
                    self.assertEqual(self.pick((-sign * 10, 0, 5)), [])
                    name = "nested/b" if sign > 0 else "nested/a"
                    self.assertEqual(self.pick((sign * 10, 4, 6), "point"), [name])
                    self.assertEqual(self.pick((-sign * 10, 4, 6), "point"), [])
                    self.assertEqual(self.pick((sign * 7, -2, 0), "face"), ["sheet:Face1"])
                    self.assertEqual(self.pixel(image, (-sign * 7, -2, 0)).alpha(), 0)
                    alpha = self.pixel(image, (sign * 7, -2, 0)).alpha()
                    self.assertTrue(0 < alpha < 255)

    def test_fit_orbit_zoom_and_section_work_coordinates(self):
        v = self.v
        v.result = SimpleNamespace(frames={})
        v.flags["wcs"] = False
        base = Part.makeBox(50, 25, 16)
        self.scene.set_items([dict(id="p", shape=base)])
        v.set_perspective()
        v.fit()
        for p in self.scene.points():
            self.assertTrue(v.rect().adjusted(48, 48, -48, -48).contains(v.project(p).toPoint()))
        p = (36, 9, 16)
        held = v.project(p)
        v.orbit(p, 25, 30)
        v.zoom(1.3, held)
        self.assertLess((v.project(p) - held).manhattanLength(), 1e-7)
        self.assertEqual(self.scene.hits(v, held), ["p"])
        v.set_clip(YZ, 5, ref="datum")
        datum = Frame((4, 8, 12))
        v.resolve_clip({"datum": datum})
        self.assertEqual(v.clip.origin, (4, 8, 17))
        transform = ABS.offset((10, -3, 1), (math.pi / 2, 0, 0))
        v.rebase_clip(transform)
        self.assertEqual(v.clip.frame, compose(transform, datum))
        v.resolve_clip({"datum": ABS})
        self.assertLess(math.dist(v.clip.origin, transform.point((4, 8, 17))), 1e-10)
        self.assertEqual(v.clip.ref, "")


class InspectionWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = w = Window()
        w.resize(1440, 840)
        w.show()
        w.doc.create("block", "Plate", length=40, width=24, height=10)
        w.sync()
        w.view.fit()
        self.app.processEvents()

    def tearDown(self):
        w = self.window
        w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        self.app.processEvents()

    def test_preselected_datum_tracks_edits_and_undo_without_affecting_layers(self):
        w, v, d = self.window, self.window.view, self.window.doc
        ref = d.add("plane", "Inspection", mode="offset", plane="ABS.XY", distance=3)
        w.sync()
        w.select(ref)
        w.command("clip_section")
        self.assertEqual(v.clip.ref, ref)
        self.assertEqual(v.clip.origin, (0, 0, 3))
        w.editor.set_value("offset", "1 mm")
        w.confirm()
        self.assertEqual(v.clip.origin, (0, 0, 4))
        d.edit(ref, distance=6)
        w.sync()
        self.assertEqual(v.clip.origin, (0, 0, 7))
        d.undo()
        w.sync()
        self.assertEqual(v.clip.origin, (0, 0, 4))
        v.hidden_layers.add(1)
        w.display()
        self.assertEqual(v.scene.items, [])
        self.assertEqual(v.clip.ref, ref)
        w.command("clip_off")
        self.assertEqual(v.hidden_layers, {1})
        self.assertFalse(v.scene.items)

    def test_drag_reverse_cancel_and_remove_without_document_edit(self):
        w, v, d = self.window, self.window.view, self.window.doc
        before = d.state(), d.depth
        w.command("perspective")
        w.command("clip_section")
        panel = w.editor
        self.app.processEvents()
        self.assertTrue(v.perspective)
        self.assertAlmostEqual(v.clip.offset, 5)
        grip = v.handle.grip.toPoint()
        end = grip + QPoint(0, -24)
        QTest.mousePress(v, Qt.LeftButton, pos=grip)
        QTest.mouseMove(v, end)
        QTest.mouseRelease(v, Qt.LeftButton, pos=end)
        self.assertGreater(v.clip.offset, 5)
        panel.set_value("plane", "ABS.YZ")
        panel.slider.setValue(750)
        self.assertAlmostEqual(v.clip.offset, 30)
        panel.set_value("offset", "0.5 in")
        self.assertAlmostEqual(v.clip.offset, 12.7)
        panel.set_value("flip", True)
        self.assertTrue(v.clip.flip)
        panel.apply_now()
        saved = v.clip
        panel.set_value("offset", "30 deg")
        self.assertFalse(panel.ok.isEnabled())
        panel.set_value("enabled", False)
        self.assertIsNone(v.clip)
        w.cancel()
        self.assertEqual(v.clip, saved)
        self.assertIsNone(v.handle)
        w.command("clip_section")
        self.assertTrue(w.editor.value("flip"))
        w.editor.set_value("offset", "1 cm")
        w.confirm()
        self.assertAlmostEqual(v.clip.offset, 10)
        w.command("clip_off")
        self.assertIsNone(v.clip)
        self.assertTrue(v.perspective)
        w.command("block")
        self.assertFalse(v.perspective)
        w.command("perspective")
        self.assertFalse(v.perspective)
        w.cancel()
        self.assertEqual((d.state(), d.depth), before)
