"""Rebuild OCCT paths on temporary copies, retaining link directions and end stations."""

from math import cos, pi

import Part

from modeling.curves import parameter
from modeling.refine import _rebuild, deviation
from modeling.sections import Inputs, TOL


def _parameterized(path, degree):
    # Exact degree elevation on the original knot intervals, including conics.
    edges = []
    for edge in path.OrderedEdges:
        converted = edge.toNurbs().Edges[0]
        curve = converted.Curve
        curve.segment(*converted.ParameterRange)
        if degree < curve.Degree:
            raise ValueError("Choose a degree at least as high as the input spline")
        curve.increaseDegree(degree)
        result = curve.toShape()
        if edge.Orientation == "Reversed":
            result.reverse()
        edges.append(result)
    return Part.Wire(edges)


def _trials(mode, degree, cap):
    if mode == "Manual":
        return [(degree, cap)]
    if mode == "Degree and tolerance":
        cap = 96
    spans = sorted({n for n in (1, 2, 4, 8, 16, 32, 64, cap) if n <= cap})
    # Auto fit tries a single Bezier span through the full degree range before
    # allowing additional knots. Every trial respects the input degree cap.
    if mode == "Auto fit":
        return [(d, n) for n in spans for d in range(min(3, degree), degree + 1)]
    return [(degree, n) for n in spans]


def _fit(original, trials, v, tolerance, angle, family):
    def tangent(e, t):
        direction = e.tangentAt(parameter(e, t * e.Length))
        return -direction if e.Orientation == "Reversed" else direction

    for degree, n in trials:
        if n + degree < 4:
            continue
        opts = Inputs(dict(degree=degree, pole_count=n + degree, preserve_tangents=True), v.q)
        fit = _rebuild(original, opts)
        candidate = fit.OrderedEdges[0]
        if len(original.Edges) == 1:
            edge = original.OrderedEdges[0]
            if any(tangent(edge, i / 32).dot(tangent(candidate, i / 32)) < cos(angle)
                   for i in range(33)):
                continue
        else:
            # A sharp corner has no unique tangent. The smoothed string
            # constrains both ends and measures G0 over every original edge.
            if any(tangent(original.OrderedEdges[i], t).dot(tangent(candidate, t)) < cos(angle)
                   for i, t in ((0, 0), (-1, 1))):
                continue
        if deviation(original, fit) <= tolerance:
            return candidate
    raise ValueError(f"The {family} rebuild exceeds tolerance. Increase degree or segments.")


def rebuild(path, family, v):
    mode = v.raw[family + "_rebuild"]
    smooth = family == "section" and not v.flag("preserve_shape")
    if smooth and v.raw["section_alignment"] not in ("Parameter", "Points"):
        raise ValueError("Use Parameter or Points to approximate the section")
    if mode == "None" and not smooth:
        return path
    degree = v.count(family + "_degree", 2, 12)
    if mode == "Keep parameterization":
        if smooth:
            raise ValueError("Choose fitting or preserve the section shape")
        return _parameterized(path, degree)
    cap = v.count(family + "_segments", 1, 96) if mode in ("Advanced", "Manual", "Auto fit") else 96
    tolerance = v.positive("distance_tolerance")
    angle = v.number("angle_tolerance", "angle")
    if not 0 < angle < pi / 2:
        raise ValueError("Use a rebuild angle tolerance between 0 and 90 degrees")
    if len(path.Edges) > 128:
        raise ValueError("Rebuild at most 128 edges in a single profile")
    trials = _trials(mode, degree, cap)
    edges = []
    if smooth:
        edges.append(_fit(path, trials, v, tolerance, angle, family))
    else:
        for edge in path.OrderedEdges:
            original = Part.Wire([edge])
            if isinstance(edge.Curve, Part.Line):
                edges.extend(_parameterized(original, degree).OrderedEdges)
            else:
                edges.append(_fit(original, trials, v, tolerance, angle, family))
    rebuilt = Part.Wire(edges)
    if rebuilt.Length <= TOL or rebuilt.isClosed() != path.isClosed():
        raise ValueError("The rebuild changed the closure of the input")
    rebuilt.check(True)
    return rebuilt
