"""Normal punches and idealized constant-gauge press profiles in panel coordinates."""

from math import atan, cos, sin, hypot, degrees
from FreeCAD import Vector
import Part

from modeling.sections import TOL


def detail_spec(op, args, v):
    d = dict(panel=args["panel"], x=v.number("x"), y=v.number("y"), form=op == "sheet_form")
    if d["form"]:
        if args["style"] not in ("Bead", "Dimple", "Louver"):
            raise ValueError("Choose a bead, dimple or louver")
        d.update(
            kind=args["style"],
            width=v.positive("width"),
            length=v.positive("length") if args["style"] != "Dimple" else 0,
            reverse=v.flag("reverse"),
            depth=v.positive("depth"),
        )
    elif args["kind"] == "Circle":
        d.update(kind="Circle", width=v.positive("diameter"))
    elif args["kind"] in ("Rectangle", "Slot"):
        d.update(kind=args["kind"], width=v.positive("width"), length=v.positive("height"))
    else:
        raise ValueError("Choose a circle, rectangle or round-ended slot")
    d.update(rotation=v.number("rotation", "angle"), clearance=v.number("clearance"))
    if d["clearance"] < 0:
        raise ValueError("Choose nonnegative edge clearance")
    rows = v.count("rows", 1, 12)
    cols = v.count("columns", 1, 12)
    if rows * cols > 48:
        raise ValueError("Use at most 48 positions per detail pattern")
    dx = v.positive("pitch_x") if cols > 1 else 0
    dy = v.positive("pitch_y") if rows > 1 else 0
    return tuple(
        dict(d, x=d["x"] + i * dx, y=d["y"] + j * dy) for j in range(rows) for i in range(cols)
    )


def _punch(kind, width, length, t, gap):
    if kind in ("Rectangle", "Louver"):
        a, b = (width, length) if kind == "Rectangle" else (length, width)
        return Part.makeBox(
            a + 2 * gap, b + 2 * gap, 3 * t, Vector(-a / 2 - gap, -b / 2 - gap, -1.5 * t)
        )
    radius = width / 2 + gap
    if kind in ("Bead", "Slot"):
        center = (length - width) / 2
        if center < TOL:
            raise ValueError("A slot or bead must be longer than its width")
        caps = [Part.makeCylinder(radius, 3 * t, Vector(x, 0, -1.5 * t)) for x in (-center, center)]
        web = Part.makeBox(2 * center, 2 * radius, 3 * t, Vector(-center, -radius, -1.5 * t))
        return web.fuse(caps).removeSplitter()
    return Part.makeCylinder(radius, 3 * t, Vector(0, 0, -1.5 * t))


def _face(points):
    return Part.Face(Part.makePolygon(points + points[:1]))


def _press(kind, width, length, h, t):
    # Equal offsets of the sloping meridian keep the wall gauge constant.
    radius = width / 2
    root = radius - t
    crown = root / 2
    shift = t / 2 * h / (hypot(h, root - crown) + root - crown)
    if crown <= shift + TOL or width <= 4 * t:
        raise ValueError("Increase the form width for the selected thickness")

    def profile(sign):
        z = sign * t / 2
        return [(radius, z), (root + sign * shift, z), (crown + sign * shift, h + z), (0, h + z)]

    top, bottom = profile(1), profile(-1)
    cap = _face([Vector(r, 0, z) for r, z in top + bottom[::-1]])
    if kind == "Dimple":
        return cap.revolve(Vector(), Vector(0, 0, 1), 360)
    span = (length - width) / 2
    if span <= TOL:
        raise ValueError("Use a bead length larger than its width")
    ends = []
    for sign in (1, -1):
        p = cap.rotated(Vector(), Vector(0, 0, 1), -90 * sign)
        ends.append(p.revolve(Vector(), Vector(0, 0, 1), 180).translated(Vector(sign * span, 0, 0)))

    def rail(points):
        return points[:-1] + [(-r, z) for r, z in points[-2::-1]]

    section = rail(top) + rail(bottom)[::-1]
    mid = _face([Vector(-span, y, z) for y, z in section]).extrude(Vector(2 * span, 0, 0))
    return mid.fuse(ends).removeSplitter()


def _louver(width, length, height, t):
    if width <= 3 * t or length <= 5 * t:
        raise ValueError("Increase the louver width and length for this gauge")
    start = -length / 2
    pivot = start + 2 * t
    end = length / 2 - t
    angle = atan(height / (end - pivot))
    if angle > 1.2:
        raise ValueError("Reduce the louver height or increase its length")

    def side(sign):
        h = sign * t / 2
        return [
            (start, h),
            (pivot - h * sin(angle) / (1 + cos(angle)), h),
            (end - h * sin(angle), height + h * cos(angle)),
        ]

    profile = side(1) + side(-1)[::-1]
    span = width - t / 2
    return _face([Vector(x, -span / 2, z) for x, z in profile]).extrude(Vector(0, span, 0))


def apply_detail(local, d, t, flat):
    kind = d["kind"]
    width = d["width"]
    length = d.get("length", 0)
    delta = Vector(d["x"], d["y"], 0)
    gap = max(d["clearance"], t if d["form"] else max(1e-5, t * 0.01))

    def locate(shape):
        if d["rotation"]:
            shape = shape.rotated(Vector(), Vector(0, 0, 1), degrees(d["rotation"]))
        return shape.translated(delta)

    boundary = locate(_punch(kind, width, length, t, gap))
    expected = boundary.Volume / 3
    if abs(local.common(boundary).Volume - expected) > max(1e-7, expected * 1e-7):
        raise ValueError("The cut or forming die touches a panel edge, bend or another detail")
    if flat and d["form"]:
        return local
    tool = locate(_punch(kind, width, length, t, 0))
    body = local.cut(tool)
    if d["form"]:
        die = (
            _louver(width, length, d["depth"], t)
            if kind == "Louver"
            else _press(kind, width, length, d["depth"], t)
        )
        if d["reverse"]:
            die = die.mirror(Vector(), Vector(0, 0, 1))
        body = body.fuse(locate(die)).removeSplitter()
    elif abs(body.Volume - local.Volume + tool.Volume / 3) > max(1e-7, tool.Volume * 1e-7):
        raise ValueError("The normal cut could not preserve the surrounding stock")
    if not body.isValid() or len(body.Solids) != 1:
        raise ValueError("The detail would split or detach from the sheet")
    return body.Solids[0]
