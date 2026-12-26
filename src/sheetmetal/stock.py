"""Replay the stock and its ordered tangential bends in sheet-local coordinates."""

from dataclasses import dataclass, field, replace
from math import atan2, pi, cos, sin, tan, hypot

import Part
from FreeCAD import Vector

from core.frames import Frame, cross, mul, sub, unit
from core.rigid import inverse
from modeling.sections import Inputs, TOL, placed
from .fields import EDGES, ENDS, LENGTHS, CORNERS
from .corners import rip, set_corner


@dataclass(frozen=True)
class Bend:
    angle: float
    radius: float
    length: float
    length2: float
    start_miter: float = 0
    finish_miter: float = 0


@dataclass(frozen=True)
class Branch:
    bends: tuple = ()
    # Width limits on the positive and negative ends of each bend axis.
    start: float = 0
    finish: float = 0
    relief_start: float = 0
    relief_finish: float = 0
    profile_start: str = "Square"
    profile_finish: str = "Square"


@dataclass
class Sheet:
    frame: Frame
    base: object
    rules: object
    branches: dict = field(default_factory=dict)
    details: tuple = ()
    flat: bool = False
    blank: bool = False
    panels: dict = field(default_factory=dict)
    bends: tuple = ()
    flat_size: tuple = ()
    joints: dict = field(default_factory=dict)
    corner_stats: tuple = ()


def _points(args, q, wire):
    if wire is not None:
        wires = wire.makeWires("Contour").Wires
        if (
            len(wires) != 1
            or wires[0].isClosed()
            or any(not isinstance(e.Curve, Part.Line) for e in wire.Edges)
        ):
            raise ValueError("Select a single open chain of straight segments")
        return [(v.Point.x, v.Point.y) for v in wires[0].OrderedVertexes]
    return [(p.x, p.y) for p in Inputs(args, q).points("points", 2)]


def _contour(plane, pts, width, rules):
    if not 2 <= len(pts) <= 66:
        raise ValueError("Use 2 to 66 points for the open contour")
    segments = []
    for (x, y), (u, v) in zip(pts, pts[1:]):
        length = hypot(u - x, v - y)
        if length < TOL:
            raise ValueError("Remove coincident contour points")
        segments.append(((u - x) / length, (v - y) / length, length))
    angles = []
    trims = [0]
    for (a, b, _), (c, d, _) in zip(segments, segments[1:]):
        angle = atan2(a * d - b * c, a * c + b * d)
        if abs(angle) <= TOL or abs(angle) >= pi - TOL:
            raise ValueError("Remove straight or reversing contour corners")
        angles.append(angle)
        trims.append((rules.radius + rules.thickness / 2) * tan(abs(angle) / 2))
    trims.append(0)
    lengths = [s[2] - trims[i] - trims[i + 1] for i, s in enumerate(segments)]
    if min(lengths) <= TOL:
        raise ValueError("Contour legs are shorter than their tangent setbacks")
    u, v, _ = segments[0]
    x = unit(plane.vector((u, v, 0)))
    y = mul(plane.z, -1)
    z = cross(x, y)
    start = plane.point((*pts[0], 0))
    basis = Frame(sub(start, mul(z, rules.thickness / 2)), x, y, z)
    sheet = Sheet(basis, Part.makeBox(lengths[0], width, rules.thickness), rules)
    if angles:
        sheet.branches["Right"] = Branch(
            tuple(Bend(a, rules.radius, leg, leg) for a, leg in zip(angles, lengths[1:]))
        )
    return sheet


