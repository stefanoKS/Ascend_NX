"""Exact planar profiles and their solid or sheet sweeps."""

from math import cos, degrees, sin, tau

import FreeCAD as App
from FreeCAD import Vector
import Part

from core.cad_values import pose as read_pose
from .fields import CHOICES, ELEMENTS

# The bundled kernel's linear confusion distance, in millimetres.
TOL = 1e-7


class Inputs:
    """Resolve every editable dimension in the owning part's unit system."""

    def __init__(self, raw, q):
        self.raw, self.q = raw, q

    def number(self, name, dimension="length"):
        try:
            return self.q.read(self.raw[name], dimension)
        except KeyError as exc:
            raise ValueError(f"Enter {name}") from exc
        except ValueError as exc:
            raise ValueError(f"{name} · {exc}") from exc

    def positive(self, name):
        value = self.number(name)
        if value <= TOL:
            raise ValueError(f"Enter a positive {name}")
        return value

    def count(self, name, minimum=2, maximum=10000):
        value = self.number(name, None)
        if not value.is_integer() or not minimum <= value <= maximum:
            raise ValueError(f"Enter an integer {name} from {minimum} to {maximum}")
        return int(value)

    def flag(self, name):
        value = self.raw.get(name, False)
        if type(value) is not bool:
            raise ValueError(f"Expected a switch for {name}")
        return value

    def choice(self, name):
        value = self.raw[name]
        if value not in CHOICES[name]:
            raise ValueError(f"Choose {name} from {', '.join(CHOICES[name])}")
        return value

    def points(self, name, size):
        points = self.raw.get(name)
        if not isinstance(points, (list, tuple)):
            raise ValueError(f"Enter a list of {name}")
        for point in points:
            if not isinstance(point, (list, tuple)) or len(point) != size:
                raise ValueError(f"Each point requires {size} coordinates")
            yield Vector(*(self.q.read(n, "length") for n in point))


def placed(shape, frame):
    """Move newly constructed local geometry into the part frame."""
    rotation = App.Rotation(*(Vector(*v) for v in (frame.x, frame.y, frame.z)), "XYZ")
    pose = App.Placement(Vector(*frame.o), rotation)
    shape.Placement = pose.multiply(read_pose(shape))
    return shape


def _polyline(kind, values):
    points = list(values.points("points", 2))
    closed = values.flag("closed")
    if len(points) >= 2 and (points[0] - points[-1]).Length <= TOL:
        closed = True
        points.pop()
    if len(points) < (3 if closed else 2):
        raise ValueError("Supply two points for an open curve or three for a closed curve")
    if any((a - b).Length <= TOL for a, b in zip(points, points[1:])):
        raise ValueError("Adjacent points must be distinct")
    if kind == "spline":
        spline = Part.BSplineCurve()
        spline.interpolate(Points=points, PeriodicFlag=closed, Tolerance=TOL)
        return [spline.toShape()]
    return Part.makePolygon(points + ([points[0]] if closed else [])).Edges


def _edges(kind, v):
    if kind in ("trace", "pole_spline", "sketch_conic"):
        from sketching.extras import extra_edges

        return extra_edges(kind, v)
    if kind in ("polyline", "spline"):
        return _polyline(kind, v)
    a = Vector(v.number("x"), v.number("y"))
    if kind == "sketch_point":
        return [Part.Vertex(a)]
    if kind in ("sketch_ellipse", "polygon"):
        angle = v.number("rotation", "angle") if "rotation" in v.raw else 0
        if kind == "sketch_ellipse":
            major, minor = v.positive("major"), v.positive("minor")
            if minor > major:
                raise ValueError("Minor radius exceeds the major radius")
            edge = Part.Ellipse(a, major, minor).toShape()
            edge.rotate(a, Vector(0, 0, 1), degrees(angle))
            return [edge]
        radius, count = v.positive("radius"), v.count("sides", 3)
        points = [
            a + Vector(radius * cos(angle + i * tau / count), radius * sin(angle + i * tau / count))
            for i in range(count)
        ]
        return Part.makePolygon(points + [points[0]]).Edges
    if kind == "rectangle":
        dx, dy = Vector(v.positive("width"), 0), Vector(0, v.positive("height"))
        return Part.makePolygon([a, a + dx, a + dx + dy, a + dy, a]).Edges
    if kind == "circle":
        return [Part.makeCircle(v.positive("diameter") / 2, a)]
    if kind == "arc":
        radius = v.positive("radius")
        start, end = v.number("start", "angle"), v.number("end", "angle")
        if not 1e-9 < abs(end - start) < tau - 1e-9:
            raise ValueError("Arc sweep must be between zero and one turn")

        def at(theta):
            return a + Vector(radius * cos(theta), radius * sin(theta))

        return [Part.Arc(at(start), at((start + end) / 2), at(end)).toShape()]
    b = Vector(v.number("x2"), v.number("y2"))
    if (b - a).Length <= TOL:
        raise ValueError("Choose two distinct endpoints")
    if kind == "line":
        return [Part.makeLine(a, b)]
    # Slot endpoints are the two cap centers.
    offset = (b - a).normalize() * (v.positive("width") / 2)
    side = Vector(-offset.y, offset.x)
    return [
        Part.makeLine(a - side, b - side),
        Part.Arc(b - side, b + offset, b + side).toShape(),
        Part.makeLine(b + side, a + side),
        Part.Arc(a + side, a - offset, a - side).toShape(),
    ]


