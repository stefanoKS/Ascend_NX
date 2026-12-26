"""Expand bounded surface domains while retaining the original face locus."""

from math import isclose, pi
import numpy as np
import Part

from .patches import _untrim
from modeling.sections import TOL
from .surface_jets import _net, from_net, rectangular
from modeling.surfaces import _checked


def _span(iso, side, distance):
    if not distance:
        return 0.0

    def length(dt):
        return iso.length(1, 1 + dt) if side else iso.length(-dt, 0)

    low, high = 0.0, distance / max(iso.length(), TOL)
    for _ in range(16):
        if length(high) >= distance:
            break
        high *= 2
    else:
        raise ValueError("The surface does not reach the requested extension")
    for _ in range(50):
        guess = (low + high) * 0.5
        if length(guess) < distance:
            low = guess
        else:
            high = guess
    return (low + high) * 0.5


def _continue(s, first, last):
    """Re-express the same piecewise polynomials on a longer first and last span."""
    from scipy.interpolate import BSpline

    if not first and not last:
        return
    knots = s.getUKnots()
    degree = s.UDegree
    before = BSpline(s.UKnotSequence, _net(s), degree, extrapolate=True)
    knots[0] -= first
    knots[-1] += last
    sequence = np.repeat(knots, s.getUMultiplicities())
    sites = np.asarray([np.mean(sequence[i + 1 : i + degree + 1]) for i in range(s.NbUPoles)])
    design = BSpline.design_matrix(sites, sequence, degree).toarray()
    net = np.linalg.solve(design, before(sites).reshape(len(sites), -1)).reshape(len(sites), -1, 4)
    return from_net(
        net, s.getUMultiplicities(), s.getVMultiplicities(), knots, s.getVKnots(), degree, s.VDegree
    )


def enlarge(face, v, restore):
    sides = [v.number(k) for k in ("u_before", "u_after", "v_before", "v_after")]
    if min(sides) < 0 or max(sides) <= TOL:
        raise ValueError("Use nonnegative distances and extend at least one side")
    if restore:
        face = _untrim(face)
    surface = face.Surface
    u0, u1, v0, v1 = face.ParameterRange
    if not isclose(surface.toShape(u0, u1, v0, v1).Area, face.Area, rel_tol=1e-7):
        raise ValueError("Use Untrim and Extend on a trimmed face")
    if isinstance(surface, (Part.Plane, Part.Cylinder)):
        factor = surface.Radius if isinstance(surface, Part.Cylinder) else 1
        u0 -= sides[0] / factor
        u1 += sides[1] / factor
        if isinstance(surface, Part.Cylinder) and u1 - u0 > 2 * pi + 1e-9:
            raise ValueError("Do not extend a cylindrical patch beyond a full turn")
        result = surface.toShape(u0, u1, v0 - sides[2], v1 + sides[3])
    else:
        original = rectangular(face)
        expanded = original.copy()
        for i, guide in enumerate((original.vIso(0.5), original.uIso(0.5))):
            extents = [_span(guide, j, sides[2 * i + j]) for j in (0, 1)]
            if any(extents):
                expanded = _continue(expanded, *extents)
            expanded.exchangeUV()
        if any(
            (expanded.value(u, t) - original.value(u, t)).Length > 1e-6
            for u in np.linspace(0, 1, 13)
            for t in np.linspace(0, 1, 13)
        ):
            raise ValueError("Extension would move the retained surface")
        result = expanded.toShape()
    if result.Area <= face.Area:
        raise ValueError("The requested extension did not increase surface area")
    if face.Orientation == "Reversed":
        result.reverse()
    return _checked(result)
