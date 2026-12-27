"""Candidate relations at a snap, expressed in sketch coordinates."""

from dataclasses import dataclass
from math import dist, hypot, sqrt

from .constraints import contains, on_sweep, project, segment_ends
from .geometry import difference, direction, dot, item, normal, point, radius, refs, segment, unit


def _opposite(elements, roles, key):
    owner = key.partition(".")[0]
    for name, types in roles.items():
        if name.partition(".")[0] != owner:
            yield name, types


def _point(elements, roles, key):
    p = point(elements, key)
    matches = []
    for other, types in _opposite(elements, roles, key):
        if "point" in types and dist(p, point(elements, other)) < 1e-8:
            if (
                key.endswith(".center")
                and other.endswith(".center")
                and all("circular" in roles[r.partition(".")[0]] for r in (key, other))
            ):
                matches.append(("concentric", key.partition(".")[0], other.partition(".")[0]))
            else:
                matches.append(("coincident", key, other))
    if matches:
        return matches
    for other, types in _opposite(elements, roles, key):
        if "segment" in types:
            a, b = segment(elements, other)
            if dist(a, b) < 1e-7:
                continue
            mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            if dist(p, mid) < 1e-8:
                matches.append(("midpoint", key, other))
            elif dist(p, project(p, a, b)) < 1e-8 and contains(elements, other, p, roles):
                matches.append(("point_on_curve", key, other))
        elif "circular" in types:
            if abs(
                dist(p, point(elements, other)) - radius(item(elements, other))
            ) < 1e-8 and contains(elements, other, p, roles):
                matches.append(("point_on_curve", key, other))
    return matches


def _segment(elements, roles, key):
    x, y = direction(elements, key)
    if max(abs(x), abs(y)) <= 1e-7:
        return []
    if min(abs(x), abs(y)) < 1e-8:
        return [("vertical" if abs(x) < abs(y) else "horizontal", key)]
    axis = unit((x, y))
    matches = []
    for other, types in _opposite(elements, roles, key):
        if "segment" not in types:
            continue
        base = direction(elements, other)
        if hypot(*base) < 1e-7:
            continue
        if abs(dot(axis, normal(unit(base)))) < 1e-9:
            matches.append(("parallel", key, other))
        elif abs(dot(axis, unit(base))) < 1e-9:
            matches.append(("perpendicular", key, other))
    return matches


@dataclass(frozen=True)
class Rim:
    key: str
    point: tuple
    side: int  # Outside (+1) requests tangency, inside (-1) requests a plain point.


@dataclass(frozen=True)
class Tangency:
    start: tuple
    end: tuple
    first: str | None
    last: str | None


def _nearest(choices, tolerance=0.5):
    """Leave indistinguishable choices unresolved instead of using feature order."""
    choices.sort(key=lambda pair: pair[0])
    if choices and (len(choices) == 1 or choices[1][0] > choices[0][0] + tolerance):
        return choices[0][1]


def circle_hit(elements, location, pixels):
    """Resolve a unique circular rim. Never infer from a display tessellation."""
    choices = []
    for i, v in enumerate(elements, 1):
        if v["type"] not in ("circle", "arc"):
            continue
        key = str(i)
        center, r = (v["x"], v["y"]), radius(v)
        d = dist(location, center)
        if d <= 1e-7 or r <= 1e-7:
            continue
        hit = tuple(c + (p - c) * r / d for p, c in zip(location, center))
        gap = pixels(location, hit)
        if gap <= 7 and on_sweep(v, hit):
            side = 0 if gap <= 0.75 else (1 if d > r else -1)
            choices.append((gap, Rim(key, hit, side)))
    return _nearest(choices)


