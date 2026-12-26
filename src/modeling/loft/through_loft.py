"""Loft alignment by physical stations and exact homogeneous section interpolation."""

from math import atan2, pi

import numpy as np
import Part
from FreeCAD import Vector
from scipy.interpolate import BSpline, make_interp_spline
from scipy.optimize import brentq

from modeling.curves import parameter, wire
from modeling.surface.network import _compatible, _homogeneous
from modeling.sections import TOL
from modeling.surface.surface_fit import _assemble, _guard
from modeling.surfaces import _sew
from modeling.sweep.sweep_alignment import _profile, _normals
from .through_rebuild import verify_planes
from .through_contact import Support, loft_end

MATCH = ("Parameter", "By points", "Distance", "Angle", "Spine curve", "Spline points", "Developable")
PATCHES = ("Automatic", "Single", "Multiple", "Match string")
FLOW = ("Not specified", "Isoparametric", "Perpendicular", "Adjacent edges", "Vector")


def soften(path, tolerance):
    """Round line junctions with tangent arcs confined to the tolerance ball."""
    edges = path.OrderedEdges
    if len(edges) == 1:
        return path
    if any(not isinstance(e.Curve, (Part.Line, Part.LineSegment)) for e in edges):
        raise ValueError("Use Preserve shape for composite curves with nonlinear segments")
    starts = [e.firstVertex(True).Point for e in edges]
    ends = [e.lastVertex(True).Point for e in edges]
    arcs = {}
    for i in range(0 if path.isClosed() else 1, len(edges)):
        p = starts[i]
        back = (starts[i-1]-p).normalize()
        ahead = (ends[i]-p).normalize()
        if (back+ahead).Length < 1e-7:
            continue
        if (back-ahead).Length < 1e-7:
            raise ValueError("Remove overlapping profile segments before rounding")
        trim = min(tolerance, .4*edges[i-1].Length, .4*edges[i].Length)
        ends[i-1], starts[i] = p + back*trim, p + ahead*trim
        mid = p + (back+ahead)*(trim/(2+(back-ahead).Length))
        arcs[(i-1)%len(edges)] = Part.Arc(ends[i-1], mid, starts[i]).toShape()
    result = []
    for i, (a, b) in enumerate(zip(starts, ends)):
        result.append(Part.makeLine(a, b))
        if i in arcs:
            result.append(arcs[i])
    return Part.Wire(result)


