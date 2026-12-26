"""Analytic sketch references. Element numbers start at one, in native record order."""

from math import atan2, cos, dist, hypot, pi, sin, tau

from modeling.fields import ELEMENTS as BASIC

ELEMENTS = {
    **BASIC,
    "sketch_conic": dict(points=[[0, 0], [10, 12], [20, 0]], weight=0.7),
    "pole_spline": dict(points=[[0, 0], [10, 18], [20, -5], [30, 8]]),
}
CONTROL = ("spline", "pole_spline", "sketch_conic")

ANGLES = {"start", "end", "rotation"}
SIZES = {"width", "height", "radius", "diameter", "major", "minor"}


def resolved(raw, q):
    """Read a sketch element in millimetres and radians, preserving discrete fields."""
    kind = raw["type"]
    if kind in ("pattern", "trace", "corner"):
        return {}
    if kind not in ELEMENTS:
        raise ValueError("Unsupported sketch element")
    values = {}
    for key in ELEMENTS[kind]:
        if key in ("x", "y", "rotation"):
            value = raw.get(key, 0)
        elif key == "closed":
            value = raw.get(key, False)
        elif key not in raw:
            raise ValueError("Enter " + key)
        else:
            value = raw[key]
        if key == "points":
            if not isinstance(value, (list, tuple)) or any(
                not isinstance(p, (list, tuple)) or len(p) != 2 for p in value
            ):
                raise ValueError("Each point needs X and Y")
            values[key] = [tuple(q.read(n, "length") for n in p) for p in value]
        elif key == "closed":
            if type(value) is not bool:
                raise ValueError("Choose an open or closed curve")
            values[key] = value
        elif key == "weight":
            values[key] = q.read(value, None)
            if values[key] <= 0:
                raise ValueError("Enter a positive conic weight")
        elif key == "sides":
            n = q.read(value, None)
            if not n.is_integer() or not 3 <= n <= 360:
                raise ValueError("Use 3 to 360 sides")
            values[key] = int(n)
        else:
            values[key] = q.read(value, "angle" if key in ANGLES else "length")
    return values


def difference(b, a):
    return (b[0] - a[0], b[1] - a[1])


def turn(a, b):
    return atan2(a[0] * b[1] - a[1] * b[0], a[0] * b[0] + a[1] * b[1])


def unit(v):
    size = max(1e-12, hypot(*v))
    return v[0] / size, v[1] / size


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def normal(v):
    return -v[1], v[0]


def radial(c, r, a):
    return c[0] + r * cos(a), c[1] + r * sin(a)


def vertices(v):
    kind = v["type"]
    if kind in ("polyline", *CONTROL):
        return v["points"]
    x, y = v["x"], v["y"]
    if kind == "rectangle":
        r, t = x + v["width"], y + v["height"]
        return [(x, y), (r, y), (r, t), (x, t)]
    if kind == "polygon":
        return [
            radial((x, y), v["radius"], v["rotation"] + i * tau / v["sides"])
            for i in range(v["sides"])
        ]
    raise ValueError("Choose a polygon, rectangle or path")


def refs(elements):
    """Return available roles for combo boxes and for native reference validation."""
    options = {"origin": ("point",)}
    for i, v in enumerate(elements, 1):
        k = v["type"]
        if k in ("pattern", "trace", "corner"):
            continue
        key = str(i)
        roles = ["element"]
        points = []
        if k in ("line", "slot"):
            roles.extend(["segment", "curve"])
            points = ["start", "end"]
        if k in ("circle", "arc"):
            roles.extend(["round", "curve", "circular"])
        if k == "arc":
            roles.append("arc")
        if k in ("slot", "polygon"):
            roles.append("round")
        if k in ("circle", "arc", "sketch_ellipse", "polygon", "rectangle", "sketch_point"):
            points.append("center")
        if k == "arc":
            points.extend(["start", "end"])
        if k in ("rectangle", "slot"):
            roles.append("width")
        if k == "rectangle":
            roles.append("height")
        options[key] = tuple(roles)
        for name in points:
            options[key + "." + name] = (
                ("point", "end")
                if k in ("arc", "line") and name in ("start", "end")
                else ("point",)
            )
        if k in ("rectangle", "polygon", "polyline", *CONTROL):
            if k == "rectangle":
                count = 4
            elif k == "polygon":
                try:
                    count = min(360, max(0, int(v.get("sides", 0))))
                except (ValueError, TypeError):
                    count = 0
            else:
                count = len(v["points"])
            for j in range(count):
                endpoint = k in CONTROL and not v.get("closed") and j in (0, count - 1)
                options[f"{key}.p{j + 1}"] = ("point", "end") if endpoint else ("point",)
                if k not in CONTROL and (
                    j < count - 1 or v.get("closed") or k in ("rectangle", "polygon")
                ):
                    options[f"{key}.s{j + 1}"] = ("segment", "curve")
    return options


