"""Faceted shell creation under a fixed work budget and explicit solid conversion."""

from FreeCAD import Vector
import Part
import numpy as np

from neutral_io import facets

MAX_FACES = 4500


def carrier(points, triangles):
    if len(triangles) > MAX_FACES:
        raise ValueError(f"Reduce resolution to at most {MAX_FACES:,} faces")
    p, t = facets.validate(points, triangles)
    info = facets.check((p, t), True)
    shape = Part.Shape()
    shape.makeShapeFromMesh(([Vector(*pt) for pt in p], list(map(tuple, t.tolist()))), 1e-7)
    if (
        not shape.isValid()
        or len(shape.Faces) != len(t)
        or 2 * len(shape.Edges) != 3 * len(t)
        or len(shape.Vertexes) != len(p)
    ):
        raise ValueError("The calculated triangles cannot form a closed consistent shell")
    return shape, dict(triangles=len(t), volume=info["volume_mm3"])


def closed(points, triangles):
    shape, report = carrier(points, triangles)
    body = facets.convert(shape)
    if not np.isclose(body.Volume, report["volume"], rtol=1e-6, atol=1e-6):
        raise ValueError("Faceted conversion changed the measured volume")
    report["faces"] = len(body.Faces)
    return body, report
