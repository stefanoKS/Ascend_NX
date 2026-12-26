"""Retain a branch by a work-part point and extend by a measured arc length."""

from bisect import bisect_right
from math import isclose, pi, sin

from FreeCAD import Vector
import Part

from modeling.curves import _curvature, _trim, chain, endpoint, wire
from modeling.surface.network import crossing_parameter
from modeling.sections import TOL


def nearest_on_view(source, project, pos):
    """Minimize screen distance on the exact edges without altering their geometry."""
    from scipy.optimize import minimize_scalar

    options = []
    for edge in wire(source).OrderedEdges:
        lo, hi = edge.ParameterRange

        def point(t):
            return edge.valueAt(lo + (hi - lo) * t)

        def error(t):
            pixel = project(tuple(point(t)))
            return (pixel.x() - pos.x()) ** 2 + (pixel.y() - pos.y()) ** 2

        count = max(64, min(2048, 8 * getattr(edge.Curve, "NbPoles", 0)))
        costs = [error(i / count) for i in range(count + 1)]
        if max(costs) - min(costs) < 1e-10:
            if min(costs) <= 144:
                raise ValueError("Turn the view to distinguish this projected curve")
            continue
        for i, d in enumerate(costs):
            if (i and d > costs[i - 1]) or (i < count and d > costs[i + 1]):
                continue
            fit = minimize_scalar(
                error,
                bounds=(max(0, (i - 1) / count), min(1, (i + 1) / count)),
                method="bounded",
                options={"xatol": 1e-13},
            )
            t = i / count if d <= fit.fun else fit.x
            options.append((error(t), point(t)))
    if not options or min(d for d, _ in options) > 144:
        raise ValueError("Pick within 12 pixels of the source curve")
    d, best = min(options, key=lambda item: item[0])
    if any(abs(k - d) < 1e-5 and (p - best).Length > 1e-5 for k, p in options):
        raise ValueError("Several curve positions coincide in this view. Orbit and pick again")
    return tuple(best)


def _station(edge, p):
    u = crossing_parameter(edge, p)
    start = edge.LastParameter if edge.Orientation == "Reversed" else edge.FirstParameter
    return 0.0 if u == start else edge.Curve.length(min(start, u), max(start, u))


def trim_branch(path, tool, v):
    raw = v.raw.get("keep_point")
    if not isinstance(raw, (tuple, list)) or len(raw) != 3:
        raise ValueError("Pick a point on the branch to retain")
    point = Part.Vertex(Vector(*(v.q.read(x, "length") for x in raw)))
    if not tool.Edges:
        raise ValueError("Select an intersecting curve or face")
    path.check(True)
    start = 0.0
    cuts = []
    locations = []
    length = path.Length
    closed = path.isClosed()
    for edge in path.OrderedEdges:
        intersection = edge.section(tool)
        if intersection.Edges:
            raise ValueError("Overlapping boundary intervals cannot identify one branch")
        for vertex in intersection.Vertexes:
            cuts.append(start + _station(edge, vertex.Point))
        distance, pairs, _ = edge.distToShape(point)
        for hit, _ in pairs:
            locations.append((distance, start + _station(edge, hit)))
        # OCCT may return only the seam vertex for a point on the circle
        # axis. Every station is then equally close to that point.
        c = edge.Curve
        if isinstance(c, Part.Circle) and c.Axis.cross(point.Point - c.Location).Length <= TOL:
            locations.extend((distance, start + t * edge.Length) for t in (0, 0.5))
        start += edge.Length
    if not locations:
        raise ValueError("Cannot locate the retained point on the source curve")
    nearest = min(d for d, _ in locations)

    def canonical(x):
        return 0.0 if closed and x >= length - TOL else x

    def unique(values):
        result = []
        for value in sorted(canonical(x) for x in values):
            if not result or value - result[-1] > TOL:
                result.append(value)
        return result

    selected = unique(t for d, t in locations if d <= nearest + TOL)
    if len(selected) != 1:
        raise ValueError("Pick the retained branch closer to one position of the source")
    station = selected[0]
    split = unique(x for x in cuts if closed or TOL < x < length - TOL)
    if len(split) < (2 if closed else 1):
        raise ValueError("The boundary does not divide this curve into distinct branches")
    if any(abs(station - x) <= TOL for x in split):
        raise ValueError("Pick away from a boundary intersection")
    if not closed:
        split = [0.0, *split, length]
    i = min(len(split) - 2, max(0, bisect_right(split, station) - 1))
    if closed and (station < split[0] or station > split[-1]):
        pieces = [_trim(path, split[-1], length)]
        if split[0] > TOL:
            pieces.append(_trim(path, 0, split[0]))
        return chain(pieces)
    return _trim(path, split[i], split[i + 1])


def extend(path, v):
    if path.isClosed():
        raise ValueError("Choose an open path to extend")
    distance = v.positive("distance")
    reverse = v.flag("reverse")
    if reverse:
        path = path.reversed()
    last = path.OrderedEdges[-1]
    p, t = endpoint(last, True)
    curvature = v.choice("continuation") == "Curvature"
    k = _curvature(last, True) if curvature else Vector()
    if k.Length < 1e-12:
        extra = Part.makeLine(p, p + t * distance)
    else:
        radius = 1 / k.Length
        angle = distance / radius
        if angle >= 2 * pi - 1e-8:
            raise ValueError("A curvature extension must be shorter than one full turn")
        inward = k.normalize()

        def position(a):
            return p + t * (sin(a) * radius) + inward * (2 * sin(a / 2) ** 2 * radius)

        extra = Part.Arc(p, position(angle / 2), position(angle)).toShape()
        if (_curvature(last, True) - _curvature(extra, False)).Length > 1e-7:
            raise ValueError("Could not preserve the endpoint curvature")
    if endpoint(extra)[1].dot(t) < 1 - 1e-8 or not isclose(
        extra.Length, distance, rel_tol=1e-7, abs_tol=TOL
    ):
        raise ValueError("Could not extend by the requested arc length")
    result = chain([path, extra])
    return result.reversed() if reverse else result
