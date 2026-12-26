"""Rational section correspondence with optional guide-frame transport."""

import numpy as np
import Part
from FreeCAD import Vector

from modeling.curves import endpoint, parameter
from modeling.surface.network import _compatible, _homogeneous, _segment
from modeling.sections import TOL
from modeling.surface.surface_fit import _guard
from modeling.surfaces import _sew
from .sweep_alignment import _profile
from .sweep_laws import _check_stations
from .swept_transport import Transport, breaks as guide_breaks, limits


def _straight_guide(path):
    """Degree elevation can represent the same line as a rational spline."""
    origin, direction = endpoint(path.OrderedEdges[0])
    for edge in path.OrderedEdges:
        if endpoint(edge)[1].dot(direction) < 1 - 1e-10:
            return False
        curve = edge.Curve
        if isinstance(curve, Part.Line):
            continue
        if not isinstance(curve, Part.BSplineCurve):
            return False
        # Prove collinearity on the control polygon rather than at samples.
        curve.segment(*edge.ParameterRange)
        poles = curve.getPoles()
        if edge.Orientation == "Reversed":
            poles.reverse()
        if (any((p - origin).cross(direction).Length > TOL for p in poles)
                or any((q - p).dot(direction) < -TOL for p, q in zip(poles, poles[1:]))):
            return False
    return True


def _knots(sections, ids, v):
    mode = v.raw["section_alignment"]
    if mode == "Points":
        rows = v.raw["align_points"]
        if not rows or len(rows) > 60 or any(len(row) != max(ids) + 1 for row in rows):
            raise ValueError("Enter one percentage per original section in each alignment row")
        knots = np.array([[0.] * len(ids)] +
                         [[v.q.read(row[i], None) / 100 for i in ids] for row in rows] +
                         [[1.] * len(ids)])
        if np.min(np.diff(knots, axis=0)) < 1e-7:
            raise ValueError("Keep each alignment column increasing between 0 and 100")
        return np.linspace(0., 1., len(knots)), knots.T
    if mode == "Segments" and len({len(w.Edges) for w in sections}) > 1:
        raise ValueError("Select matching segment counts or use arc length")
    return [0., 1.], [[0., 1.]] * len(ids)


def _intervals(path, mode, events, marks):
    edges = path.OrderedEdges
    lengths = [e.Length for e in edges]
    if mode == "Parameter":
        lengths = [e.LastParameter - e.FirstParameter for e in edges]
    limits = np.cumsum([0., *lengths])
    limits /= limits[-1]
    corners = list(limits)
    for i, e in enumerate(edges):
        if (isinstance(e.Curve, (Part.Circle, Part.Ellipse))
                and e.LastParameter - e.FirstParameter > np.pi):
            corners.extend(np.linspace(limits[i], limits[i + 1], 5)[1:4])

    def section(a, b):
        u, w = np.interp([a, b], events, marks)
        i = np.searchsorted(limits, (u + w) / 2) - 1
        edge = edges[i]

        def param(t):
            f = float(np.clip((t - limits[i]) / (limits[i + 1] - limits[i]), 0., 1.))
            if mode == "Parameter":
                if edge.Orientation == "Reversed":
                    f = 1 - f
                return edge.FirstParameter + (edge.LastParameter - edge.FirstParameter) * f
            return parameter(edge, f * edge.Length)

        return _segment(edge, param(u), param(w))

    return np.interp(corners, marks, events), section


def _controls(curves):
    basis = curves[0]
    for _ in range(2):
        for curve in curves[1:]:
            _compatible(basis, curve)
    if len(curves) * basis.NbPoles > 120000:
        raise ValueError("Use fewer alignment bands or simpler sections")
    # Interpolate homogeneous coefficients. This preserves rational arcs and
    # uses the physical station fractions even for uneven section placements.
    return basis, np.asarray([[(*p, w) for p, w in _homogeneous(c)] for c in curves])


