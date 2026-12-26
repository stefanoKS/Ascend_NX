"""Curve chain fairing and constrained rebuilds, retaining oriented endpoints."""

import numpy as np
from FreeCAD import Vector
import Part

from .curves import _bridge, _piece, endpoint, wire
from .sections import TOL


def _joints(edges, closed):
    return zip(edges, edges[1:] + edges[: int(closed)])


def _smooth_chain(path, tolerance):
    edges = path.OrderedEdges
    closed = path.isClosed()
    trims = [[0.0, e.Length] for e in edges]
    for i, (left, right) in enumerate(_joints(edges, closed)):
        dot = endpoint(left, True)[1].dot(endpoint(right)[1])
        if dot < -1 + 1e-8:
            raise ValueError(f"Segment {i + 1} doubles back. Reorder the chain or remove the cusp")
        if dot < 1 - 1e-10:
            # Both trimmed arcs fit inside a ball at the joint. The new cubic's
            # inner poles are at most an extra 2 * trim / 3 away.
            trim = min(0.55 * tolerance, 0.3 * left.Length, 0.3 * right.Length)
            if trim <= 2 * TOL:
                raise ValueError(f"Increase tolerance or remove short segment {i + 1}")
            trims[i][1] -= trim
            trims[(i + 1) % len(edges)][0] += trim
    if not any(start for start, _ in trims):
        raise ValueError("Select a connected chain with at least one tangent break")
    spans = [_piece(e, *limits) for e, limits in zip(edges, trims)]
    output = []
    for i, span in enumerate(spans):
        output.append(span)
        if trims[i][1] < edges[i].Length:
            next_span = spans[(i + 1) % len(spans)]
            output.append(_bridge(Part.Wire([span]), Part.Wire([next_span]), "G1"))
    result = Part.Wire(output)
    for left, right in _joints(result.OrderedEdges, closed):
        if endpoint(left, True)[1].dot(endpoint(right)[1]) < 1 - 1e-8:
            raise ValueError("Cannot establish tangent continuity across this chain")
    return result


def _smooth_spline(path, v, tolerance):
    if len(path.Edges) != 1 or not isinstance(
        path.Edges[0].Curve, (Part.BSplineCurve, Part.BezierCurve)
    ):
        raise ValueError("Choose one open spline to smooth")
    edge = path.OrderedEdges[0]
    if isinstance(edge.Curve, Part.BSplineCurve):
        spline = edge.Curve.copy()
    else:
        spline = edge.toNurbs().Edges[0].Curve
    spline.segment(*edge.ParameterRange)
    if spline.isPeriodic() or spline.Degree < 2:
        raise ValueError("Select an open spline of degree two or greater")
    if edge.Orientation == "Reversed":
        spline.reverse()
    strength = v.number("strength", None)
    if not 0 < strength <= 1:
        raise ValueError("Smoothing strength must be greater than zero and at most one")
    while spline.NbPoles < 8:
        knots = spline.getKnots()
        a, b = max(zip(knots, knots[1:]), key=lambda t: t[1] - t[0])
        spline.insertKnot((a + b) / 2)
    # Greville station spacing avoids changing a linear segment merely because
    # its knot spans differ. The rational weights and protected poles stay fixed.
    knots, d = spline.KnotSequence, spline.Degree
    points = np.asarray(spline.getPoles(), dtype=float)
    stations = np.array([sum(knots[i + 1 : i + 1 + d]) / d for i in range(len(points))])
    margin = 2 if v.flag("preserve_tangents") else 1
    movable = np.arange(margin, len(points) - margin)
    t = (
        (stations[movable] - stations[movable - 1])
        / (stations[movable + 1] - stations[movable - 1])
    )[:, None]
    changed = points.copy()
    for _ in range(4):
        average = (1 - t) * changed[movable - 1] + t * changed[movable + 1]
        changed[movable] += (average - changed[movable]) * (0.5 * strength)
    delta = changed - points
    peak = np.linalg.norm(delta, axis=1).max()
    if peak <= TOL:
        raise ValueError("This spline has no adjustable variation to smooth")
    # Unchanged nonnegative basis weights bound deviation by peak pole motion.
    final = points + delta * min(1.0, tolerance / peak)
    for i in movable:
        spline.setPole(int(i + 1), Vector(*final[i]), spline.getWeight(int(i + 1)))
    return Part.Wire([spline.toShape()])


