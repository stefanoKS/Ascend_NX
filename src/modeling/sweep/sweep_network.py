"""A fitted Gordon surface for two families of ordered, open paths.

All station and distance calculations are in part-local millimetres. Both
curve families are approximated between crossings. Their interpolants and
the common crossing correction are then combined in one tensor basis.
"""

from bisect import bisect_left
from dataclasses import dataclass

import numpy as np
from scipy.interpolate import PchipInterpolator, make_interp_spline
import Part
from core.cad_values import point
from modeling.curve.curve_limits import _station
from modeling.curves import parameter
from modeling.sections import Inputs, TOL
from modeling.surface.surface_fit import _assemble, _guard
from modeling.surfaces import _checked, _guide


EMPHASIS = ("Both", "Primary", "Cross")
SPACING = ("Arc length", "Centripetal", "Uniform")
ORDERS = ("Cubic", "Quintic")
LIMIT = 161
CONTROLS = (
    ("start_plane", "First primary"),
    ("end_plane", "Last primary"),
    ("x_plane", "First cross"),
    ("y_plane", "Last cross"),
)


def resolve_edges(raw, shapes):
    """Resolve each owner/witness pair in a private map without touching the bodies."""
    from modeling.curve.path_token import JOINED_PREFIX, PREFIX, indices, station
    from modeling.curve.station_path import resolve_joined

    data = raw.copy()
    local = shapes.copy()
    entries = raw.get("_entries", {})
    supports = {}
    seen = set()
    sources = raw.get("station_sources", ())
    chained = set(sources) | {
        owner for family in ("section", "guide")
        if isinstance(raw[family + "_keys"], (list, tuple))
        for owner, key in zip(raw[family + "s"], raw[family + "_keys"])
        if isinstance(key, str) and key.startswith((PREFIX, JOINED_PREFIX))
    }
    consumed = set()
    for family in ("section", "guide"):
        ids = raw[family + "s"]
        keys = raw[family + "_keys"]
        reversed_rows = raw[family + "_reverse_rows"]
        if not keys and not reversed_rows:
            if any(uid in chained for uid in ids):
                raise ValueError("Choose distinct chain and whole-feature inputs")
            continue
        if (
            not isinstance(keys, (list, tuple))
            or len(keys) != len(ids)
            or not all(isinstance(key, str) for key in keys)
        ):
            raise ValueError(f"Choose one edge reference for each {family} row")
        if (
            not isinstance(reversed_rows, (list, tuple))
            or not all(type(i) is int and 1 <= i <= len(ids) for i in reversed_rows)
            or len(set(reversed_rows)) != len(reversed_rows)
            or raw[family + "_flips"]
        ):
            raise ValueError(f"Select distinct {family} rows to reverse")
        tokens = []
        for i, (uid, key) in enumerate(zip(ids, keys), 1):
            if (uid, key) in seen:
                raise ValueError("Select each network curve or edge only once")
            seen.add((uid, key))
            path = None
            if uid in chained:
                if key.startswith(JOINED_PREFIX):
                    path, members = resolve_joined(shapes, uid, key, sources)
                else:
                    members = tuple(f"{uid}:Edge{n}" for n in indices(shapes[uid], key))
                if consumed.intersection(members):
                    raise ValueError("Two station rows share an edge. Choose distinct paths")
                consumed.update(members)
            if key:
                name = f"@{family}{i}"
                if path is not None and family == "section" and uid in entries:
                    # A joined section inherits its primary sketch frame for
                    # placement and Sketch origin even under the temporary ID.
                    supports[name] = entries[uid]
                try:
                    local[name] = path if path is not None else station(shapes[uid], key)
                except (
                    KeyError,
                    ValueError,
                    RuntimeError,
                    TypeError,
                    AttributeError,
                    IndexError,
                ) as exc:
                    raise ValueError(
                        f"Reselect the missing or ambiguous edge for {family} {i}"
                    ) from exc
                tokens.append(name)
            else:
                tokens.append(uid)
        data[family + "s"] = tokens
        data[family + "_flips"] = [tokens[i - 1] for i in reversed_rows]
    if supports:
        data["_entries"] = {**entries, **supports}
    return data, local