def tangent_line(elements, start, end, first, last, pixels):
    """Choose the tangent closest to both indicated sides in the actual view.

    A point is a circle of radius zero. Reversing the sign of the second
    radius also considers the two internal tangents for disjoint circles.
    """
    if first and last and first.key == last.key:
        return None
    if first and first.side < 0:
        first = None
    if last and last.side < 0:
        end, last = last.point, None
    if not (first or last):
        return None
    a = point(elements, first.key) if first else start
    b = point(elements, last.key) if last else end
    ra = radius(item(elements, first.key)) if first else 0
    rb = radius(item(elements, last.key)) if last else 0
    d = dist(a, b)
    if d <= 1e-7 or (first and abs(dist(a, first.point) - ra) > 1e-7):
        return None

    def gap(rim, p, r):
        if not rim:
            return 0, True
        if not on_sweep(item(elements, rim.key), p):
            return None
        error = pixels(rim.point, p)
        # Clicking just outside lets the contact travel with the pointer,
        # while a direct rim pick stays local. Never jump to the far side.
        return error, error <= 7 or (rim.side > 0 and dist(p, rim.point) <= r)

    options = []
    dx, dy = unit(difference(b, a))
    for signed in (rb, -rb) if first and last else (rb,):
        x = (ra - signed) / d
        if abs(x) >= 1:
            continue
        y = sqrt((1 - x) * (1 + x))
        for sign in (1, -1):
            n = (dx * x - dy * y * sign, dy * x + dx * y * sign)
            p = (a[0] + ra * n[0], a[1] + ra * n[1])
            q = (b[0] + signed * n[0], b[1] + signed * n[1])
            u, v = gap(first, p, ra), gap(last, q, rb)
            if u is None or v is None or dist(p, q) <= 1e-7:
                continue
            # Rank both sides before applying the contact travel limit.
            # Fractional display coordinates can put one of two symmetric
            # contacts just inside that limit and the other just outside.
            choice = None
            if u[1] and v[1]:
                choice = Tangency(p, q, first and first.key, last and last.key)
            options.append((hypot(u[0], v[0]), choice))
    return _nearest(options, tolerance=1.5)


def infer(elements, i):
    """Ignore ambiguous matches rather than choosing an arbitrary owner."""
    key = str(i + 1)
    current = elements[i]
    roles = refs(elements)
    out = []
    for name, types in roles.items():
        if name.partition(".")[0] != key:
            continue
        if "segment" in types and current["type"] in ("line", "slot", "polyline"):
            found = _segment(elements, roles, name)
        elif "point" in types and (current["type"] != "polygon" or name.endswith(".center")):
            found = _point(elements, roles, name)
        else:
            continue
        if len(found) == 1:
            kind, *keys = found[0]
            out.append(dict(type=kind, refs=keys, inferred=True))

    if current["type"] in ("line", "polyline"):
        # Contact is only unambiguous if the matching on-curve relation was
        # itself unique. This also allows both ends to touch separate circles.
        circles = {}
        for r in out:
            if r["type"] == "point_on_curve":
                p, c = r["refs"]
                if "circular" in roles[c]:
                    circles[p] = c
        if not circles:
            return out
        for name, types in roles.items():
            if "segment" not in types or name.partition(".")[0] != key:
                continue
            axis = direction(elements, name)
            if hypot(*axis) <= 1e-7:
                continue
            for end in segment_ends(elements, name):
                circle = circles.get(end)
                if circle:
                    radial = difference(point(elements, end), point(elements, circle))
                    if abs(dot(unit(axis), radial)) < 1e-8:
                        out.append(dict(type="tangent", refs=[name, circle], inferred=True))
    return out


def nearby(elements, location, start):
    """Return labeled hints for clients that only display a suggestion."""
    for p, kind, key in projections(elements, location, start):
        label = "On" if kind == "point_on_curve" else kind.capitalize()
        yield p, label + " " + key


def projections(elements, location, start, *, circles=True):
    """Positions with stable relation and owner identifiers for interactive picks."""
    roles = refs(elements)
    for key, types in roles.items():
        if "segment" in types:
            a, b = segment(elements, key)
            if dist(a, b) < 1e-7:
                continue
            p = project(location, a, b)
            if contains(elements, key, p, roles):
                yield p, "point_on_curve", key
            if start is not None:
                direction = unit(difference(b, a))
                if min(abs(x) for x in direction) < 1e-7:
                    continue
                for kind, axis in (("parallel", direction), ("perpendicular", normal(direction))):
                    d = dot(difference(location, start), axis)
                    if abs(d) > 1e-7:
                        yield (start[0] + d * axis[0], start[1] + d * axis[1]), kind, key
        elif circles and "circular" in types:
            center = point(elements, key)
            if dist(location, center) <= 1e-7:
                continue
            dx, dy = unit(difference(location, center))
            r = radius(item(elements, key))
            p = (center[0] + r * dx, center[1] + r * dy)
            if contains(elements, key, p, roles):
                yield p, "point_on_curve", key
