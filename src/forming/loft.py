"""Rational section interpolation and two-sided boundary-constrained highlight control."""

from math import comb, acos, degrees
import numpy as np
from scipy.interpolate import make_interp_spline
from modeling.sections import TOL
from modeling.surface.patches import _single, _sheet, _pair
from modeling.surfaces import _checked
from modeling.surface.surface_fit import _guard
from modeling.surface.surface_jets import (
    _agree,
    _boundary,
    _speed,
    _bezier_rows,
    _jets,
    _surface,
    _face,
    _verify,
    from_net,
)
from modeling.sweep.sweep_profiles import _rail, _rail_net


def _unify(curves, supports):
    """Express all rows in a common U basis by elevation and knot insertion only."""
    degree = max([c.Degree for c in curves] + [s.UDegree for s in supports])
    knots = {}
    for c in curves:
        c.increaseDegree(degree)
        for k, m in zip(c.getKnots()[1:-1], c.getMultiplicities()[1:-1]):
            knots[k] = max(knots.get(k, 0), m)
    for s in supports:
        s.increaseDegree(degree, s.VDegree)
        for k, m in zip(s.getUKnots()[1:-1], s.getUMultiplicities()[1:-1]):
            knots[k] = max(knots.get(k, 0), m)
    if sum(knots.values()) + degree > 500:
        raise ValueError("Reduce the number of interior knots across the sections")
    for k, m in sorted(knots.items()):
        for c in curves:
            c.insertKnot(k, m, 1e-11, False)
        for s in supports:
            s.insertUKnot(k, m, 1e-11, False)
    keys = [c.KnotSequence for c in curves] + [s.UKnotSequence for s in supports]
    if any(
        len(x) != len(keys[0]) or not np.allclose(keys[0], x, atol=1e-10, rtol=0) for x in keys[1:]
    ):
        raise ValueError("Check coincident knots or simplify the sections")


def _orient(curves, a):
    ends = tuple(a.value(i, 1) for i in (0, 1)) if a else None
    for c in curves:
        if ends:
            direct = sum((p - c.value(i)).Length for i, p in enumerate(ends))
            flipped = sum((p - c.value(1 - i)).Length for i, p in enumerate(ends))
            if flipped < direct:
                c.reverse()
        ends = tuple(c.value(t) for t in (0, 1))


def _loft(v, sections, supports):
    if len(sections) < (1 if supports else 2) or len(sections) > 50:
        raise ValueError("Use 2–50 free sections or at least one section between supports")
    curves = [_rail(section) for section in sections]
    _orient(curves, supports[0] if supports else None)
    if not supports and v.flag("reverse_second"):
        curves[-1].reverse()
    _unify(curves, supports)
    rows = [_rail_net(c) for c in curves]
    points = [c.value(0.5) for c in curves]
    if supports:
        a, b = supports
        order = int(v.choice("continuity")[1])
        left, right = _jets(a, order), _jets(b, order)
        rows = [left[0], *rows, right[0]]
        points = [a.value(0.5, 1), *points, b.value(0.5, 1)]
    else:
        order = 0
    distances = np.asarray([(b - a).Length for a, b in zip(points, points[1:])])
    if min(distances) <= TOL:
        raise ValueError("Separate consecutive sections at the centre of their spans")
    knots = np.r_[0, distances.cumsum() / distances.sum()]
    if order:
        factor = v.number("influence", None) * distances.sum()
        if factor <= 0:
            raise ValueError("Use positive tangent influence")
        bc = tuple(
            [(d, jets[d] * (sign * factor / _speed(s)) ** d) for d in range(1, order + 1)]
            for jets, sign, s in ((left, 1, a), (right, -1, b))
        )
        k = 2 * order + 1
    else:
        bc = None
        k = min(3, len(rows) - 1)
    law = make_interp_spline(knots, np.stack(rows), k=k, bc_type=bc)
    vk, vm = np.unique(law.t, return_counts=True)
    c = curves[0]
    result = from_net(
        np.swapaxes(law.c, 0, 1),
        c.getMultiplicities(),
        vm.tolist(),
        c.getKnots(),
        vk.tolist(),
        c.Degree,
        k,
    )
    offset = int(bool(supports))
    for i, c in enumerate(curves):
        if any(
            (c.value(u) - result.value(u, knots[i + offset])).Length > 1e-6
            for u in np.linspace(0, 1, 17)
        ):
            raise ValueError(f"Section {i + 1} did not interpolate")
    return result