def sketch(elements, plane, q):
    if not isinstance(elements, (list, tuple)):
        raise ValueError("Expected sketch elements")
    if any(isinstance(e, dict) and e.get("type") == "corner" for e in elements):
        from sketching.extras import cut_corners

        elements = cut_corners(elements, q)
    edges, points = [], []
    for i, element in enumerate(elements, 1):
        try:
            if not isinstance(element, dict) or element.get("type") not in (
                *ELEMENTS,
                "trace",
                "pole_spline",
                "sketch_conic",
                "pattern",
            ):
                raise ValueError("Choose a supported sketch element")
            if element["type"] == "pattern":
                from sketching.extras import members

                for member in members(elements, i - 1, q):
                    v = Inputs(member, q)
                    geometry = _edges(member["type"], v)
                    if not v.flag("construction"):
                        edges.extend(geometry)
                continue
            v = Inputs({"x": 0, "y": 0, **element}, q)
            geometry = _edges(element["type"], v)
            if not v.flag("construction"):
                if element["type"] == "sketch_point":
                    points.extend(geometry)
                else:
                    edges.extend(geometry)
        except (ValueError, Part.OCCError) as exc:
            raise ValueError(f"Sketch element {i} · {exc}") from exc
    if not edges and points:
        return placed(points[0] if len(points) == 1 else Part.makeCompound(points), plane)
    if not edges:
        raise ValueError("Add section geometry to the sketch")
    profile = Part.makeCompound(edges).makeWires("Sketch")
    if len(profile.Edges) != len(edges):
        raise ValueError("Check for duplicate or disconnected sketch elements")
    return placed(profile, plane)


def sweep(kind, values, section, frame):
    """Sweep a private copy so preview transforms never change the stored section."""
    solid = values.choice("output") == "Solid"
    if section.Faces or not section.Edges:
        raise ValueError("Select a curve or sketch section")
    wires = section.copy().makeWires("Section")
    try:
        wires.check(True)
    except ValueError as exc:
        raise ValueError("Check for overlapping or self-intersecting section curves") from exc
    if solid:
        if not all(w.isClosed() for w in wires.Wires):
            raise ValueError("Close every section loop for a solid or choose Sheet")
        # Bullseye gives nested loops their even/odd material sense.
        source = Part.makeFace(wires.Wires, "Part::FaceMakerBullseye")
        source.check(True)
    else:
        source = wires
    direction = Vector(*frame.z)
    if kind == "extrude":
        start, end = values.number("start"), values.number("end")
        if abs(end - start) <= TOL:
            raise ValueError("Extrude limits must be distinct")
        source.translate(direction * start)
        result = source.extrude(direction * (end - start))
    else:
        start, end = values.number("start", "angle"), values.number("end", "angle")
        angle = end - start
        if not 1e-9 < abs(angle) <= tau + 1e-12:
            raise ValueError("Revolve needs a nonzero sweep of at most one turn")
        pivot = Vector(*frame.o)
        source.rotate(pivot, direction, degrees(start))
        result = source.revolve(
            pivot, direction if angle > 0 else -direction, min(360, degrees(abs(angle)))
        )
    if not result.Faces or bool(result.Solids) != solid:
        raise ValueError("Section and direction cannot produce the requested body type")
    result.check(True)
    return result
