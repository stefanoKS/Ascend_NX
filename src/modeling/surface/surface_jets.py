"""Exact boundary rows and cross-boundary derivatives of tensor-product surfaces."""

from math import comb, factorial, isclose
import numpy as np
from FreeCAD import Vector
import Part

from .patches import _reverse
from modeling.sections import TOL
from modeling.surfaces import _checked, _sew


def rectangular(face):
    if len(face.Wires) != 1:
        raise ValueError("Choose one rectangular patch without internal trims")
    nurbs = face if isinstance(face.Surface, Part.BSplineSurface) else face.toNurbs().Faces[0]
    surface = nurbs.Surface.copy()
    if surface.isUPeriodic() or surface.isVPeriodic():
        raise ValueError("Split periodic surfaces before editing a boundary")
    surface.segment(*nurbs.ParameterRange)
    surface.scaleKnotsToBounds()
    if not isclose(surface.toShape().Area, nurbs.Area, rel_tol=1e-7):
        raise ValueError("Use a full rectangular surface without trimmed sides")
    return surface


def _boundary(face, edge):
    """Use a common convention. U follows the edge and V increases toward it."""
    if edge.isSeam(face) or edge.isClosed():
        raise ValueError("Choose an open side on a rectangular patch")
    surface = rectangular(face)
    first, last = edge.firstVertex(True).Point, edge.lastVertex(True).Point

    def corner(p):
        options = [
            (u, v) for u in (0, 1) for v in (0, 1) if (surface.value(u, v) - p).Length <= 1e-6
        ]
        if len(options) != 1:
            raise ValueError("Select one complete, nonsingular boundary")
        return options[0]

    u, v = corner(first)
    x, y = corner(last)
    if u == x:
        surface.exchangeUV()
        u, v, x, y = v, u, y, x
    if v != y or u == x:
        raise ValueError("Select a constant-parameter boundary")
    if v == 0:
        surface = _reverse(surface, False)
    if u == 1:
        surface = _reverse(surface, True)
    return surface


def unify_u(a, b):
    degree = max(a.UDegree, b.UDegree)
    for side in (a, b):
        side.increaseDegree(degree, side.VDegree)
    for src, dst in ((a, b), (b, a)):
        for k, m in zip(src.getUKnots()[1:-1], src.getUMultiplicities()[1:-1]):
            dst.insertUKnot(k, m, 1e-12, False)
    if a.NbUPoles != b.NbUPoles or not np.allclose(
        a.UKnotSequence, b.UKnotSequence, atol=1e-11, rtol=0
    ):
        raise ValueError("Could not unify the two boundary knot sequences")


def _agree(a, b, reverse):
    def ends(flip):
        return sum((a.value(i, 1) - b.value(1 - i if flip else i, 1)).Length for i in (0, 1))

    if (ends(True) < ends(False)) != reverse:
        b = _reverse(b, True)
    unify_u(a, b)
    return a, b


def _net(s):
    w = np.asarray(s.getWeights(), dtype=float)[:, :, None]
    p = np.asarray(s.getPoles(), dtype=float)
    return np.concatenate((p * w, w), axis=2)


def _jets(s, order):
    """Homogeneous derivatives at V=1, one value for every U pole."""
    from scipy.interpolate import BSpline

    curve = BSpline(s.VKnotSequence, _net(s), s.VDegree, axis=1)
    return [
        curve(1, nu=d) if d <= s.VDegree else np.zeros((s.NbUPoles, 4)) for d in range(order + 1)
    ]


def _surface(s, net, degree=None):
    return from_net(
        net,
        s.getUMultiplicities(),
        [degree + 1] * 2 if degree else s.getVMultiplicities(),
        s.getUKnots(),
        [0, 1] if degree else s.getVKnots(),
        s.UDegree,
        degree or s.VDegree,
    )


