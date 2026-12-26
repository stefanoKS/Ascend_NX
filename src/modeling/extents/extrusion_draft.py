"""Exact circular and straight-sided drafts with the section as neutral plane."""

from math import atan2, pi, tan, isclose, tau
import Part
from FreeCAD import Vector

from core.cad_values import point, location, axis
from modeling.sections import TOL


def _polygon(wire, z, offsets, solid, frame=None):
    pts = [point(v) for v in wire.OrderedVertexes]
    edges = [b - a for a, b in zip(pts, pts[1:] + pts[:1])]
    if len(edges) < 3 or any(abs(e.dot(z)) > 1e-6 or e.Length < TOL for e in edges):
        raise ValueError("Use a simple polygon normal to the draft direction")
    for e in edges:
        e.normalize()
    turns = [a.cross(b).dot(z) for a, b in zip(edges[-1:] + edges[:-1], edges)]
    if not min(turns) > 1e-9 and not max(turns) < -1e-9:
        raise ValueError("Choose a convex polygon without collinear segments for draft")
    normals = [e.cross(z) * (1 if turns[0] > 0 else -1) for e in edges]
    # Match independent angle rows to outward normals, independent of the
    # wire seam or OCCT traversal sense. Begin at local X and proceed CCW.
    order = None
    if frame is not None:
        x, y = Vector(*frame.x), Vector(*frame.y)
        angles = [(atan2(n.dot(y), n.dot(x)) + 1e-10) % tau for n in normals]
        order = sorted(range(len(normals)), key=angles.__getitem__)

    def layer(height, amount):
        distances = [amount] * len(pts)
        if order is not None:
            for i, value in zip(order, amount, strict=True):
                distances[i] = value
        row = []
        for i, p in enumerate(pts):
            a, b = normals[i - 1], normals[i]
            da, db = distances[i - 1], distances[i]
            c = a.dot(b)
            if 1 - c * c < 1e-14:
                raise ValueError("Draft needs well separated polygon corners")
            # Intersection of the two translated supporting lines in this layer.
            shift = (a * (da - c * db) + b * (db - c * da)) / (1 - c * c)
            row.append(p + z * height + shift)
        if any((b - a).dot(e) <= TOL for a, b, e in zip(row, row[1:] + row[:1], edges)):
            raise ValueError("Draft collapses a section edge")
        return row

    lo, hi = [layer(*pair) for pair in offsets]

    def face(row):
        return Part.Face(Part.makePolygon(row + row[:1]))

    sides = [face([lo[i - 1], lo[i], hi[i], hi[i - 1]]) for i in range(len(lo))]
    if not solid:
        return Part.makeShell(sides)
    caps = [face(lo), face(hi)]
    shell = Part.makeShell(sides + caps)
    result = Part.makeSolid(shell)
    if result.Volume < 0:
        result.reverse()
    mid = face([(a + b) * 0.5 for a, b in zip(lo, hi)])
    expected = (caps[0].Area + 4 * mid.Area + caps[1].Area) * (offsets[1][0] - offsets[0][0]) / 6
    if not isclose(result.Volume, expected, abs_tol=1e-6, rel_tol=1e-8):
        raise ValueError("The drafted volume is inconsistent with its sections")
    return result


def draft(v, section, frame, angle):
    if not 1e-9 < abs(angle) < pi / 2 - 1e-5:
        raise ValueError("Choose a nonzero draft between −90 and +90 degrees")
    lo, hi = sorted((v.number("start"), v.number("end")))
    if hi - lo <= TOL:
        raise ValueError("Extrude limits must be distinct")
    source = section.copy().makeWires("Draft")
    if len(source.Wires) != 1 or not source.Wires[0].isClosed():
        raise ValueError("Choose a closed circle or convex polygon for draft")
    wire = source.Wires[0]
    z = Vector(*frame.z)
    solid = v.choice("output") == "Solid"
    offsets = [(h, h * tan(angle)) for h in (lo, hi)]
    if len(wire.Edges) == 1 and isinstance(wire.Edges[0].Curve, Part.Circle):
        c = wire.Edges[0].Curve
        r1, r2 = [c.Radius + d for _, d in offsets]
        if min(r1, r2) <= TOL or z.cross(axis(c)).Length > TOL:
            raise ValueError("Draft must keep both circular ends normal and positive in radius")
        body = Part.makeCone(r1, r2, hi - lo, location(c) + z * lo, z)
        result = body if solid else next(f for f in body.Faces if isinstance(f.Surface, Part.Cone))
    elif all(isinstance(e.Curve, Part.Line) for e in wire.Edges):
        result = _polygon(wire, z, offsets, solid)
    else:
        raise ValueError("Use a circle or straight-edged convex polygon for draft")
    if result.isNull() or not result.isValid() or bool(result.Solids) != solid:
        raise ValueError("Draft would create an invalid body")
    result.check(True)
    return result
