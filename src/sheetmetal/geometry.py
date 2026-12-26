"""Finite-radius tangency geometry for prismatic webs and exact folded or developed stock."""

from math import sin, cos, degrees, tan
from FreeCAD import Vector
import Part

from core.frames import Frame, X, Y, Z, mul, cross
from modeling.sections import placed, TOL
from .forms import apply_detail
from .fields import CORNERS
from .corners import limits, notch, relief


def valid(shape):
    if (
        shape.isNull()
        or not shape.isValid()
        or len(shape.Solids) != 1
        or shape.Volume <= TOL
        or not shape.Solids[0].isClosed()
    ):
        raise ValueError("The sheet must remain one valid connected solid")
    return shape.Solids[0]


def _root(sheet, edge):
    t = sheet.rules.thickness
    b = sheet.base.optimalBoundingBox(False)
    p, x, span = {
        "Right": ((b.XMax, b.YMin), X, b.YLength),
        "Back": ((b.XMax, b.YMax), Y, b.XLength),
        "Left": ((b.XMin, b.YMax), mul(X, -1), b.YLength),
        "Front": ((b.XMin, b.YMin), mul(Y, -1), b.XLength),
    }[edge]
    return Frame((*p, t / 2), x, cross(Z, x), Z), span


def _arc(bend, span, t):
    sign = 1 if bend.angle > 0 else -1
    angle = abs(bend.angle)
    radius = bend.radius + t / 2
    pts = [Vector(0, y, z) for y, z in ((0, -t / 2), (span, -t / 2), (span, t / 2), (0, t / 2))]
    start = Part.Face(Part.makePolygon(pts + pts[:1]))
    segment = start.revolve(Vector(0, 0, sign * radius), Vector(0, -sign, 0), degrees(angle))
    expected = radius * angle * span * t
    if abs(segment.Volume - expected) > max(1e-7, expected * 1e-8):
        raise ValueError("Bend volume does not match the selected radii")
    return segment, (radius * sin(angle), 0, sign * radius * (1 - cos(angle)))


def _leg(bend, width, t, ends, edge):
    a, b = ends.get((edge, "start"), (0, -bend.length * tan(bend.start_miter)))
    c, d = ends.get((edge, "finish"), (0, -bend.length2 * tan(bend.finish_miter)))
    if width + c + a <= TOL or width + d + b <= TOL or min(width, width + c) - max(0, -a) <= TOL:
        raise ValueError(edge + " · The end trims leave no continuous flange")
    outline = ((0, -a), (bend.length, -b), (bend.length2, width + d), (0, width + c))
    pts = [Vector(x, y, -t / 2) for x, y in outline]
    face = Part.Face(Part.makePolygon(pts + pts[:1]))
    face.check(True)
    return face.extrude(Vector(0, 0, t)), outline


def create(sheet):
    base = valid(sheet.base.copy())
    t = sheet.rules.thickness
    bb = base.optimalBoundingBox(False)
    footprint = [(bb.XMin, bb.YMin), (bb.XMax, bb.YMax)]
    offsets, ends = limits(sheet)
    for name, joint in sheet.joints.items():
        edge = CORNERS[name][0]
        f, width = _root(sheet, edge)
        base = valid(notch(base, f.offset((0, width, 0), (0, 0, 0)), joint, t))
    roots = {}
    for edge, branch in sheet.branches.items():
        f, width = _root(sheet, edge)
        start, finish = offsets[edge, "start"], offsets[edge, "finish"]
        if width - start - finish <= TOL:
            raise ValueError(edge + " · No material remains between the end reliefs")
        for y, w, depth, style in [
            (0, start, branch.relief_start, branch.profile_start),
            (width - finish, finish, branch.relief_finish, branch.profile_finish),
        ]:
            if depth:
                if w <= TOL or depth >= (bb.XLength if edge in ("Left", "Right") else bb.YLength):
                    raise ValueError(edge + " · Relief must fit inside the web")
                tool = relief(y, w, depth, t, style)
                base = valid(base.cut(placed(tool, f)))
        roots[edge] = (
            f.offset((0, start, 0), (0, 0, 0)),
            width - start - finish,
        )
    pieces = []
    markers = []
    report = []
    walls = {}

    def panel(name, local, frame):
        for detail in sheet.details:
            if detail["panel"] == name:
                local = apply_detail(local, detail, t, sheet.flat)
        sheet.panels[name] = frame
        pieces.append(placed(local, frame))
        walls[name] = pieces[-1]

    panel("Base", base.translated(Vector(0, 0, -t / 2)), Frame((0, 0, t / 2)))
    for edge, branch in sheet.branches.items():
        f, width = roots[edge]
        support = Part.makeLine(Vector(*f.o), Vector(*f.point((0, width, 0))))
        if abs(support.common(base).Length - width) > 1e-6:
            raise ValueError(
                edge + " · Choose a continuous straight tab side or increase the end setback"
            )
        flat_frame = f
        for i, bend in enumerate(branch.bends, 1):
            name = f"{edge} {i}"
            ba, method = sheet.rules.development(bend.angle, bend.radius)
            report.append(
                dict(
                    panel=name,
                    radius=bend.radius,
                    angle=degrees(bend.angle),
                    allowance=ba,
                    basis=method,
                    length=bend.length,
                    end_length=bend.length2,
                    width=width,
                )
            )
            if sheet.flat:
                bend_body = Part.makeBox(ba, width, t, Vector(0, 0, -t / 2))
                next_frame = f.offset((ba, 0, 0), (0, 0, 0))
                points = [Vector(*f.point((ba / 2, y, t / 2))) for y in (0, width)]
                markers.append(Part.makeLine(*points))
            else:
                bend_body, delta = _arc(bend, width, t)
                next_frame = f.offset(delta, (0, -bend.angle, 0))
            pieces.append(placed(bend_body, f))
            leg, outline = _leg(bend, width, t, ends if i == 1 else {}, edge)
            panel(name, leg, next_frame)
            footprint.extend(flat_frame.point((ba + x, y, 0))[:2] for x, y in outline)
            flat_frame = flat_frame.offset((ba + bend.length, 0, 0), (0, 0, 0))
            report[-1].update(
                start_width=outline[3][1] - outline[0][1], tip_width=outline[2][1] - outline[1][1]
            )
            f = next_frame.offset((bend.length, 0, 0), (0, 0, 0))
    stats = []
    for name, joint in sheet.joints.items():
        first, second = (walls[k + " 1"] for k in CORNERS[name])
        actual = first.distToShape(second)[0]
        if joint.treatment != "Open":
            if sheet.flat and actual <= TOL:
                raise ValueError(name + " · Flange blanks touch in the developed state")
            if not sheet.flat and abs(actual - joint.seam) > max(1e-6, joint.seam * 1e-7):
                raise ValueError(name + " · The straight walls cannot hold the requested clearance")
        stats.append(
            dict(
                corner=name,
                treatment=joint.treatment,
                seam=joint.seam,
                measured=actual,
                notch=joint.notch,
            )
        )
    sheet.corner_stats = tuple(stats)
    sheet.flat_size = tuple(max(coords) - min(coords) for coords in zip(*footprint))
    sheet.bends = tuple(report)
    expected = sum(p.Volume for p in pieces)
    result = pieces[0].fuse(pieces[1:]) if len(pieces) > 1 else pieces[0]
    if abs(result.Volume - expected) > max(1e-6, expected * 1e-8):
        raise ValueError("Overlapping sheet material. Add clearance or adjust the bend")
    body = valid(result.removeSplitter())
    body.check(True)
    return body, Part.makeCompound(markers) if markers else None
