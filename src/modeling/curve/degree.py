"""Degree editing with a control-net bound and exact parameter splits."""

from math import isclose
import numpy as np

from modeling.sections import TOL
from modeling.surface.surface_jets import _net, from_net, rectangular, unify_u
from modeling.surfaces import _checked, _sew


def _reduced(s, degree):
    """Least-squares reduction in U, with the end rows held exactly."""
    from scipy.interpolate import BSpline

    knots = s.getUKnots()
    drop = s.UDegree - degree
    mult = [max(1, m - drop) for m in s.getUMultiplicities()]
    new = np.repeat(knots, mult)
    parameters = np.unique(
        np.concatenate([np.linspace(a, b, 2 * s.UDegree + 3) for a, b in zip(knots, knots[1:])])
    )
    basis = BSpline.design_matrix(parameters, new, degree).toarray()
    old = _net(s)
    old = old.reshape(len(old), -1)
    values = BSpline(s.UKnotSequence, old, s.UDegree)(parameters)
    result = np.empty((basis.shape[1], old.shape[1]))
    result[[0, -1]] = old[[0, -1]]
    if len(result) > 2:
        free = basis[:, 1:-1]
        rhs = values - basis[:, [0, -1]] @ old[[0, -1]]
        fitted, _, rank, _ = np.linalg.lstsq(free, rhs, rcond=None)
        if rank != free.shape[1]:
            raise ValueError("Split the surface before reducing this degree")
        result[1:-1] = fitted
    return from_net(
        result.reshape(len(result), s.NbVPoles, 4),
        mult,
        s.getVMultiplicities(),
        knots,
        s.getVKnots(),
        degree,
        s.VDegree,
    )


def bound(a, b):
    """Conservative Euclidean distance bound at equal normalized U,V.

    After basis unification, each difference is a convex combination of
    homogeneous coefficient differences divided by the old weight function.
    Bounding the new rational point by its pole hull covers unequal weights.
    """
    a, b = a.copy(), b.copy()
    for _ in range(2):
        unify_u(a, b)
        a.exchangeUV()
        b.exchangeUV()
    p, q = _net(a), _net(b)
    points = q[:, :, :3] / q[:, :, 3:]
    center = points.mean(axis=(0, 1))
    radius = np.linalg.norm(points - center, axis=2).max()
    delta = p - q
    shift = delta[:, :, :3] - delta[:, :, 3:] * center
    local = np.linalg.norm(shift, axis=2) + radius * np.abs(delta[:, :, 3])
    return float(local.max() / p[:, :, 3].min())


def change(face, u, v, tolerance):
    before = rectangular(face)
    if (u, v) == (before.UDegree, before.VDegree):
        raise ValueError("Choose a different degree in U or V")
    after = before.copy()
    for degree in (u, v):
        if degree < after.UDegree:
            after = _reduced(after, degree)
        elif degree > after.UDegree:
            after.increaseDegree(degree, after.VDegree)
        after.exchangeUV()
    error = bound(before, after)
    if error > tolerance:
        raise ValueError(f"Degree change error bound {error:.6g} mm exceeds {tolerance:.6g} mm")
    result = after.toShape()
    if face.Orientation == "Reversed":
        result.reverse()
    return _checked(result)


def split(face, direction, fraction):
    if not TOL < fraction < 1 - TOL:
        raise ValueError("Choose an interior split parameter between zero and one")
    surface = face.Surface
    p = list(face.ParameterRange)
    if not isclose(surface.toShape(*p).Area, face.Area, rel_tol=1e-8):
        raise ValueError("Choose a complete surface patch without trimmed boundaries")
    i = 0 if direction == "U" else 2
    joint = p[i] + fraction * (p[i + 1] - p[i])
    first, second = p[:], p[:]
    first[i + 1] = second[i] = joint
    faces = [surface.toShape(*limits) for limits in (first, second)]
    if face.Orientation == "Reversed":
        for f in faces:
            f.reverse()
    result = _sew(faces)
    if not isclose(result.Area, face.Area, rel_tol=1e-6, abs_tol=TOL):
        raise ValueError("The split would change the retained surface area")
    return result
