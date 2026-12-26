"""Display-only sampling for untrimmed periodic pipe spans with round end cuts.

Some OCCT meshes contain hundreds of thousands of triangles for a short coil.
Use the actual B-spline parameterization and face orientation. Return no mesh
whenever trim topology, seam continuity or the chord tolerance is uncertain.
"""

from math import ceil, sqrt
import numpy as np


def _grid(surface, nu, nv):
    u0, u1, v0, v1 = surface.bounds()
    us = np.linspace(u0, u1, 2 * nu + 1).tolist()
    vs = np.linspace(v0, v1, 2 * nv + 1).tolist()
    evaluate = surface.value
    points = [tuple(evaluate(u, v)) for u in us for v in vs]
    values = np.asarray(points).reshape(len(us), len(vs), 3)
    p = values[::2, ::2]

    def error(delta):
        return np.linalg.norm(delta, axis=2).max()

    eu = error(values[1::2, ::2] - (p[1:] + p[:-1]) / 2)
    ev = error(values[::2, 1::2] - (p[:, 1:] + p[:, :-1]) / 2)
    diagonal = error(values[1::2, 1::2] - (p[1:, 1:] + p[:-1, :-1]) / 2)
    return p, eu, ev, diagonal


def _ends(face, surface):
    import Part

    if (
        len(face.Wires) != 1
        or len(face.Edges) != 3
        or not surface.isUPeriodic()
        or surface.isVPeriodic()
        or surface.NbUKnots != 2
        or surface.NbVKnots > 8
        or surface.UDegree != 6
        or not np.allclose(surface.bounds(), face.ParameterRange, rtol=0, atol=1e-8)
    ):
        return
    u0, u1, v0, v1 = face.ParameterRange
    result = {}
    for edge in face.Edges:
        if edge.isSeam(face):
            continue
        if not edge.isClosed():
            return
        line, a, b = face.curveOnSurface(edge)
        if not isinstance(line, (Part.Geom2d.Line2d, Part.Geom2d.Line2dSegment)):
            return
        start, end = line.value(a), line.value(b)
        if (
            abs(start.y - end.y) > 1e-8
            or abs(min(start.x, end.x) - u0) > 1e-8
            or abs(max(start.x, end.x) - u1) > 1e-8
        ):
            return
        if abs(start.y - v0) < 1e-8:
            result[0] = edge
        if abs(start.y - v1) < 1e-8:
            result[-1] = edge
    if len(result) == 2:
        return result


def _sample(faces, tol):
    import Part

    spans, caps = [], []
    nu, nv = 16, 24
    for index, face in enumerate(faces, 1):
        surface = face.Surface
        if isinstance(surface, Part.Plane) and len(face.Edges) == 1:
            caps.append((index, face))
            continue
        if not isinstance(surface, Part.BSplineSurface):
            return
        ends = _ends(face, surface)
        if not ends:
            return
        _, du, dv, _ = _grid(surface, 16, 24)
        nu = max(nu, ceil(16 * sqrt(du / (0.34 * tol))))
        nv = max(nv, ceil(24 * sqrt(dv / (0.34 * tol))))
        spans.append((index, face, surface, ends))
    if len(caps) != 2 or not spans or nu * nv * len(spans) > 300000:
        return
    # All spans use the same ring subdivision. The last sample is the seam.
    indices = np.arange(nu * (nv + 1)).reshape(nu, nv + 1)
    next_ring = np.roll(indices, -1, axis=0)
    a, b = indices[:, :-1].ravel(), indices[:, 1:].ravel()
    c, d = next_ring[:, :-1].ravel(), next_ring[:, 1:].ravel()
    triangles = np.vstack((np.column_stack((a, c, d)), np.column_stack((a, d, b))))
    result = {}
    rings = {}
    for index, face, surface, ends in spans:
        p, du, dv, diagonal = _grid(surface, nu, nv)
        if max(du, dv, diagonal) > 0.96 * tol or not np.allclose(p[0], p[-1], rtol=0, atol=1e-7):
            return
        for j, edge in ends.items():
            ring = p[:-1, j]
            previous = rings.pop(hash(edge), None)
            if previous:
                if not previous[0].isSame(edge) or not np.allclose(
                    previous[1], ring, rtol=0, atol=1e-6
                ):
                    return
            else:
                rings[hash(edge)] = (edge, ring)
        cells = triangles if face.Orientation == "Forward" else triangles[:, ::-1]
        result[index] = (p[:-1].reshape(-1, 3), cells)
    for index, face in caps:
        edge = face.Edges[0]
        boundary = rings.pop(hash(edge), None)
        if not boundary or not boundary[0].isSame(edge):
            return
        ring = boundary[1]
        center = np.array(tuple(face.CenterOfMass))
        vectors = ring - center
        if np.ptp(np.linalg.norm(vectors, axis=1)) > tol:
            return
        sense = np.cross(vectors, np.roll(vectors, -1, axis=0)) @ np.array(
            tuple(face.normalAt(0, 0))
        )
        if not (np.all(sense > 0) or np.all(sense < 0)):
            return
        ids = np.arange(nu)
        cells = np.column_stack((ids, np.roll(ids, -1), np.full(nu, nu)))
        result[index] = (np.vstack((ring, center)), cells if sense[0] > 0 else cells[:, ::-1])
    return result if not rings else None


def coil_mesh(shape, faces, tolerance):
    if not 4 <= len(faces) <= 34 or len(shape.Solids) != 1:
        return
    import Part

    try:
        return _sample(faces, tolerance)
    except (Part.OCCError, RuntimeError, TypeError, ValueError, ArithmeticError, AttributeError):
        return
