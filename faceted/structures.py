"""Orthogonal clipped struts and Catmull–Clark cage refinement."""

from itertools import product

from FreeCAD import Vector
import Part
import numpy as np

from core.rigid import inverse
from detailing.solids import solid
from modeling.sections import placed, TOL
from .triangles import closed


def lattice(source, frame, v):
    v.flag("keep_original")
    body = placed(solid(source.copy()), inverse(frame))
    bounds = body.optimalBoundingBox(False, False)
    start = np.array([bounds.XMin, bounds.YMin, bounds.ZMin])
    dims = np.array([bounds.XLength, bounds.YLength, bounds.ZLength])
    count = np.asarray([v.count(axis + "_cells", 1, 4) for axis in "xyz"])
    thickness = v.positive("thickness")
    if min(dims / count) <= thickness + TOL:
        raise ValueError("Use struts thinner than every cell pitch")
    # Full-length bars coincide only at cell nodes. Terminate the outer
    # bars half a section beyond the bounds, then intersect once.
    bars = []
    for i in range(3):
        a, b = (i + 1) % 3, (i + 2) % 3
        for u, w in product(range(count[a] + 1), range(count[b] + 1)):
            origin = start - thickness / 2
            origin[a] += u * dims[a] / count[a]
            origin[b] += w * dims[b] / count[b]
            span = [thickness] * 3
            span[i] += dims[i]
            bars.append(Part.makeBox(*span, Vector(*origin)))
    grid = bars[0].fuse(tuple(bars[1:]))
    trimmed = body.common(grid).removeSplitter()
    if len(trimmed.Solids) != 1:
        raise ValueError("The envelope leaves disconnected struts. Change the cell count or frame")
    result = solid(trimmed)
    result.check(True)
    density = result.Volume / body.Volume
    if not 0 < density < 1:
        raise ValueError("Choose a larger envelope or thinner struts")
    return placed(result, frame), dict(
        density=density, volume=result.Volume, cells=int(np.prod(count)), bars=len(bars)
    )


CAGE_FACES = ((3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))


def _refine(points, faces):
    face_points = points[faces].mean(axis=1)
    incident = [[] for _ in points]
    neighbors = [set() for _ in points]
    pair = {}
    for i, face in enumerate(faces):
        for a, b in zip(face, np.roll(face, -1)):
            incident[a].append(i)
            neighbors[a].update([b])
            neighbors[b].update([a])
            pair.setdefault(tuple(sorted((a, b))), []).append(i)
    edge_points = []
    ids = {}
    for (a, b), (j, k) in pair.items():
        ids[a, b] = ids[b, a] = len(points) + len(edge_points)
        edge_points.append((points[a] + points[b] + face_points[j] + face_points[k]) / 4)
    moved = []
    for i, p in enumerate(points):
        n = len(incident[i])
        f = face_points[incident[i]].mean(axis=0)
        r = (points[list(neighbors[i])].mean(axis=0) + p) / 2
        moved.append((f + 2 * r + (n - 3) * p) / n)
    result = np.vstack((moved, edge_points, face_points))
    patches = []
    for i, face in enumerate(faces):
        center = len(points) + len(edge_points) + i
        for j, p in enumerate(face):
            patches.append((p, ids[p, face[(j + 1) % 4]], center, ids[p, face[j - 1]]))
    return result, np.asarray(patches)


def subdivision(frame, v):
    cage = np.asarray([tuple(frame.point(tuple(p))) for p in v.points("points", 3)])
    if cage.shape != (8, 3) or len(np.unique(cage, axis=0)) != 8:
        raise ValueError("Enter eight distinct cage corners, four per ring")
    levels = v.count("iterations", 1, 3)
    vertices, faces = cage, np.asarray(CAGE_FACES)
    for _ in range(levels):
        vertices, faces = _refine(vertices, faces)
    triangles = np.vstack((faces[:, [0, 1, 2]], faces[:, [0, 2, 3]]))
    result, report = closed(vertices, triangles)
    report.update(quads=len(faces), cage=cage)
    return result, report
