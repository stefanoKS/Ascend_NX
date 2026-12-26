"""Shape a rational control net while preserving protected edges and compact support."""

from math import isclose
import numpy as np
from scipy.interpolate import BSpline
from modeling.sections import TOL
from modeling.surface.surface_jets import rectangular, _net, _surface
from modeling.surface.surface_fit import _guard
from modeling.surfaces import _checked


def _zone(s, v):
    center = (v.number("u_center", None), v.number("v_center", None))
    radii = (v.number("u_radius", None), v.number("v_radius", None))
    limits = []
    for c, r, degree, insert in zip(
        center, radii, (s.UDegree, s.VDegree), (s.insertUKnot, s.insertVKnot)
    ):
        low, high = c - r, c + r
        if not 0.005 <= r <= 0.5 or low < -1e-10 or high > 1 + 1e-10:
            raise ValueError("A forming radius must be at least 0.005 and fit inside the patch")
        # Multiplicity degree-2 leaves C2 at the join to untouched stock.
        for t in (low, high):
            if 1e-10 < t < 1 - 1e-10:
                insert(t, degree - 2, 1e-12, False)
        limits.append((low, high))
    return center, limits


def _knots(s):
    return ((s.UKnotSequence, s.UDegree, s.NbUPoles), (s.VKnotSequence, s.VDegree, s.NbVPoles))


def _greville(knots, degree, count):
    return np.array([sum(knots[i + 1 : i + degree + 1]) / degree for i in range(count)])


def _bell(info, order, bounds=(0, 1), toward=None):
    knots, k, n = info
    start, end = bounds
    law = np.zeros(n)
    for i, t in enumerate(_greville(*info)):
        if (
            i <= order
            or i >= n - order - 1
            or knots[i] < start - 1e-10
            or knots[i + k + 1] > end + 1e-10
        ):
            continue
        x = (t - start) / (end - start)
        y = 1 - x
        if toward == "min":
            x, y = y, x
        law[i] = (x**4 * y if toward else x * y) ** (order + 1)
    if law.max() <= 0:
        raise ValueError("The influence rectangle does not contain an editable pole")
    return law / law.max()


def _ramp(info, order, side, ease=False):
    t = _greville(*info)
    if side == "min":
        t = 1 - t
    # End multiplicities leave derivative rows untouched in the constrained direction.
    t[slice(0, order + 1) if side == "max" else slice(-order - 1, None)] = 0
    if ease:
        t[slice(-order - 1, None) if side == "max" else slice(0, order + 1)] = 1
        t = t**2 * (3 - 2 * t)
    else:
        t = t ** (order + 1)
    return t


def _center(op, v):
    if op == "interactive_form":
        return (v.number("u_center", None), v.number("v_center", None))
    if op == "styled_corner":
        extent = 0.75 if v.flag("fix_perimeter") else 1
        return tuple(
            extent if end == "max" else 1 - extent for end in v.raw["corner_side"].split()[1::2]
        )
    if op == "global_deform":
        axis, side = v.raw["fixed_side"].split()
        t = 0 if side == "max" else 1
        return (t, 0.5) if axis == "U" else (0.5, t)
    return (0.5, 0.5)


def _law(op, v, s):
    info = _knots(s)
    if op == "interactive_form":
        _, limits = _zone(s, v)
        return np.outer(*[_bell(axis, 2, zone) for axis, zone in zip(_knots(s), limits)])
    if op == "global_deform":
        fixed, side = v.raw["fixed_side"].split()
        idx = 0 if fixed == "U" else 1
        values = [np.ones(i[2]) for i in info]
        curve = _ramp(info[idx], 1, "max" if side == "min" else "min", v.flag("ease_out"))
        values[idx] = curve
        return np.outer(*values)
    order = int(v.choice("continuity")[1])
    if op == "styled_corner":
        corner = v.raw["corner_side"].split()[1::2]
        return np.outer(
            *[
                (
                    _bell(axis, order, toward=side)
                    if v.flag("fix_perimeter")
                    else _ramp(axis, order, side)
                )
                for axis, side in zip(info, corner)
            ]
        )
    return np.outer(*[_bell(axis, order) for axis in info])


def change(op, face, v, frames):
    original = rectangular(face)
    s = original.copy()
    # At least one free interior row after protecting position, tangent and curvature.
    s.increaseDegree(max(6, s.UDegree), max(6, s.VDegree))
    center = _center(op, v)
    law = _law(op, v, s)
    if law.size > 150000:
        raise ValueError("Reduce the patch size before forming")
    point = s.value(*center)
    direction = v.raw.get("direction", "")
    if direction:
        if direction not in frames:
            raise ValueError("Choose a direction in the work part")
        axis = np.asarray(frames[direction].z)
    else:
        axis = np.asarray(tuple(face.normalAt(*face.Surface.parameter(point))))
    height = v.number("height")
    if abs(height) <= TOL:
        raise ValueError("Enter a nonzero height")
    net = _net(s)
    # Normalize in rational, rather than control-point, space at the selected station.
    u, w = [
        BSpline.design_matrix([t], knots, k).toarray()[0]
        for t, (knots, k, n) in zip(center, _knots(s))
    ]
    basis = np.outer(u, w) * net[:, :, 3]
    gain = (basis * law).sum() / basis.sum()
    if gain < 1e-10:
        raise ValueError("Widen the active region")
    net[:, :, :3] += (law * net[:, :, 3] * height / gain)[:, :, None] * axis
    moved = _surface(s, net)
    _guard(moved, original)
    if not isclose((moved.value(*center) - point).Length, abs(height), rel_tol=1e-8, abs_tol=1e-7):
        raise ValueError("Selected station did not reach the requested height")
    out = moved.toShape()
    if face.Orientation == "Reversed":
        out.reverse()
    return _checked(out)


def inspection(op, source, result, v):
    s = rectangular(source)
    b = result.Surface
    center = _center(op, v)
    rise = (s.value(*center) - b.value(*center)).Length
    peak = max(
        (s.value(u, t) - b.value(u, t)).Length
        for u in np.linspace(0, 1, 21)
        for t in np.linspace(0, 1, 21)
    )
    return f"Selected rise {rise:.6g} mm · sampled maximum {max(peak, rise):.6g} mm"
