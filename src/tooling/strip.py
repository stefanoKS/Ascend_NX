"""Exact prismatic blanks, indexed stock, and two through-profile tool stations."""

from math import degrees, isclose

from FreeCAD import Vector
import Part

from core.cad_values import center_of_mass, location
from detailing.solids import solid, volume
from modeling.sections import TOL
from .fields import STRIP_OUTPUTS, DIE_OUTPUTS

Z = Vector(0, 0, 1)


def _profile(source, v):
    """Take one planar region or prove a solid is a constant prismatic blank."""
    if source.Solids:
        body = solid(source.removeSplitter())
        box = body.optimalBoundingBox(False, False)
        base = [
            f
            for f in body.Faces
            if isinstance(f.Surface, Part.Plane)
            and f.normalAt(0, 0).z < -1 + TOL
            and abs(center_of_mass(f).z - box.ZMin) < TOL
        ]
        if len(base) != 1 or box.ZLength <= TOL:
            raise ValueError(
                "Choose a single flat blank with its broad face parallel to the feed plane"
            )
        face = base[0]
        thickness = box.ZLength
        prism = face.extrude(Z * thickness)
        if not (
            isclose(prism.Volume, body.Volume, rel_tol=1e-8, abs_tol=1e-6)
            and isclose(prism.common(body).Volume, body.Volume, rel_tol=1e-8, abs_tol=1e-6)
        ):
            raise ValueError(
                "Use a flat pattern. The solid has a bend, recess or changing cross-section."
            )
        return face, thickness
    if not source.Faces:
        wires = source.makeWires("Strip")
        if (
            not wires.Wires
            or len(wires.Edges) != len(source.Edges)
            or not all(w.isClosed() for w in wires.Wires)
        ):
            raise ValueError("Close every loop in the blank sketch")
        source = Part.makeFace(wires.Wires, "Part::FaceMakerBullseye")
    if len(source.Faces) != 1 or len(source.Edges) != len(source.Faces[0].Edges):
        raise ValueError("Choose one planar blank with optional inner loops")
    face = source.Faces[0]
    face.check(True)
    if (
        not isinstance(face.Surface, Part.Plane)
        or abs(face.normalAt(0, 0).z) < 1 - TOL
        or face.optimalBoundingBox(False, False).ZLength > TOL
    ):
        raise ValueError("Choose a planar blank parallel to the feed plane")
    return face, v.positive("thickness")


def _sections(face):
    outer = face.OuterWire
    holes = [Part.Face(w) for w in face.Wires if not w.isSame(outer)]
    full = Part.Face(outer)
    if not isclose(full.Area - sum(f.Area for f in holes), face.Area, rel_tol=1e-8, abs_tol=1e-6):
        raise ValueError("The blank boundary contains nested or intersecting islands")
    return full, holes


def _change_profile(face, amount):
    if not amount:
        return face
    try:
        # A through-hole drilled from above can carry a circle whose natural
        # axis points down. Set its radius explicitly to avoid offset reversal.
        if len(face.Edges) == 1 and isinstance(face.Edges[0].Curve, Part.Circle):
            circle = face.Edges[0].Curve
            radius = circle.Radius + amount
            if radius <= TOL:
                raise ValueError("Collapsed circular insert")
            return Part.Face(Part.Wire([Part.makeCircle(radius, location(circle))]))
        shifted = face.OuterWire.makeOffset2D(amount, join=2)
        if len(shifted.Wires) != 1 or not shifted.Wires[0].isClosed():
            raise ValueError("Split opening")
        result = Part.Face(shifted.Wires[0])
        result.check(True)
        if (
            (result.Area - face.Area) * amount <= 0
            or not isclose(
                result.common(face).Area, min(result.Area, face.Area), rel_tol=1e-8, abs_tol=1e-6
            )
            or not isclose(
                result.OuterWire.distToShape(face.OuterWire)[0], abs(amount), abs_tol=1e-6
            )
        ):
            raise ValueError("Changing clearance lost a boundary")
        return result
    except (Part.OCCError, RuntimeError, ValueError) as exc:
        raise ValueError(
            "Die clearance collapses or splits a profile. Use a smaller clearance."
        ) from exc


def _cut(stock, profiles, height):
    if not profiles:
        return stock
    cutters = [face.extrude(Z * height) for face in profiles]
    expected = stock.Volume - sum(f.Area for f in profiles) * height
    try:
        result = solid(stock.cut(tuple(cutters)).removeSplitter())
        result.check(True)
        return volume(result, expected)
    except (ValueError, Part.OCCError) as exc:
        raise ValueError(
            "Openings overlap, cross the stock boundary or divide the carrier"
        ) from exc


def _tools(v, thickness, operations, dims, box):
    # Blanking size belongs to the die. Piercing size belongs to the punch.
    c = v.nonnegative("clearance")
    depth, height, gap = v.positive("depth"), v.positive("height"), v.positive("opening")
    if c and c <= TOL:
        raise ValueError("Use zero or a larger clearance")
    openings = []
    punches = []
    for kind, face in operations:
        cut = _change_profile(face, c) if kind == "pierce" else face
        punch = _change_profile(face, -c) if kind == "blank" else face
        openings.append(cut)
        punches.append(solid(punch.extrude(Z * height)).translated(Z * (thickness + gap)))
    die = Part.makeBox(box.XLength, box.YLength, depth, Vector(box.XMin, box.YMin, box.ZMin))
    die = _cut(die, openings, depth).translated(-Z * (depth + gap))
    x, y, z = box.XMin, box.YMin, box.ZMin
    p = center_of_mass(operations[-1][1])
    first = center_of_mass(operations[0][1])
    dims.update(
        depth=((x, y, z - gap - depth), (x, y, z - gap)),
        height=(p + Z * (thickness + gap), p + Z * (thickness + gap + height)),
        opening=(first + Z * thickness, first + Z * (thickness + gap)),
        clearance=(p, p),
    )
    return die, punches


