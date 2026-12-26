"""Convert screen picks and driving dimensions in one planar frame."""

from math import atan2, cos, degrees, dist, hypot, sin, tau

from core.units import UNITS
from sketching.geometry import difference, dot, normal, unit as unit2d, vertices


def intersect(view, frame, pos):
    origin = view.project(frame.o)
    u = view.project(frame.point((1, 0, 0))) - origin
    v = view.project(frame.point((0, 1, 0))) - origin
    det = u.x() * v.y() - v.x() * u.y()
    if abs(det) <= view.scale**2 * 1e-6:
        raise ValueError("The plane is edge-on. Click Look at plane before drawing.")
    p = pos - origin
    return ((p.x() * v.y() - v.x() * p.y()) / det, (u.x() * p.y() - p.x() * u.y()) / det)


def _third_point_arc(a, b, c):
    x, y = b[0] - a[0], b[1] - a[1]
    u, v = c[0] - a[0], c[1] - a[1]
    denominator = 2 * (x * v - y * u)
    if abs(denominator) <= 1e-9 * hypot(x, y) * hypot(u, v):
        raise ValueError("Select three distinct, non-collinear points")
    dx = ((x * x + y * y) * v - (u * u + v * v) * y) / denominator
    dy = ((u * u + v * v) * x - (x * x + y * y) * u) / denominator
    return (a[0] + dx, a[1] + dy), denominator < 0


def tangent_arc(line, end, units):
    start = (line["x2"], line["y2"])
    n = normal(unit2d(difference(start, (line["x"], line["y"]))))
    chord = difference(end, start)
    height = dot(n, chord)
    if abs(height) < 1e-7:
        raise ValueError("Pick an arc endpoint away from the preceding line")
    r = dot(chord, chord) / (2 * height)
    center = (start[0] + r * n[0], start[1] + r * n[1])
    return from_picks("arc", [center, start, end], units, "clockwise" if r < 0 else "center")


def from_picks(kind, points, units, method="", closed=False, sides=6):
    """Encode dimensions in part units. Keep mouse placement independent of the camera."""
    scale = UNITS[units][0]

    def length(v):
        return float(f"{v / scale:.13g}") or 0.0

    def coords(seq):
        return [[length(x), length(y)] for x, y in seq]

    if kind in ("pole_spline", "sketch_conic"):
        raw = dict(type=kind, points=coords(points))
        if kind == "sketch_conic":
            raw["weight"] = 0.7
        return raw
    if kind in ("polyline", "spline"):
        return dict(type=kind, points=coords(points), closed=closed)
    if kind == "sketch_point":
        return dict(type=kind, x=length(points[0][0]), y=length(points[0][1]))
    a, b = points[:2]
    x, y = a
    dx, dy = b[0] - x, b[1] - y
    if dist(a, b) < 1e-7:
        raise ValueError("Choose distinct points")
    values = dict(type=kind, x=length(x), y=length(y))
    if kind == "rectangle":
        if method == "oriented":
            u, v = -dy / dist(a, b), dx / dist(a, b)
            h = (points[2][0] - x) * u + (points[2][1] - y) * v
            if abs(h) < 1e-7:
                raise ValueError("Pick the third point away from the first side")
            chain = [a, b, (b[0] + u * h, b[1] + v * h), (x + u * h, y + v * h)]
            return dict(type="polyline", points=coords(chain), closed=True)
        if method == "center":
            a = x - dx, y - dy
            dx, dy = 2 * dx, 2 * dy
        if min(abs(dx), abs(dy)) < 1e-7:
            raise ValueError("Pick corners with nonzero width and height")
        values.update(
            x=length(min(a[0], b[0])),
            y=length(min(a[1], b[1])),
            width=length(abs(dx)),
            height=length(abs(dy)),
        )
    elif kind == "circle":
        center = _third_point_arc(a, b, points[2])[0] if method == "circle_three" else a
        values.update(x=length(center[0]), y=length(center[1]), diameter=length(2 * dist(center, b)))
    elif kind == "polygon":
        values.update(radius=length(dist(a, b)), sides=sides, rotation=degrees(atan2(dy, dx)))
    elif kind == "sketch_ellipse":
        major = dist(a, b)
        minor = abs((points[2][1] - y) * dx - (points[2][0] - x) * dy) / major
        if not 1e-7 < minor <= major:
            raise ValueError("Pick a positive minor radius no larger than the major radius")
        values.update(major=length(major), minor=length(minor), rotation=degrees(atan2(dy, dx)))
    elif kind == "arc":
        c = points[2]
        clockwise = method == "clockwise"
        if method in ("three", "ends", "radius"):
            if method in ("ends", "radius"):
                b, c = c, b
            center, clockwise = _third_point_arc(a, b, c)
            a, b = center, a
        if dist(a, c) < 1e-7:
            raise ValueError("Pick an end direction away from the center")
        start = atan2(b[1] - a[1], b[0] - a[0])
        angle = atan2(c[1] - a[1], c[0] - a[0])
        sweep = (angle - start) % (-tau if clockwise else tau)
        if min(abs(sweep), tau - abs(sweep)) <= 1e-9:
            raise ValueError("Choose a different arc end direction")
        values.update(
            x=length(a[0]),
            y=length(a[1]),
            radius=length(dist(a, b)),
            start=degrees(start),
            end=degrees(start + sweep),
        )
    else:
        values.update(x2=length(b[0]), y2=length(b[1]))
        if kind == "slot":
            distance = abs(dx * (points[2][1] - y) - dy * (points[2][0] - x)) / hypot(dx, dy)
            if distance < 1e-7:
                raise ValueError("Pick the slot width away from the centerline")
            values.update(width=length(distance * 2))
    return values


