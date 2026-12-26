"""Fiber traces for inspection only. Production geometry contains just the ply solids."""

from math import cos, sin, tau, degrees
from FreeCAD import Vector
import Part
from core.cad_values import center_of_mass
from core.frames import Frame
from modeling.sections import placed
from .layup import EPS


def _cylindrical(c):
    # Straight lines in developed coordinates (axial distance, perimeter),
    # lifted as exact generators, arcs or constant-pitch helices.
    axis, zero = Vector(*c["axis"]), Vector(*c["radial"])
    other = axis.cross(zero)
    a, r, u = c["angle"], c["radius"], c["sweep"]
    sign = c["handed"]
    dx, dy = cos(a), -sign * c["sign"] * sin(a)
    length, width = c["hi"] - c["lo"], u * r
    span = length * abs(dy) + width * abs(dx)
    for i in range(-3, 4):
        offset = i * span / 8
        x0, y0 = length / 2 - offset * dy, width / 2 + offset * dx
        low, high = -length - width, length + width
        for v, d, maxv in [(x0, dx, length), (y0, dy, width)]:
            if abs(d) > 1e-10:
                begin, end = sorted([-v / d, (maxv - v) / d])
                low, high = max(low, begin), min(high, end)
        if high - low <= EPS:
            continue
        if dx < 0:
            high, low = low, high
        delta = sign * dy * (high - low) / r
        rise = dx * (high - low)
        t = sign * (y0 + dy * low) / r
        if rise <= EPS and delta < 0:
            t += delta
            delta = -delta
        radial = zero * cos(t) + other * sin(t)
        origin = Vector(*c["origin"]) + axis * (c["lo"] + x0 + low * dx)
        if abs(delta) < 1e-8:
            yield Part.makeLine(origin + radial * r, origin + radial * r + axis * rise)
        else:
            basis = Frame(tuple(origin), tuple(radial), tuple(axis.cross(radial)), tuple(axis))
            if rise <= EPS:
                guide = Part.makeCircle(r, Vector(), Vector(0, 0, 1), 0, min(360, degrees(delta)))
            else:
                guide = Part.makeHelix(rise * tau / abs(delta), rise, r, 0, delta < 0)
            yield placed(guide, basis)


def _flat(row):
    face = row["top"]
    direction = Vector(*row["direction"])
    side = Vector(*row["normal"]).cross(direction)
    reach = face.optimalBoundingBox(False).DiagonalLength
    middle = center_of_mass(face)
    for i in range(-4, 5):
        c = middle + side * (i * reach / 10)
        yield from face.common(Part.makeLine(c - direction * reach, c + direction * reach)).Edges


def traces(row):
    lines = list(_cylindrical(row["cylinder"]) if "cylinder" in row else _flat(row))
    return Part.makeCompound(lines) if lines else None
