"""Exact tangent circular bends and parallel-transported conductor centerlines.

All computations use millimetres and radians. A waypoint is the theoretical
intersection of the adjacent straights. The bend trims both back by R tan(a/2).
"""

from dataclasses import dataclass
from math import atan2, dist, hypot, pi, sin, tan

from core.frames import ABS, ZERO, add, along, cross, dot, mul, rotate, sub, unit


OPS = ("tube_route", "harness_route")
STOCK = {
    "tube_route": {
        "6 × 1 mm": dict(diameter="6 mm", wall="1 mm"),
        "8 × 1 mm": dict(diameter="8 mm", wall="1 mm"),
        "12 × 1.5 mm": dict(diameter="12 mm", wall="1.5 mm"),
        "16 × 2 mm": dict(diameter="16 mm", wall="2 mm"),
        "22 × 2 mm": dict(diameter="22 mm", wall="2 mm"),
        "¼ × 0.035 in": dict(diameter="0.25 in", wall="0.035 in"),
    },
    "harness_route": {
        "Single 2 mm": dict(diameter="2 mm", conductors=1, spacing=0, jacket=0),
        "3 × 2 mm": dict(diameter="2 mm", conductors=3, spacing="0.25 mm", jacket="0.6 mm"),
        "4 × 2.5 mm": dict(diameter="2.5 mm", conductors=4, spacing="0.3 mm", jacket="0.7 mm"),
        "6 × 1.5 mm": dict(diameter="1.5 mm", conductors=6, spacing="0.2 mm", jacket="0.5 mm"),
    },
}


def settings(op, args):
    if op not in OPS or not isinstance(args, dict):
        raise ValueError("Select a mechanical or harness route")
    key = args.get("stock", "Custom")
    stock = STOCK[op]
    if key != "Custom" and key not in stock:
        raise ValueError("Choose an available stock size")
    default = stock["12 × 1.5 mm" if op == "tube_route" else "3 × 2 mm"]
    base = dict(
        frame="ABS",
        start_ref="",
        end_ref="",
        start=[0, 0, 0],
        end=["120 mm", "60 mm", 0],
        lead_in=0,
        lead_out=0,
        flip_start=False,
        flip_end=False,
        stock="Custom",
        radius="20 mm",
        minimum=0,
        start_fitting="None",
        end_fitting="None",
        fitting_length="8 mm",
        fitting_diameter=0,
        reserve=0,
        clocking=0,
        via=[],
        radii=[],
        point_refs=[],
    )
    return base | default | args | stock.get(key, {})


def example(op):
    return settings(op, dict(via=[["60 mm", 0, 0], ["60 mm", "60 mm", 0]]))


@dataclass(frozen=True)
class Span:
    start: tuple
    end: tuple
    tangent: tuple
    middle: tuple = ()
    axis: tuple = ()
    angle: float = 0
    radius: float = 0

    @property
    def length(self):
        return self.radius * self.angle if self.angle else dist(self.start, self.end)

    def offset(self, v):
        start = add(self.start, v)
        if not self.angle:
            return Span(start, add(self.end, v), self.tangent), v
        new = rotate(v, self.axis, self.angle)
        mid = add(self.middle, rotate(v, self.axis, self.angle / 2))
        radius = self.radius - dot(cross(self.axis, self.tangent), v)
        return Span(
            start, add(self.end, new), self.tangent, mid, self.axis, self.angle, radius
        ), new


def _parallel(spans, offset):
    path = []
    for span in spans:
        part, offset = span.offset(offset)
        path.append(part)
    return tuple(path)


def _bends(points, radii):
    directions = []
    for i, (a, b) in enumerate(zip(points, points[1:]), 1):
        if dist(a, b) < 1e-6:
            raise ValueError(f"Route points {i} and {i + 1} coincide")
        directions.append(unit(sub(b, a)))
    spans = []
    start = points[0]
    for i, (u, v) in enumerate(zip(directions, directions[1:]), 1):
        corner = points[i]
        axis = cross(u, v)
        turn = atan2(hypot(*axis), dot(u, v))
        if turn < 1e-9:
            continue
        if pi - turn < 1e-7:
            raise ValueError(f"Route reverses at point {i + 1}. Add two corners for a return")
        axis = unit(axis)
        radius = radii[i - 1]
        offset = radius * tan(turn / 2)
        first = add(corner, mul(u, -offset))
        last = add(corner, mul(v, offset))
        if dot(sub(first, start), u) < 1e-6 or dot(sub(points[i + 1], last), v) < 1e-6:
            raise ValueError(f"Bend at point {i + 1} needs longer straights or a smaller radius")
        center = add(first, mul(cross(axis, u), radius))
        mid = add(center, rotate(sub(first, center), axis, turn / 2))
        spans.extend((Span(start, first, u), Span(first, last, u, mid, axis, turn, radius)))
        start = last
    spans.append(Span(start, points[-1], directions[-1]))
    return tuple(spans)


