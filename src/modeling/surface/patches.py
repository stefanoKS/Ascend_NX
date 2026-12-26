"""Sheet repair, boundary extension and edits on rectangular control nets."""

from heapq import nsmallest
from math import isclose

from FreeCAD import Vector
import Part

from modeling.picks import picked_edges, picked_faces, boundaries, boundary_rows
from modeling.sections import TOL
from modeling.surfaces import _checked, _sew, free_edges


def _sheet(target):
    if not target.Faces or target.Solids:
        raise ValueError("Select a sheet body")
    return target


def _single(target):
    if len(target.Faces) != 1:
        raise ValueError("Choose a single sheet face")
    return target.Faces[0]


def _patch(target, v):
    boundaries = free_edges(target)
    if not boundaries:
        raise ValueError("No openings to patch on this sheet")
    loops = Part.sortEdges(boundaries)
    selected = []
    for edge in picked_edges(target, v.points("edges", 3)):
        indices = [i for i, loop in enumerate(loops) if any(e.isSame(edge) for e in loop)]
        if len(indices) != 1:
            raise ValueError("Choose one free edge on each opening")
        if indices[0] in selected:
            raise ValueError("The same opening was selected twice")
        selected.append(indices[0])
    planar = target.findPlane() is not None
    caps = []
    for i in selected or range(len(loops)):
        boundary = Part.Wire(loops[i])
        if not boundary.isClosed() or not boundary.isValid():
            raise ValueError("An opening must have one closed boundary")
        if boundary.findPlane() is not None:
            cap = Part.Face(boundary)
            # After a partial repair the sheet can contain multiple planar
            # faces. The outer loop is the one that would cover existing area.
            if planar and target.common(cap).Area > TOL**2:
                if selected:
                    raise ValueError("Select a free opening inside the outer boundary")
                continue
            caps.append(cap)
        else:
            caps.append(Part.makeFilledFace(boundary.OrderedEdges))
    if not caps:
        raise ValueError("No openings to patch on this sheet")
    return _sew(target.Faces + caps, v.choice("output") == "Solid")


def _straight_boundary(sheet, edge):
    """Get the oriented endpoints and outward tangent of a straight free side."""
    faces = sheet.ancestorsOfType(edge, Part.Face)
    if len(faces) != 1 or edge.isSeam(faces[0]):
        raise ValueError("Select a free boundary edge")
    face = faces[0]
    if not isinstance(edge.Curve, Part.Line) or not isinstance(face.Surface, Part.Plane):
        raise ValueError("Select a straight boundary on a planar sheet")
    side = next(e for e in face.Edges if e.isSame(edge))
    a, b = side.firstVertex(True).Point, side.lastVertex(True).Point
    return a, b, (b - a).cross(face.normalAt(0, 0)).normalize()


def _extend(target, v, frame):
    edges = boundaries(target, boundary_rows(v), v.q) or free_edges(target)
    if not edges:
        raise ValueError("Select a free boundary edge")
    limit = frame("end_plane") if v.raw["end_plane"] else None
    distance = None if limit else v.positive("distance")
    faces = target.Faces
    for edge in edges:
        a, b, direction = _straight_boundary(target, edge)
        if limit:
            normal, origin = Vector(*limit.z), Vector(*limit.o)
            slope = direction.dot(normal)
            if abs(slope) <= 1e-9:
                raise ValueError("Boundary extension runs parallel to the end plane")
            d0, d1 = ((origin - p).dot(normal) / slope for p in (a, b))
            if min(d0, d1) <= TOL:
                raise ValueError("The end plane must lie beyond the entire boundary")
        else:
            d0 = d1 = distance
        strip = Part.makePolygon([a, b, b + direction * d1, a + direction * d0, a])
        faces.append(Part.Face(strip))
    return _sew(faces)


def _pair(a, b, v):
    points = boundary_rows(v)
    if points:
        if len(points) != 2:
            raise ValueError("Select one boundary on each sheet in order")
        return boundaries(a, points[:1], v.q)[0], boundaries(b, points[1:], v.q)[0]
    # For straight edges the center of mass is the exact midpoint. A tie
    # indicates that the bridge needs a pair of explicit user selections.
    left = [(e, e.CenterOfMass) for e in free_edges(a)]
    right = [(e, e.CenterOfMass) for e in free_edges(b)]
    candidates = nsmallest(
        2,
        (((p - q).Length, e, f) for e, p in left for f, q in right),
        key=lambda row: row[0],
    )
    if not candidates or len(candidates) > 1 and candidates[1][0] - candidates[0][0] <= TOL:
        raise ValueError("Select the two bridge edges explicitly")
    return candidates[0][1:]