def _blend(v, a, b, face, styled):
    """Free middle control rows shape the interior without touching endpoint derivatives."""
    order = int(v.choice("continuity")[1])
    degree = 2 * order + 2
    span = (a.value(0.5, 1) - b.value(0.5, 1)).Length
    if span <= TOL:
        raise ValueError("Separate the supports")
    left = v.number("influence", None)
    right = left if styled else v.number("end_influence", None)
    if not 0 < min(left, right) <= max(left, right) <= 10:
        raise ValueError("Use positive influence up to 10")
    shoulder = v.number("shoulder", None) if styled else 0.5
    if not 0 <= shoulder <= 1:
        raise ValueError("Choose shoulder between 0 and 1")
    height = v.number("height")
    end = height if styled else v.number("end_height")
    starts = _bezier_rows(_jets(a, order), degree, left * span / _speed(a))
    ends = _bezier_rows(_jets(b, order), degree, right * span / _speed(b))
    middle = (1 - shoulder) * starts[-1] + shoulder * ends[-1]
    net = np.stack(starts + [middle] + ends[::-1], axis=1)
    original = _surface(a, net, degree)
    factor = 2**degree / comb(degree, degree // 2)
    sense = face.normalAt(*face.Surface.parameter(a.value(0.5, 1))).dot(original.normal(0.5, 0))
    if abs(sense) < 1e-7:
        raise ValueError("Choose a direction consistent with the first support")
    sense = 1 if sense > 0 else -1
    for i in range(a.NbUPoles):
        u = sum(a.UKnotSequence[i + 1 : i + 1 + a.UDegree]) / a.UDegree
        rise = (1 - u) * height + u * end
        normal = original.normal(u, 0.5)
        net[i, degree // 2, :3] += (
            np.asarray(tuple(normal)) * sense * rise * factor * net[i, degree // 2, 3]
        )
    return _surface(a, net, degree)


def _regular(s):
    _guard(s)
    for u in np.linspace(0, 1, 19):
        previous = None
        for t in np.linspace(0, 1, 25):
            du, dv = s.getDN(u, t, 1, 0), s.getDN(u, t, 0, 1)
            if du.cross(dv).Length <= max(TOL**2, 1e-8 * du.Length * dv.Length):
                raise ValueError("Singular section. Check order and reduce influence")
            n = s.normal(u, t)
            if previous is not None and n.dot(previous) < 0:
                raise ValueError("The surface would fold. Check section order and influence")
            previous = n


def transition(op, v, shape, many):
    loft = op == "studio_surface"
    sections = many("sections") if loft else []
    if loft and not v.raw["target"] and not v.raw["tool"]:
        if v.raw["edges"]:
            raise ValueError("Clear the edges or choose both supports")
        s = _loft(v, sections, ())
        _regular(s)
        return _checked(s.toShape())
    first, second = _sheet(shape("target")), _sheet(shape("tool"))
    if v.raw["target"] == v.raw["tool"]:
        raise ValueError("Select two different supports")
    left, right = _single(first), _single(second)
    edge1, edge2 = _pair(first, second, v)
    a, b = _agree(_boundary(left, edge1), _boundary(right, edge2), v.flag("reverse_second"))
    s = _loft(v, sections, (a, b)) if loft else _blend(v, a, b, left, op == "styled_blend")
    _regular(s)
    if not loft:
        for u in np.linspace(0, 1, 17):
            chord = s.value(u, 1) - s.value(u, 0)
            if chord.Length < TOL or any(
                chord.dot(s.getDN(u, t, 0, 1)) < -TOL * chord.Length for t in np.linspace(0, 1, 25)
            ):
                raise ValueError(
                    "The blend doubles back. Reduce influence or change the support edges"
                )
    _verify(s, 0, a, v.choice("continuity"))
    _verify(s, 1, b, v.choice("continuity"))
    return _face(s, left, 0)


def report_blend(face, raw):
    s = face.Surface
    samples = []
    turn = []
    for u in (0.1, 0.5, 0.9):
        normals = []
        for t in np.linspace(0, 1, 25):
            n = s.normal(u, t)
            normals.append(n)
            samples.append(abs(s.getDN(u, t, 0, 2).dot(n)) / s.getDN(u, t, 0, 1).Length ** 2)
        turn.append(
            sum(degrees(acos(max(-1, min(1, n.dot(m))))) for n, m in zip(normals, normals[1:]))
        )
    head = (
        raw["continuity"] + " both sides"
        if raw["target"]
        else f"{len(raw['sections'])} sections interpolated"
    )
    return (
        head
        + f" · peak sampled curvature {max(samples):.4g} /mm\nNormal turn "
        + " / ".join(f"{x:.3g}°" for x in turn)
    )
