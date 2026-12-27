"""Studio Spline definitions independent of the task panel or active camera."""

from FreeCAD import Vector
import Part

from core.geometry_datums import edge_by_token
from modeling.curves import _spline, endpoint, parameter
from modeling.sections import Inputs, TOL
from modeling.surface.bridge import _jet

METHODS = ("Through points", "By poles")
MATCHES = ("Position", "Tangent", "Curvature", "Curvature derivative")
ENDS = ("Free", "Direction", *MATCHES)
SPACING = ("Chord", "Centripetal", "Uniform")
MAX_POINTS = 2048


def condition(data, last):
    axis = "axis2" if last else "axis"
    return data.get(
        "end_condition" if last else "start_condition", "Direction" if data.get(axis) else "Free"
    )


def links(data):
    refs = data.get("point_refs", [])
    if not isinstance(refs, (list, tuple)):
        raise ValueError("Enter a list of point references")
    rows = data.get("point_rows", list(range(1, len(refs) + 1)))
    if not isinstance(rows, (list, tuple)) or len(rows) != len(refs):
        raise ValueError("Choose one row per point reference")
    if any(type(i) is not int or not 1 <= i <= len(data["points"]) for i in rows) or len(
        set(rows)
    ) != len(rows):
        raise ValueError("Choose distinct rows in the point table")
    if any(not isinstance(ref, str) or not ref for ref in refs):
        raise ValueError("Choose an existing point reference")
    return {i - 1: ref for i, ref in zip(rows, refs)}


def positions(data, q, frames, edge=None, *, shapes=None):
    """Defining positions for interpolation, control points and Point Set."""
    rows = data.get("points")
    if not isinstance(rows, (list, tuple)):
        raise ValueError("Enter a list of points")
    from .snap_points import curve_links, resolve

    refs = links(data)
    snaps = curve_links(data)
    if refs.keys() & snaps.keys():
        raise ValueError("Choose one reference per spline row")
    base = frames.get(data.get("frame", "ABS"))
    if not base:
        raise ValueError("Select a coordinate system")
    result = []
    for i, row in enumerate(rows):
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            raise ValueError(f"Enter three coordinates on row {i + 1}")
        if i in snaps:
            result.append(resolve(snaps[i], shapes or {}))
            continue
        if i in refs:
            f = frames.get(refs[i])
            if not f:
                raise ValueError(f"Reselect the point on row {i + 1}")
            pos = f.o
        else:
            pos = base.point(tuple(q.read(value, "length") for value in row))
        result.append(Vector(*pos))
    if edge is not None and result:
        for last in (False, True):
            if condition(data, last) in MATCHES:
                result[-1 if last else 0] = endpoint(edge, last)[0]
    return result


def _connection(data, frames, shapes, last):
    kind = condition(data, last)
    if kind not in ENDS:
        raise ValueError("Choose a supported end condition")
    if kind == "Free":
        return None
    if kind == "Direction":
        f = frames.get(data.get("axis2" if last else "axis"))
        if f is None:
            raise ValueError("Choose an axis for the end direction")
        return [None, Vector(*f.z)]
    key = "second" if last else "source"
    body = shapes.get(data.get(key))
    pin = data.get("contact2" if last else "contact", "Start" if last else "End")
    if pin not in ("Start", "End") or body is None:
        raise ValueError("Choose an adjacent curve and one endpoint")
    try:
        edge = edge_by_token(body, data.get(key + "_key", ""))
    except (ValueError, KeyError, IndexError, AttributeError, TypeError) as exc:
        raise ValueError("Reselect an unambiguous edge at the spline end") from exc
    if edge.isClosed():
        raise ValueError("Select an open curve for the end connection")
    end = pin == "End"
    # At the start leave the prior curve. At the end travel into the next curve.
    # The bridge and spline builders use the same arc-length derivatives.
    # Their signs follow edge orientation, including the odd-order G3 term.
    u = parameter(edge, edge.Length if end else 0)
    return _jet(edge, u, MATCHES.index(kind), flip=end == last)


def _poles(points, v, degree, closed):
    count = len(points)
    weights = v.raw.get("weights", [1] * count)
    if not isinstance(weights, (tuple, list)) or len(weights) != count:
        raise ValueError("Enter one weight per pole")
    weights = [v.q.read(k, None) for k in weights]
    if not all(1e-4 <= w <= 1e4 for w in weights):
        raise ValueError("Pole weights must be between 0.0001 and 10000")
    spans = count if closed else count - degree
    knots = [j / spans for j in range(spans + 1)]
    mults = [1] * len(knots)
    if not closed:
        mults[0] = mults[-1] = degree + 1
    curve = Part.BSplineCurve()
    curve.buildFromPolesMultsKnots(points, mults, knots, closed, degree, weights)
    return curve.toShape()


