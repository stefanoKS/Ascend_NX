"""Directional B-spline fitting for the two Through commands, in part millimetres."""

import numpy as np
from scipy.interpolate import BSpline

from modeling.surface.surface_fit import _assemble, _guard, _sample
from modeling.surface.surface_jets import _net, rectangular
from modeling.surfaces import _sew


MODES = ("None", "Degree and Tolerance", "Advanced", "Manual", "Keep parameterization", "Template")
AXES = ("u", "v")


def _basis(degree, spans):
    return np.r_[np.zeros(degree), np.linspace(0, 1, spans + 1), np.ones(degree)]


def _fit_axis(surface, axis, knots, degree):
    # Fit homogeneous coefficients along one axis, leaving the opposite
    # basis untouched. Fix both outside rows to preserve the two end curves.
    net = _net(surface).swapaxes(axis, 0)
    old = surface.VKnotSequence if axis else surface.UKnotSequence
    n = surface.VDegree if axis else surface.UDegree
    x = np.unique(np.r_[np.linspace(0, 1, 5 * len(knots)), old, knots])
    samples = BSpline(old, net.reshape(len(net), -1), n)(x)
    matrix = BSpline.design_matrix(x, knots, degree).toarray()
    fitted = np.zeros((matrix.shape[1], samples.shape[1]))
    fitted[[0, -1]] = samples[[0, -1]]
    if len(fitted) > 2:
        free = matrix[:, 1:-1]
        result, _, rank, _ = np.linalg.lstsq(free, samples - matrix @ fitted, rcond=None)
        if rank != len(fitted)-2:
            raise ValueError("Choose a less dense rebuild basis")
        fitted[1:-1] = result
    data = fitted.reshape(-1, *net.shape[1:]).swapaxes(axis, 0)
    if not np.isfinite(data).all() or np.min(data[:, :, 3]) <= 1e-8:
        raise ValueError("Rebuild would make invalid rational weights")
    bases = [(surface.UKnotSequence, surface.UDegree), (surface.VKnotSequence, surface.VDegree)]
    bases[axis] = knots, degree
    return _assemble(data, bases)


def _template(shape):
    if shape is None or shape.Faces or len(shape.Edges) != 1 or shape.isClosed():
        raise ValueError("Choose one open template curve")
    edge = shape.Edges[0].toNurbs().Edges[0]
    curve = edge.Curve.copy()
    curve.segment(*edge.ParameterRange)
    curve.scaleKnotsToBounds()
    if curve.NbPoles > 96:
        raise ValueError("Use a template with at most 96 poles")
    return curve.KnotSequence, curve.Degree


def _error(initial, rebuilt):
    # Independent samples, in addition to interpolation nodes.
    nu = min(129, max(23, 3 * max(initial.NbUPoles, rebuilt.NbUPoles) + 2))
    nv = min(129, max(23, 3 * max(initial.NbVPoles, rebuilt.NbVPoles) + 2))
    return np.linalg.norm(_sample(initial, nu, nv) - _sample(rebuilt, nu, nv), axis=-1).max()


def _direction(surface, v, shapes, axis, tolerance):
    key = AXES[axis]
    mode = v.raw[key + "_rebuild"]
    if mode == MODES[0]:
        return surface
    if mode not in MODES:
        raise ValueError("Choose an available rebuild method")
    if mode == "Template":
        knots, degree = _template(shapes.get(v.raw.get(key + "_template")))
        return _fit_axis(surface, axis, knots, degree)
    degree = v.count(key + "_degree", 1, 9)
    if mode == "Keep parameterization":
        old = (surface.UDegree, surface.VDegree)[axis]
        if degree < old:
            raise ValueError(f"Keep parameterization requires degree {old} or higher")
        degrees = [surface.UDegree, surface.VDegree]
        degrees[axis] = degree
        result = surface.copy()
        result.increaseDegree(*degrees)
        return result
    fixed_degree = mode == "Degree and Tolerance"
    spans = 48 if fixed_degree else v.count(key + "_segments", 1, 48)
    if mode == "Manual":
        return _fit_axis(surface, axis, _basis(degree, spans), degree)
    # Bound the search even on repeated preview. Increase complexity until
    # a candidate fits, without exceeding either limit.
    for count in sorted({min(spans, i) for i in (1, 2, 4, 8, 16, 32, 48)}):
        degrees = [degree] if fixed_degree else sorted({min(degree, i) for i in (3, 5, degree)})
        for d in degrees:
            candidate = _fit_axis(surface, axis, _basis(d, count), d)
            if _error(surface, candidate) <= tolerance:
                try:
                    _accuracy(surface, candidate, v)
                except ValueError:
                    continue
                return candidate
    raise ValueError("Increase maximum degree, segments or the rebuild tolerances")