def from_net(net, um, vm, uk, vk, ud, vd):
    if not np.isfinite(net).all() or net[:, :, 3].min() <= 1e-8:
        raise ValueError("Reduce the length or influence to preserve positive spline weights")
    w = net[:, :, 3]
    points = net[:, :, :3] / w[:, :, None]
    poles = [[Vector(*p) for p in row] for row in points]
    out = Part.BSplineSurface()
    out.buildFromPolesMultsKnots(poles, um, vm, uk, vk, False, False, ud, vd, w.tolist())
    return out


def _speed(surface):
    speed = surface.getDN(0.5, 1, 0, 1).Length
    if speed <= TOL:
        raise ValueError("The cross-boundary tangent vanishes at the midpoint")
    return speed


def _normal(face, point):
    return face.normalAt(*face.Surface.parameter(point))


def _face(s, original, at):
    # A folded interval between control rows is not always reported by BOPCheck.
    for u in np.linspace(0, 1, 9):
        previous = None
        for v in np.linspace(0, 1, 17):
            du, dv = s.getDN(u, v, 1, 0), s.getDN(u, v, 0, 1)
            n = du.cross(dv)
            if n.Length <= max(TOL**2, 1e-8 * du.Length * dv.Length) or (
                previous is not None and previous.dot(n) < 0
            ):
                raise ValueError(
                    "The surface would fold. Check boundary orientation or reduce influence"
                )
            previous = n
    face = s.toShape()
    if s.normal(0.5, at).dot(_normal(original, s.value(0.5, at))) < 0:
        face.reverse()
    return _checked(face)


def _verify(surface, end, support, continuity):
    for u in np.linspace(0, 1, 17):
        if (surface.value(u, end) - support.value(u, 1)).Length > 1e-6:
            raise ValueError("The new surface does not meet its support edge")
        if continuity != "G0" and abs(surface.normal(u, end).dot(support.normal(u, 1))) < 1 - 1e-8:
            raise ValueError("The tangent planes disagree along the boundary")
        if continuity == "G2":
            n = support.normal(u, 1)

            def curvature(s, v):
                return n.dot(s.getDN(u, v, 0, 2)) / s.getDN(u, v, 0, 1).Length ** 2

            if not isclose(
                curvature(surface, end), curvature(support, 1), abs_tol=1e-7, rel_tol=1e-6
            ):
                raise ValueError("The normal curvature does not meet the support")


def _bezier_rows(jets, degree, span):
    # Invert the endpoint finite differences of a Bezier span. Keeping the
    # weight as a fourth coordinate also matches derivatives on conic supports.
    return [
        sum(
            comb(i, j) * span**j * factorial(degree - j) / factorial(degree) * jets[j]
            for j in range(i + 1)
        )
        for i in range(len(jets))
    ]


def bridge(left, right, e1, e2, v):
    a, b = _agree(_boundary(left, e1), _boundary(right, e2), v.flag("reverse_second"))
    continuity = v.choice("continuity")
    order = int(continuity[1])
    degree = 2 * order + 1
    influence = v.number("influence", None)
    length = (a.value(0.5, 1) - b.value(0.5, 1)).Length
    if length <= TOL or influence <= 0:
        raise ValueError("Separate the boundaries and use positive tangent influence")

    def rows(s):
        return _bezier_rows(_jets(s, order), degree, influence * length / _speed(s))

    net = np.stack(rows(a) + rows(b)[::-1], axis=1)
    s = _surface(a, net, degree)
    for u in np.linspace(0, 1, 11):
        chord = s.value(u, 1) - s.value(u, 0)
        if chord.Length <= TOL or any(
            s.getDN(u, t, 0, 1).dot(chord) < -TOL * chord.Length for t in np.linspace(0, 1, 11)
        ):
            raise ValueError(
                "The bridge would double back. Check edge directions or reduce influence"
            )
    _verify(s, 0, a, continuity)
    _verify(s, 1, b, continuity)
    return _face(s, left, 0)


