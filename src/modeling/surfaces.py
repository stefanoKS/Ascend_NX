"""Sweeps, section networks, sheet construction and topology operations."""

from FreeCAD import Vector
import Part

from .curves import endpoint, wire
from .surface.network import crossing_parameter, network
from .sections import TOL, placed


def _checked(shape, solid=False):
    if shape.isNull() or not shape.Faces or not shape.isValid():
        raise ValueError("Construction produced a missing or invalid surface")
    if bool(shape.Solids) != solid or solid and shape.Volume <= TOL**3:
        raise ValueError("Input does not enclose the requested body type")
    try:
        shape.check(True)
    except ValueError as exc:
        raise ValueError("Check the result for intersecting or folded faces") from exc
    return shape


def _guide(shape):
    path = wire(shape, "Guide")
    edges = path.OrderedEdges
    joins = list(zip(edges, edges[1:]))
    if path.isClosed():
        joins.append((edges[-1], edges[0]))
    for i, (a, b) in enumerate(joins, 1):
        _, ta = endpoint(a, True)
        _, tb = endpoint(b)
        if ta.dot(tb) < 1 - 1e-8:
            raise ValueError(f"Guide segments {i} and {i % len(edges) + 1} must be tangent")
    try:
        path.check(True)
    except ValueError as exc:
        raise ValueError("The guide intersects itself") from exc
    return path


def _pipe(path, profiles, solid, frenet=False):
    for i, profile in enumerate(profiles, 1):
        if solid and not profile.isClosed():
            raise ValueError(f"Close section {i} for a solid or choose Sheet")
        profile.check(True)
    return _checked(path.makePipeShell(profiles, solid, frenet, 0), solid)


def _stations(path, sections):
    """Locate each cross section on the guide before starting a multisection sweep."""
    previous = -1.0
    for i, section in enumerate(sections, 1):
        crossing = path.section(Part.Face(section) if section.isClosed() else section)
        if crossing.Edges or len(crossing.Vertexes) != 1:
            raise ValueError(f"Section {i} and guide 1 must intersect exactly once")
        vertex = crossing.Vertexes[0]
        position = 0.0
        for edge in path.OrderedEdges:
            if edge.distToShape(vertex)[0] <= TOL:
                u = crossing_parameter(edge, vertex.Point)
                start = (
                    edge.LastParameter if edge.Orientation == "Reversed" else edge.FirstParameter
                )
                if abs(u - start) > 1e-12:
                    position += edge.Curve.length(min(start, u), max(start, u))
                break
            position += edge.Length
        else:
            raise ValueError(f"Section {i} is off guide 1")
        if position <= previous + TOL:
            raise ValueError(f"Section {i} crosses guide 1 out of order")
        previous = position


def _tube(path, values):
    # A helix can arrive as one C1 spline. Split its knot spans without
    # changing the path so the pipe builder works on smooth intervals.
    if len(path.OrderedEdges) == 1:
        edge = path.OrderedEdges[0]
        curve = edge.Curve
        if (
            isinstance(curve, Part.BSplineCurve)
            and curve.Continuity == "C1"
            and edge.Orientation == "Forward"
        ):
            a, b = edge.ParameterRange
            knots = [a] + [k for k in curve.getKnots() if a < k < b] + [b]
            if len(knots) > 2:
                path = Part.Wire([curve.toShape(lo, hi) for lo, hi in zip(knots, knots[1:])])
    outer, inner = values.positive("diameter") / 2, values.number("bore") / 2
    if inner < 0 or inner >= outer - TOL:
        raise ValueError("Bore must be nonnegative and smaller than the outside diameter")
    if 0 < inner <= TOL:
        raise ValueError("Increase the bore or set it to zero")
    # Reject local foldovers before requesting a pipe from the kernel.
    # The resulting BRep also receives a global self-intersection check.
    for i, edge in enumerate(path.OrderedEdges, 1):
        a, b = edge.ParameterRange
        if any(abs(edge.curvatureAt(a + (b - a) * j / 24)) * outer >= 1 - 1e-8 for j in range(25)):
            raise ValueError(f"Tube radius reaches the bend center on guide segment {i}")
    center, normal = endpoint(path.OrderedEdges[0])

    def pipe(radius):
        profile = Part.Wire([Part.makeCircle(radius, center, normal)])
        return _pipe(path, [profile], True)

    result = pipe(outer)
    if inner:
        result = result.cut(pipe(inner)).removeSplitter()
        if len(result.Solids) != 1:
            raise ValueError("The tube bore broke through the wall")
        result = _checked(result.Solids[0], True)
    return result


