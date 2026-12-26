"""Synthetic local bodies, retained STEP imports and seed selection by geometry."""

from pathlib import Path
from tempfile import TemporaryDirectory

import Part
from FreeCAD import Vector
from core.design import packed_shape
from core.model import Document
from direct.seeds import face_seed
from exchange.step import write_step
from tests.accept_modeling.checks import Trial


def cylinder_walls(s):
    return [f for f in s.Faces if isinstance(f.Surface, Part.Cylinder)]


def wall(s, x=None):
    choices = [
        i
        for i, f in enumerate(s.Faces, 1)
        if isinstance(f.Surface, Part.Cylinder)
        and (x is None or abs(f.Surface.Center.x - x) < 1e-6)
    ]
    if len(choices) != 1:
        raise AssertionError("One identifiable cylindrical wall required")
    return face_seed(s, f"Face{choices[0]}")


def drill(x=10, y=12, radius=5, depth=10):
    return Part.makeCylinder(radius, depth, Vector(x, y, 10 - depth))


class BodyCase(Trial):
    def put(self, s):
        return self.d.create("imported", "Body " + str(self.d.depth + 1), brep=packed_shape(s))

    def step(self, s):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        file = Path(folder.name) / "sample.step"
        write_step(
            file,
            "Sample",
            dict(Sample=dict(name="Sample", children=[], bodies=[dict(name="Part", shape=s)])),
        )
        self.d, _ = Document.from_step(file)
        self.addCleanup(self.d.close)
        (uid,) = self.d.active.outputs
        self.assertEqual(self.d.design[self.d.target]["features"][0]["op"], "imported")
        return uid
