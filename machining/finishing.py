"""Transitions along shared edges and two-sided drafts from a parting plane."""

from math import pi, tan

from FreeCAD import Vector
import Part

from detailing.solids import panel, solid
from direct.seeds import resolve, key, _same
from modeling.sections import TOL


def selected(body, v):
    seeds = v.raw["face"]
    if isinstance(seeds, str):
        seeds = [seeds] if seeds else []
    if not isinstance(seeds, (list, tuple)):
        raise ValueError("Select faces on the target body")
    result = []
    for seed in seeds:
        f = resolve(body, seed)
        if any(f.isSame(other) for other in result):
            raise ValueError("Choose each face only once")
        result.append(f)
    return result


def blend(body, v):
    supports = selected(body, v)
    if len(supports) != 2:
        raise ValueError("Select two neighboring support faces")
    first, second = supports
    shared = [e for e in first.Edges if any(e.isSame(other) for other in second.Edges)]
    if len(shared) != 1 or shared[0].Length <= TOL:
        raise ValueError("The selected faces must meet at one common edge")
    radius = v.positive("radius")
    result = solid(body.makeFillet(radius, shared))
    carrier = []
    for support in supports:
        hits = [f for f in result.Faces if _same(key(f), key(support))]
        if len(hits) != 1:
            raise ValueError("The blend removes or splits a selected support")
        carrier.append(hits[0])

    def tangent(a, b):
        for e in a.Edges:
            if e.Length <= TOL or not any(e.isSame(x) for x in b.Edges):
                continue
            for fraction in (0.25, 0.5, 0.75):
                p = e.valueAt(e.getParameterByLength(e.Length * fraction))
                x = a.normalAt(*a.Surface.parameter(p))
                y = b.normalAt(*b.Surface.parameter(p))
                if x.dot(y) < 1 - 1e-7:
                    return False
            return True
        return False

    for f in result.Faces:
        surface = f.Surface
        fitted = getattr(
            surface, "MinorRadius" if isinstance(surface, Part.Toroid) else "Radius", None
        )
        if fitted is None or abs(fitted - radius) > TOL:
            continue
        if all(tangent(f, c) for c in carrier):
            return result
    raise ValueError("No tangent constant-radius transition was found between the selected faces")


def _qualifies(body, f, pull):
    if not isinstance(f.Surface, Part.Plane) or len(f.Wires) != 1:
        return False
    n = f.normalAt(0, 0)
    return (
        abs(n.dot(pull)) <= TOL
        and all(n.dot(v.Point - f.CenterOfMass) <= TOL for v in body.Vertexes)
        and all(isinstance(e.Curve, Part.Line) for e in f.Edges)
    )


def _supports(half, walls):
    matches = []
    for wall in walls:
        hits = [f for f in half.Faces if _same(key(wall), key(f))]
        if len(hits) != 1:
            raise ValueError("Each wall must cross the parting plane without interruptions")
        matches.append(hits[0])
    return matches


def _side(half, wall_faces, origin, pull, angle):
    if abs(angle) < 1e-10:
        return half
    slope = tan(angle)
    walls = _supports(half, wall_faces)
    planes = []
    for face in walls:
        n = face.normalAt(0, 0)
        anchor = face.CenterOfMass + pull * pull.dot(origin - face.CenterOfMass)
        planes.append((anchor, (n + pull * slope).normalize()))
    result = half
    if slope < 0:
        reach = max(pull.dot(v.Point - origin) for v in half.Vertexes) * (-slope)
        result = solid(half.offsetFaces(tuple(walls), reach + 1e-5))
    for anchor, n in planes:
        tool = panel(result, anchor, n).extrude(n * (2 * result.BoundBox.DiagonalLength + 1))
        result = solid(result.cut(tool))
    if len(result.Faces) != len(half.Faces):
        raise ValueError("The draft would remove a neighboring face or expose an opening")
    for anchor, n in planes:
        matches = [
            f
            for f in result.Faces
            if isinstance(f.Surface, Part.Plane)
            and (f.normalAt(0, 0) - n).Length < TOL
            and abs(n.dot(f.CenterOfMass - anchor)) < TOL
        ]
        if len(matches) != 1:
            raise ValueError("The taper failed to retain a unique drafted wall")
    return result


def draft_body(body, v, plane):
    pull = Vector(*plane.z)
    origin = Vector(*plane.o)
    angles = [v.number(k, "angle") for k in ("angle", "opposite_angle")]
    if any(abs(a) >= pi / 2 - 1e-6 for a in angles):
        raise ValueError("Use draft angles strictly between −90 and +90 degrees")
    walls = selected(body, v) or [f for f in body.Faces if _qualifies(body, f, pull)]
    if not walls or not all(_qualifies(body, f, pull) for f in walls):
        raise ValueError("Select exterior polygonal walls perpendicular to the parting plane")
    for wall in walls:
        heights = [pull.dot(v.Point - origin) for v in wall.Vertexes]
        if min(heights) > TOL or max(heights) < -TOL:
            raise ValueError("Each wall must meet the parting plane")
    levels = [pull.dot(v.Point - origin) for v in body.Vertexes]
    neutral = panel(body, origin, pull)
    results = []
    changed = False
    for axis, angle, h in ((pull, angles[0], max(levels)), (-pull, angles[1], -min(levels))):
        if h <= TOL:
            continue
        changed = changed or abs(angle) > 1e-10
        half = solid(body.common(neutral.extrude(axis * (body.BoundBox.DiagonalLength + 1))))
        results.append(_side(half, walls, origin, axis, angle))
    if not changed:
        raise ValueError("Enter a nonzero angle on a side containing material")
    if len(results) == 1:
        return results[0]
    return solid(results[0].fuse(results[1]).removeSplitter())