def _initial(built, op, args, q):
    values = Inputs(args, q)
    rules = built.sheet_rules
    plane = built.frames.get(args["plane"])
    if plane is None:
        raise ValueError("Choose the sheet support plane")
    if op == "sheet_convert":
        source = built.shapes.get(args["target"])
        if source is None or len(source.Solids) != 1 or not source.isValid():
            raise ValueError("Choose one closed uniform plate")
        body = placed(source.Solids[0].copy(), inverse(plane))
        bb = body.optimalBoundingBox(False)
        floors = [
            f
            for f in body.Faces
            if isinstance(f.Surface, Part.Plane)
            and f.normalAt(0, 0).z < -1 + TOL
            and abs(f.CenterOfMass.z - bb.ZMin) < TOL
        ]
        if len(floors) != 1 or bb.ZLength > min(bb.XLength, bb.YLength) or bb.ZLength <= TOL:
            raise ValueError(
                "Select a plane parallel to the stock. Bent or closed sections need explicit rip and bend locations"
            )
        candidate = floors[0].extrude(Vector(0, 0, bb.ZLength))
        if (
            abs(candidate.Volume - body.Volume) > 1e-7 * body.Volume
            or candidate.cut(body).Volume > body.Volume * 1e-7
        ):
            raise ValueError("The solid has changing gauge, a blind pocket or an unresolved rip")
        return Sheet(
            plane.offset((0, 0, bb.ZMin), (0, 0, 0)),
            body.translated(Vector(0, 0, -bb.ZMin)),
            replace(rules, thickness=bb.ZLength),
        )
    wire = None
    if args["section"]:
        wire = built.shapes.get(args["section"])
        if wire is None or wire.Faces or not wire.Edges:
            raise ValueError("Select an earlier sketch or curve")
        wire = placed(wire.copy(), inverse(plane))
        bb = wire.optimalBoundingBox(False)
        if bb.ZLength > 1e-6:
            raise ValueError("The section must be parallel to the selected plane")
        plane = plane.offset((0, 0, bb.ZMin), (0, 0, 0))
        wire.translate(Vector(0, 0, -bb.ZMin))
    if op == "contour_flange":
        return _contour(plane, _points(args, q, wire), values.positive("width"), rules)
    if wire is None:
        base = Part.makeBox(values.positive("length"), values.positive("width"), rules.thickness)
    else:
        wires = wire.makeWires("Section")
        wires.check(True)
        if not wires.Wires or not all(loop.isClosed() for loop in wires.Wires):
            raise ValueError("Close the tab section and its internal loops")
        face = Part.makeFace(wires.Wires, "Part::FaceMakerBullseye")
        base = face.extrude(Vector(0, 0, rules.thickness))
    return Sheet(plane, base, rules)


def _angle(values):
    a = values.number("angle", "angle")
    if not TOL < abs(a) < pi - TOL:
        raise ValueError("Choose a nonzero bend under 180 degrees or use Hem")
    return -a if values.flag("reverse") else a


def _trim(sheet, edge, station):
    if sheet.branches or sheet.details:
        raise ValueError("Bend a plain tab before adding flanges, cuts or forms")
    b = sheet.base.optimalBoundingBox(False)
    t = sheet.rules.thickness
    if abs(b.XLength * b.YLength * t - sheet.base.Volume) > sheet.base.Volume * 1e-8:
        raise ValueError("Select a rectangular tab for a bend across the stock")
    along_x = edge in ("Right", "Left")
    if station >= (b.XLength if along_x else b.YLength):
        raise ValueError("The bend station must be inside the sheet")
    sheet.base = Part.makeBox(
        station if along_x else b.XLength,
        b.YLength if along_x else station,
        t,
        Vector(
            b.XMax - station if edge == "Left" else b.XMin,
            b.YMax - station if edge == "Front" else b.YMin,
            0,
        ),
    )
    return (b.XLength if along_x else b.YLength) - station


def _branch(sheet, op, args, v):
    edge = args["edge"]
    if edge not in EDGES:
        raise ValueError("Choose a straight boundary of the tab")
    prev = sheet.branches.get(edge, Branch())
    if op in ("sheet_relief", "sheet_rip"):
        if not prev.bends or args["end"] not in ENDS:
            raise ValueError("Select an existing bend and an end")
        width = v.positive("width") if op == "sheet_relief" else v.number("gap")
        if op == "sheet_rip":
            if args["rip_mode"] == "Seam":
                rip(sheet, edge, args["end"], width)
                return
            if args["rip_mode"] != "Setback":
                raise ValueError("Choose a setback or a closed-corner seam")
        if width < 0:
            raise ValueError("The seam gap must be nonnegative")
        changes = {}
        for end in ("Start", "Finish"):
            if args["end"] in (end, "Both"):
                if op == "sheet_rip" and any(
                    sheet.joints[name].treatment != "Open"
                    and CORNERS[name][int(end == "Start")] == edge
                    for name in sheet.joints
                ):
                    raise ValueError(
                        "Use Seam on a closed corner or open it before setting back the end"
                    )
                changes[end.lower()] = width
                if op == "sheet_relief":
                    changes["relief_" + end.lower()] = v.positive("depth")
                    changes["profile_" + end.lower()] = args["profile_shape"]
                elif width <= TOL:
                    changes["relief_" + end.lower()] = 0
        sheet.branches[edge] = replace(prev, **changes)
        return
    if prev.bends:
        last = prev.bends[-1]
        if last.length != last.length2 or last.start_miter or last.finish_miter:
            raise ValueError("A tapered or mitered free edge cannot carry another parallel bend")
    r = sheet.rules.radius
    bends = []
    if op == "sheet_hem":
        a = -pi if v.flag("reverse") else pi
        r = v.positive("gap") / 2
    else:
        a = _angle(v)
    if op == "sheet_bend":
        remain = _trim(sheet, edge, v.positive("station"))
        length = remain - sheet.rules.allowance(a)
        if length <= TOL:
            raise ValueError("Reserve the bend allowance and enough material for the free leg")
    else:
        length = v.positive("length")
    if op == "sheet_jog":
        if abs(a) > pi / 2 + TOL:
            raise ValueError("Choose a jog angle up to 90 degrees")
        web = (v.positive("offset") - 2 * (r + sheet.rules.thickness / 2) * (1 - cos(a))) / sin(
            abs(a)
        )
        if web <= TOL:
            raise ValueError("The jog offset cannot fit the two bend radii")
        bends.append(Bend(a, r, web, web))
        a = -a
    end = v.positive("length2") if op == "variable_flange" else length
    start_miter = finish_miter = 0
    if op in ("sheet_flange", "variable_flange"):
        custom = v.number("bend_radius")
        if custom < 0 or (custom and custom <= TOL):
            raise ValueError("Enter a positive bend radius or zero for the sheet preference")
        r = custom or r
        basis = args["length_basis"]
        if basis not in LENGTHS:
            raise ValueError("Choose the flange length reference")
        if basis != "Straight":
            t = sheet.rules.thickness
            shift = {"Outside": t, "Inside": 0, "Mid-plane": t / 2}[basis]
            setback = (r + shift) * tan(abs(a) / 2)
            length -= setback
            end -= setback
            if min(length, end) <= TOL:
                raise ValueError("Flange length must exceed its tangent setback")
        if op == "sheet_flange":
            start_miter, finish_miter = (
                v.number(k, "angle") for k in ("start_angle", "finish_angle")
            )
            if min(start_miter, finish_miter) < 0 or max(start_miter, finish_miter) >= pi / 2 - TOL:
                raise ValueError("Inward end miters must be from zero to less than 90 degrees")
        gap = v.number("gap")
        if gap < 0:
            raise ValueError("Use a nonnegative corner clearance")
        if gap and prev.bends:
            raise ValueError("Set the corner clearance on the first bend")
        if not prev.bends:
            prev = replace(prev, start=gap, finish=gap)
    bends.append(Bend(a, r, length, end, start_miter, finish_miter))
    sheet.branches[edge] = replace(prev, bends=prev.bends + tuple(bends))


