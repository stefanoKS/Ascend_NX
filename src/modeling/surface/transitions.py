"""Checked local junctions and support-preserving sheet operations."""

from math import cos, pi, sin

from FreeCAD import Vector
import Part

from .patches import _pair, _sheet, _single, _straight_boundary
from modeling.picks import picked_edges, boundaries, boundary_rows
from modeling.sections import TOL
from modeling.surfaces import _checked, _sew, free_edges


def _corner(target, v):
    if len(target.Solids) != 1:
        raise ValueError("Choose one solid at a three-edge corner")
    block = target.Solids[0].copy()
    edges = picked_edges(block, v.points("edges", 3))
    if len(edges) != 3 or not all(isinstance(e.Curve, Part.Line) for e in edges):
        raise ValueError("Choose the three straight edges meeting at a corner")
    shared = [
        p for p in edges[0].Vertexes if all(any(p.isSame(q) for q in e.Vertexes) for e in edges[1:])
    ]
    if len(shared) != 1 or len(block.ancestorsOfType(shared[0], Part.Edge)) != 3:
        raise ValueError("The three edges must share one isolated corner")
    radius = v.positive("radius")
    if radius >= min(e.Length for e in edges) - TOL:
        raise ValueError("Reduce the radius to retain the neighboring edges")
    rounded = _checked(block.makeFillet(radius, edges), True)
    # A common rolling sphere must join all three rounds with no open seams.
    for face in rounded.Faces:
        if not isinstance(face.Surface, Part.Sphere) or abs(face.Surface.Radius - radius) > TOL:
            continue
        if (face.Surface.Center - shared[0].Point).Length > 3 * radius:
            continue
        neighbors = []
        for e in face.Edges:
            if e.Length <= TOL or e.isSeam(face):
                continue
            adjacent = [f for f in rounded.ancestorsOfType(e, Part.Face) if not f.isSame(face)]
            if len(adjacent) != 1 or not isinstance(adjacent[0].Surface, Part.Cylinder):
                continue
            wall = adjacent[0]
            if abs(wall.Surface.Radius - radius) > TOL or any(wall.isSame(f) for f in neighbors):
                continue
            for fraction in (0.25, 0.5, 0.75):
                p = e.valueAt(e.getParameterByLength(e.Length * fraction))
                a, b = (f.normalAt(*f.Surface.parameter(p)) for f in (face, wall))
                if a.dot(b) < 1 - 1e-7:
                    raise ValueError("The corner rounds do not meet tangentially")
            neighbors.append(wall)
        if len(neighbors) == 3:
            return rounded
    raise ValueError("Choose a convex corner with room for three tangent rounds")


def _trim_extend(a, b, v):
    """Extend each chosen planar side to the opposite support and trim back."""
    first, second = _single(a), _single(b)
    edges = _pair(a, b, v)
    limit = v.positive("max_extension")

    def advance(sheet, boundary, opposite):
        start, end, direction = _straight_boundary(sheet, boundary)
        if not isinstance(opposite.Surface, Part.Plane):
            raise ValueError("Select two planar sheets with straight facing sides")
        normal = opposite.normalAt(0, 0)
        projection = normal.dot(direction)
        if abs(projection) <= 1e-9:
            raise ValueError("The selected boundary cannot reach the opposite plane")
        anchor = opposite.CenterOfMass
        travel = [(anchor - point).dot(normal) / projection for point in (start, end)]
        if max(abs(d) for d in travel) > limit + TOL:
            raise ValueError("The sheet intersection exceeds the maximum extension or trim")
        # The removed half-space is the one beyond the selected side.
        if projection < 0:
            normal = -normal
        joined = sheet.copy()
        reach = max(travel)
        if reach > TOL:
            strip = boundary.extrude(direction * reach)
            joined = joined.fuse(strip).removeSplitter()
        if min(travel) < -TOL or max(travel) - min(travel) > TOL:
            size = joined.BoundBox.DiagonalLength + (joined.CenterOfMass - anchor).Length + 1
            plane = Part.Plane(anchor, normal).toShape(-size, size, -size, size)
            joined = joined.cut(plane.extrude(normal * size)).removeSplitter()
        if len(joined.Faces) != 1 or not joined.isValid():
            raise ValueError("The trim would remove or split a retained sheet")
        return joined.Faces[0]

    left = advance(first, edges[0], second)
    right = advance(second, edges[1], first)
    result = _sew([left, right])
    seam = [e for e in result.Edges if len(result.ancestorsOfType(e, Part.Face)) == 2]
    if len(seam) != 1 or seam[0].Length <= TOL:
        raise ValueError("The selected sheet sides must meet along one shared seam")
    return result


