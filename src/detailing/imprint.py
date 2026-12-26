"""Body impressions and normal-height relief from projected sections."""

from math import isclose, pi

from FreeCAD import Vector
import Part

from modeling.sections import TOL
from .panel import nonnegative, outside_clearance
from .profiles import _boolean, footprint as profile_face
from .solids import offset, solid, volume


def stamp(body, tool, v):
    v.flag("retain_tool")
    wall = v.positive("minimum_wall")
    clearance = nonnegative(v, "clearance")
    if clearance > TOL:
        tool = offset(tool, clearance)
    # Restrict the stamp to a blind impression. The tool must penetrate
    # through one planar entry and stay clear of every other body surface.
    entries = [f for f in body.Faces if f.common(tool).Area > TOL * TOL]
    if len(entries) != 1 or not isinstance(entries[0].Surface, Part.Plane):
        raise ValueError("Pass the tool through exactly one planar entry face")
    removed = body.common(tool)
    if (
        len(removed.Solids) != 1
        or removed.Volume <= TOL**3
        or tool.Volume - removed.Volume <= TOL**3
    ):
        raise ValueError("The tool must partly enter the target in one connected region")
    outside_clearance(tool, body, entries[0], wall)
    result = _boolean(body, tool, False, full=False)
    return volume(result, body.Volume - removed.Volume)


def _entry(body, section, pull):
    center = section.CenterOfMass
    span = (center - body.BoundBox.Center).Length + body.BoundBox.DiagonalLength + 1
    line = Part.makeLine(center + pull * span, center - pull * span)
    hits = body.section(line).Vertexes
    if len(hits) < 2:
        raise ValueError("Position the section over the target")
    station = max((p.Point for p in hits), key=pull.dot)
    supports = [face for face in body.Faces if face.isInside(station, TOL, True)]
    if len(supports) != 1:
        raise ValueError("The projected center must lie on one unambiguous support")
    return supports[0], station


def _layer(face, region, pull, distance):
    surface = face.Surface
    if not isinstance(surface, (Part.Cylinder, Part.Sphere)):
        raise ValueError("Use a flat, cylindrical or spherical exterior support")
    r = surface.Radius
    low, high = sorted((r, r + distance))
    if low <= TOL or face.Orientation == "Reversed":
        raise ValueError("Keep the offset clear of the center on an exterior support")
    center = surface.Center
    section = region.translated(pull * pull.dot(center - region.CenterOfMass))
    if isinstance(surface, Part.Sphere):
        if not isclose(face.Area, 4 * pi * r * r, rel_tol=1e-8):
            raise ValueError("Choose an uninterrupted spherical support")
        disk = Part.Face(Part.Wire([Part.makeCircle(low, center, pull)]))

        def shape(radius):
            return Part.makeSphere(radius, center)
    else:
        axis = surface.Axis
        _, _, a, b = face.ParameterRange
        if abs(axis.dot(pull)) > TOL or not isclose(face.Area, 2 * pi * r * (b - a), rel_tol=1e-8):
            raise ValueError("Project normal to the axis of one complete cylindrical wall")
        start = center + axis * a
        across = axis.cross(pull)
        p = start - across * low
        q = start + across * low
        axial = axis * (b - a)
        disk = Part.Face(Part.makePolygon([p, q, q + axial, p + axial, p]))

        def shape(radius):
            return Part.makeCylinder(radius, b - a, start, axis)

    if not isclose(section.common(disk).Area, section.Area, rel_tol=1e-8) or (
        section.distToShape(disk.OuterWire)[0] <= TOL
    ):
        raise ValueError(
            "Keep the projected profile inside the support silhouette and clear of the ends"
        )
    # Concentric supports keep a constant normal offset even when the radius
    # of the parent changes. A half-prism selects only the forward intersection.
    shell = shape(high).cut(shape(low))
    mask = section.extrude(pull * (high + 1))
    layer = solid(shell.common(mask).removeSplitter())
    if not any(
        isinstance(f.Surface, type(surface)) and abs(f.Surface.Radius - (r + distance)) <= TOL
        for f in layer.Faces
    ):
        raise ValueError("The relief did not reach the requested offset surface")
    return layer


def emboss(body, section, plane, v):
    pull = Vector(*plane.z)
    distance = v.number("distance")
    if abs(distance) <= TOL:
        raise ValueError("Enter a nonzero offset")
    region = profile_face(section, pull)
    support, station = _entry(body, region, pull)
    if isinstance(support.Surface, Part.Plane):
        if (support.normalAt(0, 0) - pull).Length > TOL:
            raise ValueError("Choose a planar entry normal to the projection")
        if (
            v.raw["plane"].startswith(v.raw["target"] + ".")
            and abs(pull.dot(station - Vector(*plane.o))) > TOL
        ):
            raise ValueError("The projected section misses the chosen support face")
        footprint = region.translated(station - region.CenterOfMass)
        if not isclose(footprint.common(support).Area, footprint.Area, rel_tol=1e-8):
            raise ValueError("The entire profile must lie on the selected face")
        tool = solid(footprint.extrude(pull * distance))
        return _boolean(body, tool, distance > 0)
    tool = _layer(support, region, pull, distance)
    # Common/cut tests avoid subtracting independently integrated volumes
    # of two curved faces with different trims and seam positions.
    extra = tool.common(body) if distance > 0 else tool.cut(body)
    if extra.Solids:
        raise ValueError("The relief would intersect another wall or extend through the support")
    return _boolean(body, tool, distance > 0, full=False)
