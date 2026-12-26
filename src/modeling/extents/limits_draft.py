"""Piecewise exact extrusion drafts on complete regions, including inner boundaries."""

from math import isclose, pi, tan
import Part
from FreeCAD import Vector

from core.cad_values import location, axis
from .extrusion_draft import _polygon
from modeling.sections import TOL


def _layers(v, angles=None):
    if angles is None:
        angles = v.number("draft_angle", "angle"), v.number("back_angle", "angle")
    front, back = angles
    if v.raw.get("draft_sense") == "Inward":
        front, back = -front, -back
    if max(abs(front), abs(back)) >= pi / 2 - 1e-5:
        raise ValueError("Keep both draft angles strictly between −90 and +90 degrees")
    start, end = v.number("start"), v.number("end")
    lo, hi = sorted((start, end))
    if hi - lo <= TOL:
        raise ValueError("Extrude limits must be distinct")
    mode = v.raw["draft_from"]
    slope = tan(front)
    if mode == "Section":
        return [(h, h * slope) for h in (lo, hi)]
    if mode in ("Start", "End"):
        pivot = start if mode == "Start" else end
        return [(h, abs(h - pivot) * slope) for h in (lo, hi)]
    if lo >= -TOL or hi <= TOL:
        raise ValueError("Two-sided draft needs limits on opposite sides of the section")
    front_shift = hi * slope
    if mode == "Matched ends":
        if v.raw.get("match_reference") == "Start":
            front_shift = abs(start) * slope
        elif v.raw.get("match_reference", "Positive") != "Positive":
            raise ValueError("Choose the start or positive limit to drive matched ends")
        back_shift = front_shift
    elif mode == "Symmetric":
        back_shift = -lo * slope
    elif mode == "Independent":
        back_shift = -lo * tan(back)
    else:
        raise ValueError("Choose a draft reference")
    return [(lo, back_shift), (0, 0), (hi, front_shift)]


def _individual(v, wire):
    rows = v.raw["chain_angles"]
    count = len(wire.Edges)
    if not 3 <= count <= 128 or not all(isinstance(e.Curve, Part.Line) for e in wire.Edges):
        raise ValueError("Choose one convex straight-sided polygon for Multiple draft")
    if not isinstance(rows, (tuple, list)) or len(rows) != count:
        raise ValueError(f"Enter one row per side, {count} rows starting at the +X normal")
    columns = 2 if v.raw["draft_from"] == "Independent" else 1
    sides = []
    for i, row in enumerate(rows, 1):
        if not isinstance(row, (tuple, list)) or len(row) != columns:
            raise ValueError(f"Enter {columns} angle(s) on row {i}")
        values = [v.q.read(angle, "angle") for angle in row]
        sides.append(_layers(v, (values[0], values[-1] if columns == 2 else 0)))
    return [(station[0][0], [d for _, d in station]) for station in zip(*sides)]


def _piece(wire, z, offsets, solid):
    if len(wire.Edges) == 1 and isinstance(wire.Edges[0].Curve, Part.Circle):
        curve = wire.Edges[0].Curve
        (lo, a), (hi, b) = offsets
        r1, r2 = curve.Radius + a, curve.Radius + b
        if min(r1, r2) <= TOL or z.cross(axis(curve)).Length > TOL:
            raise ValueError("Draft must keep both circular ends normal and positive in radius")
        start = location(curve) + z * lo
        if abs(r1 - r2) < 1e-10:
            body = Part.makeCylinder(r1, hi - lo, start, z)
        else:
            body = Part.makeCone(r1, r2, hi - lo, start, z)
        return (
            body
            if solid
            else next(f for f in body.Faces if isinstance(f.Surface, (Part.Cone, Part.Cylinder)))
        )
    if all(isinstance(e.Curve, Part.Line) for e in wire.Edges):
        return _polygon(wire, z, offsets, solid)
    raise ValueError("Choose circles or straight-edged convex polygons for draft")


def _compound(pieces):
    return pieces[0] if len(pieces) == 1 else Part.makeCompound(pieces)


def _segment(face, z, offsets, solid):
    outer = face.OuterWire
    body = _piece(outer, z, offsets, solid)
    inside = [(h, -d) for h, d in offsets]
    holes = [_piece(w, z, inside, solid) for w in face.Wires if not w.isSame(outer)]
    if not holes:
        return body
    if not solid:
        return _compound([body, *holes])
    expected = body.Volume - sum(h.Volume for h in holes)
    result = body.cut(holes)
    if len(result.Solids) != 1 or not isclose(result.Volume, expected, abs_tol=1e-7, rel_tol=1e-9):
        raise ValueError("Draft makes the inner and outer walls cross")
    return result


def regional_draft(v, section, frame):
    multiple = v.raw.get("angle_option") == "Multiple"
    solid = v.choice("output") == "Solid"
    wires = section.copy().makeWires("Draft")
    if not wires.Wires or not all(w.isClosed() for w in wires.Wires):
        raise ValueError("Choose closed circles or convex polygons for draft")
    wires.check(True)
    if multiple and len(wires.Wires) != 1:
        raise ValueError("Choose one convex polygon for Multiple draft")
    layers = _individual(v, wires.Wires[0]) if multiple else _layers(v)
    regions = Part.makeFace(wires.Wires, "Part::FaceMakerBullseye")
    regions.check(True)
    z = Vector(*frame.z)
    parts = []
    for face in regions.Faces:
        segments = [
            _polygon(face.OuterWire, z, (a, b), solid, frame)
            if multiple else _segment(face, z, (a, b), solid)
            for a, b in zip(layers, layers[1:])
        ]
        if len(segments) == 1:
            body = segments[0]
        else:
            body = segments[0].fuse(segments[1]).removeSplitter()
            if solid and (
                len(body.Solids) != 1
                or not isclose(
                    body.Volume, sum(s.Volume for s in segments), rel_tol=1e-9, abs_tol=1e-7
                )
            ):
                raise ValueError("The two drafted pieces do not meet cleanly at the section")
        parts.append(body)
    result = _compound(parts)
    if result.isNull() or not result.isValid() or bool(result.Solids) != solid:
        raise ValueError("Draft would produce an invalid body")
    result.check(True)
    return result