def item(elements, ref):
    return elements[int(ref.partition(".")[0]) - 1]


def point(elements, ref):
    if ref == "origin":
        return 0.0, 0.0
    v = item(elements, ref)
    key = ref.partition(".")[2]
    if key.startswith("p"):
        return vertices(v)[int(key[1:]) - 1]
    c = (v["x"], v["y"])
    if key == "center" and v["type"] == "rectangle":
        return c[0] + v["width"] / 2, c[1] + v["height"] / 2
    if key in ("start", "end") and v["type"] == "arc":
        return radial(c, v["radius"], v[key])
    if key == "end":
        return v["x2"], v["y2"]
    return c


def segment(elements, ref):
    v = item(elements, ref)
    if "." in ref:
        j = int(ref.partition(".")[2][1:])
        chain = vertices(v)
        return chain[j - 1], chain[j % len(chain)]
    return (v["x"], v["y"]), (v["x2"], v["y2"])


def direction(elements, ref):
    a, b = segment(elements, ref)
    return difference(b, a)


def radius(v):
    if v["type"] == "circle":
        return v["diameter"] / 2
    if v["type"] == "slot":
        return v["width"] / 2
    return v["radius"]


def measure(elements, kind, keys):
    a = keys[0]
    if kind == "length":
        return dist(*segment(elements, a))
    if kind == "sweep":
        arc = item(elements, a)
        return abs(arc["end"] - arc["start"])
    if kind == "angle":
        axis = (1, 0) if len(keys) == 1 else direction(elements, a)
        return turn(axis, direction(elements, keys[-1]))
    if kind in ("width", "height"):
        return item(elements, a)[kind]
    if kind in ("radius", "diameter"):
        return radius(item(elements, a)) * (1 if kind == "radius" else 2)
    if kind == "normal_distance":
        from .constraints import signed_gap

        return signed_gap(point(elements, a), *segment(elements, keys[1]))
    p, q = [point(elements, k) for k in keys]
    if kind == "distance":
        return dist(p, q)
    return difference(q, p)[0 if kind == "distance_x" else 1]


def anchors(elements, kind, keys):
    """Endpoints for linear callouts and helpers, in the sketch frame."""
    a = keys[0]
    if kind in ("angle", "length"):
        return segment(elements, keys[-1])
    if kind == "sweep":
        return point(elements, a + ".start"), point(elements, a + ".end")
    if kind == "normal_distance":
        from .constraints import project

        start = point(elements, a)
        return start, project(start, *segment(elements, keys[1]))
    if kind.startswith("distance"):
        start, end = [point(elements, k) for k in keys]
        if kind == "distance_x":
            end = end[0], start[1]
        if kind == "distance_y":
            end = start[0], end[1]
        return start, end
    v = item(elements, a)
    c = (v["x"], v["y"])
    if kind == "height":
        return c, (c[0], c[1] + v["height"])
    if kind == "width" and v["type"] == "rectangle":
        return c, (c[0] + v["width"], c[1])
    angle = 0
    if v["type"] == "arc":
        angle = (v["start"] + v["end"]) / 2
    if v["type"] == "slot":
        angle = turn((1, 0), direction(elements, a)) + pi / 2
    end = radial(c, radius(v), angle)
    return (c if kind == "radius" else radial(c, -radius(v), angle)), end