def match(left, right, e1, e2, continuity, influence, reverse):
    if influence <= 0:
        raise ValueError("Use a positive support influence")
    a, b = _agree(_boundary(left, e1), _boundary(right, e2), reverse)
    order = int(continuity[1])
    degree = max(2 * order + 1, a.VDegree)
    a.increaseDegree(a.UDegree, degree)
    net = _net(a)
    jets = _jets(b, order)
    net[:, -1] = jets[0]
    if order:
        span = influence * _speed(a) / _speed(b)
        knots = a.VKnotSequence
        h = 1 - knots[a.NbVPoles - 1]
        net[:, -2] = jets[0] + jets[1] * (span * h / degree)
        if order == 2:
            h2 = 1 - knots[a.NbVPoles - 2]
            prev = jets[1] * span + jets[2] * (span**2 * h / (degree - 1))
            net[:, -3] = net[:, -2] + prev * (h2 / degree)
    moved = _surface(a, net)
    _verify(moved, 1, b, continuity)
    return _face(moved, left, 0)


def extend(face, edge, distance, mode):
    s = _boundary(face, edge)
    degree = 1 if mode == "Tangent" else s.VDegree
    jets = _jets(s, degree)
    span = distance / _speed(s)
    if mode == "Tangent":
        # Re-scale the homogeneous derivative so the center ruling has
        # constant speed even when the support has nonuniform weights.
        from scipy.interpolate import BSpline

        w, dw = [BSpline(s.UKnotSequence, row[:, 3], s.UDegree)(0.5) for row in jets]
        jets[1] -= (dw / w) * jets[0]
    else:
        # Continue the final polynomial span in homogeneous space. Solve for
        # the parameter travel at the center section using true arc length.
        guide = s.uIso(0.5)
        low, high = 0.0, span
        for _ in range(16):
            if guide.length(1, 1 + high) >= distance:
                break
            high *= 2
        else:
            raise ValueError("The natural surface cannot reach the requested distance")
        for _ in range(48):
            span = (low + high) / 2
            if guide.length(1, 1 + span) < distance:
                low = span
            else:
                high = span
    strip = _surface(s, np.stack(_bezier_rows(jets, degree, span), axis=1), degree)
    if not isclose(strip.uIso(0.5).length(), distance, rel_tol=1e-6, abs_tol=1e-6):
        raise ValueError("The extension misses the requested midpoint length")
    _verify(strip, 0, s, "G1" if mode == "Tangent" else "G2")
    return _sew([face, _face(strip, face, 0)])


def law_extension(face, edge, start, finish):
    """Exact linear distance law along a straight or curved extrusion boundary."""
    from scipy.interpolate import BSpline

    s = _boundary(face, edge)
    direction = s.getDN(0.5, 1, 0, 1).normalize()
    for u in np.linspace(0, 1, 23):
        if s.getDN(u, 1, 0, 1).normalize().dot(direction) < 1 - 1e-9:
            raise ValueError("Choose a side with parallel outward tangents for this linear law")
    boundary = BSpline(s.UKnotSequence, _net(s)[:, -1], s.UDegree)
    raised = s.copy()
    raised.increaseDegree(s.UDegree + 1, s.VDegree)
    # Multiplying the homogeneous weight by a linear law raises its degree by
    # one. Recover that product's exact coefficients at the Greville stations.
    d, knots = raised.UDegree, raised.UKnotSequence
    u = np.array([sum(knots[i + 1 : i + 1 + d]) / d for i in range(raised.NbUPoles)])
    collocation = BSpline.design_matrix(u, knots, d).toarray()
    ramp = np.linalg.solve(collocation, boundary(u)[:, 3] * (start + (finish - start) * u))
    rail = _net(raised)[:, -1]
    outer = rail.copy()
    outer[:, :3] += ramp[:, None] * np.asarray(tuple(direction))
    strip = _surface(raised, np.stack((rail, outer), axis=1), 1)
    _verify(strip, 0, s, "G1")
    for t in np.linspace(0, 1, 25):
        measured = (strip.value(t, 1) - strip.value(t, 0)).Length
        if not isclose(measured, start + (finish - start) * t, abs_tol=1e-6, rel_tol=1e-7):
            raise ValueError("The extension did not retain the specified distance law")
    return _sew([face, _face(strip, face, 0)])