def _rebuild(path, v):
    from scipy.interpolate import BSpline

    degree = v.count("degree", 2, 12)
    preserve = v.flag("preserve_tangents")
    count = v.count("pole_count", max(4 if preserve else 3, degree + 1), 128)
    samples = max(129, 6 * count + 1)
    stations = np.linspace(0, 1, samples)
    knots = np.linspace(0, 1, count - degree + 1)
    mult = [degree + 1] + [1] * (len(knots) - 2) + [degree + 1]
    matrix = BSpline.design_matrix(stations, np.repeat(knots, mult), degree).toarray()
    # The fit parameter is normalized arc length of the original chain.
    points = np.asarray(path.discretize(Number=samples), dtype=float)
    if len(points) != samples:
        raise ValueError("Could not sample the full path for rebuilding")
    poles = np.zeros((count, 3))
    poles[0], poles[-1] = points[0], points[-1]
    margin = 1
    if preserve:
        span = path.Length / (degree * (count - degree))
        poles[1] = poles[0] + np.asarray(tuple(endpoint(path.OrderedEdges[0])[1])) * span
        poles[-2] = poles[-1] - np.asarray(tuple(endpoint(path.OrderedEdges[-1], True)[1])) * span
        margin = 2
    if count > 2 * margin:
        design = matrix[:, margin:-margin]
        free, _, rank, _ = np.linalg.lstsq(design, points - matrix @ poles, rcond=None)
        if rank != design.shape[1]:
            raise ValueError("Choose fewer poles or split this curve")
        poles[margin:-margin] = free
    curve = Part.BSplineCurve()
    curve.buildFromPolesMultsKnots(
        [Vector(*coords) for coords in poles], mult, knots.tolist(), False, degree
    )
    return Part.Wire([curve.toShape()])


def deviation(source, result):
    """Symmetric sampled distance with each segment endpoint included."""

    def one_side(a, b):
        maximum = 0.0
        for edge in a.Edges:
            samples = max(7, round(160 * edge.Length / a.Length))
            for p in edge.discretize(Number=samples):
                maximum = max(maximum, b.distToShape(Part.Vertex(p))[0])
        return maximum

    return max(one_side(source, result), one_side(result, source))


def report(op, source, result):
    if op in ("change_degree", "regularize_poles", "refit_face"):
        from .curve.degree import bound, rectangular

        before = rectangular(source.Faces[0])
        after = result.Faces[0].Surface.copy()
        return (
            f"Degree {after.UDegree} × {after.VDegree} · {after.NbUPoles} × {after.NbVPoles} poles"
            f" · error bound {bound(before, after):.6g} mm"
        )
    if op == "heal_surface":
        from .surfaces import free_edges

        def metrics(shape):
            return (
                len(free_edges(shape)),
                sum(not e.isValid() for e in shape.Edges),
                shape.getTolerance(1),
            )

        free, bad, old = metrics(source)
        after, fixed, new = metrics(result)
        return (
            f"Free edges {free} → {after} · invalid edges {bad} → {fixed}\n"
            f"Max tolerance {old:.5g} → {new:.5g} mm"
        )
    error = deviation(source, result)
    if op == "smooth_chain":
        return f"{len(result.Edges)} tangent segments · sampled max error {error:.6g} mm"
    curve = result.Edges[0].Curve
    return f"Degree {curve.Degree} · {curve.NbPoles} poles · sampled max error {error:.6g} mm"


def refine(op, source, v):
    path = wire(source)
    path.check(True)
    tolerance = v.positive("tolerance")
    if op == "smooth_chain":
        result = _smooth_chain(path, tolerance)
    else:
        if path.isClosed():
            raise ValueError("Choose an open curve with distinct endpoints")
        result = _smooth_spline(path, v, tolerance) if op == "smooth_spline" else _rebuild(path, v)
    result.check(True)
    error = deviation(path, result)
    if error > tolerance + TOL:
        raise ValueError(
            f"Sampled error {error:.6g} mm exceeds {tolerance:.6g} mm. Adjust the fit or tolerance"
        )
    return result