def active(raw):
    return any(raw.get(key + "_rebuild", "None") != "None" for key in AXES)


def _accuracy(source, rebuilt, v):
    """Compare directional tangents and curvature vectors on the same UV grid."""
    angle = v.number("tangent_tolerance", "angle")
    limit = v.number("curvature_tolerance", None)
    if not 0 < angle <= np.pi or limit <= 0:
        raise ValueError("Use a tangent limit in (0, 180] degrees and positive curvature tolerance")

    def derivatives(s, x, y, a, b):
        first = np.asarray(tuple(s.getDN(x, y, a, b)))
        second = np.asarray(tuple(s.getDN(x, y, 2*a, 2*b)))
        speed = np.linalg.norm(first)
        if speed < 1e-10:
            raise ValueError("Cannot measure a singular surface")
        tangent = first / speed
        return tangent, (second - (second @ tangent)*tangent) / speed**2

    for x in np.linspace(0, 1, 13):
        for y in np.linspace(0, 1, 13):
            for a, b in ((1, 0), (0, 1)):
                t, k = derivatives(source, x, y, a, b)
                r, h = derivatives(rebuilt, x, y, a, b)
                if t @ r < np.cos(angle) - 1e-12:
                    raise ValueError("Rebuild exceeds tangent tolerance")
                if np.linalg.norm(k-h) > limit + 1e-10:
                    raise ValueError("Rebuild exceeds curvature tolerance")


def rebuild(shape, v, shapes, planes=()):
    if not active(v.raw):
        return shape
    if shape.Solids or len(shape.Faces) > 64:
        raise ValueError("Rebuild up to 64 rectangular sheet patches before thickening")
    simple = v.raw["construction"] == "Simple"
    limit = float("inf") if simple else v.positive("position_tolerance")
    count = sum(v.raw[k + "_rebuild"] != "None" for k in AXES)
    faces = []
    for face in shape.Faces:
        source = current = rectangular(face)
        if source.NbUPoles * source.NbVPoles > 16000:
            raise ValueError("Reduce the surface pole count before rebuilding")
        for axis in range(2):
            current = _direction(current, v, shapes, axis, limit / count)
        error = _error(source, current)
        if error > limit + 1e-7:
            raise ValueError(f"Sampled rebuild deviation {error:.6g} mm exceeds {limit:.6g} mm")
        _guard(current, source)
        if not simple:
            _accuracy(source, current, v)
        boundary = planes
        if len(planes) == 2 and v.raw["patch_type"] == "Multiple":
            # A trimmed V span touches an end support only at the original
            # outer parameter. rectangular() has already normalized its UV.
            _, _, a, b = face.ParameterRange
            boundary = [planes[0] if abs(a) < 1e-9 else (None, 0),
                        planes[1] if abs(b-1) < 1e-9 else (None, 0)]
        verify_planes(current, boundary)
        result = current.toShape()
        if result.Orientation != face.Orientation:
            result.reverse()
        faces.append(result)
    return _sew(faces)


def verify_planes(surface, planes):
    if not planes:
        return
    from .through_contact import Support, verify
    poles = np.asarray(surface.getPoles())
    sides = (poles.swapaxes(0, 1), poles.swapaxes(0, 1)[::-1], poles, poles[::-1])
    for i, ((plane, order), edge) in enumerate(zip(planes, sides)):
        if isinstance(plane, Support):
            verify(surface, i, plane, order)
            continue
        if plane and (len(edge) <= order or
                      np.max(np.abs((edge[:order+1] - plane.o) @ plane.z)) > 1e-6):
            raise ValueError(f"Rebuild does not preserve the requested G{order} plane contact")
