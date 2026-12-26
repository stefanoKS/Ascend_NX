"""Shared geometric selections on exact part geometry."""

import re

from FreeCAD import Vector
import Part

from .sections import TOL


def _sides(target):
    """Name a complete rectangular UV perimeter or return no side references."""
    if len(target.Faces) != 1 or len(target.Edges) != 4:
        return {}
    face = target.Faces[0]
    if len(face.Wires) != 1:
        return {}
    u, v, w, x = face.ParameterRange
    corners = {
        "U min": (face.valueAt(u, w), face.valueAt(u, x)),
        "U max": (face.valueAt(v, w), face.valueAt(v, x)),
        "V min": (face.valueAt(u, w), face.valueAt(v, w)),
        "V max": (face.valueAt(u, x), face.valueAt(v, x)),
    }
    sides = {}
    for edge in face.Edges:
        if edge.isClosed() or edge.isSeam(face):
            return {}
        start, end = edge.firstVertex(True).Point, edge.lastVertex(True).Point
        keys = [
            k
            for k, (a, b) in corners.items()
            if min(
                max((start - a).Length, (end - b).Length), max((start - b).Length, (end - a).Length)
            )
            <= 1e-6
        ]
        if len(keys) != 1 or keys[0] in sides:
            return {}
        side = keys[0]
        for fraction in (0.25, 0.5, 0.75):
            p = edge.valueAt(edge.getParameterByLength(edge.Length * fraction))
            a, b = face.Surface.parameter(p)
            on_support = {"U min": (u, b), "U max": (v, b), "V min": (a, w), "V max": (a, x)}[side]
            if (face.valueAt(*on_support) - p).Length > 1e-6:
                return {}
        sides[side] = edge
    return sides


def side_token(shape, subname):
    if shape is None or not isinstance(subname, str) or not re.fullmatch(r"Edge[1-9]\d*", subname):
        return None
    try:
        if shape.isNull() or int(subname[4:]) > len(shape.Edges):
            return None
        edge = shape.getElement(subname)
        return next((key for key, side in _sides(shape).items() if edge.isSame(side)), None)
    except (Part.OCCError, RuntimeError, ValueError, IndexError):
        return None


def boundary_rows(v):
    rows = v.raw.get("edges")
    if not isinstance(rows, (list, tuple)):
        raise ValueError("Select boundary edges")
    return rows


def boundaries(target, rows, q):
    """Read a side token or an existing point-on-edge seed in part units."""
    selected = []
    for row in rows:
        if not isinstance(row, (tuple, list)):
            raise ValueError("Pick a sheet boundary or provide its XYZ point")
        if len(row) == 1 and isinstance(row[0], str):
            edge = _sides(target).get(row[0].strip())
            if edge is None:
                raise ValueError("Missing or ambiguous surface side. Reselect the boundary")
        elif len(row) == 3:
            p = Vector(*(q.read(n, "length") for n in row))
            edge = picked_edges(target, [p])[0]
        else:
            raise ValueError("Choose a U or V side or enter three coordinates for the boundary")
        if any(edge.isSame(e) for e in selected):
            raise ValueError("The same edge was selected twice")
        selected.append(edge)
    return selected


def picked_edges(target, points):
    selected = []
    for point in points:
        vertex = Part.Vertex(point)
        matches = [e for e in target.Edges if e.distToShape(vertex)[0] <= TOL]
        if len(matches) != 1:
            raise ValueError("Select a point on exactly one edge, away from its endpoints")
        if any(matches[0].isSame(e) for e in selected):
            raise ValueError("The same edge was selected twice")
        selected.append(matches[0])
    return selected


def picked_faces(target, seeds):
    from direct.seeds import resolve

    if not seeds and len(target.Faces) == 1:
        return target.Faces
    if isinstance(seeds, str):
        seeds = [seeds] if seeds else []
    if not isinstance(seeds, (tuple, list)) or not seeds:
        raise ValueError("Select a face on the target")
    selected = []
    for seed in seeds:
        face = resolve(target, seed)
        if any(face.isSame(item) for item in selected):
            raise ValueError("The same face was selected twice")
        selected.append(face)
    return selected


def single_face(target, seeds):
    faces = picked_faces(target, seeds)
    if len(faces) != 1:
        raise ValueError("Select a single support face")
    return faces[0]