def _station_map(v, mode, path, ref, frames, shapes):
    """Return normalized common and local arc stations, including the endpoints."""
    raw = v.raw
    if mode == "By points":
        values = raw["align_points"].get(ref, [])
        if isinstance(values, str):
            values = [s.strip() for s in values.split(",") if s.strip()]
        stations = [0., *(v.q.read(x, None) / 100 for x in values), 1.]
        if not 3 <= len(stations) <= 34 or min(np.diff(stations)) <= 1e-7:
            raise ValueError("Supply 1 to 32 increasing alignment percentages inside each row")
        return np.linspace(0, 1, len(stations)), stations
    if mode == "Parameter" and len(path.Edges) > 1:
        # One common parameter interval per edge. Split at the union of
        # their junctions so a corner cannot fall inside a sampled edge.
        widths = np.cumsum([0., *(e.Length/path.Length for e in path.OrderedEdges)])
        return np.linspace(0, 1, len(widths)), widths
    if mode in ("Parameter", "Spline points"):
        if len(path.Edges) != 1:
            raise ValueError("Use a single edge for parameter or spline point alignment")
        edge = path.OrderedEdges[0]
        a, b = edge.ParameterRange
        if mode == "Spline points":
            if not isinstance(edge.Curve, Part.BSplineCurve):
                raise ValueError("Select B-spline sections with matching numbers of knot intervals")
            knots = [a, *(k for k in edge.Curve.getKnots() if a < k < b), b]
        else:
            knots = np.linspace(a, b, v.count("count", 1, 64)+1)
        fractions = [edge.Curve.length(a, u) / edge.Length for u in knots[1:-1]]
        if edge.Orientation == "Reversed":
            fractions = [1-u for u in reversed(fractions)]
        return np.linspace(0, 1, len(knots)), [0., *fractions, 1.]
    if mode not in ("Distance", "Angle", "Spine curve"):
        return [0., 1.], [0., 1.]
    if len(path.Edges) != 1 or path.isClosed():
        raise ValueError("Projection alignment needs one open edge per section")
    edge = path.OrderedEdges[0]
    def at(t):
        return edge.valueAt(parameter(edge, t * edge.Length))
    count = v.count("count", 2, 64)
    if mode == "Spine curve":
        source = shapes.get(raw["align_spine"])
        if source is None:
            raise ValueError("Choose a spine curve")
        spine = wire(source, "Spine")
        if len(spine.Edges) != 1 or spine.isClosed():
            raise ValueError("Use one open spine edge")
        rail = spine.OrderedEdges[0]
        stations = [0.]
        for t in np.linspace(0, 1, count+1)[1:-1]:
            u = parameter(rail, t * rail.Length)
            center, normal = rail.valueAt(u), rail.tangentAt(u)
            def distance(x):
                return (at(x) - center).dot(normal)
            probes = [distance(x) for x in np.linspace(0, 1, 65)]
            if not (min(np.diff(probes)) > TOL or max(np.diff(probes)) < -TOL) or probes[0]*probes[-1] >= 0:
                raise ValueError("Each spine station plane must cut every section once, internally")
            stations.append(brentq(distance, 0, 1))
        stations.append(1.)
        if min(np.diff(stations)) < 1e-7:
            raise ValueError("Orient the rows in the same direction as the spine")
        return np.linspace(0, 1, count+1), stations
    frame = frames.get(raw["align_axis"])
    if frame is None:
        raise ValueError("Choose an alignment axis")
    def project(t):
        relative = at(t) - Vector(*frame.o)
        if mode == "Distance":
            return relative.dot(Vector(*frame.z))
        x, y = relative.dot(Vector(*frame.x)), relative.dot(Vector(*frame.y))
        if abs(x) + abs(y) < TOL:
            raise ValueError("Keep the angular reference axis off the section")
        return atan2(y, x)
    grid = np.linspace(0, 1, 129)
    coordinates = np.array([project(t) for t in grid])
    if mode == "Angle":
        coordinates = np.unwrap(coordinates)
    if not (min(np.diff(coordinates)) > 1e-10 or max(np.diff(coordinates)) < -1e-10):
        raise ValueError("Choose a monotonic section projection or a different alignment axis")
    result = []
    for mark in np.linspace(coordinates[0], coordinates[-1], count+1)[1:-1]:
        def error(t):
            delta = project(t) - mark
            return (delta + pi) % (2*pi) - pi if mode == "Angle" else delta
        i = np.searchsorted(coordinates if coordinates[0] < coordinates[-1] else -coordinates,
                            mark if coordinates[0] < coordinates[-1] else -mark)
        result.append(brentq(error, grid[i-1], grid[i]))
    return np.linspace(0, 1, count+1), [0., *result, 1.]


def strips(refs, sections, v, frames, shapes):
    raw = v.raw
    mode = raw["section_match"]
    if mode not in (*MATCH, "Automatic", "Arc length", "Segments"):
        raise ValueError("Select a supported section alignment")
    if len({s.isClosed() for s in sections}) > 1:
        raise ValueError("Use all open or all closed sections")
    if mode == "Segments" and len({len(s.Edges) for s in sections}) > 1:
        raise ValueError("Match the number of segments in the profiles")
    if mode == "By points" and not isinstance(raw["align_points"], dict):
        raise ValueError("Supply alignment percentages by section")
    seams = raw["seams"]
    if not isinstance(seams, dict) or set(seams) - set(refs):
        raise ValueError("Set seams on selected sections only")
    events, rows = [0., 1.], []
    if mode == "Arc length":
        events.extend(np.linspace(0, 1, v.count("count", 1, 64)+1))
    for ref, path in zip(refs, sections):
        common, local = _station_map(v, mode, path, ref, frames, shapes)
        if rows and mode in ("By points", "Spline points") and len(common) != len(rows[-1][0]):
            raise ValueError("Choose the same number of alignment points on every section")
        start = v.q.read(seams.get(ref, 0), None) / 100
        if start and mode in ("Parameter", "Spline points"):
            raise ValueError("Remove seam offsets before matching native parameter stations")
        knots, sample = _profile(path, start, mode != "Segments")
        events.extend(common)
        events.extend(np.interp(knots, local, common))
        rows.append((common, local, sample))
    stops = []
    for value in sorted(events):
        if not stops or value - stops[-1] > 1e-9:
            stops.append(value)
    stops[-1] = 1.
    if len(stops) > 129:
        raise ValueError("Reduce the number of alignment bands to 128")
    return [[sample(*np.interp([a, b], common, local)) for common, local, sample in rows]
            for a, b in zip(stops, stops[1:])]


