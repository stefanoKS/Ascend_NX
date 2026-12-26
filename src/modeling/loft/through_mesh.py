"""Boundary networks with circular primary sections and collapsed ends."""

from math import pi

import numpy as np
import Part
from FreeCAD import Vector

from modeling.surface.network import _patch, _segment, crossing_parameter
from modeling.sections import TOL
from modeling.surfaces import _sew


def interpolant(path, start, end, count, tolerance):
    samples = np.linspace(start, end, count)
    points = [Vector(*path.at(x)) for x in samples]
    tangents = [Vector(*path.at(x, tangent=True)) * (end-start) for x in samples]
    spline = Part.BSplineCurve()
    spline.interpolate(Points=points, Parameters=np.linspace(0, 1, count).tolist(),
                       Tangents=tangents, TangentFlags=[True]*count, Scale=False)
    for t in np.linspace(0, 1, 4*count+1):
        if (spline.value(t)-Vector(*path.at(start + (end-start)*t))).Length > tolerance:
            raise ValueError("Spline points miss a curve. Increase samples or position tolerance")
    return spline


def spline_mesh(sections, guides, v):
    from modeling.sweep.sweep_network import _inputs

    count = v.count("sample_count", 3, 65)
    if len(sections)*len(guides)*count**2 > 400000:
        raise ValueError("Reduce the sample count for this network")
    tolerance = v.positive("position_tolerance")
    primary, cross, pairs = _inputs(sections, guides, v)
    if np.max(np.linalg.norm(pairs[:,:,0]-pairs[:,:,1], axis=-1)) > TOL:
        raise ValueError("Use a fitted network to correct crossing gaps")

    def curves(family):
        return [[interpolant(path, a, b, count, tolerance)
                 for a, b in zip(path.stations, path.stations[1:])] for path in family.paths]

    rows, cols = curves(primary), curves(cross)
    return _sew([_patch(rows[i][j], rows[i+1][j], cols[j][i], cols[j+1][i])
                 for i in range(len(rows)-1) for j in range(len(cols)-1)])


def spine_stations(primary, spine):
    from modeling.sweep.sweep_network import Path

    path = Path(spine, "Spine")
    for i, row in enumerate(primary.paths):
        hit = row.wire.section(spine)
        if len(hit.Vertexes) != 1 or hit.Edges:
            raise ValueError("The spine must intersect each primary curve once")
        p = hit.Vertexes[0].Point
        tangent = path.locate(p)
        if i in (0, len(primary.paths)-1):
            points = row.wire.discretize(Number=41)
            if max(abs((point-p).dot(tangent)) for point in points) > 1e-6:
                raise ValueError("The spine must be normal to both end sections")
    spans = path.intervals(True)
    return np.r_[0., np.cumsum(spans)/sum(spans)]


def _cut(row, rail):
    common = row.section(rail)
    if len(common.Vertexes) != 1 or common.Edges:
        raise ValueError("Each ring and rail must have one unique crossing")
    p = common.Vertexes[0].Point
    return crossing_parameter(row, p), crossing_parameter(rail, p)


def _constant(p):
    spline = Part.BSplineCurve()
    spline.buildFromPolesMultsKnots([p, p], [2, 2], [0, 1], False, 1)
    return spline


def _order(edge, values, auto):
    sign = -1 if edge.Orientation == "Reversed" else 1
    intervals = sign * np.diff(values)
    if not ((auto and np.max(intervals) < -1e-10) or np.min(intervals) > 1e-10):
        raise ValueError("Reorder or reverse the crossing curves")


def _rings(row, values, auto):
    sign = -1 if row.Orientation == "Reversed" else 1
    for direction in (sign, -sign) if auto else (sign,):
        intervals = direction * np.diff([*values, values[0]]) % (2*pi)
        if intervals.min() > 1e-9 and abs(intervals.sum() - 2*pi) < 1e-7:
            if intervals.max() <= pi + 1e-10:
                return [_segment(row, a, a + direction*d) for a, d in zip(values, intervals)]
    raise ValueError("Order the rails around each ring with no gap greater than 180 degrees")


