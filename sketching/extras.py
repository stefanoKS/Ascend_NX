"""Exact sketch geometry with control poles, reference traces and driven copies."""

from math import atan2, dist

import Part

from core.design import unpacked_shape
from modeling.sections import TOL
from .geometry import difference, dot, turn, unit
from .modify import in_part, local_element, modify


def cut_corners(elements, q):
    """Trim a private copy after solving so dimensions retain the virtual corner."""
    out = list(elements)
    for i, record in enumerate(elements):
        if record.get("type") != "corner":
            continue
        settings = record["options"]
        keys = record["seed"], settings["boundary"]
        if keys[0] == keys[1] or any(
            type(k) is not int or not 1 <= k <= i or elements[k - 1]["type"] != "line" for k in keys
        ):
            raise ValueError("Choose two earlier lines for a corner")
        left, right = (out[k - 1] for k in keys)
        if left.get("construction") or right.get("construction"):
            raise ValueError("Choose output lines for a corner")

        def ends(line):
            local = local_element(line, q)
            return (local["x"], local["y"]), (local["x2"], local["y2"])

        first, second = ends(left), ends(right)
        matches = [
            (j, k) for j, x in enumerate(first) for k, y in enumerate(second) if dist(x, y) <= TOL
        ]
        if len(matches) != 1:
            raise ValueError("The two lines must meet at one endpoint")
        j, k = matches[0]
        vertex = first[j]
        a, b = first[1 - j], second[1 - k]
        u, w = unit(difference(a, vertex)), unit(difference(b, vertex))
        sine = abs(u[0] * w[1] - u[1] * w[0])
        if sine <= 1e-9:
            raise ValueError("Choose nonparallel lines")
        size = q.read(settings["size"], "length")
        mode = record["mode"]
        if mode not in ("fillet", "chamfer") or size <= TOL:
            raise ValueError("Enter a positive fillet radius or chamfer distance")
        cosine = dot(u, w)
        setback = (
            size
            if mode == "chamfer"
            else size * ((1 + cosine) / sine if cosine >= 0 else sine / (1 - cosine))
        )
        if setback <= TOL or setback + TOL >= min(dist(vertex, a), dist(vertex, b)):
            raise ValueError("Corner size must leave a positive length on each line")
        p, r = [tuple(vertex[i] + direction[i] * setback for i in (0, 1)) for direction in (u, w)]
        if mode == "chamfer":
            created = dict(type="line", x=p[0], y=p[1], x2=r[0], y2=r[1])
        else:
            center = tuple(vertex[j] + (u[j] + w[j]) * size / sine for j in (0, 1))
            x, y = difference(p, center)
            start = atan2(y, x)
            end = start + turn((x, y), difference(r, center))
            created = dict(type="arc", x=center[0], y=center[1], radius=size, start=start, end=end)
        construction = record.get("construction", False)
        out[i] = in_part(created, q, construction)
        if not construction:
            for key, index, point in zip(keys, (j, k), (p, r)):
                line = local_element(out[key - 1], q)
                suffix = "2" if index else ""
                line["x" + suffix], line["y" + suffix] = point
                out[key - 1] = in_part(line, q, False)
    return out


def members(elements, index, q):
    """A pattern is one dependent entry, keeping subsequent solver indices stable."""
    raw = elements[index]
    if raw["type"] != "pattern":
        return [raw]
    seed = raw.get("seed")
    if type(seed) is not int or not 1 <= seed <= index:
        raise ValueError("Choose an earlier element as the pattern seed")
    source = elements[seed - 1]
    if source["type"] in ("trace", "pattern", "sketch_point"):
        raise ValueError("Select an ordinary curve or profile as the seed")
    mode = raw.get("mode")
    if mode not in ("linear", "circular", "mirror"):
        raise ValueError("Choose a linear, circular or mirror pattern")
    result = modify(source, q, mode, **raw["options"])
    for member in result:
        member["construction"] = raw.get("construction", False)
    return result


def extra_edges(kind, v):
    if kind == "trace":
        shape = unpacked_shape(v.raw["brep"])
        if shape.Faces or not shape.Edges:
            raise ValueError("Expected a planar sketch trace")
        box = shape.optimalBoundingBox(False)
        if max(abs(box.ZMin), abs(box.ZMax)) > 1e-6:
            raise ValueError("The reference leaves the sketch plane")
        return shape.Edges
    points = list(v.points("points", 2))
    if kind == "sketch_conic":
        if len(points) != 3:
            raise ValueError("Enter three conic poles")
        a, b, c = points
        if (b - a).cross(c - a).Length <= TOL * max((c - a).Length, (b - a).Length):
            raise ValueError("Use distinct noncollinear conic poles")
    if not 2 <= len(points) <= 25 or any(
        dist(tuple(a), tuple(b)) <= TOL for a, b in zip(points, points[1:])
    ):
        raise ValueError("Use 2 to 25 consecutive distinct poles")
    curve = Part.BezierCurve()
    curve.setPoles(points)
    if kind == "sketch_conic":
        weight = v.number("weight", None)
        if weight <= 0:
            raise ValueError("Enter a positive conic weight")
        curve.setWeight(2, weight)
    return [curve.toShape()]
