"""Finite midwalls, bisectors and variable normal offsets."""

from math import isclose, pi

import Part

from direct.seeds import resolve
from .surface.patches import _sheet, _single
from .sections import TOL
from .surfaces import _checked


def _support(body, seed):
    return body.Faces[0] if not seed and len(body.Faces) == 1 else resolve(body, seed)


def _overlap(first, second, normal):
    common = first.common(second)
    if common.isNull() or not common.Faces or common.Area <= TOL * TOL:
        raise ValueError("The bounded supports do not share a projected area")
    faces = []
    for f in common.Faces:
        if f.normalAt(0, 0).dot(normal) < 0:
            f.reverse()
        faces.append(f)
    return _checked(faces[0] if len(faces) == 1 else Part.makeCompound(faces))


def _cylinder_mid(a, b, thickness):
    left, right = a.Surface, b.Surface
    axis = left.Axis
    if (
        axis.cross(right.Axis).Length > TOL
        or axis.cross(left.Center - right.Center).Length > TOL
        or abs(left.Radius - right.Radius) <= TOL
    ):
        raise ValueError("Choose coaxial cylindrical walls with different radii")
    spans = []
    for face in (a, b):
        s = face.Surface
        u0, u1, v0, v1 = face.ParameterRange
        if abs(u1 - u0 - 2 * pi) > TOL or not isclose(
            face.Area, 2 * pi * s.Radius * (v1 - v0), rel_tol=1e-8
        ):
            raise ValueError("Choose two full cylindrical walls without interruptions")
        spans.append(sorted(axis.dot(s.Center + s.Axis * t - left.Center) for t in (v0, v1)))
    start = max(row[0] for row in spans)
    end = min(row[1] for row in spans)
    if end - start <= TOL:
        raise ValueError("The selected walls have no shared axial span")
    radial = right.Radius - left.Radius
    if thickness is not None:
        radial = thickness if radial > 0 else -thickness
    radius = left.Radius + radial / 2
    if radius <= TOL:
        raise ValueError("Override thickness reaches the cylinder axis")
    wall = Part.makeCylinder(radius, end - start, left.Center + axis * start, axis).Faces[0]
    if a.Orientation == "Reversed":
        wall.reverse()
    return _checked(wall)


def between(a, b, op, v):
    thickness = (
        v.positive("thickness") if op == "mid_surface" and v.flag("override_thickness") else None
    )
    if all(isinstance(f.Surface, Part.Cylinder) for f in (a, b)):
        return _cylinder_mid(a, b, thickness)
    if not all(isinstance(f.Surface, Part.Plane) for f in (a, b)):
        raise ValueError("Choose two planar supports or a pair of coaxial cylinders")
    p, q = a.CenterOfMass, b.CenterOfMass
    n, m = a.normalAt(0, 0), b.normalAt(0, 0)
    if n.cross(m).Length < TOL:
        separation = (q - p).dot(n)
        if abs(separation) <= TOL:
            raise ValueError("Choose two separated faces")
        span = separation
        if thickness is not None:
            span = thickness if separation > 0 else -thickness
        return _overlap(a.translated(n * (span / 2)), b.translated(n * (span / 2 - separation)), n)
    if op == "mid_surface":
        raise ValueError("Choose parallel wall faces or use a bisector")
    # Equate signed normal distances, using the opposite solution on request.
    sign = 1 if v.flag("reverse") else -1
    raw = n + m * sign
    origin = (p + q) * 0.5
    offset = (n.dot(p - origin) + sign * m.dot(q - origin)) / raw.Length
    normal = raw.normalize()
    anchor = origin + normal * offset
    reach = (a.BoundBox.DiagonalLength + b.BoundBox.DiagonalLength + (p - q).Length + 1) / abs(
        normal.dot(n)
    )
    plane = Part.Plane(anchor, normal).toShape(-reach, reach, -reach, reach)

    def footprint(face, direction):
        wires = []
        for source in face.Wires:
            loops = plane.makeParallelProjection(source, direction).Wires
            if len(loops) != 1 or not loops[0].isClosed():
                raise ValueError("The face boundary cannot be projected to the bisector")
            wires.append(loops[0])
        return Part.makeFace(wires, "Part::FaceMakerBullseye")

    return _overlap(footprint(a, n), footprint(b, m), normal)


def _distances(v):
    values = [v.number(k) for k in ("distance", "mid_distance", "end_distance")]
    if max(map(abs, values)) <= TOL:
        raise ValueError("Specify a nonzero offset at one or more stations")
    return values


