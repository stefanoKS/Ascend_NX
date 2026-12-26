"""Exact polygonal edge edits, redundant support removal and selective shelling."""

from FreeCAD import Vector
import Part

from modeling.sections import TOL
from modeling.picks import picked_edges
from .planes import normal
from .details import _near
from .reuse import check_volume


def _polyhedron(solid, point, tolerance=None):
    faces = []
    for face in solid.Faces:
        if len(face.Wires) != 1:
            raise ValueError("Select a polygonal solid without openings")
        vertices = [point(v) for v in face.OuterWire.OrderedVertexes]
        if len(vertices) < 3:
            raise ValueError("Expected a closed polygon")
        loop = Part.makePolygon(vertices + vertices[:1])
        if loop.findPlane(TOL) is None:
            raise ValueError("The edit would twist a neighboring face")
        surface = Part.Face(loop)
        if tolerance is not None and isinstance(face.Surface, Part.BSplineSurface):
            # The plane through the retained polygon is the actual replacement.
            # Bound its deviation using the full control hull of the source.
            plane = surface.Surface
            if any(
                abs((p - plane.Position).dot(plane.Axis)) > tolerance
                for row in face.Surface.getPoles()
                for p in row
            ):
                raise ValueError("Spline control points exceed the permitted planar deviation")
        u, v = face.Surface.parameter(face.CenterOfMass)
        cosine = surface.normalAt(0, 0).dot(face.normalAt(u, v))
        if abs(cosine) < TOL:
            raise ValueError("A neighboring wall would collapse or reverse")
        if cosine < 0:
            surface.reverse()
        faces.append(surface)
    shell = Part.makeShell(faces)
    if not shell.isClosed():
        raise ValueError("Rebuilt faces do not enclose a solid")
    result = Part.makeSolid(shell)
    if not result.isValid() or result.Volume <= 0 or len(result.Faces) != len(solid.Faces):
        raise ValueError("The rebuilt polyhedron is invalid")
    return result


def edge_edit(op, solid, values):
    picked = picked_edges(solid, values.points("edges", 3))
    if len(picked) != 1:
        raise ValueError("Pick one edge away from its endpoints")
    edge = picked[0]
    if any(not isinstance(e.Curve, Part.Line) for e in solid.Edges) or any(
        not isinstance(f.Surface, Part.Plane) for f in solid.Faces
    ):
        raise ValueError("This edge edit requires a straight-edged, planar body")
    sides = solid.ancestorsOfType(edge, Part.Face)
    if len(sides) != 2:
        raise ValueError("Choose an edge with two neighbors")
    a, b = map(normal, sides)
    if a.cross(b).Length <= TOL:
        raise ValueError("Choose a sharp edge")
    if op == "offset_edge":
        delta = (a + b).normalize() * values.number("distance")
    else:
        delta = Vector(*(values.number(k) for k in "xyz"))
    if delta.Length <= TOL or abs(delta.dot(edge.tangentAt(0))) > TOL:
        raise ValueError("Displace the edge perpendicular to its length")
    result = _polyhedron(
        solid, lambda v: v.Point + delta if any(v.isSame(t) for t in edge.Vertexes) else v.Point
    )
    if not any(
        (e.CenterOfMass - edge.CenterOfMass - delta).Length < TOL and _near(e.Length, edge.Length)
        for e in result.Edges
    ):
        raise ValueError("The displaced edge could not be recovered")
    return result


def _linear_poles(edge, tol):
    if isinstance(edge.Curve, Part.Line):
        return
    if not isinstance(edge.Curve, Part.BSplineCurve) or len(edge.Vertexes) != 2:
        raise ValueError("Only straight spline edges can be optimized")
    a, b = [v.Point for v in edge.Vertexes]
    length = (b - a).Length
    direction = (b - a).normalize()
    previous = -tol
    points = edge.Curve.getPoles()
    if (points[0] - b).Length < (points[0] - a).Length:
        points.reverse()
    for p in points:
        station = (p - a).dot(direction)
        if (p - a).cross(direction).Length > tol or not previous <= station <= length + tol:
            raise ValueError("Spline boundary departs from a straight edge")
        previous = station


def optimize(solid, values):
    tol = values.positive("tolerance")
    result = solid.removeSplitter()
    if any(isinstance(face.Surface, Part.BSplineSurface) for face in result.Faces):
        for e in result.Edges:
            _linear_poles(e, tol)
        for f in result.Faces:
            if isinstance(f.Surface, Part.Plane):
                continue
            if not isinstance(f.Surface, Part.BSplineSurface):
                raise ValueError("Select a planar spline body")
        result = _polyhedron(result, lambda v: v.Point, tol).removeSplitter()
    elif len(result.Faces) >= len(solid.Faces) and len(result.Edges) >= len(solid.Edges):
        raise ValueError("No redundant boundaries or planar splines to simplify")
    if abs(result.Volume - solid.Volume) > max(1e-8, solid.Area * tol):
        raise ValueError("Optimization exceeds the requested deviation")
    return result


def adaptive_offsets(body, openings, values):
    requested = values.positive("thickness")
    minimum = values.positive("minimum")
    if minimum > requested:
        raise ValueError("Minimum thickness exceeds the target")
    if len(body.Faces) != 6 or len(body.Vertexes) != 8:
        raise ValueError("Adaptive thickness requires rectangular stock")
    walls = {}
    for f in body.Faces:
        n = normal(f)
        axis = next((i for i, t in enumerate(n) if abs(t) > 1 - TOL), None)
        if axis is None or len(f.Edges) != 4:
            raise ValueError("Select a rectangular block aligned to part axes")
        if not any(f.isSame(other) for other in openings):
            walls.setdefault(axis, []).append(f)
    if not walls:
        raise ValueError("Keep at least one wall")
    bounds = body.optimalBoundingBox(False)
    offsets = {}
    for i, faces in walls.items():
        span = (bounds.XLength, bounds.YLength, bounds.ZLength)[i]
        actual = min(requested, 0.9 * span / len(faces))
        if actual < minimum - TOL:
            raise ValueError(
                f"Minimum thickness cannot fit {'XYZ'[i]} walls · maximum {actual:.6g} mm"
            )
        offsets[i] = (faces, actual)
    return offsets


def shell(op, body, faces, values):
    for f in faces:
        normal(f)
    if len(faces) == len(body.Faces):
        raise ValueError("Keep at least one wall")
    if op == "adaptive_shell":
        offsets = adaptive_offsets(body, faces, values)
        cavity = body.offsetFaces({f: -float(n) for sides, n in offsets.values() for f in sides})
        if not cavity.isValid() or len(cavity.Solids) != 1 or cavity.Volume <= TOL:
            raise ValueError("Could not retain an interior cavity")
        shell = body.cut(cavity).removeSplitter()
        return check_volume(shell, body.Volume - cavity.Volume, cavity.Volume)
    width = values.positive("thickness")
    outward = values.flag("outward")
    result = body.makeThickness(faces, width if outward else -width, TOL, False, False, 0, 2)
    if (
        not result.isValid()
        or (not outward and result.Volume >= body.Volume)
        or len(result.Faces) <= len(body.Faces)
    ):
        raise ValueError("The selected openings leave no valid inner walls")
    return result
