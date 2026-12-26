"""Check the fast display path against the actual installed OCCT surfaces."""

import numpy as np
from unittest import TestCase

from assembly.components.deform_parts import SPRING, spring
from core.model import Document
from ui.commands.assembly.deform_mesh import coil_mesh
from ui.scene import _tessellate


class CoilDisplayTests(TestCase):
    def test_transformed_coil_midpoints_normals_and_face_ids(self):
        import Part
        from FreeCAD import Vector

        d = Document()
        self.addCleanup(d.close)
        change = spring(d, "Spring", SPRING, lengths=(30,))
        original = next(change.model.scene())["shape"]
        shape = original.copy()
        shape.rotate(Vector(), Vector(0, 1, 0), 27)
        shape.translate(Vector(25, 10, 42))
        before = shape.exportBrepToString()
        tol = shape.optimalBoundingBox(False).DiagonalLength / 5000
        sampled = coil_mesh(shape, shape.Faces, tol)
        self.assertTrue(sampled)
        mesh = _tessellate(shape)
        self.assertEqual(set(mesh.faces), set(range(1, len(shape.Faces) + 1)))
        self.assertLess(len(mesh.triangles), 90000)
        for fid, face in enumerate(shape.Faces, 1):
            cells = mesh.triangles[mesh.faces == fid]
            for tri in cells[:: max(1, len(cells) // 6)]:
                a, b, c = mesh.points[tri]
                point = Vector(*((a + b + c) / 3))
                measured = Part.Vertex(point).distToShape(face)[0]
                self.assertLessEqual(measured, tol)
                u, v = face.Surface.parameter(point)
                normal = np.array(tuple(face.normalAt(u, v)))
                self.assertGreater(np.dot(np.cross(b - a, c - a), normal), 0)
        self.assertEqual(before, shape.exportBrepToString())

    def test_unrelated_body_uses_fallback(self):
        import Part

        block = Part.makeBox(10, 6, 2)
        self.assertIsNone(coil_mesh(block, block.Faces, 0.003))
        self.assertEqual(set(_tessellate(block).faces), set(range(1, 7)))