def free_edges(shape):
    """Count open boundaries without treating a periodic seam as a gap."""
    result = []
    for edge in shape.Edges:
        faces = shape.ancestorsOfType(edge, Part.Face)
        if len(faces) == 1 and not edge.isSeam(faces[0]) and edge.Length > TOL:
            result.append(edge)
    return result


def _sew(faces, solid=False, tolerance=1e-6):
    if not faces:
        raise ValueError("Select sheet faces to sew")
    if len(faces) == 1:
        joined = faces[0].copy()
    else:
        joined = Part.makeCompound([f.copy() for f in faces])
        joined.sewShape(tolerance)
        if len(joined.Shells) != 1 or len(joined.Shells[0].Faces) != len(faces):
            raise ValueError("The selected patches do not form one connected shell")
        joined = joined.Shells[0]
    if solid:
        if joined.ShapeType != "Shell" or not joined.isClosed():
            raise ValueError(
                f"Open shell with {len(free_edges(joined))} free edges. Close the gaps or choose Sheet"
            )
        joined = Part.makeSolid(joined)
        if joined.Volume < 0:
            joined.reverse()
    return _checked(joined, solid)


def _through_points(v, frame):
    points = list(v.points("points", 3))
    cols = v.count("columns")
    if len(points) % cols or len(points) < 2 * cols:
        raise ValueError("Enter a rectangular grid with at least two rows and columns")
    grid = [points[i : i + cols] for i in range(0, len(points), cols)]
    surface = Part.BSplineSurface()
    if v.flag("poles"):

        def basis(n):
            degree = min(3, n - 1)
            spans = n - degree
            return (
                [degree + 1] + [1] * (spans - 1) + [degree + 1],
                [i / spans for i in range(spans + 1)],
                degree,
            )

        um, uk, ud = basis(len(grid))
        vm, vk, vd = basis(cols)
        surface.buildFromPolesMultsKnots(grid, um, vm, uk, vk, False, False, ud, vd)
    else:
        surface.interpolate(grid)
    return _checked(placed(surface.toShape(), frame))


def _boundaries(sections, fill):
    edges = []
    for section in sections:
        if section.Faces or not section.Edges:
            raise ValueError("Select planar loops or linked boundary curves")
        edges.extend(section.copy().Edges)
    paths = Part.makeCompound(edges).makeWires("Boundary")
    if len(paths.Edges) != len(edges) or not all(w.isClosed() for w in paths.Wires):
        raise ValueError("Join all boundary endpoints before making a patch")
    paths.check(True)
    if fill:
        if len(paths.Wires) != 1:
            raise ValueError("Select one closed opening to fill")
        result = Part.makeFilledFace(paths.Wires[0].OrderedEdges)
    else:
        result = Part.makeFace(paths.Wires, "Part::FaceMakerBullseye")
        if any(not isinstance(f.Surface, Part.Plane) for f in result.Faces):
            raise ValueError("Select coplanar boundary loops")
    return _checked(result)


def _offset(target, v, thicken):
    thickness = v.number("distance")
    if abs(thickness) <= TOL:
        raise ValueError("Enter a nonzero face offset")
    symmetric = thicken and v.flag("symmetric")
    # An inward offset through the axis collapses a cylindrical sheet.
    # Symmetric thickening visits both sides of the original face.
    for i, face in enumerate(target.Faces, 1):
        surface = face.Surface
        if isinstance(surface, Part.Cylinder):
            inward = thickness if face.Orientation == "Reversed" else -thickness
            if symmetric:
                inward = abs(thickness) / 2
            if surface.Radius - inward <= TOL:
                raise ValueError(
                    f"Offset would fold face {i} at the cylinder axis "
                    f"(radius {surface.Radius:.6g} mm). Reduce the inward offset"
                )
    if symmetric:
        target = target.makeOffsetShape(-thickness / 2, TOL)
    result = target.makeOffsetShape(thickness, TOL, fill=thicken)
    return _checked(result, thicken)


