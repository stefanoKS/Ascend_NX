"""One exact local substrate plus separate component envelopes and keep-out guides."""

from math import degrees, hypot, isclose, pi

import Part
from FreeCAD import Vector

from core.frames import ABS, children
from core.rigid import inverse
from detailing.solids import solid, volume
from modeling.sections import Inputs, placed, TOL

from .fields import DEFAULTS, ROWS, LIMITS, OWNERS
from .profile import contour, outline, rectangle, Z
from .review import _key


def identifier(text):
    if (
        not isinstance(text, str)
        or not text.strip()
        or len(text) > 128
        or '"' in text
        or not text.isprintable()
    ):
        raise ValueError("Enter a short printable board or package name without quotes")
    return text.strip()


def pick(text, options):
    value = identifier(text).upper()
    if value not in options:
        raise ValueError("Choose " + ", ".join(options))
    return value


def records(raw, key, q):
    entries = raw[key]
    if not isinstance(entries, list) or len(entries) > LIMITS[key]:
        raise ValueError(f"Use up to {LIMITS[key]} {key}")
    for i, item in enumerate(entries, 1):
        if not isinstance(item, dict):
            raise ValueError("Enter valid " + key)
        yield i, Inputs({**ROWS[key], **item}, q)


def substrate(v, base, shapes):
    mode = v.raw["mode"]
    if mode == "Rectangle":
        return rectangle(v.positive("length"), v.positive("width"))
    if mode == "Outline":
        return contour(v.raw["outline"])
    if mode != "Sketch" or v.raw["section"] not in shapes:
        raise ValueError("Choose a rectangle, imported outline or closed sketch")
    source = placed(shapes[v.raw["section"]].copy(), inverse(base))
    if source.Faces or not source.Edges:
        raise ValueError("Choose sketch curves for the outline")
    wires = source.makeWires("Board")
    bounds = wires.optimalBoundingBox(False, False)
    if (
        not wires.Wires
        or len(wires.Edges) != len(source.Edges)
        or not all(w.isClosed() for w in wires.Wires)
        or abs(bounds.ZMin) > 1e-6
        or abs(bounds.ZMax) > 1e-6
    ):
        raise ValueError("Choose closed sketch loops lying on the board plane")
    result = Part.makeFace(wires.Wires, "Part::FaceMakerBullseye")
    result.check(True)
    if len(result.Faces) != 1:
        raise ValueError("The sketch must define one board")
    return contour(outline(result.Faces[0]))


def drill(face, raw, q, thickness):
    holes = []
    tools = []
    area = face.Area
    boundary = Part.makeCompound(face.Wires)
    for i, v in records(raw, "holes", q):
        x, y, d = v.number("x"), v.number("y"), v.positive("diameter")
        data = v.raw
        plating = pick(data["plating"], ("NPTH", "PTH"))
        use = identifier(data["use"])
        if boundary.distToShape(Part.Vertex(x, y, 0))[0] <= d / 2 + TOL or any(
            hypot(x - h["x"], y - h["y"]) <= (d + h["diameter"]) / 2 + TOL for h in holes
        ):
            raise ValueError(f"Hole {i} touches or crosses a board edge, cutout or hole")
        holes.append(
            dict(
                x=x,
                y=y,
                diameter=d,
                plating=plating,
                use=use,
                ref=identifier(data["ref"]),
                owner=pick(data["owner"], OWNERS),
            )
        )
        tools.append(Part.makeCylinder(d / 2, thickness, Vector(x, y, 0)))
        area -= pi * d * d / 4
    board = solid(face.extrude(Z * thickness))
    if tools:
        try:
            board = solid(board.cut(tuple(tools)))
            board.check(True)
            volume(board, area * thickness)
        except (Part.OCCError, ValueError) as exc:
            raise ValueError(
                "Drilled holes must lie inside the board without crossing a cutout or each other"
            ) from exc
    return board, holes


def region(v, component):
    data = v.raw
    if data.get("outline"):
        face = contour(data["outline"])
        if len(face.Wires) != 1:
            raise ValueError("Use one simple package or placement keep-out boundary")
    else:
        face = rectangle(v.positive("length"), v.positive("width"), True)
    side = pick(data["side"], ("TOP", "BOTTOM") if component else ("TOP", "BOTTOM", "BOTH"))
    x, y, r = v.number("x"), v.number("y"), degrees(v.number("angle", "angle"))
    original = outline(face)
    # IDF 3.0 bottom placement flips about the package's own Y then rotates
    # counter-clockwise in the flipped component coordinate system.
    if component and side == "BOTTOM":
        face.rotate(Vector(), Vector(0, 1, 0), 180)
        r = -r
    if r:
        face.rotate(Vector(), Z, r)
    face.translate(Vector(x, y, 0))
    return face, side, original


def keepouts(raw, q, thickness):
    guides = []
    regions = []
    origins = []
    for i, v in records(raw, "keepouts", q):
        face, side, _ = region(v, False)
        height = v.number("height")
        if height < 0:
            raise ValueError("Keep-out height must be zero or positive")
        record = dict(
            side=side, height=height, owner=pick(v.raw["owner"], OWNERS), outline=outline(face)
        )
        regions.append((face, record))
        origins.append(dict(side=side, x=v.number("x"), y=v.number("y")))
        for sign in [1, -1] if side == "BOTH" else [1] if side == "TOP" else [-1]:
            start = thickness if sign == 1 else 0
            guides.append(face.OuterWire.translated(Z * start))
            if height > TOL:
                guides.append(face.OuterWire.translated(Z * (start + height * sign)))
    return guides, regions, origins