def _adjacent(ref, shapes, points, rates):
    from core.topology import all_planes

    owner, _, name = ref.partition(".")
    face = next((face for tag, _, face in all_planes(shapes[owner]) if tag == name),
                None) if owner in shapes else None
    if face is None:
        raise ValueError("Select a planar face with identifiable adjacent edges")
    ends = []
    for index, neighbor in ((0, 1), (-1, -2)):
        boundary = points[neighbor] - points[index]
        candidates = []
        for edge in face.Edges:
            for u in edge.ParameterRange:
                if (edge.valueAt(u) - Vector(*points[index])).Length > 1e-6:
                    continue
                direction = np.array(tuple(edge.tangentAt(u)))
                if np.linalg.norm(np.cross(boundary, direction)) > 1e-7:
                    candidates.append(direction * np.dot(direction, rates[index]))
        if len(candidates) != 1:
            raise ValueError("Choose a boundary with one adjacent edge at each corner")
        ends.append(candidates[0])
    return np.linspace(*ends, len(points))


def _conditions(curves, data, planes, normals, raw, frames, shapes):
    ends = []
    for j, (i, nxt, sign) in enumerate(((0, 1, 1), (-1, -2, -1))):
        plane, order = planes[j]
        points = data[i, :, :3] / data[i, :, 3:]
        chord = sign * (len(data)-1) * (data[nxt, :, :3] / data[nxt, :, 3:] - points)
        if normals:
            rates = np.broadcast_to(tuple(normals[j]), points.shape)
            order = 1
        elif isinstance(plane, Support):
            ends.append(loft_end(curves[i], data, i, nxt, sign, plane, order, raw, frames))
            continue
        elif plane:
            n = np.asarray(plane.z)
            if np.max(np.abs((points - plane.o) @ n)) > 1e-6:
                raise ValueError("The end profile must lie on its constraint plane")
            rates = chord - np.outer(chord @ n, n)
            if raw["flow"] == "Adjacent edges":
                rates = _adjacent(raw["start_plane" if j == 0 else "end_plane"], shapes, points, rates)
            elif raw["flow"] != "Not specified":
                if raw["flow"] == "Perpendicular":
                    delta = points[-1]-points[0]
                    if np.linalg.norm(np.cross(points-points[0], delta), axis=1).max() > 1e-6:
                        raise ValueError("Perpendicular flow requires a straight boundary")
                    direction = np.cross(n, delta)
                elif raw["flow"] == "Isoparametric":
                    # Pick the support direction most transverse to this profile.
                    delta = points[-1]-points[0]
                    direction = np.array(min((plane.x, plane.y), key=lambda d: abs(delta @ d)))
                else:
                    axis = frames.get(raw["flow_axis"])
                    if not axis or abs(np.dot(axis.z, n)) > 1e-7:
                        raise ValueError("Choose a flow axis parallel to the constraint plane")
                    direction = np.array(axis.z)
                if np.linalg.norm(direction) < TOL:
                    raise ValueError("Choose a nondegenerate flow direction")
                direction = direction / np.linalg.norm(direction)
                rates = np.outer(rates @ direction, direction)
        else:
            ends.append(None)
            continue
        if np.min(np.linalg.norm(rates, axis=1)) < TOL:
            raise ValueError("End tangent vanishes. Choose another support or flow")
        derivative = np.zeros_like(data[i])
        derivative[:, :3] = data[i, :, 3:] * rates
        ends.append([(1, derivative), *[(k, np.zeros_like(derivative)) for k in range(2, order+1)]])
    return ends


def _local_hermite(grid, data, ends):
    """Blend a curved end into the next row, leaving remote spans unchanged."""
    order = max(len(end or ()) for end in ends)
    base = make_interp_spline(grid, data, k=min(len(grid)-1, 3))
    jets = [data] + [base(grid, nu=k) if k <= base.k else np.zeros_like(data)
                     for k in range(1, order+1)]
    for i, end in zip((0, -1), ends):
        for k, values in end or ():
            jets[k][i] = values
    # Clamped Hermite basis with C^order joins. Normalize rates per interval.
    degree = 2*order+1
    knots = np.repeat(np.r_[0., grid, 1.], order+1)
    count = len(grid)*(order+1)
    basis = BSpline(knots, np.eye(count), degree)
    h = grid[1]
    matrix = np.vstack([basis(grid, nu=k)*h**k for k in range(order+1)])
    rhs = np.concatenate([row*h**k for k, row in enumerate(jets)])
    poles = np.linalg.solve(matrix, rhs.reshape(count, -1)).reshape(rhs.shape)
    return BSpline(knots, poles, degree)


