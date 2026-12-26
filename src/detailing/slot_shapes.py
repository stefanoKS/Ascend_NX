"""Analytic sections for straight slots and coaxial shaft or bore recesses."""

from math import pi, sqrt, tan

from FreeCAD import Vector
import Part

from core.cad_values import axis as read_axis, center as read_center, point
from core.frames import Frame
from modeling.sections import TOL, placed
from .profiles import _boolean
from .solids import solid


def section(v, kind, width, depth, at):
    """One planar wire in (transverse distance, inward depth) coordinates."""
    a = width / 2
    d = depth
    start = at(-a, 0)
    last = start
    edges = []

    def to(x, z, through=None):
        nonlocal last
        p = at(x, z)
        if (p - last).Length > TOL:
            edges.append(
                Part.makeLine(last, p)
                if through is None
                else Part.Arc(last, at(*through), p).toShape()
            )
        last = p

    to(a, 0)
    if kind == "Rectangular":
        to(a, d)
        to(-a, d)
    elif kind == "Ball end":
        if d < a - TOL:
            raise ValueError("Ball-end depth must be at least half the width")
        to(a, d - a)
        to(-a, d - a, (0, d))
    elif kind == "U":
        r = v.positive("floor_radius")
        if r >= min(a, d) - TOL:
            raise ValueError("Keep the U radius below both half the width and the depth")
        h = r / sqrt(2)
        to(a, d - r)
        to(a - r, d, (a - r + h, d - r + h))
        to(-a + r, d)
        to(-a, d - r, (-a + r - h, d - r + h))
    elif kind == "T":
        b = v.positive("head_width") / 2
        step = d - v.positive("thickness")
        if b <= a + TOL or step <= TOL:
            raise ValueError("Make the head wider than the mouth and thinner than the full depth")
        for x, z in ((a, step), (b, step), (b, d), (-b, d), (-b, step), (-a, step)):
            to(x, z)
    elif kind == "Dovetail":
        angle = v.number("angle", "angle")
        if not 0 < angle < pi / 2 - 1e-5:
            raise ValueError("Dovetail wall angle must be between 0 and 90 degrees")
        b = a + d * tan(angle)
        to(b, d)
        to(-b, d)
    else:
        raise ValueError("Choose a supported section")
    to(-a, 0)
    outline = Part.Face(Part.Wire(edges))
    if not outline.isValid() or outline.Area <= TOL**2:
        raise ValueError("The chosen dimensions do not form a valid section")
    return outline


def anchored(station, width, anchor):
    return station - {"Start": 0, "Center": 0.5, "End": 1}[anchor] * width


def slot_range(body, entry, v, stop=None):
    mode = v.raw["slot_limit"]
    if mode == "Through":
        # Optical orientation and display meshes play no part in the extent.
        box = body.optimalBoundingBox(False)
        span = box.DiagonalLength + 1
        center = Vector(*entry.x).dot(box.Center - Vector(*entry.o))
        return center - span, center + span
    if mode == "To plane":
        if stop is None or abs(Vector(*entry.x).dot(Vector(*stop.z))) < 1 - 1e-9:
            raise ValueError("Choose an end plane normal to the slot direction")
        length = entry.local_point(stop.o)[0]
        if length <= TOL:
            raise ValueError("Select an end plane ahead of the start")
        return 0, length
    length = v.positive("length")
    start = anchored(0, length, v.raw["anchor"])
    return start, start + length


def straight_slot(body, entry, v, stop):
    width, depth = v.positive("width"), v.positive("depth")
    start, end = slot_range(body, entry, v, stop)
    kind = v.raw["slot_type"]
    if kind == "Round ends":
        r = width / 2
        length = end - start - width
        if length <= TOL:
            raise ValueError("The overall slot length must exceed its width")
        tool = Part.makeBox(length, width, depth, Vector(start + r, -r, -depth))
        for x in (start + r, end - r):
            tool = tool.fuse(Part.makeCylinder(r, depth, Vector(x, 0, -depth)))
        tool = tool.removeSplitter()
    else:
        face = section(v, kind, width, depth, lambda y, d: Vector(start, y, -d))
        tool = face.extrude(Vector(end - start, 0, 0))
    return _boolean(body, placed(solid(tool), entry), False, full=False)


