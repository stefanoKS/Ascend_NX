"""Nominal exact weld volumes. Contact geometry must fit both selected solids."""

from math import degrees, dist, floor, hypot, isclose

import Part
from FreeCAD import Vector
from core.cad_values import center_of_mass, location
from core.frames import Frame, add, cross, dot, mul, rotate, sub, unit
from core.geometry_datums import edge_by_token
from modeling.sections import TOL
from .geometry import combine, disjoint, only_solid, panel, positive_or_zero, support_plane


def _contact(face, patch):
    if patch.Area <= TOL or not isclose(
        face.common(patch).Area, patch.Area, rel_tol=1e-8, abs_tol=1e-7
    ):
        raise ValueError("The full weld footprint must lie on both selected support faces")


def _segments(v, total):
    start = positive_or_zero(v, "start_gap")
    free = total - start - positive_or_zero(v, "end_gap")
    if free <= TOL:
        raise ValueError("The end gaps leave no seam")
    if not v.flag("intermittent"):
        return [(start, free)]
    length = v.positive("segment_length")
    pitch = v.positive("pitch")
    if pitch - length <= TOL:
        raise ValueError("Intermittent pitch must exceed the bead length")
    count = v.count("count", 0, 64)
    capacity = 1 + floor((free - length + TOL) / pitch)
    if capacity < 1 or count > capacity:
        raise ValueError("The requested intermittent beads do not fit the seam")
    count = count or capacity
    if count > 64:
        raise ValueError("Allow up to 64 weld segments. Increase pitch or enter a smaller count")
    return [(start + i * pitch, length) for i in range(count)]


def _seam(edge, source, support, reverse):
    n = tuple(support.normalAt(0, 0))
    o = tuple(center_of_mass(support))
    faces = [a for a in source.Faces if any(edge.isSame(e) for e in a.Edges)]
    p = tuple(edge.firstVertex(True).Point)
    if abs(dot(sub(p, o), n)) > TOL:
        raise ValueError("The selected seam must lie in the support plane")
    if isinstance(edge.Curve, Part.Line):
        q = tuple(edge.lastVertex(True).Point)
        if reverse:
            p, q = q, p
        z = unit(sub(q, p))
        if abs(dot(sub(q, o), n)) > TOL:
            raise ValueError("Both ends of the seam must lie in the support plane")
        candidates = [
            a
            for a in faces
            if isinstance(a.Surface, Part.Plane) and abs(dot(tuple(a.normalAt(0, 0)), n)) < 1 - 1e-6
        ]
        if len(candidates) != 1:
            raise ValueError(
                "Missing or ambiguous leg face. Pick the edge of a planar wall at the joint"
            )
        face = candidates[0]
        wall = tuple(face.normalAt(0, 0))
        a = unit(sub(n, mul(wall, dot(n, wall))))
        b = unit(sub(wall, mul(n, dot(n, wall))))

        def make(start, length):
            root = add(p, mul(z, start))

            def sweep(shape):
                return shape.extrude(Vector(*mul(z, length)))

            return root, a, b, sweep
    elif isinstance(edge.Curve, Part.Circle) and edge.isClosed():
        circle = edge.Curve
        if hypot(*cross(tuple(circle.Axis), n)) > TOL:
            raise ValueError("The circular seam must lie in the support plane")
        candidates = [a for a in faces if isinstance(a.Surface, Part.Cylinder)]
        if len(candidates) != 1:
            raise ValueError("Pick a complete circular edge on a cylindrical wall")
        face = candidates[0]
        c = tuple(location(circle))
        radius = circle.Radius
        u = unit(sub(p, c))
        direction = mul(n, -1) if reverse else n
        if dot(tuple(face.normalAt(*face.Surface.parameter(Vector(*p)))), u) < 1 - TOL:
            raise ValueError("A circular weld requires an exterior cylindrical wall")

        def make(start, length):
            radial = rotate(u, direction, start / radius)
            root = add(c, mul(radial, radius))

            def sweep(shape):
                return shape.revolve(
                    Vector(*c), Vector(*direction), min(360, degrees(length / radius))
                )

            return root, n, radial, sweep
    else:
        raise ValueError("Pick a straight edge or a complete circular edge")
    return face, make