def _balanced_inner(u, degree, inner):
    """Choose a dyadic interior knot near each averaged parameter."""
    if degree < 2 or not len(inner):
        return inner
    # A single rounding bit can decide a strict quarter-boundary tie. Add
    # each window from its last station backwards in a fixed order, leaving
    # the original averages intact for fallback and legacy evaluation.
    bounds = [0.0]
    for i in range(1, len(inner) + 1):
        total = 0.0
        for j in range(i + degree - 1, i - 1, -1):
            total += float(u[j])
        bounds.append(total / degree)
    bounds.append(1.0)
    chosen = []
    for i, site in enumerate(bounds[1:-1], 1):
        # A quarter of either neighbouring gap leaves at least half of
        # every original span between successive candidates.
        low = site + (bounds[i - 1] - site) / 4
        high = site + (bounds[i + 1] - site) / 4
        a, b = 0.0, 1.0
        for _ in range(52):
            mid = (a + b) / 2
            if low < mid < high:
                # Uneven chords can move a knot outside its defining stations.
                # Keep the ordinary averages for the entire basis in that case.
                if not u[i] < mid < u[i + degree - 1]:
                    return inner
                chosen.append(mid)
                break
            if mid <= low:
                a = mid
            else:
                b = mid
        else:
            return inner
    return chosen


def _interpolate(
    points, v, degree, closed, connections, spacing, *, target, balanced, averaged=False
):
    import numpy as np
    from scipy.interpolate import make_interp_spline

    rows = np.array([tuple(p) for p in points + points[: int(closed)]])
    lengths = np.linalg.norm(np.diff(rows, axis=0), axis=1)
    intervals = lengths ** {"Uniform": 0, "Centripetal": 0.5, "Chord": 1}[spacing]
    u = np.r_[0, intervals.cumsum()]
    u /= u[-1]
    if np.min(np.diff(u)) < 1e-10:
        raise ValueError("Stations are too close for this parameterization")
    retry = False

    def unstable(message):
        # Retry only a changed basis. The averaged fit must pass the same checks.
        if not retry:
            raise ValueError(message)
        return _interpolate(
            points, v, degree, closed, connections, spacing,
            target=target, balanced=True, averaged=True,
        )

    response = 0
    if closed:
        spline = make_interp_spline(u, rows, k=degree, bc_type="periodic")
        poles = spline.c[: len(points)]
        knots = spline.t[degree : degree + len(points) + 1]
        mults = np.ones(len(knots), dtype=int)
    else:
        conditions = []
        for last, connection in enumerate(connections):
            jets = []
            if connection and len(connection) > 1:
                scale = v.number("end_influence" if last else "influence", None)
                if not 0.01 <= scale <= 20:
                    raise ValueError("Tangent scale must be between 0.01 and 20")
                reverse = v.flag("reverse_second" if last else "reverse")
                i = -1 if last else 0
                speed = float(lengths[i] / np.diff(u)[i]) * scale
                if reverse:
                    speed = -speed
                for order, derivative in enumerate(connection[1:], 1):
                    jets.append((order, tuple(derivative * (speed**order))))
            conditions.append(jets)
        # Average the ordered interpolation parameters with endpoint repetitions
        # for each specified derivative. These knots set a clamped Hermite basis.
        params = np.r_[[0.0] * len(conditions[0]), u, [1.0] * len(conditions[1])]
        inner = [params[i : i + degree].mean() for i in range(1, len(params) - degree)]
        if balanced and not averaged:
            proposal = _balanced_inner(u, degree, inner)
            retry = proposal != inner
            inner = proposal
        knots = np.r_[0.0, inner, 1.0]
        if np.min(np.diff(knots)) < 1e-11:
            raise ValueError("Increase the degree or remove competing end conditions")
        mults = np.ones(len(knots), dtype=int)
        mults[0] = mults[-1] = degree + 1
        args = {"t": np.repeat(knots, mults)}
        if any(conditions):
            args["bc_type"] = tuple(c or None for c in conditions)
        # A fourth ordinate solves for the response to alternating unit errors.
        # For ordered, unconstrained B-spline interpolation the inverse has
        # checkerboard signs, so its largest response is the infinity norm.
        guard = not any(conditions) and (balanced or target > degree)
        ordinates = np.column_stack((rows, (-1.0) ** np.arange(len(u)))) if guard else rows
        try:
            spline = make_interp_spline(u, ordinates, k=degree, **args)
        except np.linalg.LinAlgError:
            return unstable("Stations are ill-conditioned. Use Uniform spacing or Auto degree")
        if guard:
            response = np.max(np.abs(spline.c[:, 3]))
            if not np.isfinite(response) or response > 1e8:
                return unstable("Stations are ill-conditioned. Use Uniform spacing or Auto degree")
        poles = spline.c[:, :3]
    if not np.isfinite(poles).all() or np.max(np.abs(poles)) > 1e15:
        return unstable("Spline is ill-conditioned. Reduce the degree or adjust the points")
    curve = Part.BSplineCurve()
    curve.buildFromPolesMultsKnots(
        [Vector(*row) for row in poles], mults.tolist(), knots.tolist(), closed, degree
    )
    if target > degree:
        # Elevate the unique lower-degree Hermite interpolant. No artificial
        # points or end derivatives are introduced to fill the extra poles.
        curve.increaseDegree(target)
    if max((curve.value(float(t)) - p).Length for t, p in zip(u, points)) > 1e-6:
        return unstable(
            "Spline interpolation missed a point. Choose a lower degree or wider spacing"
        )
    edge = curve.toShape()
    # Highly sensitive fits can hit every station yet loop far outside the
    # part. Check the actual excursion before rejecting a large control net.
    if response > 100 and edge.Length > 10 * lengths.sum():
        return unstable("Excessive spline oscillation. Use Uniform spacing or Auto degree")
    if (balanced or target > degree) and not edge.isValid():
        return unstable("Invalid interpolated edge. Check the degree and point spacing")
    for last, connection in enumerate(connections):
        if connection:
            u_end = parameter(edge, edge.Length if last else 0)
            reverse = v.flag("reverse_second" if last else "reverse")
            actual = _jet(edge, u_end, len(connection) - 1, flip=reverse)
            for order, (a, expected) in enumerate(zip(actual, connection)):
                if expected is not None and (a - expected).Length > 1e-6:
                    raise ValueError(f"Could not hold G{order} at the spline endpoint")
    return edge


