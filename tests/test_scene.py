"""Offscreen checks for the single viewport's B-rep display and occurrence picking."""

import math
import unittest

import FreeCAD as App
import Part
from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QApplication, QLineEdit

from core.frames import ABS, ZERO, Frame
from ui.rendering.software import Renderer as Software
from ui.scene import Scene
from ui.view import View


class SceneChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.scene = Scene()
        self.addCleanup(self.scene.close)
        self.view = View()
        self.view.resize(400, 300)
        self.view.camera = ABS
        self.view.scale = 8
        self.addCleanup(self.view.close)

    def draw(self):
        im = QImage(400, 300, QImage.Format.Format_ARGB32)
        im.fill(0)
        self.view.p = QPainter(im)
        try:
            self.scene.draw(self.view)
        finally:
            self.view.p.end()
        return im

    def pick(self, world, mode="Body"):
        return self.scene.hits(self.view, self.view.project(world), mode)

    def test_empty_invalid_and_replacement(self):
        self.assertEqual(self.scene.points(), [])
        self.draw()
        self.assertIsNone(self.scene._renderer)
        item = dict(id="A", shape=Part.makeBox(10, 10, 10))
        self.scene.set_items([item])
        for invalid in (
            [item, item],
            [item | {"color": (1, 2, 3)}],
            [item | {"shape": Part.Shape()}],
        ):
            with self.assertRaises(ValueError):
                self.scene.set_items(invalid)
            self.assertEqual(self.pick((5, 5, 0)), ["A"])
        self.scene.set_items([])
        self.assertEqual(self.pick((5, 5, 0)), [])

    def test_pose_fit_and_subshape_indices_do_not_mutate_definition(self):
        shape = Part.makeBox(10, 4, 3)
        placement = shape.Placement
        pose = ABS.offset((12, 4, 5), (0, 0, math.pi / 2))
        self.scene.set_items(
            [
                dict(id="root/left", shape=shape, frame=pose),
                dict(id="root/right", shape=shape, frame=Frame((-12, -8, 2))),
            ]
        )
        corners = self.scene.points()
        self.assertEqual(len(corners), 16)
        self.assertEqual(tuple(map(min, zip(*corners))), (-12, -8, 2))
        self.assertEqual(tuple(map(max, zip(*corners))), (12, 14, 8))
        self.assertEqual(shape.Placement, placement)
        self.assertAlmostEqual(shape.Volume, 120)
        self.assertEqual(self.pick((10, 10, 8)), ["root/left"])
        self.assertEqual(self.pick((-10, -6, 5)), ["root/right"])
        self.assertEqual(self.pick((4, 2, 3)), [])
        top = self.pick((10, 10, 8), "Face")[0]
        self.assertTrue(top.startswith("root/left:Face"))
        face = shape.Faces[int(top.split(":Face")[1]) - 1]
        self.assertAlmostEqual(face.CenterOfMass.z, 3)
        edge = self.pick((12, 9, 8), "Edge")[0]
        self.assertTrue(edge.startswith("root/left:Edge"))
        center = shape.Edges[int(edge.split(":Edge")[1]) - 1].CenterOfMass
        self.assertEqual(tuple(center), (5, 0, 3))
        self.view.orbit(ZERO, 12, 8)
        self.view.pan += QPointF(4, 8)
        self.assertEqual(self.pick((10, 10, 8))[0], "root/left")

    def test_solid_hole_hover_and_hidden_window(self):
        edit = QLineEdit()
        self.addCleanup(edit.close)
        edit.show()
        edit.setFocus()
        self.app.processEvents()
        focus = self.app.focusWidget()
        plate = Part.makeBox(32, 24, 3, App.Vector(-16, -12, 0))
        plate = plate.cut(Part.makeCylinder(4, 3))
        self.scene.set_items([dict(id="plate", shape=plate)])
        plain = self.draw()
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), focus)
        if hasattr(self.scene._renderer, "window"):
            self.assertFalse(self.scene._renderer.window.GetShowWindow())
        self.assertEqual(self.pick(ZERO), [])
        self.assertEqual(plain.pixelColor(200, 150).alpha(), 0)
        self.assertEqual(plain.pixelColor(280, 150).alpha(), 255)
        self.assertEqual(self.pick((10, 0, 3)), ["plate"])
        self.view.hover = self.pick((10, 0, 3), "Face")[0]
        hover = self.draw()
        self.assertNotEqual(hover.pixelColor(280, 150), plain.pixelColor(280, 150))
        self.view.selected = "plate"
        selected = self.draw()
        self.assertGreater(selected.pixelColor(280, 150).red(), hover.pixelColor(280, 150).red())
        self.view.hover = self.view.selected = ""
        self.assertEqual(plain, self.draw())
        self.scene.close()
        self.assertEqual(self.scene.points(), [])

    def test_depth_order_hole_behind_body_and_software_fallback(self):
        front = Part.makeBox(20, 20, 3, App.Vector(-10, -10, 2)).cut(Part.makeCylinder(4, 6))
        rear = Part.makeBox(20, 20, 3, App.Vector(-10, -10, -5))
        a = dict(id="front", shape=front, color=(0.95, 0.2, 0.1))
        b = dict(id="rear", shape=rear, color=(0.1, 0.3, 0.9))
        for software in (False, True):
            if software:
                self.scene.close()
                self.scene._renderer = Software()
            for items in ([a, b], [b, a]):
                self.scene.set_items(items)
                self.assertEqual(self.pick((7, 0, 0)), ["front", "rear"])
                self.assertEqual(self.pick(ZERO), ["rear"])
                im = self.draw()
                center, side = im.pixelColor(200, 150), im.pixelColor(256, 150)
                self.assertGreater(center.blue(), center.red())
                self.assertGreater(side.red(), side.blue())

    def test_sheet_wire_and_preview_filters(self):
        sheet = Part.makePlane(24, 18, App.Vector(-12, -9, 0))
        line = Part.makeLine((-10, 3, 4), (10, 3, 4))
        self.scene.set_items(
            [
                dict(id="support", shape=sheet),
                dict(id="section", shape=line, color=(1, 0, 0)),
                dict(
                    id="temporary",
                    shape=sheet,
                    preview=True,
                    pickable=False,
                    frame=Frame((0, 0, -2)),
                ),
            ]
        )
        self.assertEqual(self.pick((1, 3, 4)), ["section", "support"])
        self.assertEqual(self.pick((1, 3, 4), "curve"), ["section"])
        self.assertEqual(self.pick((1, 3, 4), "face"), ["support:Face1"])
        self.assertEqual(self.pick((1, 3, 4), "edge"), ["section:Edge1"])
        self.assertEqual(self.pick((1, 3, 4), "solid"), [])
        self.assertEqual(self.pick((1, 3, 4), "sheet"), ["support"])
        self.assertEqual(self.pick((1, 5, 4), "curve"), [])
        im = self.draw()
        self.assertGreater(im.pixelColor(208, 126).red(), im.pixelColor(208, 126).blue())
        self.assertGreater(im.pixelColor(208, 150).alpha(), 0)
        self.assertEqual(im.pixelColor(0, 0).alpha(), 0)
