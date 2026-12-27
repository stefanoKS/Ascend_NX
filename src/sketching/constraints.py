"""Constraint grammar and analytic residuals. All distances in mm, angles in radians."""

from math import atan2, cos, dist, isfinite, pi, sin, tau

from .geometry import (
    difference,
    direction,
    dot,
    item,
    measure,
    normal,
    point,
    radius,
    segment,
    turn,
    unit,
    vertices,
)

RELATIONS = {
    "horizontal": ("segment",),
    "vertical": ("segment",),
    "coincident": ("point", "point"),
    "point_on_curve": ("point", "curve"),
    "fix": ("element|point",),
    "parallel": ("segment", "segment"),
    "perpendicular": ("segment", "segment"),
    "equal": ("segment|round", "segment|round"),
    "collinear": ("segment", "segment"),
    "concentric": ("circular", "circular"),
    "tangent": ("segment|circular", "segment|circular"),
    "smooth": ("end", "end"),
    "curvature": ("end", "end"),
    "curvature_rate": ("end", "end"),
    "midpoint": ("point", "segment"),
    "symmetric": ("point", "point", "segment"),
}
DIMENSIONS = {
    "length": ("segment",),
    "distance": ("point", "point"),
    "distance_x": ("point", "point"),
    "distance_y": ("point", "point"),
    "normal_distance": ("point", "segment"),
    "angle": ("segment", "segment?"),
    "sweep": ("arc",),
    "diameter": ("round",),
    "radius": ("round",),
    "width": ("width",),
    "height": ("height",),
}


def accepts(roles, spec):
    return bool(set(roles).intersection(spec.rstrip("?").split("|")))


def validate(record, roles, group):
    if not isinstance(record, dict):
        raise ValueError("Invalid constraint")
    kind = record.get("type")
    if not isinstance(kind, str) or kind not in group:
        raise ValueError("Unknown relation or dimension")
    spec = group[kind]
    keys = record.get("refs")
    if not isinstance(keys, (list, tuple)) or not len(spec) - int(spec[-1].endswith("?")) <= len(
        keys
    ) <= len(spec):
        raise ValueError("Check the number of selected references")
    for key, required in zip(keys, spec):
        if not isinstance(key, str) or key not in roles or not accepts(roles[key], required):
            raise ValueError(f"Reselect {required} · {key}")
    if len(keys) != len(set(keys)) or (kind == "fix" and keys == ["origin"]):
        raise ValueError("Pick distinct, editable references")
    if kind == "equal" and ("segment" in roles[keys[0]]) != ("segment" in roles[keys[1]]):
        raise ValueError("Match two lengths or two radii")
    if kind == "tangent" and all("segment" in roles[k] for k in keys):
        raise ValueError("Tangency needs a circle or an arc")
    if any(type(record.get(k, False)) is not bool for k in ("suppressed", "reference", "internal")):
        raise ValueError("Invalid constraint switch")
    if group is RELATIONS and record.get("reference"):
        raise ValueError("Only dimensions can be reference measurements")
    if "label_offset" in record:
        offset = record["label_offset"]
        if (
            group is not DIMENSIONS
            or not isinstance(offset, (tuple, list))
            or len(offset) != 2
            or any(
                type(x) not in (int, float) or abs(x) > 100000 or not isfinite(x) for x in offset
            )
        ):
            raise ValueError("Reset the dimension label position")
    return kind, keys


def fixed(elements, ref):
    if "." in ref:
        return list(point(elements, ref))
    v = item(elements, ref)
    if "points" in v:
        return [x for p in v["points"] for x in p]
    return [x for k, x in v.items() if k not in ("type", "construction", "sides")]


def signed_gap(p, a, b):
    return dot(difference(p, a), normal(unit(difference(b, a))))


def project(p, a, b):
    gap = signed_gap(p, a, b)
    u = normal(unit(difference(b, a)))
    return p[0] - gap * u[0], p[1] - gap * u[1]


def contains(elements, key, p, roles):
    if "segment" in roles[key]:
        a, b = segment(elements, key)
        return dist(a, p) + dist(b, p) <= dist(a, b) + 1e-7
    return on_sweep(item(elements, key), p)