@dataclass(frozen=True)
class Route:
    op: str
    stock: str
    frame: object
    path: tuple
    lanes: tuple
    diameter: float
    bore: float
    outside: float
    jacket: float
    reserve: float
    minimum: float
    fittings: tuple
    fitting_length: float
    fitting_diameter: float

    @property
    def length(self):
        return sum(span.length for span in self.path)

    @property
    def cuts(self):
        return tuple(sum(span.length for span in path) + self.reserve for path in self.lanes)

    @property
    def bends(self):
        return tuple(span for span in self.path if span.angle)

    @property
    def tightest(self):
        return min(
            (span.radius for path in self.lanes for span in path if span.angle), default=None
        )


def solve(op, args, q, frames):
    a = settings(op, args)
    frame = frames.get(a["frame"], ABS if a["frame"] == "ABS" else None)
    if frame is None:
        raise ValueError("Select an available route coordinate system")

    def read(form):
        return q.read(form, "length")

    def size(key, strict=False):
        value = read(a[key])
        if value < 0 or strict and value < 1e-6:
            raise ValueError("Enter a valid " + key.replace("_", " "))
        return value

    def point(value):
        if isinstance(value, str):
            if value not in frames:
                raise ValueError("A route point or port is missing. Reselect its reference")
            return frames[value].o
        if not isinstance(value, (list, tuple)) or len(value) != 3:
            raise ValueError("Each route point needs X, Y and Z")
        return frame.point(tuple(read(n) for n in value))

    via = a["via"]
    if not isinstance(via, (list, tuple)) or len(via) > 100:
        raise ValueError("Use up to 100 routing points")
    if [x for x in via if isinstance(x, str)] != a["point_refs"]:
        raise ValueError("Restore the selected waypoint references")
    if a["radii"] and len(a["radii"]) != len(via):
        raise ValueError("Provide one optional bend radius for each waypoint")
    radius = size("radius", True)
    minimum = size("minimum")
    radii = [read(value) if value not in (None, "") else radius for value in a["radii"]] or [
        radius
    ] * len(via)
    points = list(map(point, via))
    for side, lead in (("start", "lead_in"), ("end", "lead_out")):
        ref = a[side + "_ref"]
        port = point(ref or a[side])
        straight = size(lead)
        if straight:
            direction = frames[ref].z if ref else frame.z
            along_z = add(port, mul(direction, -straight if a["flip_" + side] else straight))
            if side == "start":
                points.insert(0, along_z)
                radii.insert(0, radius)
            else:
                points.append(along_z)
                radii.append(radius)
        if side == "start":
            points.insert(0, port)
        else:
            points.append(port)
    diameter = size("diameter", True)
    jacket = bore = reserve = ring = 0
    count = 1
    if op == "tube_route":
        bore = diameter - 2 * size("wall", True)
        if bore < 1e-6:
            raise ValueError("Wall thickness must be less than half the outside diameter")
    else:
        n = q.read(a["conductors"], None)
        if not n.is_integer() or not 1 <= n <= 12:
            raise ValueError("Choose a whole wire count from 1 to 12")
        count = int(n)
        spacing = size("spacing")
        jacket = size("jacket")
        reserve = size("reserve")
        if count > 1:
            ring = (diameter + spacing) / (2 * sin(pi / count))
    outside = 2 * ring + diameter + 2 * jacket
    if any(r <= outside / 2 + 1e-6 for r in radii):
        raise ValueError("Bend radius must exceed half the overall diameter")
    path = _bends(points, radii)
    normal = path[0].tangent
    first = frames.get(a["start_ref"], frame)
    x = sub(first.x, mul(normal, dot(first.x, normal)))
    x = unit(x) if hypot(*x) > 1e-7 else along(ZERO, normal).x
    clocking = q.read(a["clocking"], "angle") if op == "harness_route" else 0
    lanes = tuple(
        _parallel(path, rotate(mul(x, ring), normal, clocking + 2 * pi * i / count))
        for i in range(count)
    )
    fittings = (a["start_fitting"], a["end_fitting"])
    allowed = ("None", "Sleeve", "Flange") if op == "tube_route" else ("None", "Sleeve", "Boot")
    if any(f not in allowed for f in fittings):
        raise ValueError("Choose compatible end fittings")
    length = outer = 0
    if any(f != "None" for f in fittings):
        length = size("fitting_length", True)
        outer = size("fitting_diameter") or outside * 1.7
        if outer <= outside + 1e-5:
            raise ValueError("Fitting diameter must exceed the stock diameter")
        if any(
            f != "None" and length > span.length + 1e-7
            for f, span in zip(fittings, (path[0], path[-1]))
        ) or (
            len(path) == 1 and sum(f != "None" for f in fittings) * length > path[0].length + 1e-7
        ):
            raise ValueError("Provide enough straight stock for the end fittings")
    route = Route(
        op,
        a["stock"],
        frame,
        path,
        lanes,
        diameter,
        bore,
        outside,
        jacket,
        reserve,
        minimum,
        fittings,
        length,
        outer,
    )
    if route.tightest is not None and route.tightest + 1e-7 < minimum:
        raise ValueError(
            f"Tightest bend {route.tightest:.6g} mm is below the {minimum:.6g} mm minimum"
        )
    return route