def _walls(body, base, internal):
    """Return only coaxial cylindrical bands on the chosen material side."""
    axis = Vector(*base.z)
    origin = Vector(*base.o)
    for f in body.Faces:
        s = f.Surface
        if not isinstance(s, Part.Cylinder) or axis.cross(read_axis(s)).Length > TOL:
            continue
        center = read_center(s)
        if (center - origin).cross(axis).Length > TOL:
            continue
        concave = f.normalAt(0, 0).dot(f.valueAt(0, 0) - center) < 0
        if concave != internal:
            continue
        lo, hi, _, _ = f.ParameterRange
        if abs(hi - lo - 2 * pi) < TOL:
            yield f


def wall_seed(body, base, internal, sub):
    """Bind simple shafts to their driven axis and stepped ones to a geometric witness."""
    from direct.seeds import face_seed

    bands = list(_walls(body, base, internal))
    if not any(face.isSame(body.getElement(sub)) for face in bands):
        raise ValueError("Select a complete cylindrical wall")
    if len(bands) == 1:
        return "Unique"
    try:
        return face_seed(body, sub)
    except ValueError as exc:
        raise ValueError(
            "Repeated cylindrical bands. Select the axis, wall side and station instead."
        ) from exc


def groove_layout(body, base, v, stop):
    if v.flag("reverse"):
        base = base.reversed()
    axis = Vector(*base.z)
    if stop:
        if abs(axis.dot(Vector(*stop.z))) < 1 - 1e-9:
            raise ValueError("Choose a groove station plane perpendicular to the shaft")
        base = Frame(base.point((0, 0, base.local_point(stop.o)[2])), base.x, base.y, base.z)
    origin = Vector(*base.o)
    width = v.positive("width")
    start = anchored(v.number("start"), width, v.raw["anchor"])
    internal = v.raw["wall"] == "Internal"
    bands = list(_walls(body, base, internal))
    seed = v.raw.get("wall_seed")
    if seed == "Unique":
        if len(bands) != 1:
            raise ValueError("The picked wall is missing or ambiguous. Pick it again.")
    elif seed:
        from direct.seeds import resolve

        picked = resolve(body, seed)
        bands = [f for f in bands if f.isSame(picked)]
    radii = []
    for f in bands:
        stations = [axis.dot(point(vtx) - origin) for vtx in f.Vertexes]
        if min(stations) + TOL < start and start + width < max(stations) - TOL:
            radii.append(f.Surface.Radius)
    if len(radii) != 1:
        if seed:
            raise ValueError("Move the groove inside the picked wall or clear the wall selection")
        raise ValueError("Place the groove inside one complete coaxial shaft or bore wall")
    radius = radii[0]
    sign = 1 if internal else -1
    depth = (
        (v.positive("diameter") / 2 - radius) * sign
        if v.raw["depth_mode"] == "Root diameter"
        else v.positive("depth")
    )
    if depth <= TOL or radius + sign * depth <= TOL:
        raise ValueError("The root must cut into the chosen wall without reaching the axis")
    return base, start, width, radius, sign * depth


def groove(body, base, v, stop=None):
    f, start, width, radius, depth = groove_layout(body, base, v, stop)

    def at(x, d):
        return Vector(radius + (d if depth > 0 else -d), 0, start + width / 2 + x)

    profile = section(v, v.raw["groove_type"], width, abs(depth), at)
    tool = solid(profile.revolve(Vector(), Vector(0, 0, 1), 360))
    return _boolean(body, placed(tool, f), False)