def _interpolate(curves, planes, normals, raw, frames, shapes):
    base = curves[0]
    if any(isinstance(p, Support) for p, _ in planes):
        # Refine the derivative field without approximating the input profile.
        base.increaseDegree(max(3, base.Degree))
        for knot in np.linspace(0, 1, 13)[1:-1]:
            base.insertKnot(knot, 1, 1e-12, False)
    for _ in range(2):
        for other in curves[1:]:
            _compatible(base, other)
    if len(curves)*base.NbPoles > 150000:
        raise ValueError("Reduce the loft pole count")
    data = np.array([[(*p, w) for p, w in _homogeneous(c)] for c in curves])
    if raw["closed_v"]:
        data = np.concatenate((data, data[:1]))
        velocity = (data[1]-data[-2]) * (len(data)-1) / 2
        ends = [[(1, velocity)], [(1, velocity)]]
    else:
        ends = _conditions(curves, data, planes, normals, raw, frames, shapes)
    constraints = sum(len(side or ()) for side in ends)
    degree = min(len(data)-1+constraints, max(3, constraints+1))
    grid = np.linspace(0, 1, len(data))
    if raw["patch_type"] == "Single":
        degree = len(data) - 1
        knots = np.repeat([0., 1.], degree + 1)
        curve = make_interp_spline(grid, data, k=degree, t=knots)
        if np.max(np.abs(curve(grid)-data)) > 1e-6:
            raise ValueError("Use multiple patches for a better conditioned loft")
    elif any(isinstance(p, Support) for p, _ in planes):
        curve = _local_hermite(grid, data, ends)
        degree = curve.k
    elif constraints:
        # Explicit clamped vector supports independent left/right jet orders.
        interior = len(data) + constraints - degree - 1
        knots = np.r_[np.zeros(degree), np.linspace(0, 1, interior+2), np.ones(degree)]
        curve = make_interp_spline(grid, data, k=degree, t=knots, bc_type=tuple(ends))
    else:
        curve = make_interp_spline(grid, data, k=degree)
    s = _assemble(curve.c.swapaxes(0, 1), [(base.KnotSequence, base.Degree), (curve.t, degree)])
    _guard(s)
    verify_planes(s, planes)
    return s


def aligned(refs, sections, v, frames, shapes, planes, solid):
    raw = v.raw
    if not 2 <= len(refs) <= 48 or len(set(refs)) != len(refs):
        raise ValueError("Choose 2 to 48 distinct sections")
    closed = v.flag("closed_v")
    if closed and len(refs) < 3:
        raise ValueError("Choose at least three sections for Closed V")
    if solid and not all(s.isClosed() for s in sections):
        raise ValueError("Select closed sections for a solid")
    constrained = any(plane for plane, _ in planes)
    developable = raw["section_match"] == "Developable"
    if developable and (len(refs) != 2 or not raw["ruled"] or closed):
        raise ValueError("Developable alignment requires two ruled sections")
    if (constrained or raw["normal_to_ends"]) and (closed or raw["ruled"]):
        raise ValueError("Use a smooth open loft for end conditions")
    if constrained and raw["normal_to_ends"]:
        raise ValueError("Choose plane constraints or normal ends")
    normals = _normals(sections) if v.flag("normal_to_ends") else []
    faces = []
    bands = strips(refs, sections, v, frames, shapes)
    if raw["patch_type"] == "Single":
        if len(refs) > 25:
            raise ValueError("Single supports at most 25 sections")
        if closed or normals or constrained or (raw["ruled"] and len(refs) > 2):
            raise ValueError("Use a smooth open loft without end constraints for Single")
    if v.flag("ruled") and closed:
        for band in bands:
            band.append(band[0])
    for band in bands:
        groups = list(zip(band, band[1:])) if raw["ruled"] else [band]
        for group in groups:
            s = _interpolate(group, planes, normals, raw | {"closed_v": closed and not raw["ruled"]}, frames, shapes)
            if developable:
                # A ruling is torsal when the two boundary tangents and
                # its displacement lie in a common plane.
                for u in np.linspace(0, 1, max(41, 4*s.NbUPoles)):
                    if s.normal(u, 0).cross(s.normal(u, 1)).Length > 1e-7:
                        raise ValueError("These rulings twist. Change the correspondence or sections")
            if raw["patch_type"] == "Multiple" and not raw["ruled"]:
                steps = len(refs) if closed else len(refs)-1
                for i in range(steps):
                    faces.append(s.toShape(0., 1., i/steps, (i+1)/steps))
            else:
                faces.append(s.toShape())
    if solid and not closed:
        faces.extend([Part.Face(sections[0]), Part.Face(sections[-1])])
    return _sew(faces, solid)
