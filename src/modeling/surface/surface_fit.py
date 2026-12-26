"""Point-grid fitting, bounded control-net edits and variable normal offsets."""

import numpy as np
from scipy.interpolate import BSpline, make_interp_spline

from core.frames import ABS
from modeling.curve.degree import bound
from modeling.sections import Inputs, TOL
from .surface_jets import _net, _surface, from_net, rectangular
from modeling.surfaces import _checked


def _basis(count):
    degree = min(3, count - 1)
    knots = np.linspace(0, 1, count - degree + 1)
    mult = [degree + 1] + [1] * (len(knots) - 2) + [degree + 1]
    return np.repeat(knots, mult), degree


def _assemble(net, bases):
    (uk, ud), (vk, vd) = bases
    u, um = np.unique(uk, return_counts=True)
    v, vm = np.unique(vk, return_counts=True)
    if net.shape[2] == 3:
        net = np.concatenate((net, np.ones((*net.shape[:2], 1))), axis=2)
    return from_net(net, um.tolist(), vm.tolist(), u.tolist(), v.tolist(), ud, vd)


def _fit(data, counts):
    """Solve each dimension with clamped end coefficients, preserving all corners."""
    bases = []
    for count in counts:
        if count > len(data):
            raise ValueError("Choose no more poles than samples along each direction")
        knots, degree = _basis(count)
        bases.append((knots, degree))
        grid = np.linspace(0, 1, len(data))
        design = BSpline.design_matrix(grid, knots, degree).toarray()
        flat = data.reshape(len(data), -1)
        net = np.zeros((count, flat.shape[1]))
        net[[0, -1]] = flat[[0, -1]]
        if count > 2:
            poles, _, rank, _ = np.linalg.lstsq(design[:, 1:-1], flat - design @ net, rcond=None)
            if rank != count - 2:
                raise ValueError("Choose fewer poles for a well-conditioned surface fit")
            net[1:-1] = poles
        data = net.reshape(count, *data.shape[1:]).swapaxes(0, 1)
    return _assemble(data, bases)


def _sample(s, rows, cols):
    return np.asarray(
        [[s.value(u, v) for v in np.linspace(0, 1, cols)] for u in np.linspace(0, 1, rows)],
        dtype=float,
    )


def _guard(s, original=None):
    for u in np.linspace(0, 1, 13):
        for v in np.linspace(0, 1, 13):
            first, second = s.getDN(u, v, 1, 0), s.getDN(u, v, 0, 1)
            cross = first.cross(second)
            if cross.Length <= max(TOL**2, 1e-8 * first.Length * second.Length):
                raise ValueError("The proposed surface has a singular station")
            if original and cross.dot(original.normal(u, v)) <= 0:
                raise ValueError("The offset or control motion folds the original surface")


def _grid(v, frame):
    columns = v.count("columns")
    points = [frame.point(tuple(p)) for p in v.points("points", 3)]
    if len(points) < 2 * columns or len(points) % columns:
        raise ValueError("Enter a rectangular grid with at least two rows and two columns")
    return np.asarray(points).reshape(-1, columns, 3)


def _counts(v):
    return v.count("u_poles", 2, 128), v.count("v_poles", 2, 128)


def _errors(points, s):
    sample = _sample(s, *points.shape[:2])
    values = np.linalg.norm(sample - points, axis=2)
    return values.max(), np.sqrt(np.mean(values**2))


def fit_grid(v, frame):
    data = _grid(v, frame)
    fit = _fit(data, _counts(v))
    maximum, _ = _errors(data, fit)
    tolerance = v.positive("tolerance")
    if maximum > tolerance + TOL:
        raise ValueError(
            f"Maximum point error {maximum:.6g} mm exceeds {tolerance:.6g} mm. Add poles or adjust the tolerance"
        )
    _guard(fit)
    return _checked(fit.toShape())


def fit_report(args, q, frames, result):
    from modeling.fields import DEFAULTS

    settings = Inputs(DEFAULTS["fit_surface"] | args, q)
    key = settings.raw["frame"]
    frame = ABS if key == "ABS" else frames[key]
    points = _grid(settings, frame)
    peak, rms = _errors(points, result.Faces[0].Surface)
    return f"{points.shape[0] * points.shape[1]} stations · max {peak:.6g} mm · RMS {rms:.6g} mm"


