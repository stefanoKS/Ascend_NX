"""Raster and signed drag checks without an editor or model transaction."""

import unittest
from math import cos, hypot, inf, pi, radians, sin, sqrt
from types import SimpleNamespace

from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage, QPainter, QPen

from core.frames import ABS, ZERO, Frame, X, Y, Z, basis
from ui.viewport.manipulator import Handle


class PreviewHandle(unittest.TestCase):
    def render(self, handle, camera=ABS, scale=4):
        image = QImage(480, 360, QImage.Format.Format_ARGB32)
        image.fill(0)

        def project(point):
            x, y, _ = camera.local_point(point)
            return QPointF(240 + scale * x, 180 - scale * y)

        painter = QPainter(image)
        try:
            pen = QPen(QColor("magenta"), 3)
            painter.setPen(pen)
            painter.setBrush(QColor("green"))
            hints = painter.renderHints()
            view = SimpleNamespace(p=painter, camera=camera, scale=scale, project=project)
            handle.draw(view)
            self.assertEqual(painter.pen(), pen)
            self.assertEqual(painter.brush().color(), QColor("green"))
            self.assertEqual(painter.renderHints(), hints)
            self.assertEqual((view.camera, view.scale), (camera, scale))
        finally:
            painter.end()
        return image

    def test_offset_pivot_grip_hit_and_paint(self):
        for kind in ("translate", "rotate"):
            handle = Handle(kind, Frame((11, 8, 20)), 0)
            self.assertFalse(handle.hit(QPointF()))
            image = self.render(handle)
            self.assertEqual(handle.pivot, QPointF(284, 148))
            self.assertFalse(handle.hit(handle.pivot))
            self.assertTrue(handle.hit(handle.knob + QPointF(3, -4)))
            self.assertFalse(handle.hit(handle.knob + QPointF(12, 0)))
            self.assertGreater(image.pixelColor(handle.pivot.toPoint()).alpha(), 0)
            grip = image.pixelColor(handle.knob.toPoint().x() + 4, handle.knob.toPoint().y())
            self.assertGreater(grip.red(), grip.green())

    def test_translation_uses_original_value_and_ignores_cross_axis_motion(self):
        axis = Frame((4, 6, 0), Y, Z, X)
        for flip in (False, True):
            handle = Handle("translate", axis, -3, flip)
            self.render(handle)
            pos = handle.knob + QPointF(-3, 4)
            handle.begin(pos)
            self.assertEqual(handle.move(pos), -3)
            self.assertEqual(handle.move(pos + QPointF(0, 30)), -3)
            self.assertAlmostEqual(handle.move(pos + QPointF(16, 30)), -7 if flip else 1)
            self.assertEqual(handle.move(pos), -3)
            self.assertEqual(handle.value, -3)

    def test_translation_oblique_scale_and_end_on_fallback(self):
        camera = Frame(ZERO, X, (0, 0.8, 0.6), (0, -0.6, 0.8))
        for view, pixels in ((camera, -12), (ABS, -20), (ABS.reversed(), 20)):
            handle = Handle("translate", ABS, 0)
            self.render(handle, view, 5)
            pos = handle.knob
            handle.begin(pos)
            self.assertAlmostEqual(handle.move(pos + QPointF(0, pixels)), 4)

    def test_rotation_accumulates_across_wrap_and_reverse(self):
        for flip in (False, True):
            sign = -1 if flip else 1
            initial = radians(170)
            handle = Handle("rotate", ABS, initial, flip)
            self.render(handle)
            arm = handle.knob - handle.pivot
            radius = hypot(arm.x(), arm.y())
            grab = QPointF(3, 2)
            pos = handle.knob + grab
            handle.begin(pos)
            self.assertEqual(handle.move(pos), initial)
            for step in range(1, 21):
                moved = step * pi / 4
                theta = initial * sign + moved
                pos = handle.pivot + grab + QPointF(cos(theta), -sin(theta)) * radius
                self.assertAlmostEqual(handle.move(pos), initial + sign * moved)
            self.assertAlmostEqual(handle.move(handle.pivot + grab), initial + sign * 5 * pi)

    def test_rotation_inverts_oblique_ellipse_and_retains_press_projection(self):
        camera = basis(ZERO, (1, 1, 0), (-1, 1, 2))
        handle = Handle("rotate", Frame((5, 4, 9)), 0)
        self.render(handle, camera)
        grab = QPointF(-2, 2)
        handle.begin(handle.knob + grab)
        # ISO projects X to (1/sqrt(2), 1/sqrt(6)) and Y to (1/sqrt(2), -1/sqrt(6)).
        radius = (handle.knob.x() - handle.pivot.x()) * sqrt(2)
        target = handle.pivot + grab + QPointF(radius / sqrt(2), -radius / sqrt(6))
        self.render(handle, ABS, 20)
        self.assertAlmostEqual(handle.move(target), pi / 2)

    def test_edge_on_rotation_has_a_usable_dial(self):
        axis = Frame((8, 3, 0), Y, Z, X)
        handle = Handle("rotate", axis, 0)
        self.render(handle)
        radius = handle.knob.x() - handle.pivot.x()
        self.assertGreater(radius, 20)
        handle.begin(handle.knob)
        self.assertAlmostEqual(handle.move(handle.pivot + QPointF(0, radius)), -pi / 2)

    def test_bounded_overlay_with_distant_origin_large_values_and_extreme_zoom(self):
        for kind in ("translate", "rotate"):
            for scale in (1e-12, 1e6):
                handle = Handle(kind, Frame((1e15, -1e15, 0)), -1e15, True)
                image = self.render(handle, scale=scale)
                for point in (handle.knob, handle.pivot):
                    self.assertTrue(image.rect().adjusted(7, 7, -7, -7).contains(point.toPoint()))
                handle.begin(handle.knob)
                self.assertEqual(handle.move(handle.knob), -1e15)
        with self.assertRaises(ValueError):
            Handle("translate", ABS, inf)
