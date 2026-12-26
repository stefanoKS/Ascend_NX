"""Exact planar line and arc loops with signed IDF included angles."""

from math import degrees, isfinite, tan, radians
import Part
from FreeCAD import Vector

from core.cad_values import axis, location, point
from modeling.sections import TOL

Z = Vector(0, 0, 1)


def path(wire):
    out = []
    for edge in wire.OrderedEdges:
        a, b = point(edge.firstVertex(True)), point(edge.lastVertex(True))
        if not out:
            out.append([a.x, a.y, 0])
        curve = edge.Curve
        if isinstance(curve, Part.Line):
            angle = 0
        elif isinstance(curve, Part.Circle):
            if edge.isClosed():
                c = location(curve)
                return [[c.x, c.y, 0], [a.x, a.y, 360]]
            angle = degrees(edge.Length / curve.Radius) * axis(curve).z
            if edge.Orientation == "Reversed":
                angle = -angle
        else:
            raise ValueError("Use straight lines or circular arcs for a PCB outline")
        out.append([b.x, b.y, angle])
    return out


def wire(points):
    if not isinstance(points, (tuple, list)) or not 2 <= len(points) <= 2048:
        raise ValueError("Use a closed outline with at most 2048 records")
    vertices = []
    angles = []
    for row in points:
        if (
            not isinstance(row, (tuple, list))
            or len(row) != 3
            or any(type(c) not in (int, float) or not isfinite(c) or abs(c) > 1e6 for c in row)
        ):
            raise ValueError("Expected finite outline coordinates in mm and degrees")
        x, y, angle = row
        vertices.append(Vector(x, y, 0))
        angles.append(angle)
    if angles[0] != 0:
        raise ValueError("An outline must begin at zero angle")
    if len(points) == 2 and angles[1] == 360:
        c, p = vertices
        if (c - p).Length <= TOL:
            raise ValueError("Empty circular loop")
        return Part.Wire([Part.makeCircle((c - p).Length, c)])
    if (vertices[-1] - vertices[0]).Length > TOL:
        raise ValueError("Close every outline")
    edges = []
    for a, b, angle in zip(vertices, vertices[1:], angles[1:]):
        if (b - a).Length <= TOL or abs(angle) >= 360:
            raise ValueError("Invalid circular arc or repeated board point")
        if not angle:
            edges.append(Part.makeLine(a, b))
        else:
            m = (a + b) / 2 + (b - a).cross(Z) * (tan(radians(angle) / 4) / 2)
            edges.append(Part.Arc(a, m, b).toShape())
    result = Part.Wire(edges)
    result.check(True)
    return result


def contour(loops):
    if not isinstance(loops, (list, tuple)) or not 1 <= len(loops) <= 256:
        raise ValueError("Choose one board outline with optional internal cutouts")
    wires = [wire(points) for points in loops]
    result = Part.makeFace(wires, "Part::FaceMakerBullseye")
    result.check(True)
    if (
        len(result.Faces) != 1
        or not result.Faces[0].OuterWire.isSame(wires[0])
        or len(result.Wires) != len(wires)
    ):
        raise ValueError("The first loop must enclose all cutouts")
    return result.Faces[0]


def rectangle(length, width, centered=False):
    x, y = (-length / 2, -width / 2) if centered else (0, 0)
    return Part.makePlane(length, width, Vector(x, y, 0))


def outline(face):
    loops = []
    for w in [face.OuterWire, *[w for w in face.Wires if not w.isSame(face.OuterWire)]]:
        points = path(w)
        if not (len(points) == 2 and points[1][2] == 360):
            # Recover the signed traversal even if the original face was reversed.
            orientation = Part.Face(w).normalAt(0, 0).z
            if (orientation > 0) != (len(loops) == 0):
                points = [[points[-1][0], points[-1][1], 0]] + [
                    [a[0], a[1], -b[2]] for a, b in reversed(list(zip(points, points[1:])))
                ]
        loops.append(points)
    return loops
