"""Explicit section correspondence and support direction for lofts and networks."""

from math import pi
import Part
from FreeCAD import Vector

from core.cad_values import axis, point
from core.feature_inputs import section_center
from modeling.curves import parameter, wire
from modeling.surface.network import _compatible, _homogeneous, _segment, crossing_parameter, network
from modeling.sections import TOL
from modeling.surfaces import _checked, _sew

PAIRING = ("Automatic", "Segments", "Arc length")
MESH = ("Boundary patches", "Through crossings", "Fitted network")
ANCHORS = ("Center", "Start", "At percent", "Sketch origin", "Datum")
OPTIONS = dict(
    section_match=PAIRING[0],
    seams={},
    section_flips=[],
    guide_flips=[],
    normal_to_ends=False,
    closed_v=False,
    count=4,
    auto_orient=False,
    mesh_method=MESH[0],
    emphasis="Both",
    mesh_order="Cubic",
    mesh_spacing="Arc length",
    intersection_tolerance="0.001 mm",
    fit_tolerance="0.01 mm",
    section_keys=[],
    guide_keys=[],
    section_reverse_rows=[],
    guide_reverse_rows=[],
    start_plane="",
    end_plane="",
    x_plane="",
    y_plane="",
    anchor=ANCHORS[0],
    position="",
    parameter=0,
    x=0,
    y=0,
)


def orient(wires, refs, flips):
    if (
        not isinstance(flips, (tuple, list))
        or any(k not in refs for k in flips)
        or len(set(flips)) != len(flips)
    ):
        raise ValueError("Choose distinct curves from this list to reverse")
    return [w.reversed() if ref in flips else w for ref, w in zip(refs, wires)]


def _crossings(rows, cols, auto):
    # Keep the order of each list. Reverse only wholly descending paths.
    if len(rows) < 2 or len(cols) < 2:
        raise ValueError("Choose at least two sections and two guides")
    if len(rows) * len(cols) > 1600:
        raise ValueError("Use at most 1600 network crossings")

    def station(w, p):
        length = 0
        vertex = Part.Vertex(p)
        for edge in w.OrderedEdges:
            if edge.distToShape(vertex)[0] <= TOL:
                t = crossing_parameter(edge, p)
                first = (
                    edge.LastParameter if edge.Orientation == "Reversed" else edge.FirstParameter
                )
                if abs(t - first) > 1e-12:
                    length += edge.Curve.length(min(t, first), max(t, first))
                return length
            length += edge.Length
        raise ValueError("Check that the crossing belongs to a path")

    def check(path, pts, label):
        if path.isClosed():
            raise ValueError(f"Use an open {label} for a boundary network")
        values = [station(path, p) for p in pts]
        diff = [b - a for a, b in zip(values, values[1:])]
        if all(d > TOL for d in diff):
            return path
        if auto and all(d < -TOL for d in diff):
            return path.reversed()
        raise ValueError(
            f"{label} crosses out of order. Reverse that row or reorder the other list"
        )

    grid = []
    for i, row in enumerate(rows, 1):
        points = []
        for j, column in enumerate(cols, 1):
            cross = row.section(column)
            if len(cross.Vertexes) != 1 or cross.Edges:
                raise ValueError(f"Section {i} and guide {j} must intersect exactly once")
            points.append(point(cross.Vertexes[0]))
        grid.append(points)
    first = [check(row, pts, f"Section {i}") for i, (row, pts) in enumerate(zip(rows, grid), 1)]
    second = [
        check(col, pts, f"Guide {i}") for i, (col, pts) in enumerate(zip(cols, zip(*grid)), 1)
    ]
    return first, second, grid