def build(v, frames, shapes):
    data = v.raw
    by = data.get("method", METHODS[0])
    if by not in METHODS:
        raise ValueError("Choose through points or by poles")
    poles = by == METHODS[1]
    spacing = data.get("spacing_rule", SPACING[0])
    if spacing not in SPACING:
        raise ValueError("Choose a supported parameterization")
    degree = v.count("degree", 0, 12) if "degree" in data else 0
    single = v.flag("single_segment")
    closed = v.flag("closed")
    if single and closed:
        raise ValueError("Use an open curve for a single segment")
    end_modes = [condition(data, last) for last in (False, True)]
    if any(mode != "Free" for mode in end_modes) and (closed or poles):
        raise ValueError("Use an open through-points spline for endpoint directions")
    scales = {
        key: v.number(key, None) if key in data else 1 for key in ("influence", "end_influence")
    }
    if not poles and data.get("weights"):
        raise ValueError("Use weights with the By poles method")
    # Preserve OCCT's original interpolation for legacy and default records.
    if (
        not poles
        and not degree
        and not single
        and spacing == "Chord"
        and not any(k in MATCHES for k in end_modes)
        and not v.flag("reverse")
        and not v.flag("reverse_second")
        and all(n == 1 for n in scales.values())
        and all(
            mode == ("Direction" if data.get(key) else "Free")
            for mode, key in zip(end_modes, ("axis", "axis2"))
        )
    ):

        def frame(key):
            ref = frames.get(data.get(key))
            if ref is None:
                raise ValueError("Choose a coordinate system or direction")
            return ref

        return _spline("studio_spline", v, frame, positions(data, v.q, frames, shapes=shapes))

    points = positions(data, v.q, frames, shapes=shapes)
    if not (3 if closed else 2) <= len(points) <= MAX_POINTS:
        raise ValueError(
            f"Use at least {3 if closed else 2} and at most {MAX_POINTS} ordered points"
        )
    connections = [_connection(data, frames, shapes, last) for last in (False, True)]
    conditions = 0
    for last, connection in enumerate(connections):
        if connection:
            p = connection[0]
            if p is not None:
                i = len(points) - 1 if last else 0
                from .snap_points import curve_links
                if i in links(data) or i in curve_links(data):
                    raise ValueError("Release the endpoint reference before matching a curve")
                points[i] = p
            conditions += len(connection) - 1
    if closed and (points[0] - points[-1]).Length <= TOL:
        if poles:
            raise ValueError("A periodic pole list must omit the repeated seam pole")
        points.pop()
    if len(points) < (3 if closed else 2) or any(
        (p - q).Length <= TOL for p, q in zip(points, points[1:] + points[: int(closed)])
    ):
        raise ValueError("Select distinct, ordered spline points")
    max_degree = len(points) + conditions - 1
    if single and degree and degree != max_degree:
        raise ValueError(f"Single segment needs degree {max_degree} or Auto")
    minimum = max(len(c or [None]) for c in connections)
    balanced = bool(degree) and not (poles or closed or conditions) and v.flag("balanced_knots")
    degree = degree or (max_degree if single else min(max(3, minimum), max_degree))
    limit = min(12, max_degree) if poles or closed else 12
    if not 1 <= degree <= limit:
        raise ValueError(f"Use degree 1 to {limit} for these inputs")
    if degree < minimum:
        raise ValueError("Increase the degree for the requested endpoint derivatives")
    if poles:
        return _poles(points, v, degree, closed)
    enriched = Inputs({"influence": 1, "end_influence": 1, **data}, v.q)
    try:
        return _interpolate(
            points, enriched, min(degree, max_degree), closed, connections, spacing,
            target=degree, balanced=balanced,
        )
    except (RuntimeError, ArithmeticError, ValueError) as exc:
        raise ValueError(f"Check spline degree, ends and spacing. {exc}") from exc