class Path:
    def __init__(self, wire, name):
        self.wire = _guide(wire)
        self.name = name
        if wire.isClosed():
            raise ValueError(f"{name} must be open")
        self.edges = self.wire.OrderedEdges
        self.ends = np.cumsum([e.Length for e in self.edges])
        self.stations = []

    def locate(self, p):
        v = Part.Vertex(p)
        start = 0.0
        for e, end in zip(self.edges, self.ends):
            if e.distToShape(v)[0] <= TOL:
                length = _station(e, p)
                self.stations.append(start + length)
                return e.tangentAt(parameter(e, length))
            start = end
        raise ValueError(f"Cannot locate a crossing on {self.name}")

    def at(self, length, tangent=False):
        i = min(bisect_left(self.ends, length), len(self.edges) - 1)
        edge = self.edges[i]
        u = parameter(edge, float(length - (self.ends[i - 1] if i else 0.0)))
        if tangent:
            return tuple(edge.tangentAt(u) * (-1 if edge.Orientation == "Reversed" else 1))
        return tuple(edge.valueAt(u))

    def intervals(self, auto):
        spans = np.diff(self.stations)
        if auto and (spans < -TOL).all():
            return -spans
        if not (spans > TOL).all():
            raise ValueError(
                f"{self.name} crosses out of order. Reverse the row or reorder the other list"
            )
        return spans


def _pair(row, col, tolerance):
    label = f"{row.name} and {col.name}"
    crossing = row.wire.section(col.wire)
    if crossing.Edges or len(crossing.Vertexes) > 1:
        raise ValueError(f"{label} must have one unambiguous crossing")
    if crossing.Vertexes:
        a = b = point(crossing.Vertexes[0])
    else:
        gap, pairs, _ = row.wire.distToShape(col.wire)
        if gap > tolerance:
            raise ValueError(f"{label} gap {gap:.6g} mm exceeds the intersection tolerance")
        if len(pairs) != 1:
            raise ValueError(f"{label} have ambiguous closest points")
        a, b = pairs[0]
    t1, t2 = row.locate(a), col.locate(b)
    if t1.cross(t2).Length <= 1e-6:
        raise ValueError(f"{label} touch tangentially. Choose crossing paths")
    return tuple(a), tuple(b)


def _stations(paths, auto, spacing):
    spans = np.array([p.intervals(auto) for p in paths])
    if spacing == "Centripetal":
        spans = np.sqrt(spans)
    elif spacing == "Uniform":
        spans = np.ones_like(spans)
    elif spacing != "Arc length":
        raise ValueError("Choose an available crossing spacing")
    widths = np.mean(spans / spans.sum(axis=1, keepdims=True), axis=0)
    if min(widths) < 1e-5:
        raise ValueError("Space neighboring crossings farther apart")
    result = np.r_[0, np.cumsum(widths)]
    result[-1] = 1.0
    return result


@dataclass
class Family:
    paths: list
    knots: np.ndarray

    def points(self, x):
        """Shape-preserving, monotone maps from common stations to arc length."""
        coords = []
        for p in self.paths:
            lengths = PchipInterpolator(self.knots, p.stations)(x)
            coords.append([p.at(s) for s in lengths])
        return np.array(coords).swapaxes(0, 1)

    def grid(self, count):
        x = self.knots
        return np.r_[np.linspace(x[:-1], x[1:], count, endpoint=False, axis=-1).ravel(), 1.0]

    def _spline(self, grid, data, degree, planes, cardinal=False):
        """Preserve each crossing tangent and flatten the other loft's blend there."""
        fit = make_interp_spline(grid, data, k=degree)
        if not any(planes):
            return fit
        ends = []
        for index, plane in enumerate(planes):
            rates = fit(index, 1)
            if plane:
                if cardinal:
                    rates[:] = 0
                else:
                    for i, path in enumerate(self.paths):
                        station = PchipInterpolator(self.knots, path.stations)
                        tangent = np.asarray(path.at(station(index), tangent=True))
                        if abs(tangent @ plane.z) > 1e-7:
                            raise ValueError(f"{path.name} is not tangent to the selected plane")
                        rates[i] = tangent * station(index, 1)
            condition = [(1, rates)]
            if degree == 5:
                condition.append((2, fit(index, 2)))
            ends.append(condition)
        return make_interp_spline(grid, data, k=degree, bc_type=tuple(ends))

    def fit(self, degree, tolerance, planes):
        # Include every crossing in the interpolation vector. This lets both
        # lofts use cardinal splines whose values at the crossings are identity.
        count = degree
        while count * (len(self.knots) - 1) < LIMIT:
            grid = self.grid(count)
            data = self.points(grid)
            fit = self._spline(grid, data, degree, planes)
            checks = self.grid(3 * count)
            checks = np.delete(checks, np.arange(0, len(checks), 3))
            deviation = np.linalg.norm(fit(checks) - self.points(checks), axis=-1)
            if deviation.max() <= tolerance:
                n = len(self.knots)
                if any(planes):
                    ends = tuple([(1 if plane else 2, np.zeros(n))] for plane in planes)
                    basis = make_interp_spline(self.knots, np.eye(n), k=3, bc_type=ends)
                else:
                    basis = make_interp_spline(self.knots, np.eye(n), k=min(3, n - 1))
                blend = self._spline(grid, basis(grid), degree, planes, cardinal=True)
                return fit.c, blend.c, (fit.t, fit.k)
            count *= 2
        raise ValueError(
            f"More than {LIMIT} poles needed for {self.paths[0].name.split()[0]} paths. Increase Fit tolerance or simplify the curves"
        )