def _repair(target, v):
    from .surface_jets import match

    tolerance = v.positive("tolerance")
    work = target.copy()
    work.fix(min(tolerance, 1e-5), TOL, tolerance)
    faces = work.Faces
    if not faces:
        raise ValueError("No sheet faces remain after repair")
    if len(faces) == 1:
        if target.isValid() and target.getTolerance(1) <= tolerance:
            raise ValueError("No damaged edges or open joins were found")
        result = _checked(faces[0])
    else:
        # Close a uniquely matching pair at a time. Only the moving boundary
        # row changes, instead of loosening every tolerance in the model.
        edges = free_edges(work)
        pairs = []
        for i, a in enumerate(edges):
            for b in edges[:i]:
                left = work.ancestorsOfType(a, Part.Face)[0]
                right = work.ancestorsOfType(b, Part.Face)[0]
                if left.isSame(right) or abs(a.Length - b.Length) > 2 * tolerance:
                    continue
                p = a.discretize(Number=9)
                q = b.discretize(Number=9)
                gap = min(max((x - y).Length for x, y in zip(p, d)) for d in (q, q[::-1]))
                if gap <= tolerance:
                    pairs.append((gap, a, b, left, right))
        for e in edges:
            if sum(e.isSame(a) or e.isSame(b) for _, a, b, _, _ in pairs) > 1:
                raise ValueError("Ambiguous healing boundaries. Reduce the tolerance")
        changed = set()
        for gap, a, b, left, right in pairs:
            if gap <= TOL:
                continue
            i = next(k for k, f in enumerate(work.Faces) if f.isSame(left))
            j = next(k for k, f in enumerate(work.Faces) if f.isSame(right))
            if i in changed or j in changed:
                raise ValueError("Repair adjacent moving boundaries separately")
            moved = match(left, right, a, b, "G0", 1, False)
            for edge in moved.Edges:
                if any(
                    left.distToShape(Part.Vertex(p))[0] > tolerance + TOL
                    for p in edge.discretize(Number=13)
                ):
                    raise ValueError("Repair would exceed the chosen gap tolerance")
            faces[i] = moved
            changed.update((i, j))
        result = _sew(faces, False, tolerance)
    if result.getTolerance(1) > tolerance + TOL:
        raise ValueError("The repaired edges exceed the requested tolerance")
    if abs(result.Area - target.Area) > target.Length * tolerance + TOL:
        raise ValueError("Repair would remove or add too much of the original sheet")
    if (
        target.isValid()
        and len(free_edges(result)) >= len(free_edges(target))
        and result.getTolerance(1) >= target.getTolerance(1) - 1e-12
    ):
        raise ValueError("No open joins were healed at this tolerance")
    return result


def _edge(target, v):
    selected = boundaries(target, boundary_rows(v), v.q)
    if len(selected) != 1:
        raise ValueError("Select one free edge to extend")
    return selected[0]


def _ribbon(guide, axis, width):
    from modeling.curves import wire

    path = wire(guide)
    direction = Vector(*axis.z)
    for edge in path.Edges:
        for i in range(25):
            u = edge.FirstParameter + (edge.LastParameter - edge.FirstParameter) * i / 24
            if edge.tangentAt(u).cross(direction).Length < 1e-7:
                raise ValueError("The ribbon direction is tangent to its guide")
    return _checked(path.extrude(direction * width))


def transition(op, v, shape, frame):
    if op == "ribbon_surface":
        return _ribbon(shape("guide"), frame("axis"), v.positive("width"))
    target = shape("target")
    if op == "blend_corner":
        return _corner(target, v)
    _sheet(target)
    if op == "heal_surface":
        return _repair(target, v)
    if op == "trim_extend":
        return _trim_extend(target, _sheet(shape("tool")), v)
    if op == "split_patches":
        from modeling.curve.degree import split

        return split(_single(target), v.choice("isoparameter"), v.number("parameter", None))
    if op == "change_degree":
        from modeling.curve.degree import change

        return change(
            _single(target),
            v.count("u_degree", 1, 15),
            v.count("v_degree", 1, 15),
            v.positive("tolerance"),
        )
    if op == "surface_flange":
        edge = _edge(target, v)
        _, _, out = _straight_boundary(target, edge)
        normal = target.ancestorsOfType(edge, Part.Face)[0].normalAt(0, 0)
        angle = v.number("angle", "angle")
        if abs(angle) >= pi - 1e-8:
            raise ValueError("Use a flange angle between -180 and 180 degrees")
        vector = (out * cos(angle) + normal * sin(angle)) * v.positive("distance")
        return _sew([*target.Faces, edge.extrude(vector)])
    from .surface_jets import extend, match, law_extension

    if op == "law_extension":
        return law_extension(
            _single(target), _edge(target, v), v.positive("distance"), v.positive("end_distance")
        )
    if op == "extend_surface":
        return extend(
            _single(target), _edge(target, v), v.positive("distance"), v.choice("extension_mode")
        )
    if op == "match_edge":
        tool = _sheet(shape("tool"))
        edges = _pair(target, tool, v)
        return match(
            _single(target),
            _single(tool),
            *edges,
            v.choice("continuity"),
            v.number("influence", None),
            v.flag("reverse_second"),
        )
    raise ValueError(f"Unknown transition {op}")
