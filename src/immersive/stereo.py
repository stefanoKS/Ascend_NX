"""Parallel optical axes with independent off-axis projections for each eye."""

from dataclasses import dataclass
from math import dist, isfinite, radians
import numpy as np
from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage, QPainter
from core.frames import ABS, ZERO, Z, Frame, add, basis, dot, mul, rotate, sub

MODES = ("Side by side", "Red / cyan", "Single eye")


@dataclass
class Rig:
    camera: Frame = ABS
    focus: tuple = ZERO
    radius: float = 1.0
    scale: float = 1.0
    pan: tuple = (0.0, 0.0)
    distance: float = 3.0
    separation: float = 0.08
    convergence: float = 0.0

    def eye(self, side, w, h):
        if (
            side not in (-1, 0, 1)
            or min(w, h) <= 0
            or not all(
                isfinite(x)
                for x in (self.radius, self.scale, self.distance, self.separation, self.convergence)
            )
            or min(self.radius, self.scale) <= 0
            or not 1.25 <= self.distance <= 10
            or not 0 <= self.separation <= 0.3
            or not -0.9 <= self.convergence <= 0.9
        ):
            raise ValueError("Use positive camera size and valid stereo settings")
        d = self.distance * self.radius
        offset = side * self.separation * self.radius * 0.5
        focus = add(self.focus, mul(self.camera.x, offset))
        shift = offset * self.scale / (1 - self.convergence / self.distance)
        return Eye(
            w, h, self.camera, focus, d, self.scale, QPointF(self.pan[0] + shift, self.pan[1])
        )

    def fit(self, points, w, h, *, selection=None, focus=None):
        if not len(points):
            raise ValueError("Show geometry before fitting the review")
        chosen = points if selection is None else selection
        if not len(chosen):
            raise ValueError("The selected geometry is hidden")
        if focus is None:
            a = np.asarray(chosen)
            focus = tuple(map(float, (a.max(axis=0) + a.min(axis=0)) * 0.5))
        self.focus = focus
        # Even when fitting just one part, keep every visible point in front of both eyes.
        self.radius = max(max(dist(self.focus, p) for p in points), 1e-5)
        self.pan = (0.0, 0.0)
        self.scale = 1.0
        coords = []
        for side in (-1, 1):
            view = self.eye(side, w, h)
            coords.extend(view.project(p) - QPointF(w / 2, h / 2) for p in chosen)
        half_x = max(1e-5, max(abs(p.x()) for p in coords))
        half_y = max(1e-5, max(abs(p.y()) for p in coords))
        self.scale = 0.43 * min(w / half_x, h / half_y)

    def orbit(self, dx, dy):
        x = rotate(self.camera.x, self.camera.y, -dx * 0.008)
        y = rotate(self.camera.y, x, -dy * 0.008)
        self.camera = basis(ZERO, x, y)

    def turn(self, angle):
        self.camera = basis(
            ZERO, rotate(self.camera.x, Z, radians(angle)), rotate(self.camera.y, Z, radians(angle))
        )

    def shift(self, dx, dy):
        self.pan = (self.pan[0] + dx, self.pan[1] + dy)

    def zoom(self, factor, anchor=(0.0, 0.0)):
        new = max(1e-4 / self.radius, min(self.scale * factor, 1e7 / self.radius))
        ratio = new / self.scale
        self.pan = tuple(target + (old - target) * ratio for old, target in zip(self.pan, anchor))
        self.scale = new


@dataclass
class Eye:
    w: int
    h: int
    camera: Frame
    focus: tuple
    eye_distance: float
    scale: float
    pan: QPointF
    selected: str = ""
    hover: str = ""
    clip: object = None

    def width(self):
        return self.w

    def height(self):
        return self.h

    def project(self, p):
        delta = sub(p, self.focus)
        factor = self.scale / max(1e-8, 1 - dot(self.camera.z, delta) / self.eye_distance)
        return QPointF(
            self.w / 2 + self.pan.x() + dot(self.camera.x, delta) * factor,
            self.h / 2 + self.pan.y() - dot(self.camera.y, delta) * factor,
        )

    def render(self, scene, style, lighting):
        self.display_style = style
        self.lighting = lighting
        image = QImage(self.w, self.h, QImage.Format_RGBA8888)
        if image.isNull():
            raise ValueError("Unable to allocate an eye image")
        image.fill(0xFFEEF3F7)
        self.p = QPainter(image)
        try:
            scene.draw(self)
        finally:
            self.p.end()
        return image


def anaglyph(left, right):
    """Red from the first eye and cyan from the second. Use monochrome luminance."""
    if left.size() != right.size() or left.isNull():
        raise ValueError("Use two eye images with the same dimensions")
    out = QImage(left.size(), QImage.Format_RGBA8888)
    if out.isNull():
        raise ValueError("Unable to allocate a combined image")
    a = np.frombuffer(out.bits(), dtype=np.uint8).reshape(out.height(), out.width(), 4)
    for i, src in enumerate([left, right]):
        image = src.convertToFormat(QImage.Format_RGBA8888)
        rgb = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(out.height(), out.width(), 4)
        a[:, :, i] = (rgb[:, :, :3] @ np.array([54, 183, 19], dtype=np.uint16)) >> 8
    a[:, :, 2] = a[:, :, 1]
    a[:, :, 3] = 255
    return out