def fillet(v, source, other):
    if not source.Solids or not other.Solids:
        raise ValueError("Select two solid supports")
    support = support_plane(other, v.raw["support"])
    edge = edge_by_token(source, v.raw["edge_seed"])
    face, section = _seam(edge, source, support, v.flag("reverse"))
    if not disjoint(source, other):
        raise ValueError("Trim intersecting members before welding")
    segments = _segments(v, edge.Length)
    a, b = v.positive("first_leg"), v.positive("second_leg")
    beads = []
    for start, length in segments:
        root, first, second, sweep = section(start, length)
        side_a = add(root, mul(first, a))
        side_b = add(root, mul(second, b))
        for f, to in ((face, side_a), (support, side_b)):
            _contact(f, sweep(Part.makeLine(Vector(*root), Vector(*to))))
        bead = only_solid(sweep(panel([root, side_a, side_b])), "Fillet bead")
        if not disjoint(bead, source) or not disjoint(bead, other):
            raise ValueError("Bead penetrates a support. Check wall direction and leg sizes")
        beads.append(bead)
    result = combine(beads)
    return result, dict(
        kind="fillet",
        count=len(beads),
        length=sum(b for a, b in segments),
        seam=edge.Length,
        volume=result.Volume,
    )


def spot_frame(frame, support):
    """Reference axes shared by the spot array and viewport point placement."""
    o = tuple(center_of_mass(support))
    n = tuple(support.normalAt(0, 0))
    x = frame.x if abs(dot(frame.x, n)) < 1 - 1e-8 else frame.y
    x = unit(sub(x, mul(n, dot(n, x))))
    origin = add(frame.o, mul(n, dot(sub(o, frame.o), n)))
    return Frame(origin, x, cross(n, x), n)


def _spot_points(v, frame, radius):
    rows, count = v.count("rows", 1, 64), v.count("count", 1, 64)
    if rows * count > 64:
        raise ValueError("Reduce the array to 64 spots or fewer")
    pitch = v.positive("pitch") if count > 1 else 0
    step = v.positive("row_pitch") if rows > 1 else 0
    if any(p and p <= radius * 2 + TOL for p in (step, pitch)):
        raise ValueError("Space spots farther apart than the diameter and both clearances")
    origin = frame.point((v.number("x"), v.number("y"), 0))
    # Positive angles about the outward normal of the second support.
    x = rotate(frame.x, frame.z, v.number("angle", "angle"))
    y = cross(frame.z, x)
    for i in range(rows):
        for j in range(count):
            yield add(origin, add(mul(x, j * pitch), mul(y, i * step)))


def spot(v, target, other, frame):
    target = only_solid(target, "First spot support")
    other = only_solid(other, "Second spot support")
    a, b = support_plane(target, v.raw["face"]), support_plane(other, v.raw["support"])
    plane = spot_frame(frame, b)
    o, n = plane.o, plane.z
    if (
        dist(tuple(a.normalAt(0, 0)), mul(n, -1)) > TOL
        or abs(dot(sub(tuple(center_of_mass(a)), o), n)) > TOL
    ):
        raise ValueError("Select opposing, coplanar faces at the lap joint")
    if not disjoint(target, other):
        raise ValueError("Spot supports must touch without penetrating one another")
    radius = v.positive("diameter") / 2
    clearance = positive_or_zero(v, "clearance")
    outer = radius + clearance
    first, second = v.positive("depth_a"), v.positive("depth_b")
    spots = []
    points = list(_spot_points(v, plane, outer))
    for p in points:
        disk = Part.Face(Part.Wire(Part.makeCircle(outer, Vector(*p), Vector(*n))))
        _contact(a, disk)
        _contact(b, disk)
        for body, depth, axis in ((target, first, n), (other, second, mul(n, -1))):
            test = Part.makeCylinder(outer, depth, Vector(*p), Vector(*axis))
            if not isclose(body.common(test).Volume, test.Volume, rel_tol=1e-8, abs_tol=1e-7):
                raise ValueError("Depth or radial clearance leaves a support")
        spots.append(
            Part.makeCylinder(radius, first + second, Vector(*sub(p, mul(n, second))), Vector(*n))
        )
    # Replace the intersected volumes with the actual connection. Exporting
    # separate overlaid cylinders would double count material in measurements.
    tool = combine(spots)
    plates = [only_solid(s.cut(tool), "Spot pocket") for s in (target, other)]
    result = combine(plates + spots)
    if not isclose(result.Volume, target.Volume + other.Volume, rel_tol=1e-9, abs_tol=1e-7):
        raise ValueError("Spot pockets failed the conservation of volume check")
    return result, dict(
        kind="spot",
        count=len(spots),
        volume=tool.Volume,
        plane=plane,
        radius=radius,
        centers=points,
        supports=[v.raw["target"], v.raw["other"]],
    )