def on_sweep(v, p):
    """Reject radial hits on the extended, untrimmed part of an arc."""
    if v["type"] != "arc":
        return True
    angle = atan2(p[1] - v["y"], p[0] - v["x"])
    start, end = v["start"], v["end"]
    sweep = ((angle - start) * (1 if end > start else -1)) % tau
    return sweep <= abs(end - start) + 1e-8 or tau - sweep <= 1e-8


def segment_ends(elements, key):
    """Point refs at each end of a line or indexed segment, in wire order."""
    owner, _, side = key.partition(".")
    if not side:
        return key + ".start", key + ".end"
    i = int(side[1:])
    n = len(vertices(item(elements, key)))
    return f"{owner}.p{i}", f"{owner}.p{i % n + 1}"


def contact(elements, k1, k2, roles):
    if "segment" in roles[k1]:
        return project(point(elements, k2), *segment(elements, k1))
    if "segment" in roles[k2]:
        return project(point(elements, k1), *segment(elements, k2))
    a, b = point(elements, k1), point(elements, k2)
    r = radius(item(elements, k1))
    if dist(a, b) < 1e-8:
        raise ValueError("Tangent circles need distinct centers")
    u = unit(difference(b, a))
    offsets = [(a[0] + s * r * u[0], a[1] + s * r * u[1]) for s in (1, -1)]
    return min(offsets, key=lambda p: abs(dist(p, b) - radius(item(elements, k2))))


def _into(elements, key):
    """Tangent pointing from an endpoint into the curve, in sketch coordinates."""
    v = item(elements, key)
    ref, _, role = key.partition(".")
    start = role in ("start", "p1")
    sign = 1 if start else -1
    if v["type"] == "line":
        tangent = direction(elements, ref)
    elif v["type"] == "arc":
        sign *= 1 if v["end"] > v["start"] else -1
        tangent = normal((cos(v[role]), sin(v[role])))
    elif v["type"] == "spline":
        from FreeCAD import Vector
        import Part

        curve = Part.BSplineCurve()
        try:
            curve.interpolate(
                Points=[Vector(x, y) for x, y in v["points"]], PeriodicFlag=False, Tolerance=1e-7
            )
            vector = curve.tangent(curve.FirstParameter if start else curve.LastParameter)[0]
            tangent = vector.x, vector.y
        except (Part.OCCError, RuntimeError) as exc:
            raise ValueError("Choose a spline with a well-defined endpoint tangent") from exc
    else:
        points = v["points"]
        tangent = difference(points[1], points[0]) if start else difference(points[-1], points[-2])
    if dot(tangent, tangent) < 1e-20:
        raise ValueError("The endpoint tangent is undefined")
    return sign * tangent[0], sign * tangent[1]