def _inputs(sections, guides, v, spine=None):
    if not 2 <= len(sections) <= 40 or not 2 <= len(guides) <= 40:
        raise ValueError("Choose 2 to 40 open curves for each family")
    tolerance = v.positive("intersection_tolerance")
    rows = [Path(w, f"Section {i}") for i, w in enumerate(sections, 1)]
    cols = [Path(w, f"Guide {i}") for i, w in enumerate(guides, 1)]
    pairs = np.array([[_pair(r, c, tolerance) for c in cols] for r in rows])
    mode = v.raw["mesh_spacing"]
    auto = v.flag("auto_orient")
    a = Family(rows, _stations(rows, auto, mode))
    b = Family(cols, _stations(cols, auto, mode))
    if spine is not None:
        from modeling.loft.through_mesh import spine_stations
        b.knots = spine_stations(a, spine)
    return a, b, pairs


def surface(sections, guides, v, frames, spine=None):
    order = v.raw["mesh_order"]
    emphasis = v.raw["emphasis"]
    if order not in ORDERS or emphasis not in EMPHASIS:
        raise ValueError("Choose a supported fit degree and curve emphasis")
    degree = 3 if order == "Cubic" else 5
    tolerance = v.positive("fit_tolerance")
    primary, cross, pairs = _inputs(sections, guides, v, spine)
    planes = []
    for key, label in CONTROLS:
        reference = v.raw[key]
        frame = frames.get(reference)
        if reference and not frame:
            raise ValueError(f"Reselect the {label.lower()} tangent plane")
        planes.append(frame)
    p, lu, ub = primary.fit(degree, tolerance, planes[2:])
    c, lv, vb = cross.fit(degree, tolerance, planes[:2])
    # The shared term is counted twice. Subtract the cross family at
    # crossings for primary emphasis, the primary family for cross emphasis.
    if emphasis == "Both":
        correction = pairs.mean(axis=2)
    else:
        correction = pairs[:, :, 1 if emphasis == "Primary" else 0, :]
    poles = (
        np.einsum("uik,vi->uvk", p, lv)
        + np.einsum("uj,vjk->uvk", lu, c)
        - np.einsum("uj,ijk,vi->uvk", lu, correction, lv, optimize=True)
    )
    # For clamped splines the first two rows of poles span the tangent
    # plane everywhere on that end. Check all poles, not only the crossings.
    edges = (poles[:, :2], poles[:, -2:], poles[:2], poles[-2:])
    for plane, edge, (_, label) in zip(planes, edges, CONTROLS):
        if plane and np.abs((edge - plane.o) @ plane.z).max() > 1e-6:
            raise ValueError(f"{label} boundary and tangent must lie in the selected plane")
    result = _assemble(poles, [ub, vb])
    _guard(result)
    for i, v0 in enumerate(cross.knots):
        for j, u0 in enumerate(primary.knots):
            expected = pairs[i, j].sum(axis=0) - correction[i, j]
            if np.linalg.norm(tuple(result.value(u0, v0)) - expected) > 1e-6:
                raise ValueError("Unstable surface at a crossing. Separate nearby stations")
    return _checked(result.toShape())


def report(args, q, shapes, shape):
    """Measure the final sheet against the inputs, including any gap correction."""
    from .sweep_alignment import orient
    from .sweep_options import EXTRAS, _sections
    from modeling.curves import wire

    raw, shapes = resolve_edges(EXTRAS | args, shapes)
    v = Inputs(raw, q)
    _, sections = _sections(raw, shapes, v)
    gids = raw["guides"]
    guides = orient([wire(shapes[k]) for k in gids], gids, raw["guide_flips"])
    spine = wire(shapes[raw["path"]]) if raw.get("path") else None
    a, b, pairs = _inputs(sections, guides, v, spine)
    gap = np.linalg.norm(pairs[:, :, 0] - pairs[:, :, 1], axis=-1).max()
    s = shape.Faces[0].Surface

    def maximum(family, stations, flip):
        x = family.grid(8)
        pts = family.points(x)
        data = np.array(
            [[tuple(s.value(t, z) if flip else s.value(z, t)) for t in stations] for z in x]
        )
        return np.linalg.norm(pts - data, axis=-1).max()

    return (
        f"Fitted {s.NbUPoles} × {s.NbVPoles} poles · Gap {gap:.5g} mm · "
        f"Sampled deviation (primary / cross) {maximum(a, b.knots, False):.5g} / {maximum(b, a.knots, True):.5g} mm"
    )