def geometry(kind, v):
    """Return the control points, a temporary stroke and driving dimension anchors."""
    if kind in ("trace", "pattern"):
        return [], [], {}
    if kind in ("polyline", "spline", "pole_spline", "sketch_conic"):
        points = v["points"]
        return points, points + (points[:1] if v.get("closed") else []), {}
    x, y = a = v["x"], v["y"]
    if kind == "sketch_point":
        return [a], [a], {}
    if kind == "polygon":
        corners = vertices(dict(type=kind, **v))
        return [a, *corners], corners + corners[:1], {"radius": (a, corners[0])}
    if kind == "sketch_ellipse":
        c, s = cos(v["rotation"]), sin(v["rotation"])

        def at(t):
            dx, dy = v["major"] * cos(t), v["minor"] * sin(t)
            return (x + c * dx - s * dy, y + s * dx + c * dy)

        path = [at(i * tau / 96) for i in range(97)]
        return [a, *path[:96:24]], path, {"major": (a, path[0]), "minor": (a, path[24])}
    if kind == "rectangle":
        b = x + v["width"], y
        c = b[0], y + v["height"]
        d = x, c[1]
        return [a, b, c, d], [a, b, c, d, a], {"width": (a, b), "height": (a, d)}
    if kind == "line":
        b = v["x2"], v["y2"]
        corner = (b[0], y)
        return [a, b], [a, b], {"x2": ((0, y), corner), "y2": ((b[0], 0), b)}

    def arc(center, radius, begin, finish):
        return [
            (center[0] + radius * cos(t), center[1] + radius * sin(t))
            for t in (begin + (finish - begin) * i / 64 for i in range(65))
        ]

    if kind == "circle":
        path = arc(a, v["diameter"] / 2, 0, tau)
        return [a, *path[:64:16]], path, {"diameter": (path[32], path[0])}
    if kind == "arc":
        path = arc(a, v["radius"], v["start"], v["end"])
        return [a, path[0], path[-1]], path, {"radius": (a, path[32])}
    b = v["x2"], v["y2"]
    angle = atan2(b[1] - y, b[0] - x)
    first = arc(a, v["width"] / 2, angle + tau / 4, angle + 3 * tau / 4)
    second = arc(b, v["width"] / 2, angle - tau / 4, angle + tau / 4)
    return (
        [a, b, first[0], first[-1], second[0], second[-1]],
        first + second + first[:1],
        {"width": (first[0], first[-1])},
    )
