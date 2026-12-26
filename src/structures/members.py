"""Analytic straight members. Stock axes are +Z along each path segment."""

from math import atan2, cos, degrees, dist, hypot, radians, sin

import Part
from FreeCAD import Vector
from core.frames import Frame, add, cross, mul, sub, unit
from core.geometry_datums import edge_by_token
from modeling.sections import TOL, placed
from .fields import ANCHORS, SECTIONS
from .geometry import combine, disjoint, only_solid, oriented_cut, positive_or_zero


def _rectangle(w, h):
    a, b = w / 2, h / 2
    return Part.makePolygon(
        [Vector(x, y) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b), (-a, -b))]
    )


def _section(v):
    kind = v.raw["section_type"]
    sizes = {k: v.positive(k) for k in SECTIONS[kind]}
    t, f = sizes.get("wall", 0), sizes.get("flange", 0)
    if "diameter" in sizes:
        w = h = sizes["diameter"]
    else:
        w, h = sizes["width"], sizes["height"]
    if max(w, h) > 1e6:
        raise ValueError("Stock dimensions must be within 1 km")
    if kind in ("Round tube", "Box tube") and min(w, h) - 2 * t <= TOL:
        raise ValueError("The wall must leave a hollow core")
    if kind in ("I beam", "Channel") and (w - t <= TOL or h - 2 * f <= TOL):
        raise ValueError("Allow room for the web and both flanges")
    if kind == "T bar" and (w - t <= TOL or h - f <= TOL):
        raise ValueError("Allow room for the stem and flange")
    if kind == "Angle" and min(w, h) - t <= TOL:
        raise ValueError("Both legs must extend beyond the angle wall")
    if "diameter" in sizes:
        wires = [Part.Wire(Part.makeCircle(w / 2))]
        if t:
            wires.append(Part.Wire(Part.makeCircle(w / 2 - t)))
    elif kind in ("Box tube", "Flat bar"):
        wires = [_rectangle(w, h)]
        if t:
            wires.append(_rectangle(w - 2 * t, h - 2 * t))
    else:
        if kind == "Angle":
            xy = [(0, 0), (w, 0), (w, t), (t, t), (t, h), (0, h)]
        elif kind == "T bar":
            x = (w - t) / 2
            xy = [
                (x, 0),
                (x + t, 0),
                (x + t, h - f),
                (w, h - f),
                (w, h),
                (0, h),
                (0, h - f),
                (x, h - f),
            ]
        else:
            x = 0 if kind == "Channel" else (w - t) / 2
            xy = [(0, 0), (w, 0), (w, f), (x + t, f), (x + t, h - f), (w, h - f), (w, h), (0, h)]
            if x:
                xy.extend([(0, h - f), (x, h - f), (x, f), (0, f)])
        wires = [Part.makePolygon([Vector(a - w / 2, b - h / 2) for a, b in xy + [xy[0]]])]
    stock = Part.makeFace(wires, "Part::FaceMakerBullseye")
    ax, ay = ANCHORS[v.raw["anchor"]]
    stock.translate(Vector(v.number("offset_x") - w * ax / 2, v.number("offset_y") - h * ay / 2))
    return stock, sizes


def _path(v, source, frame):
    seed = v.raw["edge_seed"]
    if source is None:
        if seed:
            raise ValueError("Select an edge source")
        if len(v.raw["points"]) > 65:
            raise ValueError("Use up to 64 straight segments per feature")
        points = [frame.point(tuple(p)) for p in v.points("points", 3)]
        closed = v.flag("closed")
        if len(points) > 1 and dist(points[0], points[-1]) <= TOL:
            closed = True
            points.pop()
    elif seed:
        edge = edge_by_token(source, seed)
        if not isinstance(edge.Curve, Part.Line):
            raise ValueError("Pick one straight edge")
        points = [tuple(edge.firstVertex(True).Point), tuple(edge.lastVertex(True).Point)]
        closed = False
    else:
        if source.Faces:
            raise ValueError("Pick a straight edge on the body")
        edges = source.Edges
        if not 1 <= len(edges) <= 64 or any(not isinstance(e.Curve, Part.Line) for e in edges):
            raise ValueError("Choose a path of 1–64 straight segments")
        if len(source.Wires) == 1 and len(source.Wires[0].Edges) == len(edges):
            wire = source.Wires[0]
        else:
            chains = Part.sortEdges(edges)
            if len(chains) != 1 or len(chains[0]) != len(edges):
                raise ValueError("The path must be one connected, unbranched chain")
            wire = Part.Wire(chains[0])
        points = [tuple(vertex.Point) for vertex in wire.OrderedVertexes]
        closed = wire.isClosed()
        if len(points) != len(edges) + (0 if closed else 1):
            raise ValueError("Select one simple chain without branches")
    if len(points) < (3 if closed else 2) or len(points) > 64 + (not closed):
        raise ValueError("Use 2–65 points or 3–64 for a closed path")
    if any(dist(p, b) <= TOL for i, p in enumerate(points) for b in points[:i]):
        raise ValueError("The path contains repeated or coincident points")
    if v.flag("reverse"):
        points.reverse()
    if closed:
        points.append(points[0])
    return points, closed