def _bridge(a, b, v):
    edge1, edge2 = _pair(a, b, v)
    if not all(
        isinstance(edge.Curve, Part.Line)
        and isinstance(sheet.ancestorsOfType(edge, Part.Face)[0].Surface, Part.Plane)
        for sheet, edge in ((a, edge1), (b, edge2))
    ):
        from .surface_jets import bridge

        return bridge(_single(a), _single(b), edge1, edge2, v)
    p, q, t = _straight_boundary(a, edge1)
    r, s, u = _straight_boundary(b, edge2)
    flip = (p - s).Length + (q - r).Length < (p - r).Length + (q - s).Length
    if flip != v.flag("reverse_second"):
        r, s = s, r
    if (q - p).normalize().dot((s - r).normalize()) < -1 + 1e-9:
        raise ValueError("The bridge would twist. Check boundary directions")
    degree = {"G0": 1, "G1": 3, "G2": 5}[v.choice("continuity")]
    influence = v.number("influence", None)
    if influence <= 0:
        raise ValueError("Use a positive tangent influence")

    def row(start, end):
        delta = end - start
        if delta.Length <= TOL:
            raise ValueError("Bridge boundaries must be separated")
        if degree == 1:
            return [start, end]
        distance = delta.Length * influence / degree
        x, y = start + t * distance, end + u * distance
        # Cubic rows match tangent planes. Quintics additionally set the
        # terminal second differences to zero for planar curvature continuity.
        poles = (
            [start, x, y, end] if degree == 3 else [start, x, 2 * x - start, 2 * y - end, y, end]
        )
        if any((j - i).dot(delta) < -TOL * delta.Length for i, j in zip(poles, poles[1:])):
            raise ValueError("Check boundary directions or reduce tangent influence")
        return poles

    grid = [row(p, r), row(q, s)]
    surface = Part.BSplineSurface()
    surface.buildFromPolesMultsKnots(
        grid, [2, 2], [degree + 1] * 2, [0, 1], [0, 1], False, False, 1, degree
    )
    # U follows the first oriented boundary and V points outward, so the
    # natural cross product points opposite the first support's normal.
    return _checked(surface.toShape().reversed())


def _untrim(face):
    surface = face.Surface
    # Analytic supports can be unbounded. Keep the existing parameter extent
    # on those axes and restore the natural domain of the finite axes.
    bounds = tuple(
        trimmed if abs(natural) >= 1e99 else natural
        for natural, trimmed in zip(surface.bounds(), face.ParameterRange)
    )
    restored = surface.toShape(*bounds)
    if face.Orientation == "Reversed":
        restored.reverse()
    return _checked(restored)


def _reverse(surface, reverse_u):
    grid, weights = surface.getPoles(), surface.getWeights()
    um, vm = surface.getUMultiplicities(), surface.getVMultiplicities()
    uk, vk = surface.getUKnots(), surface.getVKnots()
    knots, mults = (uk, um) if reverse_u else (vk, vm)
    knots[:] = [knots[0] + knots[-1] - k for k in reversed(knots)]
    mults.reverse()
    for table in (grid, weights):
        if reverse_u:
            table.reverse()
        else:
            for row in table:
                row.reverse()
    rebuilt = Part.BSplineSurface()
    rebuilt.buildFromPolesMultsKnots(
        grid, um, vm, uk, vk, False, False, surface.UDegree, surface.VDegree, weights
    )
    return rebuilt


def _control_net(face, op, v):
    if not isinstance(face.Surface, Part.BSplineSurface):
        face = face.toNurbs().Faces[0]
    surface = face.Surface.copy()
    if surface.isUPeriodic() or surface.isVPeriodic():
        raise ValueError("Choose an open rectangular control net")
    if len(face.Wires) != 1 or not isclose(face.Area, surface.toShape().Area, rel_tol=1e-8):
        raise ValueError("Untrim the sheet before editing its control net")
    reverse = face.Orientation == "Reversed"
    if op == "surface_pole":
        row = v.count("row", 1, surface.NbUPoles)
        col = v.count("column", 1, surface.NbVPoles)
        offset = Vector(*(v.number(key) for key in "xyz"))
        if offset.Length <= TOL:
            raise ValueError("Enter a nonzero pole displacement")
        surface.setPole(row, col, surface.getPole(row, col) + offset)
    else:
        action = v.choice("uv_action")
        if action == "Swap":
            surface.exchangeUV()
        else:
            surface = _reverse(surface, action == "Reverse U")
        reverse = not reverse
    result = surface.toShape()
    if reverse:
        result.reverse()
    return _checked(result)


def build_patch(op, v, frame, shape):
    target = shape("target")
    if op == "sheet_faces":
        faces = picked_faces(target, v.raw["face"])
        return _checked(faces[0].copy() if len(faces) == 1 else Part.makeCompound(faces).copy())
    _sheet(target)
    if op == "patch_openings":
        return _patch(target, v)
    if op == "extend_sheet":
        return _extend(target, v, frame)
    if op == "bridge_surface":
        return _bridge(target, _sheet(shape("tool")), v)
    if op == "untrim":
        return _untrim(_single(target))
    if op in ("surface_pole", "change_uv"):
        return _control_net(_single(target), op, v)
    if op == "delete_edge":
        result = target.removeSplitter()
        if len(result.Edges) >= len(target.Edges):
            raise ValueError("No redundant sheet edges were found")
        if not isclose(target.Area, result.Area, rel_tol=1e-8):
            raise ValueError("Merging the sheet edges changed its area")
        return _checked(result)
    raise ValueError(f"Unknown sheet edit {op}")