def mesh(sections, guides, v, frames=None):
    mode = v.raw["mesh_method"]
    if mode not in MESH:
        raise ValueError("Choose an available network construction method")
    refs = v.raw["guides"]
    paths = orient([wire(s, "Guide") for s in guides], refs, v.raw["guide_flips"])
    auto = v.flag("auto_orient")
    if auto and (v.raw["section_flips"] or v.raw["guide_flips"]):
        raise ValueError("Choose automatic repair or manual row reversals")
    if mode == MESH[2]:
        from .sweep_network import surface

        return surface(sections, paths, v, frames or {})
    if auto or mode == MESH[1]:
        sections, paths, grid = _crossings(sections, paths, auto)
        if mode == MESH[1]:
            surface = Part.BSplineSurface()
            surface.interpolate(grid)
            shape = _checked(surface.toShape())
            for row in grid:
                for pt in row:
                    if Part.Vertex(pt).distToShape(shape)[0] > 1e-5:
                        raise ValueError("The interpolated surface missed a crossing")
            return shape
    return _sew(network(sections, paths))


def _profile(path, start, arc):
    edges = path.OrderedEdges
    bounds = [0.0]
    for edge in edges:
        bounds.append(bounds[-1] + (edge.Length / path.Length if arc else 1 / len(edges)))
    bounds[-1] = 1.0
    if not 0 <= start < 1 or start and not path.isClosed():
        raise ValueError("Supply seams from 0 to less than 100 percent on closed sections only")
    events = [(u - start) % 1 for u in bounds[:-1]]
    for edge, a, b in zip(edges, bounds, bounds[1:]):
        if (
            isinstance(edge.Curve, (Part.Circle, Part.Ellipse))
            and edge.LastParameter - edge.FirstParameter > pi + 1e-10
        ):
            events.extend((a + (b - a) * k / 4 - start) % 1 for k in (1, 2, 3))

    def slice_at(u, v):
        mid = ((u + v) / 2 + start) % 1
        i = next(i for i, t in enumerate(bounds[1:]) if t > mid)
        edge = edges[i]
        begin, end = bounds[i : i + 2]

        def param(t):
            r = (mid + t - (u + v) / 2 - begin) / (end - begin)
            if not -1e-7 <= r <= 1 + 1e-7:
                raise ValueError("The section correspondence crosses a segment junction")
            return parameter(edge, min(1, max(0, r)) * edge.Length)

        return _segment(edge, param(u), param(v))

    return events, slice_at


def _normals(sections):
    centers = [Vector(*section_center(w)) for w in sections]
    result = []
    for i, d in ((0, centers[1] - centers[0]), (-1, centers[-1] - centers[-2])):
        edges = sections[i].OrderedEdges
        if len(edges) == 1 and isinstance(edges[0].Curve, (Part.Line, Part.LineSegment)):
            tangent = edges[0].tangentAt(edges[0].FirstParameter)
            normal = d - tangent * d.dot(tangent)
            if normal.Length < TOL:
                raise ValueError("Separate adjacent profiles across the end line")
            result.append(normal * (len(sections)-1))
            continue
        plane = sections[i].findPlane(TOL)
        if plane is None:
            import numpy as np
            points = np.asarray(sections[i].discretize(Number=65))
            _, values, directions = np.linalg.svd(points-points.mean(axis=0), full_matrices=False)
            if values[1]-values[2] < TOL:
                raise ValueError("Choose a section with a unique average normal")
            n = Vector(*directions[-1])
        else:
            n = axis(plane)
        if abs(d.dot(n)) < TOL:
            raise ValueError("Separate adjacent profiles along the end normal")
        result.append(n * (d.Length * (len(sections) - 1) * (1 if d.dot(n) > 0 else -1)))
    return result


