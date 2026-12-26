"""Fit ruled extension sheets using shared weights for both boundary curves."""

from functools import lru_cache
from math import acos
import numpy as np
from scipy.interpolate import BSpline
from scipy.linalg import solve_banded
from FreeCAD import Vector
from modeling.sections import TOL
from .surface_jets import from_net

METHODS = ("Auto Fit", "Degree and Segments", "Degree and Tolerance", "Keep Parameterization")


def _basis(curve, degree, segments, breaks):
    c = curve.copy()
    lo, hi = c.getKnots()[0], c.getKnots()[-1]
    if degree < c.Degree:
        raise ValueError(f"The base curve needs degree {c.Degree} or higher")
    if degree > c.Degree:
        c.increaseDegree(degree)
    for u in breaks:
        if 1e-10 < u < 1-1e-10:
            c.insertKnot(lo + (hi-lo) * u, degree, 1e-10, False)
    knots = c.getKnots()
    for _ in range(segments-len(knots)+1):
        j = int(np.argmax(np.diff(knots)))
        u = (knots[j]+knots[j+1])/2
        c.insertKnot(u, 1)
        knots.insert(j+1, u)
    return c


def _collocate(c, station):
    """Collocate the homogeneous poles at Greville points with fixed end values."""
    w = np.asarray(c.getWeights())
    d = c.Degree
    if len(w) > 2048:
        raise ValueError("Simplify the base spline or reduce the number of spans")
    k = np.asarray(c.getKnots())
    k = (k - k[0])/(k[-1]-k[0])
    knots = np.repeat(k, c.getMultiplicities())
    u = np.convolve(knots[1:-1], np.ones(d)/d, mode="valid")
    u[0], u[-1] = 0., 1.
    basis = BSpline.design_matrix(u, knots, d)
    samples = np.array([station(float(t)) for t in u], dtype=float)
    rhs = samples.reshape(len(u), 6) * (basis @ w)[:, None]
    band = np.zeros((2*d + 1, len(w)))
    entries = basis.tocoo()
    band[d+entries.row-entries.col, entries.col] = entries.data
    poles = solve_banded((d,d), band, rhs, check_finite=True).reshape(len(u), 2, 3)
    net = np.concatenate((poles, np.broadcast_to(w[:,None,None], (len(w),2,1))), axis=2)
    return from_net(net, c.getMultiplicities(), [2,2], k.tolist(), [0.,1.], d, 1), k


def _deviation(surface, knots, station):
    position = tangent = 0.
    for a, b in zip(knots, knots[1:]):
        for t in np.linspace(a, b, 7)[1:-1]:
            delta = min(1e-5, (b-a)*1e-4)
            exact = station(float(t))
            left = station(float(t-delta))
            right = station(float(t+delta))
            for side in (0, 1):
                position = max(position, (surface.value(t,side) - exact[side]).Length)
                speed = right[side] - left[side]
                deriv = surface.getDN(t,side,1,0)
                if min(speed.Length, deriv.Length) > 1e-11:
                    tangent = max(tangent, acos(max(-1., min(1.,
                        speed.dot(deriv) / (speed.Length * deriv.Length)))))
                normal = deriv.cross(surface.getDN(t,side,0,1))
                if normal.Length <= TOL*TOL:
                    raise ValueError("An extension ruling collapses. Change the direction or angle.")
    return position, tangent


def fit(curve, sample, breaks, v):
    """Keep the source rational basis, raising its degree and refining as needed."""
    method = v.raw["fit_method"]
    if method not in METHODS:
        raise ValueError("Choose a curve fit method")
    distance = v.positive("tolerance")
    angle = v.number("angle_tolerance", "angle")
    if not 0 < angle < 1.5708:
        raise ValueError("Use a positive angular tolerance under 90 degrees")
    sample = lru_cache(maxsize=20000)(sample)
    if method == "Keep Parameterization":
        surface, _ = _collocate(curve, sample)
        return surface
    if method == "Auto Fit":
        lower = max(curve.Degree, v.count("min_degree", 1, 15))
        upper = v.count("max_degree", 1, 15)
        if upper < lower:
            raise ValueError("Increase maximum degree to cover the base curve and minimum degree")
    else:
        lower = upper = v.count("degree", 1, 15)
    if method == "Degree and Segments":
        count = v.count("segments", 1, 512)
        c = _basis(curve, upper, count, breaks)
        if len(c.getKnots()) > count + 1:
            raise ValueError("Add spans to retain the input knots and transition points")
        return _collocate(c, sample)[0]
    limit = v.count("max_segments", 1, 512)
    count = max(1, len(curve.getKnots())-1)
    degree = lower
    while count <= limit:
        c = _basis(curve, degree, count, breaks)
        count = len(c.getKnots())-1
        if count > limit:
            break
        surface, knots = _collocate(c, sample)
        error, slope = _deviation(surface, knots, sample)
        if error <= distance and slope <= angle:
            return surface
        if degree < upper:
            degree += 1
        elif count < limit:
            count = min(limit, count*2)
        else:
            from math import degrees
            raise ValueError(f"Fit missed tolerance · {error:.5g} mm / {degrees(slope):.5g}°. "
                             "Increase degree or segments, or loosen tolerance.")
    raise ValueError("Increase the maximum segments to include the input and transition knots")