def boundary(rows, cols, ends, auto, solid):
    """Interpolate every open rail span. The two outside rings also serve as caps."""
    if len(cols) < 2 or len(rows) + sum(p is not None for p in ends) < 2:
        raise ValueError("Choose at least two rows and two cross curves")
    if not rows or len(rows) * len(cols) > 1600:
        raise ValueError("Choose a primary section and at most 1600 crossings")
    if any(len(w.Edges) != 1 for w in rows + cols) or any(c.isClosed() for c in cols):
        raise ValueError("Use single-edge profiles and open rails")
    closed = all(row.isClosed() for row in rows)
    if solid and not closed:
        raise ValueError("Solid requires closed circular or elliptic sections and open rails")
    if not closed and any(row.isClosed() for row in rows):
        raise ValueError("Use all open sections or all rings")
    rows = [w.OrderedEdges[0] for w in rows]
    cols = [w.OrderedEdges[0] for w in cols]
    if closed and not all(isinstance(r.Curve, (Part.Circle, Part.Ellipse)) for r in rows):
        raise ValueError("Use full circles or ellipses for a wrapped network")
    bands = []
    cuts = []
    width = len(cols) if closed else len(cols)-1
    for row in rows:
        u, v = zip(*[_cut(row, col) for col in cols])
        cuts.append(v)
        if closed:
            bands.append(_rings(row, u, auto))
        else:
            _order(row, u, auto)
            bands.append([_segment(row, a, b) for a, b in zip(u, u[1:])])
    for i, vertex in enumerate(ends):
        if vertex is not None:
            p = vertex.Point
            index = len(cuts) if i else 0
            cuts.insert(index, [crossing_parameter(c, p) for c in cols])
            bands.insert(index, [_constant(p) for _ in range(width)])
    for col, values in zip(cols, zip(*cuts)):
        _order(col, values, auto)
    faces = []
    for i, (lower, upper) in enumerate(zip(bands, bands[1:])):
        rails = [_segment(col, a, b) for col, a, b in zip(cols, cuts[i], cuts[i+1])]
        for j in range(width):
            faces.append(_patch(lower[j], upper[j], rails[j], rails[(j+1) % len(cols)]))
    if solid:
        caps = [Part.Face(Part.Wire([ring])) for vertex, ring in zip(ends, (rows[0], rows[-1]))
                if vertex is None]
        try:
            return _sew(faces + caps, True)
        except ValueError:
            # A periodic cap can lose its p-curve across a half-turn. Split
            # the same surface in U and match cap edges to the patch edges.
            if not caps or all(min(c.getWeights()) > .5 for band in bands for c in band):
                raise
        faces = [f.Surface.toShape(a, b, 0., 1.) for f in faces for a, b in ((0., .5), (.5, 1.))]
        for vertex, band in zip(ends, (bands[0], bands[-1])):
            if vertex is None:
                arcs = [c.toShape(a, b) for c in band for a, b in ((0., .5), (.5, 1.))]
                faces.append(Part.Face(Part.Wire(arcs)))
    return _sew(faces, solid)


def contact(shape, planes, tolerance):
    """Flatten higher normal derivatives near a fitted plane, bounding the change."""
    from modeling.surface.surface_fit import _guard
    from .through_rebuild import verify_planes, _error

    initial = shape.Faces[0].Surface
    if all(order <= 1 for _, order in planes):
        return shape
    try:
        verify_planes(initial, planes)
        return shape
    except ValueError:
        pass
    for distance in (.1, .025, .005, .001, .0002):
        surface = initial.copy()
        for i, (plane, order) in enumerate(planes):
            if order <= 1:
                continue
            insert = surface.insertVKnot if i < 2 else surface.insertUKnot
            degree = surface.VDegree if i < 2 else surface.UDegree
            if order >= degree:
                raise ValueError(f"Choose a degree above {order} for G{order} contact")
            for k in range(1, order+2):
                t = distance * k/(order+1)
                insert(1.-t if i%2 else t, 1, 1e-12, False)
        before = np.asarray(surface.getPoles())
        for i, (plane, order) in enumerate(planes):
            if order <= 1:
                continue
            n = Vector(*plane.z)
            for j in range(2, order+1):
                a = (surface.NbVPoles if i < 2 else surface.NbUPoles)-j if i%2 else j+1
                for b in range(1, (surface.NbUPoles if i < 2 else surface.NbVPoles)+1):
                    u, v = (b, a) if i < 2 else (a, b)
                    p = surface.getPole(u, v)
                    surface.setPole(u, v, p - n * (p-Vector(*plane.o)).dot(n))
        verify_planes(surface, planes)
        shift = np.max(np.linalg.norm(np.asarray(surface.getPoles()) - before, axis=-1))
        if shift <= tolerance and _error(initial, surface) <= tolerance:
            from modeling.surfaces import _checked
            _guard(surface, initial)
            return _checked(surface.toShape())
    raise ValueError("The requested contact exceeds position tolerance")