def _orientation(v, base, p, z):
    up = v.raw["up"]
    reference = base.z if up == "Auto" else getattr(base, up.lower())
    if up == "Auto" and hypot(*cross(reference, z)) < 1e-7:
        reference = base.y
    x = unit(cross(reference, z), "Section up and member axis")
    return Frame(p, x, cross(z, x), z).offset((0, 0, 0), (0, 0, v.number("roll", "angle")))


def _cut(v, frame, direction, side, length, gap):
    """Return station on the reference axis and the forward-facing local normal."""
    sign = 1 if side == "start" else -1
    station = 0 if side == "start" else length
    if direction is None:
        angle = v.number(side + "_angle", "angle")
        spin = v.number(side + "_rotation", "angle")
        if abs(angle) >= radians(85):
            raise ValueError("End angles must be within ±85° from square")
        normal = sin(angle) * cos(spin), sin(angle) * sin(spin), cos(angle)
        station += sign * v.number(side + "_trim")
    else:
        n = unit(add(frame.z, direction), "Miter bisector")
        normal = frame.local_vector(n)
        if normal[2] <= cos(radians(85)):
            raise ValueError("Miter angle exceeds the 85° end limit")
        station += sign * gap / (2 * normal[2])
    return station, normal


def _cut_station(cut, x, y):
    station, (a, b, c) = cut
    return station - (x * a + y * b) / c


def _cut_angle(cut):
    a, b, c = cut[1]
    return degrees(atan2(hypot(a, b), c))


def _piece(stock, frame, start, end):
    box = stock.optimalBoundingBox(False, False)
    corners = [(x, y) for x in (box.XMin, box.XMax) for y in (box.YMin, box.YMax)]
    limits = [(_cut_station(start, x, y), _cut_station(end, x, y)) for x, y in corners]
    if any(b - a <= TOL for a, b in limits):
        raise ValueError("End cuts cross the section. Reduce trim or gap, or use a longer span")
    lo = min(a for a, b in limits)
    hi = max(b for a, b in limits)
    if abs(lo) > 1e7 or abs(hi) > 1e7:
        raise ValueError("Member length or trim exceeds 10 km")
    clips = []
    for (station, (a, b, c)), sign in ((start, 1), (end, -1)):
        if hypot(a, b) > 1e-10:
            if sign > 0:
                lo -= 1
            else:
                hi += 1
            clips.append((station, mul((a, b, c), sign)))
    section = stock.copy()
    section.translate(Vector(0, 0, lo))
    solid = section.extrude(Vector(0, 0, hi - lo))
    for station, inward in clips:
        solid = oriented_cut(solid, (0, 0, station), inward)
    solid = only_solid(solid, "Member")
    row = dict(
        frame=frame,
        length=solid.optimalBoundingBox(False, False).ZLength,
        axis_length=end[0] - start[0],
        start=_cut_angle(start),
        end=_cut_angle(end),
        volume=solid.Volume,
    )
    return placed(solid, frame), row


def member(v, source, frame):
    points, closed = _path(v, source, frame)
    if closed and any(
        v.number(k + "_trim") or v.number(k + "_angle", "angle") for k in ("start", "end")
    ):
        raise ValueError("A closed path has miters only. Clear the open end trims and angles")
    gap = positive_or_zero(v, "joint_gap")
    stock, sizes = _section(v)
    axes = [unit(sub(b, a), "Member axis") for a, b in zip(points, points[1:])]
    pieces = []
    rows = []
    for i, z in enumerate(axes):
        local = _orientation(v, frame, points[i], z)
        length = dist(points[i], points[i + 1])
        prior = axes[i - 1] if i or closed else None
        following = axes[(i + 1) % len(axes)] if i < len(axes) - 1 or closed else None
        start = _cut(v, local, prior, "start", length, gap)
        end = _cut(v, local, following, "end", length, gap)
        piece, row = _piece(stock, local, start, end)
        for j, previous in enumerate(pieces):
            # Adjacent pieces lie in opposite half spaces of the common miter.
            if j == i - 1 or (closed and i == len(axes) - 1 and j == 0):
                if previous.distToShape(piece)[0] > gap + 1e-5:
                    raise ValueError(
                        f"Members {j + 1} and {i + 1} miss at the miter. Adjust the roll, anchor or section up"
                    )
                continue
            if not disjoint(previous, piece):
                raise ValueError(
                    f"Members {j + 1} and {i + 1} intersect. Revise the path or section"
                )
        rows.append(row)
        pieces.append(piece)
    metadata = {}
    for key in ("mark", "grade"):
        text = v.raw[key]
        if not isinstance(text, str) or len(text) > 80 or (text and not text.isprintable()):
            raise ValueError(f"Enter up to 80 printable characters for {key}")
        metadata[key] = text.strip()
    return combine(pieces), dict(
        kind="member",
        section=v.raw["section_type"],
        sizes=sizes,
        area=stock.Area,
        rows=rows,
        closed=closed,
        **metadata,
    )
