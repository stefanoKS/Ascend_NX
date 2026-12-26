"""Bounds and exact geometry shared by members, end cuts and welds."""

from math import dist

import Part
from FreeCAD import Vector

from core.cad_values import bounds, center_of_mass
from core.frames import along, mul, add
from core.geometry_datums import face_by_token
from modeling.sections import placed, TOL


def positive_or_zero(v, k):
    a = v.number(k)
    if a < 0:
        raise ValueError(f"Enter a non-negative {k.replace('_', ' ')}")
    return a


def panel(coords):
    points = [Vector(*p) for p in coords]
    return Part.Face(Part.makePolygon(points + [points[0]]))


def only_solid(shape, action):
    solids = shape.Solids
    if (
        len(solids) != 1
        or solids[0].Volume <= TOL
        or not solids[0].isValid()
        or len(shape.Faces) != len(solids[0].Faces)
    ):
        raise ValueError(f"{action} requires one valid connected solid")
    return solids[0]


def combine(parts):
    return parts[0] if len(parts) == 1 else Part.makeCompound(parts)


def support_plane(shape, token):
    if not isinstance(token, str) or not token:
        raise ValueError("Pick a planar support face")
    face = face_by_token(shape, token)
    if not isinstance(face.Surface, Part.Plane):
        raise ValueError("A planar support face is required")
    return face


def oriented_cut(body, origin, normal):
    """Intersect with the inward half of an oriented bounding cube enclosing the body."""
    box = bounds(body)
    r = dist(origin, tuple(box.Center)) + box.DiagonalLength + 1
    clip = Part.makeBox(2 * r, 2 * r, r, Vector(-r, -r, 0))
    return body.common(placed(clip, along(origin, normal)))


def disjoint(first, second):
    if not bounds(first).intersect(bounds(second)):
        return True
    return sum(s.Volume for s in first.common(second).Solids) <= 1e-7


def trim(v, target, other, frame):
    target = only_solid(target, "Trim Member")
    treatment = v.raw["treatment"]
    offset = v.number("offset")
    if treatment == "Cope":
        if offset < 0:
            raise ValueError("Enter a non-negative cope clearance")
        if not other.Solids:
            raise ValueError("Cope requires a solid cutter")
        if offset:
            tool = only_solid(other, "Cope clearance")
            other = only_solid(tool.makeOffsetShape(offset, 1e-6), "Offset cutter")
        result = target.cut(other)
    else:
        if treatment == "Plane":
            o, n = frame.o, frame.z
        else:
            face = support_plane(other, v.raw["support"])
            o, n = tuple(center_of_mass(face)), tuple(face.normalAt(0, 0))
        if v.flag("flip"):
            n = mul(n, -1)
        result = oriented_cut(target, add(o, mul(n, offset)), n)
    if not result.Solids:
        raise ValueError(
            "This treatment removes the entire member. Reverse the cut or check the offset"
        )
    result = only_solid(result, "End treatment")
    removed = target.Volume - result.Volume
    if removed <= TOL:
        raise ValueError("No material removed. Check the trim support and retained side")
    return result, dict(kind="trim", target=v.raw["target"], treatment=treatment, removed=removed)