def _bands(strings, fractions, mode, tangent, transport, cuts):
    from scipy.interpolate import make_interp_spline

    # All U bands must share a common fitted V grid. Independent refinement
    # can otherwise leave small cracks even if each individual band passes.
    controls = [_controls(curves) for curves in strings]
    if sum(data.size for _, data in controls) > 640000:
        raise ValueError("Use simpler sections or fewer subdivisions")
    data = np.concatenate([d for _, d in controls], axis=1)
    curves = data.shape[0]
    degree = 1 if mode == "Linear" else min(curves - 1, 3)
    ends = None
    if mode == "Blend":
        degree = 3
        ends = tuple([(1, data[i, :, 3, None] * np.array((*tangent, 0.)))] for i in (0, -1))
    span = fractions[-1] - fractions[0]
    if transport is None:
        normalized = (np.asarray(fractions) - fractions[0]) / span
        fit = make_interp_spline(normalized, data, k=degree, bc_type=ends)
    else:
        fit = transport.fit(data, fractions, mode)
    knots, mults = np.unique(fit.t, return_counts=True)
    net = fit.c.transpose(1, 0, 2)
    start = 0
    for basis, _ in controls:
        stop = start + basis.NbPoles
        yield from _patch(basis, net[start:stop], mults, knots, fit.k, cuts, fractions)
        start = stop


def _patch(basis, net, mults, knots, degree, cuts, fractions):
    weights = net[:, :, 3]
    if np.min(weights) <= 1e-8 or not np.isfinite(net).all():
        raise ValueError("Invalid rational sweep weights. Try linear interpolation")
    poles = [[Vector(*p) for p in row] for row in net[:, :, :3] / weights[:, :, None]]
    surf = Part.BSplineSurface()
    surf.buildFromPolesMultsKnots(poles, basis.getMultiplicities(), mults.tolist(),
                                  basis.getKnots(), knots.tolist(), False, False,
                                  basis.Degree, degree, weights.tolist())
    _guard(surf)
    if not len(cuts):
        return [surf.toShape()]
    span = fractions[-1] - fractions[0]
    bounds = [0., *((t - fractions[0]) / span for t in cuts
                     if fractions[0] + 1e-9 < t < fractions[-1] - 1e-9), 1.]
    return [surf.toShape(0., 1., a, b) for a, b in zip(bounds, bounds[1:])]


def interpolate(path, sections, ids, fractions, v, solid):
    limits(v)
    transport = None if _straight_guide(path) else Transport(path, v)
    cuts = guide_breaks(path) if v.flag("split_output") else ()
    if len({w.isClosed() for w in sections}) > 1:
        raise ValueError("Use all open or all closed profiles")
    method = v.raw["section_alignment"]
    mode = v.raw["interpolation_method"]
    if mode == "Automatic":
        mode = "Linear" if v.raw["transition"] == "Intervals" else "Cubic"
    events, ordered = _knots(sections, ids, v)
    breaks, functions = list(events), []
    if method == "Arc length":
        breaks.extend(np.linspace(0, 1, v.count("align_bands", 1, 64) + 1))
    refs = v.raw.get("sections", [v.raw.get("section")])
    seams = v.raw["seams"]
    if not isinstance(seams, dict) or any(key not in refs for key in seams):
        raise ValueError("Set the seam on an existing section")
    if seams and method not in ("Arc length", "Segments"):
        raise ValueError("Choose Arc length or Segments to set section seams")
    for profile, marks, i in zip(sections, ordered, ids):
        if method in ("Arc length", "Segments"):
            start = v.q.read(seams.get(refs[i], 0), None) / 100
            corners, sample = _profile(profile, start, method == "Arc length")
        else:
            corners, sample = _intervals(profile, method, events, marks)
        breaks.extend(corners)
        functions.append(sample)
    times = [0.]
    for t in sorted(breaks):
        if t - times[-1] > 1e-9:
            times.append(t)
    times[-1] = 1.
    if len(times) > 129 or (len(times) - 1) * len(sections) > 2048:
        raise ValueError("Use fewer profile splits or section stations")
    tangent = endpoint(path.OrderedEdges[0])[1] * path.Length
    # Keep derivative breaks on real topology edges, never inside a C0 face.
    groups = ([slice(i, i + 2) for i in range(len(sections) - 1)]
              if mode == "Linear" else [slice(None)])
    faces = []
    for group in groups:
        strings = ([get(a, b) for get in functions[group]] for a, b in zip(times, times[1:]))
        faces.extend(_bands(strings, fractions[group], mode, tangent, transport, cuts))
    if solid:
        faces.extend((Part.Face(sections[0]), Part.Face(sections[-1])))
    result = _sew(faces, solid)
    _check_stations(result, sections)
    return result