def _intersect(a, b):
    return sum(f.Area for f in a.common(b).Faces) > 1e-8


def packages(face, raw, q, thickness, regions):
    names = set()
    parts = {}
    public = []
    previous = []
    solids = []
    issues = []
    margin = q.read(raw["clearance"], "length")
    if margin < 0:
        raise ValueError("Use a nonnegative component clearance")
    for i, v in records(raw, "components", q):
        data = v.raw
        ref = identifier(data["ref"])
        if ref.upper() in names or ref.upper() in ("NOREFDES", "BOARD", "PANEL"):
            raise ValueError(f"Use a unique electrical reference designator for component {i}")
        names.add(ref.upper())
        key = identifier(data["package"]), identifier(data["part"])
        height, offset = v.positive("height"), v.number("offset")
        if offset < 0:
            raise ValueError(f"{ref} · Use a nonnegative mounting offset")
        footprint, side, original = region(v, True)
        properties = data.get("properties", [])
        if (
            not isinstance(properties, list)
            or len(properties) > 128
            or any(not isinstance(row, list) or len(row) != 2 for row in properties)
        ):
            raise ValueError("Use a list of two-column package properties")
        properties = [[identifier(k), identifier(value)] for k, value in properties]
        profile = _key(dict(height=height, outline=original, properties=properties))
        if parts.setdefault(key, profile) != profile:
            raise ValueError(
                f"{ref} · Use one envelope and height for each package and part number"
            )
        record = dict(
            ref=ref,
            package=key[0],
            part=key[1],
            side=side,
            x=v.number("x"),
            y=v.number("y"),
            angle=degrees(v.number("angle", "angle")),
            height=height,
            offset=offset,
            status=pick(data["status"], ("PLACED", "MCAD", "ECAD")),
            outline=original,
            properties=properties,
        )
        public.append(record)
        sign = 1 if side == "TOP" else -1
        base = thickness + offset if sign > 0 else -offset
        body = solid(footprint.extrude(Z * (height * sign))).translated(Z * base)
        solids.append(body)
        if not isclose(footprint.common(face).Area, footprint.Area, rel_tol=1e-8, abs_tol=1e-6):
            issues.append(f"{ref} crosses the board outline or a cutout")
        for j, (area, zone) in enumerate(regions, 1):
            if (
                zone["side"] in (side, "BOTH")
                and height + offset > zone["height"] + TOL
                and _intersect(area, footprint)
            ):
                issues.append(f"{ref} exceeds keep-out {j} on {side}")
        box = body.optimalBoundingBox(False, False)
        for other, other_box, other_id in previous:
            if any(
                getattr(box, ax + "Max") + margin < getattr(other_box, ax + "Min") - TOL
                or getattr(other_box, ax + "Max") + margin < getattr(box, ax + "Min") - TOL
                for ax in "XYZ"
            ):
                continue
            if sum(s.Volume for s in body.common(other).Solids) > 1e-7:
                issues.append(f"{ref} overlaps {other_id}")
            elif margin and body.distToShape(other)[0] + TOL < margin:
                issues.append(f"{ref} and {other_id} violate component clearance")
        previous.append((body, box, ref))
    return solids, public, issues


def build(op, args, q, frames, shapes):
    if op != "pcb_layout" or not isinstance(args, dict):
        raise ValueError("Choose a PCB layout")
    raw = {**DEFAULTS, **args}
    v = Inputs(raw, q)
    refs = {"ABS": ABS, **{"ABS." + k: f for k, f in children(ABS).items()}, **frames}
    try:
        base = refs.get(raw["plane"])
        if base is None:
            raise ValueError("Choose a planar board support")
        f = base.offset(
            tuple(v.number(k) for k in ("x", "y", "offset")), (0, 0, v.number("angle", "angle"))
        )
        face = substrate(v, base, shapes)
        size = face.optimalBoundingBox(False, False)
        t = v.positive("thickness")
        board, holes = drill(face, raw, q, t)
        guides, regions, origins = keepouts(raw, q, t)
        shapes, components, issues = packages(face, raw, q, t, regions)
        valid_refs = {"BOARD", "NOREFDES", *(c["ref"] for c in components)}
        for i, hole in enumerate(holes, 1):
            if hole["ref"] not in valid_refs:
                raise ValueError(f"Hole {i} · Choose BOARD, NOREFDES or a placed reference")
        if v.flag("strict") and issues:
            raise ValueError(" · ".join(issues[:3]))
        layout = dict(
            owner=pick(raw["owner"], OWNERS),
            outline=outline(face),
            thickness=t,
            components=components,
            holes=holes,
            keepouts=[r for _, r in regions],
        )
        dimensions = {"thickness": ((size.XMin, size.YMin, 0), (size.XMin, size.YMin, t))}
        if raw["mode"] == "Rectangle":
            dimensions.update(
                length=((0, 0, t), (size.XMax, 0, t)), width=((0, 0, t), (0, size.YMax, t))
            )
        dimensions = {k: tuple(f.point(p) for p in pair) for k, pair in dimensions.items()}
        report = dict(
            layout=layout,
            issues=issues,
            dimensions=dimensions,
            frame=f,
            keepout_positions=origins,
            board_volume=board.Volume,
            size=(size.XLength, size.YLength, t),
        )
        result = Part.makeCompound([board, *shapes]) if shapes else board
        return placed(result, f), report, placed(Part.makeCompound(guides), f) if guides else None
    except (
        Part.OCCError,
        RuntimeError,
        ArithmeticError,
        TypeError,
        KeyError,
        IndexError,
        AttributeError,
    ) as exc:
        raise ValueError("Check the board loops, drilling and package dimensions") from exc