def _compound(items):
    return items[0] if len(items) == 1 else Part.makeCompound(items)


def layout(source, v):
    output = v.select("output", STRIP_OUTPUTS)
    face, thickness = _profile(source, v)
    angle = degrees(v.number("angle", "angle"))
    if angle:
        face = face.copy()
        face.rotate(face.optimalBoundingBox(False, False).Center, Z, angle)
    bounds = face.optimalBoundingBox(False, False)
    cx, cy, z = tuple(bounds.Center)
    outer, holes = _sections(face)
    rows = v.count("rows", 1, 4)
    stations = v.count("stations", 2, 48)
    if rows * stations > 96:
        raise ValueError("Use at most 96 blank positions across the strip")
    alternate = v.flag("alternate")
    web, carrier = v.positive("web"), v.positive("carrier")
    minimum = bounds.XLength + web
    pitch = minimum if v.flag("automatic_pitch") else v.positive("pitch")
    if pitch < minimum - TOL:
        raise ValueError(f"Pitch must be at least {minimum:.7g} mm for the rotated blank and web")
    blank = stations if v.flag("blank_last") else v.count("blank", 1, stations)
    pierce = v.count("pierce", 1, stations) if holes else None
    if pierce and pierce >= blank:
        raise ValueError("Pierce the interior openings before blanking the outside profile")
    pilot = v.select("pilots", ("None", "Near", "Far", "Both"))
    diameter = v.positive("pilot_diameter") if pilot != "None" else 0
    if diameter and diameter + web > min(pitch, carrier) + TOL:
        raise ValueError("Leave the required web around pilot holes in the carrier")
    row_step = bounds.YLength + web
    length, width = stations * pitch, rows * row_step - web + 2 * carrier
    x, y = cx - pitch / 2, bounds.YMin - carrier
    stock = Part.makeBox(length, width, thickness, Vector(x, y, z))
    last = cx + (stations - 1) * pitch
    bridge = bounds.XMax + (stations - 2) * pitch
    dims = {
        "carrier": ((last, y, z), (last, bounds.YMin, z)),
        "angle": ((cx, cy, z), (cx, cy, z)),
        "web": ((bridge, cy, z), (bridge + web, cy, z)),
    }
    if not v.flag("automatic_pitch"):
        dims["pitch"] = ((cx, y, z), (cx + pitch, y, z))
    if not source.Solids:
        dims["thickness"] = ((x, y, z), (x, y, z + thickness))
    rails = []
    if pilot in ("Near", "Both"):
        rails.append(y + carrier / 2)
    if pilot in ("Far", "Both"):
        rails.append(y + width - carrier / 2)
    if rails:
        pilot_x = cx + (stations // 2) * pitch
        dims["pilot_diameter"] = (
            (pilot_x - diameter / 2, rails[-1], z),
            (pilot_x + diameter / 2, rails[-1], z),
        )
    hole_area = sum(f.Area for f in holes)
    if (len(holes) + 1) * rows * stations + len(rails) * stations > 512:
        raise ValueError("Reduce the row count, stations or openings for this layout")
    schedule = []
    cuts = []
    operations = []
    copies = []
    for i in range(1, stations + 1):
        step = Vector((i - 1) * pitch, 0, 0)
        stage = dict(
            station=i,
            pilots=len(rails) if i == 1 else 0,
            holes=len(holes) * rows if i == pierce else 0,
            blanks=rows if i == blank else 0,
            state="Open" if i >= blank else "Pierced" if pierce and i >= pierce else "Full",
        )
        schedule.append(stage)
        for rail in rails:
            disk = Part.Face(Part.Wire([Part.makeCircle(diameter / 2, Vector(cx, rail, z) + step)]))
            cuts.append(disk)
            if i == 1:
                operations.append(("pierce", disk))
        for row in range(rows):
            shift = step + Vector(0, row * row_step, 0)

            def positioned(profile):
                result = profile.translated(shift)
                if alternate and row % 2:
                    result.rotate(Vector(cx, cy, z) + shift, Z, 180)
                return result

            if output == "Blanks":
                copies.append(solid(positioned(face).extrude(Z * thickness)))
                continue
            if output == "Skeleton" or i >= blank:
                profile = positioned(outer)
                cuts.append(profile)
                if i == blank:
                    operations.append(("blank", profile))
            elif pierce and i >= pierce:
                openings = [positioned(f) for f in holes]
                cuts.extend(openings)
                if i == pierce:
                    operations.extend(("pierce", f) for f in openings)
    area = length * width
    net = face.Area * rows * stations
    report = dict(
        output=output,
        size=(length, width, thickness),
        schedule=schedule,
        dimensions=dims,
        pitch=pitch,
        minimum_pitch=minimum,
        rows=rows,
        stations=stations,
        stock_volume=stock.Volume,
        blank_area=face.Area,
        outer_area=outer.Area,
        pierced_area=hole_area,
        utilization=net / area,
        scrap_volume=(area - net) * thickness,
    )
    if output == "Stock":
        return stock, report
    if output == "Blanks":
        return _compound(copies), report
    if output in DIE_OUTPUTS:
        die, punches = _tools(
            v, thickness, operations, dims, stock.optimalBoundingBox(False, False)
        )
        report.update(punch_count=len(punches), die_volume=die.Volume)
        if output == "Die block":
            return die, report
        if output == "Punches":
            return _compound(punches), report
    strip = _cut(stock, cuts, thickness)
    report.update(strip_volume=strip.Volume)
    if output == "Strip and tools":
        return _compound([strip, die, *punches]), report
    return strip, report
