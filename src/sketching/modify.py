"""One-shot sketch edits in the active part plane. Results are ordinary editable elements."""

from math import cos, degrees, hypot, pi, sin

from core.units import UNITS
from .geometry import ANGLES, difference, normal, resolved, unit, vertices


def local_element(raw, q):
    return dict(type=raw["type"], **resolved(raw, q))


def in_part(v, q, construction):
    scale = UNITS[q.units][0]
    out = {}
    for k, value in v.items():
        if k in ("type", "closed", "sides", "weight"):
            out[k] = value
        elif k == "points":
            out[k] = [[x / scale, y / scale] for x, y in value]
        else:
            out[k] = degrees(value) if k in ANGLES else value / scale
    if construction:
        out["construction"] = True
    return out


def transform(v, dx=0, dy=0, angle=0, mirror=""):
    """Rotate about the sketch origin, reflect in a named axis, then translate."""
    c, s = cos(angle), sin(angle)

    def apply(p):
        x, y = p
        u, v = x * c - y * s, x * s + y * c
        return ((-u if mirror == "Y" else u) + dx, (-v if mirror == "X" else v) + dy)

    result = dict(v)
    if "points" in v:
        result["points"] = [apply(p) for p in v["points"]]
        return result
    if v["type"] == "rectangle":
        corners = [apply(p) for p in vertices(v)]
        if abs(s * c) > 1e-10:
            return dict(type="polyline", closed=True, points=corners)
        x, y = zip(*corners)
        return dict(
            type="rectangle", x=min(x), y=min(y), width=max(x) - min(x), height=max(y) - min(y)
        )
    result["x"], result["y"] = apply((v["x"], v["y"]))
    if "x2" in v:
        result["x2"], result["y2"] = apply((v["x2"], v["y2"]))
    for k in ANGLES.intersection(v):
        a = v[k] + angle
        result[k] = pi - a if mirror == "Y" else -a if mirror == "X" else a
    return result


def offset(v, d):
    if abs(d) < 1e-7:
        raise ValueError("Enter a nonzero offset")
    kind = v["type"]
    result = dict(v)
    if kind == "line":
        dx, dy = normal(unit((v["x2"] - v["x"], v["y2"] - v["y"])))
        return transform(v, d * dx, d * dy)
    if kind == "rectangle":
        result.update(
            x=v["x"] - d, y=v["y"] - d, width=v["width"] + 2 * d, height=v["height"] + 2 * d
        )
    elif kind == "circle":
        result["diameter"] += 2 * d
    elif kind == "slot":
        result["width"] += 2 * d
    elif kind in ("polygon", "arc"):
        result["radius"] += d / cos(pi / v["sides"]) if kind == "polygon" else d
    else:
        raise ValueError("Choose a line, arc, circle, rectangle, slot or regular polygon")
    if any(result[k] <= 1e-7 for k in ("diameter", "width", "height", "radius") if k in result):
        raise ValueError("The offset would collapse the profile")
    return result


def cut(v, kind, start=False, boundary=None, fraction=0.5):
    if v["type"] != "line":
        raise ValueError("Choose a line to edit")
    a = (v["x"], v["y"])
    u = difference((v["x2"], v["y2"]), a)
    if kind == "split":
        if not 0 < fraction < 1:
            raise ValueError("Enter a split fraction between zero and one")
        at = fraction
    else:
        if not boundary or boundary["type"] != "line":
            raise ValueError("Choose a different line as the boundary")
        b = (boundary["x"], boundary["y"])
        w = difference((boundary["x2"], boundary["y2"]), b)

        def cross(x, y):
            return x[0] * y[1] - x[1] * y[0]

        det = cross(u, w)
        if abs(det) <= 1e-9 * hypot(*u) * hypot(*w):
            raise ValueError("The two lines are parallel")
        at = cross(difference(b, a), w) / det
        other = cross(difference(b, a), u) / det
        if not -1e-9 <= other <= 1 + 1e-9:
            raise ValueError("The line misses the selected boundary segment")
        if kind == "trim" and not 0 < at < 1:
            raise ValueError("Choose a crossing line to trim")
        if kind == "extend" and (at >= 0 if start else at <= 1):
            raise ValueError("Choose a boundary beyond the selected end")
    x, y = a[0] + u[0] * at, a[1] + u[1] * at
    left = dict(v, x2=x, y2=y)
    right = dict(v, x=x, y=y)
    if min(abs(at), abs(at - 1)) * hypot(*u) < 1e-7:
        raise ValueError("The edit would create a zero-length line")
    return [left, right] if kind == "split" else [right if start else left]


def modify(raw, q, kind, **options):
    """Evaluate edit parameters in the same units as regular sketch fields."""
    v = local_element(raw, q)

    def length(name):
        return q.read(options[name], "length")

    if kind == "offset":
        results = [offset(v, length("offset"))]
    elif kind in ("trim", "extend", "split"):
        boundary = options.get("boundary")
        results = cut(
            v,
            kind,
            options.get("start", False),
            local_element(boundary, q) if boundary else None,
            q.read(options.get("fraction", 0.5), None),
        )
    else:
        dx, dy = 0, 0
        angle = 0
        mirror = ""
        count = 1
        if kind in ("move", "copy", "linear"):
            dx, dy = length("dx"), length("dy")
            if hypot(dx, dy) < 1e-7:
                raise ValueError("Enter a nonzero displacement")
        elif kind in ("rotate", "circular"):
            angle = q.read(options["angle"], "angle")
            if abs(sin(angle / 2)) < 1e-9:
                raise ValueError("Select a nonzero rotation")
        elif kind == "mirror":
            mirror = options.get("mirror", "Y")
            if mirror not in ("X", "Y"):
                raise ValueError("Choose a sketch axis")
        else:
            raise ValueError("Choose a supported sketch edit")
        if kind in ("linear", "circular"):
            count = q.read(options["count"], None)
            if not count.is_integer() or not 1 <= count <= 100:
                raise ValueError("Choose 1 to 100 new copies")
            count = int(count)
            if kind == "circular" and any(
                abs(sin(angle * i / 2)) < 1e-9 for i in range(1, count + 1)
            ):
                raise ValueError("The last copy would overlap an earlier instance")
        results = [transform(v, dx * i, dy * i, angle * i, mirror) for i in range(1, count + 1)]
    return [in_part(out, q, raw.get("construction", False)) for out in results]