def _multi(sheet, args, q):
    sides = args["sides"]
    if (
        not isinstance(sides, list)
        or not 2 <= len(sides) <= 4
        or any(k not in EDGES for k in sides)
        or len(set(sides)) != len(sides)
    ):
        raise ValueError("Select two to four distinct tab sides")
    for edge in sides:
        if edge in sheet.branches:
            raise ValueError(edge + " · Choose unused sides or add one return with Flange")
        fields = dict(args, edge=edge, start_angle=0, finish_angle=0)
        _branch(sheet, "sheet_flange", fields, Inputs(fields, q))
    for name, pair in CORNERS.items():
        if all(k in sides for k in pair):
            set_corner(sheet, name, Inputs(args, q))


def evaluate(built, op, args, q):
    from .geometry import create
    from .forms import detail_spec

    v = Inputs(args, q)
    if op in ("sheet_tab", "contour_flange", "sheet_convert"):
        sheet = _initial(built, op, args, q)
    else:
        target = args["target"]
        parent = built.sheets.get(target)
        if parent is None or parent.blank:
            raise ValueError("Choose an editable sheet in this work part")
        sheet = replace(
            parent, branches=dict(parent.branches), joints=dict(parent.joints), panels={}
        )
        if op in ("sheet_unbend", "flat_pattern", "sheet_rebend"):
            if not sheet.branches:
                raise ValueError("The selected sheet has no bends")
            want_flat = op != "sheet_rebend"
            if want_flat == sheet.flat:
                raise ValueError("Choose a folded sheet to develop or an unbent sheet to rebend")
            sheet.flat = want_flat
            sheet.blank = op == "flat_pattern"
        elif op in ("sheet_cutout", "sheet_form"):
            if args["panel"] not in parent.panels:
                raise ValueError("Choose an existing straight panel")
            if op == "sheet_form" and sheet.flat:
                raise ValueError("Rebend the sheet before adding a formed detail")
            sheet.details += detail_spec(op, args, v)
        else:
            if sheet.flat:
                raise ValueError("Rebend before changing the folded profile")
            if op == "sheet_multi_flange":
                _multi(sheet, args, q)
            elif op == "sheet_corner":
                set_corner(sheet, args["corner"], v)
            else:
                _branch(sheet, op, args, v)
    result, markers = create(sheet)
    frame = sheet.frame
    if sheet.blank:
        spacing = v.positive("spacing")
        source = placed(built.shapes[args["target"]].copy(), inverse(frame))
        distance = (
            source.optimalBoundingBox(False).XMax + spacing - result.optimalBoundingBox(False).XMin
        )
        frame = frame.offset((distance, 0, 0), (0, 0, 0))
    return sheet, placed(result, frame), placed(markers, frame) if markers is not None else None