def _trim_sheet(target, tool, v):
    if len(target.Faces) != 1 or tool.Solids:
        raise ValueError("Choose a single target face and a cutting sheet or boundary")
    face = target.Faces[0]
    if not tool.Faces:
        cutter = wire(tool, "Boundary")
        if any(face.distToShape(vertex)[0] > TOL for vertex in cutter.Vertexes):
            cutter = face.project([cutter])
        if not cutter.Edges:
            raise ValueError("The trim boundary misses the face")
    else:
        cutter = tool
    _, mapping = face.generalFuse([cutter])
    parts = [f for f in mapping[0] if f.ShapeType == "Face"]
    if len(parts) < 2:
        raise ValueError("The trim tool must divide the target sheet")
    point = v.raw["keep_point"]
    if not isinstance(point, (list, tuple)) or len(point) != 3:
        raise ValueError("Provide the retained point in part coordinates")
    p = Vector(*(v.q.read(x, "length") for x in point))
    selected = [f for f in parts if f.isInside(p, TOL, True)]
    if len(selected) != 1:
        raise ValueError("Choose a point inside one retained region, away from its boundary")
    return _checked(selected[0])


def build_surface(op, v, frame, shape, many):
    if op == "sweep":
        path = _guide(shape("guide"))
        if v.flag("reverse"):
            path.reverse()
        profile = wire(shape("section"), "Section")
        return _pipe(
            path, [profile], v.choice("output") == "Solid", v.choice("orientation") == "Frenet"
        )
    if op == "tube":
        return _tube(_guide(shape("guide")), v)
    if op in ("swept", "curve_mesh", "through_curves"):
        sections = [wire(s, f"Section {i}") for i, s in enumerate(many("sections"), 1)]
        if len(sections) < 2:
            raise ValueError("Select at least two sections in order")
        solid = op != "curve_mesh" and v.choice("output") == "Solid"
        if op == "through_curves":
            if solid and not all(w.isClosed() for w in sections):
                raise ValueError("Close each loft section for a solid")
            return _checked(Part.makeLoft(sections, solid, v.flag("ruled")), solid)
        guides = many("guides")
        if op == "swept" and len(guides) == 1:
            path = _guide(guides[0])
            _stations(path, sections)
            return _pipe(path, sections, solid)
        if solid:
            raise ValueError(
                "Use Sheet for an open guide network or a single path for a closed-section solid"
            )
        return _sew(network(sections, guides))
    if op == "ruled":
        a, b = wire(shape("section")), wire(shape("second"))
        if v.flag("reverse_second"):
            b.reverse()
        if len(a.Edges) != len(b.Edges):
            raise ValueError("Pair curves with matching numbers of segments")
        return _checked(Part.makeRuledSurface(a, b))
    if op in ("bounded_plane", "fill"):
        return _boundaries(many("sections"), op == "fill")
    if op == "through_points":
        return _through_points(v, frame("frame"))
    if op == "sew":
        sheets = many("tools")
        if any(s.Solids or not s.Faces for s in sheets):
            raise ValueError("Sew accepts sheet bodies only")
        return _sew(
            [f for s in sheets for f in s.Faces],
            v.choice("output") == "Solid",
            v.positive("tolerance"),
        )
    target = shape("target")
    if op == "unsew":
        if not target.Faces:
            raise ValueError("Select a shell or solid with faces")
        return Part.makeCompound([f.copy() for f in target.Faces])
    if target.Solids or not target.Faces:
        raise ValueError("Choose a sheet as the target")
    if op == "reverse_surface":
        return target.reversed()
    if op in ("offset_surface", "thicken"):
        return _offset(target, v, op == "thicken")
    if op == "trim_sheet":
        return _trim_sheet(target, shape("tool"), v)
    raise ValueError(f"Unknown surface operation {op}")