def _refit(surface, counts):
    if counts[0] * counts[1] >= surface.NbUPoles * surface.NbVPoles:
        raise ValueError("Refit must reduce the total number of surface poles")
    coefficients = _net(surface)
    for knots, degree in (
        (surface.UKnotSequence, surface.UDegree),
        (surface.VKnotSequence, surface.VDegree),
    ):
        params = np.linspace(0, 1, max(16, 3 * len(coefficients)))
        coefficients = BSpline(knots, coefficients, degree)(params).swapaxes(0, 1)
    return _fit(coefficients, counts)


def _edit(s, op, v):
    surface = s.copy()
    surface.increaseDegree(max(surface.UDegree, 2), max(surface.VDegree, 2))
    if op == "change_stiffness":
        row = v.count("row", 2, surface.NbUPoles - 1)
        column = v.count("column", 2, surface.NbVPoles - 1)
        stiffness = v.number("stiffness", None)
        if stiffness <= 0 or abs(stiffness - 1) < 1e-10:
            raise ValueError("Use a positive stiffness multiplier other than one")
        surface.setWeight(row, column, surface.getWeight(row, column) * stiffness)
        return surface
    strength = v.number("strength", None)
    if not 0 < strength <= 1:
        raise ValueError("Strength must be positive and no greater than one")
    net = _net(surface)
    points = net[:, :, :3] / net[:, :, 3:]
    # Relax only the interior. A convex combination of unchanged rational
    # weights gives a bound by the largest individual pole displacement.
    inner = points[1:-1, 1:-1]
    average = (points[2:, 1:-1] + points[:-2, 1:-1] + points[1:-1, 2:] + points[1:-1, :-2]) / 4
    delta = (average - inner) * strength
    peak = np.linalg.norm(delta, axis=2).max()
    if peak <= TOL:
        raise ValueError("The interior poles are already regular")
    inner += delta * min(1, v.positive("tolerance") / peak)
    net[:, :, :3] = points * net[:, :, 3:]
    return _surface(surface, net)


def adjust(face, op, v):
    original = rectangular(face)
    changed = _refit(original, _counts(v)) if op == "refit_face" else _edit(original, op, v)
    if op != "change_stiffness":
        error = bound(original, changed)
        tolerance = v.positive("tolerance")
        if error > tolerance + TOL:
            raise ValueError(f"Control-net error bound {error:.6g} mm exceeds {tolerance:.6g} mm")
    _guard(changed, original)
    result = changed.toShape()
    if face.Orientation == "Reversed":
        result.reverse()
    return _checked(result)


def variable_offset(face, direction, start, middle, end, tolerance):
    original = rectangular(face)
    sign = -1 if face.Orientation == "Reversed" else 1

    def station(u, v):
        t = u if direction == "U" else v
        distance = (1 - t) * (1 - 2 * t) * start + 4 * t * (1 - t) * middle + t * (2 * t - 1) * end
        return original.value(u, v) + original.normal(u, v) * (sign * distance)

    for count in (5, 9, 17, 33):
        grid = np.linspace(0, 1, count)
        points = np.asarray([[station(u, v) for v in grid] for u in grid], dtype=float)
        bases = []
        for _ in range(2):
            interpolation = make_interp_spline(grid, points, k=3)
            bases.append((interpolation.t, interpolation.k))
            points = interpolation.c.swapaxes(0, 1)
        candidate = _assemble(points, bases)
        checks = np.linspace(0, 1, 2 * count - 1)
        residual = max(
            (candidate.value(u, v) - station(u, v)).Length for u in checks for v in checks
        )
        if residual <= tolerance:
            _guard(candidate, original)
            result = candidate.toShape()
            if sign < 0:
                result.reverse()
            return _checked(result)
    raise ValueError(
        f"Sampled offset error {residual:.6g} mm exceeds the tolerance. Split the surface"
    )