def equation(record, initial, roles, group, q, joins=()):
    kind, keys = validate(record, roles, group)
    a = keys[0]
    b = keys[1] if len(keys) > 1 else None
    if group is DIMENSIONS:
        angle = kind in ("angle", "sweep")
        value = q.read(record.get("value"), "angle" if angle else "length")
        if kind == "sweep":
            if not 1e-9 < value < tau - 1e-9:
                raise ValueError("Use a sweep greater than 0° and less than 360°.")
            # Preserve the picked direction across 0° and for major arcs.
            arc = item(initial, a)
            sign = 1 if arc["end"] > arc["start"] else -1
            return lambda v: (sign * (item(v, a)["end"] - item(v, a)["start"]) - value,)
        if kind not in ("distance_x", "distance_y", "normal_distance", "angle") and value <= 1e-7:
            raise ValueError("Enter a positive dimension")
        if angle and abs(value) > tau:
            raise ValueError("Use an angle within a single turn")

        def residual(v):
            err = measure(v, kind, keys) - value
            return (atan2(sin(err), cos(err)) if angle else err,)

        return residual
    if kind == "fix":
        target = record.get("target", fixed(initial, a))
        if not isinstance(target, (list, tuple)) or len(target) != len(fixed(initial, a)):
            raise ValueError("Reselect the fixed geometry")
        expected = [q.read(x, None) for x in target]
        return lambda v: tuple(x - y for x, y in zip(fixed(v, a), expected))
    if kind in ("horizontal", "vertical"):
        return lambda v: (direction(v, a)[int(kind == "horizontal")],)
    if kind in ("coincident", "concentric"):
        return lambda v: difference(point(v, a), point(v, b))
    if kind in ("curvature", "curvature_rate"):
        from .continuity import join

        return join(initial, a, b, kind, frozenset((a, b)) in joins)
    if kind == "smooth":
        if a.partition(".")[0] == b.partition(".")[0]:
            raise ValueError("Select two different curves to join")
        joined = frozenset((a, b)) in joins

        def smooth(v):
            u = _into(v, a)
            w = _into(v, b)
            angle = turn(u, (-w[0], -w[1]))
            return (angle,) if joined else (*difference(point(v, a), point(v, b)), angle)

        return smooth
    if kind == "point_on_curve":
        if "segment" in roles[b]:
            return lambda v: (signed_gap(point(v, a), *segment(v, b)),)
        return lambda v: (dist(point(v, a), point(v, b)) - radius(item(v, b)),)
    if kind == "equal":
        size = "length" if "segment" in roles[a] else "radius"
        return lambda v: (measure(v, size, [a]) - measure(v, size, [b]),)
    if kind == "collinear":
        # Both endpoints have zero signed distance to the supporting line.
        # An angular error alone tends to zero as a free segment grows, even
        # with its dragged endpoint well away from the intended support.
        return lambda v: tuple(signed_gap(p, *segment(v, a)) for p in segment(v, b))
    if kind in ("parallel", "perpendicular"):

        def align(v):
            angle = turn(direction(v, a), direction(v, b))
            if kind == "perpendicular":
                angle -= pi / 2
            err = atan2(sin(angle * 2), cos(angle * 2)) / 2
            return (err,)

        return align
    if kind == "tangent":
        if "segment" in roles[b]:
            a, b = b, a
        if "segment" in roles[a]:
            # With contact constrained at an endpoint the distance-to-line
            # equation and the on-curve equation have the same gradient.
            # Use the independent right angle between the line and radius.
            ends = segment_ends(initial, a)
            for key in ends:
                if frozenset((key, b)) in joins:
                    # Preserve the chosen side even if the radius shrinks
                    # enough for an unsigned perpendicular to flip branches.
                    radial = difference(point(initial, key), point(initial, b))
                    side = 1 if dot(normal(direction(initial, a)), radial) >= 0 else -1

                    def at_contact(v):
                        x, y = normal(direction(v, a))
                        r = difference(point(v, key), point(v, b))
                        return (turn((side * x, side * y), r),)

                    return at_contact
            if item(initial, b)["type"] == "arc":
                for end in ("start", "end"):
                    key = b + "." + end
                    if any(frozenset((key, e)) in joins for e in ends):
                        return lambda v: (
                            dot(
                                unit(direction(v, a)), unit(difference(point(v, key), point(v, b)))
                            ),
                        )
            sign = 1 if signed_gap(point(initial, b), *segment(initial, a)) >= 0 else -1
            return lambda v: (signed_gap(point(v, b), *segment(v, a)) - sign * radius(item(v, b)),)

        def tangent(v):
            r, s = radius(item(v, a)), radius(item(v, b))
            expected = abs(r - s) if record.get("internal") else r + s
            return (dist(point(v, a), point(v, b)) - expected,)

        return tangent
    if kind == "midpoint":

        def mid(v):
            p, r = segment(v, b)
            return difference(point(v, a), ((p[0] + r[0]) / 2, (p[1] + r[1]) / 2))

        return mid

    def mirror(v):
        p, r = point(v, a), point(v, b)
        axis = segment(v, keys[2])
        return (
            signed_gap(p, *axis) + signed_gap(r, *axis),
            dot(difference(p, r), unit(direction(v, keys[2]))),
        )

    return mirror


def check_contact(record, elements, roles):
    kind = record["type"]
    if kind == "point_on_curve":
        a, b = record["refs"]
        if not contains(elements, b, point(elements, a), roles):
            raise ValueError("The point lies outside the selected curve")
    if kind == "tangent":
        a, b = record["refs"]
        p = contact(elements, a, b, roles)
        if not all(contains(elements, k, p, roles) for k in (a, b)):
            raise ValueError("The tangent contact lies outside the selected curve")