def _strip(curves, ruled, normals):
    import numpy as np
    from scipy.interpolate import make_interp_spline
    from modeling.surface.surface_fit import _guard

    base = curves[0]
    for _ in range(2):
        for other in curves[1:]:
            _compatible(base, other)
    # Interpolate complete homogeneous row coefficients in a shared U basis.
    # This preserves the supplied section geometry at every station.
    if len(curves) * base.NbPoles > 200000:
        raise ValueError("Reduce loft pole count")
    data = np.asarray([[(*p, w) for p, w in _homogeneous(c)] for c in curves])
    bc = None
    if normals:
        bc = tuple(
            [(1, data[i, :, 3, None] * np.array((*n, 0.0)))] for i, n in zip((0, -1), normals)
        )
    k = 3 if normals else 1 if ruled else min(3, len(curves) - 1)
    spline = make_interp_spline(np.linspace(0, 1, len(curves)), data, k=k, bc_type=bc)
    knots, mults = np.unique(spline.t, return_counts=True)
    net = np.transpose(spline.c, (1, 0, 2))
    weights = net[:, :, 3]
    if not np.isfinite(net).all() or np.min(weights) < 1e-8:
        raise ValueError("Use ruled interpolation or more sections for positive rational weights")
    points = [[Vector(*v) for v in row] for row in net[:, :, :3] / weights[:, :, None]]
    surf = Part.BSplineSurface()
    surf.buildFromPolesMultsKnots(
        points,
        base.getMultiplicities(),
        mults.tolist(),
        base.getKnots(),
        knots.tolist(),
        False,
        False,
        base.Degree,
        k,
        weights.tolist(),
    )
    _guard(surf)
    return surf.toShape()


def loft(refs, sections, v, solid):
    mode = v.raw["section_match"]
    if mode not in PAIRING:
        raise ValueError("Choose a section alignment mode")
    if len(sections) < 2:
        raise ValueError("Select at least two sections in order")
    if solid and not all(w.isClosed() for w in sections):
        raise ValueError("Close each loft section for a solid")
    seams = v.raw["seams"]
    if not isinstance(seams, dict) or any(uid not in refs for uid in seams):
        raise ValueError("Set the seam on an existing section")
    closed = v.flag("closed_v")
    ruled = v.flag("ruled")
    ends = v.flag("normal_to_ends")
    if closed and len(sections) < 3:
        raise ValueError("Choose at least three sections to close the loft")
    if mode == PAIRING[0]:
        if seams or ends or v.raw["section_flips"]:
            raise ValueError("Use Segments or Arc length to control section matching")
        return _checked(Part.makeLoft(sections, solid, ruled, closed), solid)
    if closed:
        raise ValueError("Choose Automatic to close in the loft direction")
    if ends and ruled:
        raise ValueError("Choose smooth interpolation for normal ends")
    if len(sections) > 48 or len(set(refs)) != len(refs):
        raise ValueError("Use up to 48 distinct ordered sections")
    if len({w.isClosed() for w in sections}) != 1:
        raise ValueError("Use all open or all closed sections")
    arc = mode == PAIRING[2]
    if not arc and len({len(w.Edges) for w in sections}) != 1:
        raise ValueError("Match segment counts or choose Arc length")
    normals = _normals(sections) if ends else []
    div = v.count("count", 1, 64) if arc else 1
    events = [j / div for j in range(div + 1)]
    samplers = []
    for ref, path in zip(refs, sections):
        knots, fn = _profile(path, v.q.read(seams.get(ref, 0), None) / 100, arc)
        samplers.append(fn)
        events.extend(knots)
    times = [0.0]
    for t in sorted(events):
        if t - times[-1] > 1e-10:
            times.append(t)
    times[-1] = 1.0
    if len(times) > 129:
        raise ValueError("Choose fewer sections or alignment bands (maximum 128)")
    groups = list(zip(samplers, samplers[1:])) if ruled else [samplers]
    faces = [
        _strip([get(u, w) for get in group], ruled, normals)
        for group in groups
        for u, w in zip(times, times[1:])
    ]
    if solid:
        faces += [Part.Face(sections[0]), Part.Face(sections[-1])]
    result = _sew(faces, solid)
    from .sweep_laws import _check_stations

    _check_stations(result, sections)
    return result
