"""Candidate relations at a snap, expressed in sketch coordinates."""

from math import dist, hypot

from .constraints import contains, project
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
    return out


def nearby(elements, location, start):
    """Projections and direction snaps. The caller chooses a pixel tolerance."""
    roles = refs(elements)
    for key, types in roles.items():
        if "segment" in types:
            a, b = segment(elements, key)
            if dist(a, b) < 1e-7:
                continue
            p = project(location, a, b)
            if contains(elements, key, p, roles):
                yield p, "On " + key
            if start is not None:
                direction = unit(difference(b, a))
                if min(abs(x) for x in direction) < 1e-7:
                    continue
                for label, axis in (("Parallel", direction), ("Perpendicular", normal(direction))):
                    d = dot(difference(location, start), axis)
                    if abs(d) > 1e-7:
                        yield (start[0] + d * axis[0], start[1] + d * axis[1]), label + " " + key
        elif "circular" in types:
            center = point(elements, key)
            if dist(location, center) <= 1e-7:
                continue
            dx, dy = unit(difference(location, center))
            r = radius(item(elements, key))
            p = (center[0] + r * dx, center[1] + r * dy)
            if contains(elements, key, p, roles):
                yield p, "On " + key
