"""Validate and extrude the exact boundary of a thresholded cell set."""

import numpy as np
from FreeCAD import Vector
import Part

from core.frames import ZERO
from modeling.sections import placed


def _loops(mask):
    # Boundary half-edges oriented with material on the left. Refuse
    # diagonal-only contacts instead of inventing bridges or islands.
    rows, cols = mask.shape
    edges = {}
    for y, x in zip(*np.nonzero(mask)):
        p = [(x, y), (x + 1, y), (x + 1, y + 1), (x, y + 1)]
        for i, (xx, yy) in enumerate(((x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y))):
            if 0 <= xx < cols and 0 <= yy < rows and mask[yy, xx]:
                continue
            if p[i] in edges:
                raise ValueError(
                    "Point-only contacts in the cutoff. Lower the cutoff or change the mesh"
                )
            edges[p[i]] = p[(i + 1) % 4]
    while edges:
        first = next(iter(edges))
        loop = [first]
        while True:
            pt = edges.pop(loop[-1])
            if pt == first:
                break
            loop.append(pt)
        corners = [
            b
            for a, b, c in zip(loop[-1:] + loop[:-1], loop, loop[1:] + loop[:1])
            if a[0] != c[0] and a[1] != c[1]
        ]
        yield corners + [corners[0]]


def snapshot(mesh, prepared, layout):
    from scipy.ndimage import label

    c = mesh.case
    threshold = prepared.layout.threshold
    mask = layout.densities >= threshold
    if not np.all(mask[prepared.layout.protected]):
        raise ValueError("The cutoff removes required cells")
    grid = mask.reshape(c.ny, c.nx)
    if label(grid)[1] != 1:
        raise ValueError("Disconnected cutoff. Reduce the threshold to retain a continuous body")
    if mask.all():
        raise ValueError("The cutoff leaves the entire rectangle. Increase the threshold")
    loops = [
        Part.makePolygon([Vector(x * mesh.dx, y * mesh.dy, 0) for x, y in loop])
        for loop in _loops(grid)
    ]
    face = Part.makeFace(loops, "Part::FaceMakerBullseye")
    area = mask.sum() * mesh.dx * mesh.dy
    if len(face.Faces) != 1 or abs(face.Area - area) > area * 1e-7:
        raise ValueError("Failed to preserve the retained area")
    body = face.extrude(Vector(0, 0, -c.thickness))
    if (
        len(body.Solids) != 1
        or not body.isValid()
        or abs(body.Volume - area * c.thickness) > body.Volume * 1e-7
    ):
        raise ValueError("The cutoff did not produce a single valid solid")
    body.check(True)
    # Reanalyse the actual binary design with no residual stiffness in voids.
    check = mesh.solve(retained=mask)
    frame = prepared.frame.offset((0, 1.25 * c.h, 0), ZERO)
    return placed(body.Solids[0], frame), check