def offset_face(body, v):
    """Replace a rectangular prismatic end with a quadratic section, preserving its side walls."""
    if len(body.Solids) != 1:
        raise ValueError("Choose one prismatic solid")
    source = body.Solids[0].copy()
    side = resolve(source, v.raw["face"])
    if not isinstance(side.Surface, Part.Plane) or len(side.Edges) != 4:
        raise ValueError("Choose an uninterrupted rectangular planar end face")
    axis = side.normalAt(0, 0)
    u0, u1, v0, v1 = side.ParameterRange
    origin = side.valueAt(u0, v0)
    x = side.valueAt(u1, v0) - origin
    y = side.valueAt(u0, v1) - origin
    if not isclose(side.Area, x.Length * y.Length, rel_tol=1e-8):
        raise ValueError("The picked face must fill its rectangular UV bounds")
    for edge in side.Edges:
        walls = [f for f in source.ancestorsOfType(edge, Part.Face) if not f.isSame(side)]
        if (
            len(walls) != 1
            or not isinstance(walls[0].Surface, Part.Plane)
            or abs(walls[0].normalAt(0, 0).dot(axis)) > TOL
        ):
            raise ValueError("The adjacent walls must be perpendicular to the selected end")
    if any((point.Point - origin).dot(axis) > TOL for point in source.Vertexes):
        raise ValueError("Select an exterior end face")
    if v.choice("isoparameter") == "V":
        x, y = y, x
    start, middle, end = _distances(v)
    control = 2 * middle - (start + end) / 2
    low = min(0, start, end)
    if abs(start - 2 * control + end) > 1e-12:
        t = (start - control) / (start - 2 * control + end)
        if 0 < t < 1:
            z = start * (1 - t) ** 2 + 2 * control * t * (1 - t) + end * t**2
            low = min(low, z)
    p, r = origin + axis * start, origin + x + axis * end
    if abs(control - middle) < TOL:
        edge = Part.makeLine(p, r)
    else:
        curve = Part.BSplineCurve()
        curve.buildFromPolesMultsKnots(
            [p, origin + x * 0.5 + axis * control, r], [3, 3], [0, 1], False, 2
        )
        edge = curve.toShape()

    def prism(level):
        a = origin + axis * level
        b = a + x
        loop = Part.Wire([edge, Part.makeLine(r, b), Part.makeLine(b, a), Part.makeLine(a, p)])
        return Part.Face(loop).extrude(y)

    margin = max(1e-5, 1e-6 * source.BoundBox.DiagonalLength)
    baseline = low - margin
    support = side.extrude(axis * baseline)
    if not isclose(source.common(support).Volume, support.Volume, rel_tol=1e-8, abs_tol=1e-9):
        raise ValueError("The offsets would cross a wall or reach an opening")
    # Replace one complete cap. A direct cut through mixed signed offsets
    # would split the new wall at each crossing of the old end plane.
    edited = source.cut(support).fuse(prism(baseline)).removeSplitter()
    expected = source.Volume + side.Area * (start + 4 * middle + end) / 6
    if (
        len(edited.Solids) != 1
        or len(edited.Faces) != len(source.Faces)
        or not isclose(edited.Volume, expected, rel_tol=1e-8, abs_tol=1e-6)
    ):
        raise ValueError("The offset cannot preserve the adjacent walls")
    return _checked(edited.Solids[0], True)


def advanced(op, v, shape, frame):
    if op in ("styled_sweep", "variational_sweep", "section_surface", "swept_volume"):
        from .sweep.sweep_profiles import profile

        return profile(op, v, shape, frame)
    if op == "fit_surface":
        from .surface.surface_fit import fit_grid

        return fit_grid(v, frame("frame"))
    target = shape("target")
    if op in ("mid_surface", "bisector_surface"):
        reference = shape("base") if v.raw["base"] else target
        return between(_support(target, v.raw["face"]), _support(reference, v.raw["face2"]), op, v)
    if op == "variable_offset_face":
        return offset_face(target, v)
    face = _single(_sheet(target))
    if op in ("enlarge_surface", "untrim_extend"):
        from .surface.enlarge import enlarge

        return enlarge(face, v, op == "untrim_extend")
    from .surface.surface_fit import adjust, variable_offset

    if op == "variable_offset_surface":
        return variable_offset(
            face, v.choice("isoparameter"), *_distances(v), v.positive("tolerance")
        )
    return adjust(face, op, v)
