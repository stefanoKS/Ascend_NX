"""Two exact insert solids separated on a stationary planar section."""

from math import isclose

from FreeCAD import Vector
import Part

from core.cad_values import axis, center, center_of_mass
from detailing.solids import solid, volume
from direct.seeds import cylinder_kind
from modeling.sections import TOL

from .fields import CORE_OUTPUTS


def _scaled(body, v, anchor):
    mode = v.select("compensation", ("Shrinkage", "Scale", "None"))
    scale = 1
    if mode == "Shrinkage":
        rate = v.number("shrinkage", None)
        if not 0 <= rate < 100:
            raise ValueError("Shrinkage must be a percentage from 0 up to 100 exclusive")
        # Shrinkage is measured relative to the enlarged impression.
        scale = 1 / (1 - rate / 100)
    elif mode == "Scale":
        scale = v.number("factor", None)
    if not 0.1 <= scale <= 10:
        raise ValueError("Use a scale factor from 0.1 to 10")
    expected = body.Volume * scale**3
    if scale != 1:
        base = (
            Vector(*anchor) if anchor is not None else body.optimalBoundingBox(False, False).Center
        )
        body.scale(scale, base)
    return volume(solid(body), expected), scale, mode


def _pin_support(face, body, box):
    # Each core pin must follow an existing straight through-hole for its full
    # length. A circle on the split plane alone cannot establish that.
    if len(face.Wires) != 1 or len(face.Edges) != 1:
        return False
    curve = face.Edges[0].Curve
    if not isinstance(curve, Part.Circle) or not face.Edges[0].isClosed():
        return False
    p = center_of_mass(face)
    matches = 0
    for wall in body.Faces:
        s = wall.Surface
        if not isinstance(s, Part.Cylinder) or cylinder_kind(wall) != "Bore":
            continue
        c = center(s)
        if (
            abs(axis(s).z) < 1 - TOL
            or abs(s.Radius - curve.Radius) > TOL
            or abs(c.x - p.x) > TOL
            or abs(c.y - p.y) > TOL
        ):
            continue
        rims = [e for e in wall.Edges if isinstance(e.Curve, Part.Circle) and e.isClosed()]
        if len(rims) == 2 and len(wall.Wires) == 1:
            low, high = sorted(center_of_mass(e).z for e in rims)
            if abs(low - box.ZMin) <= TOL and abs(high - box.ZMax) <= TOL:
                matches += 1
    return matches == 1


def _section(body, box, plate, split, pins):
    if any(
        isinstance(f.Surface, Part.Plane)
        and abs(f.normalAt(0, 0).z) > 1 - TOL
        and abs(center_of_mass(f).z - split) <= TOL
        for f in body.Faces
    ):
        raise ValueError("The plane coincides with a ledge. Offset it into the product.")
    section = plate.common(body)
    land = plate.cut(body)
    if (
        not section.Faces
        or not land.Faces
        or not isclose(land.Area + section.Area, plate.Area, rel_tol=1e-8, abs_tol=1e-6)
    ):
        raise ValueError("The parting plane must cross the product interior")
    outside = []
    patches = []
    for face in land.Faces:
        if face.optimalBoundingBox(False, False).XMin < box.XMin - TOL:
            outside.append(face)
        else:
            patches.append(face)
    if len(outside) != 1:
        raise ValueError("The split has no continuous surrounding parting surface")
    # Exterior boundaries are the inner loops of the surrounding land. Closed
    # islands are the shutoffs, potentially moved to the matching bore rim.
    boundary = [w for w in outside[0].Wires if not w.isSame(outside[0].OuterWire)]
    if not boundary:
        raise ValueError("No closed parting line on the selected plane")
    extensions = []
    if pins != "Split":
        if not patches or any(not _pin_support(f, body, box) for f in patches):
            raise ValueError(
                "Assign pins only for straight circular through-holes spanning the product"
            )
        distance = (box.ZMax if pins == "Core" else box.ZMin) - split
        delta = Vector(0, 0, distance)
        extensions = [solid(face.extrude(delta)) for face in patches]
        patches = [face.translated(delta) for face in patches]
    lines = boundary + [wire for face in patches for wire in face.Wires]
    return outside, patches, lines, extensions


def _pack(items):
    return items[0] if len(items) == 1 else Part.makeCompound(items)


def _overlap(a, b):
    return sum(s.Volume for s in a.common(b).Solids)


def inserts(source, v, anchor):
    body, scale, mode = _scaled(solid(source), v, anchor)
    output = v.select("output", CORE_OUTPUTS)
    box = body.optimalBoundingBox(False, False)
    x, y, z = tuple(box.Center)
    dims = {}
    if mode != "None":
        point = (box.XMax, box.YMax, box.ZMax)
        dims["shrinkage" if mode == "Shrinkage" else "factor"] = (point, point)
    report = dict(output=output, factor=scale, product_volume=body.Volume, dimensions=dims)
    if output == "Compensated part":
        return body, report
    reference = z if v.flag("centered") else 0
    split = reference + v.number("offset")
    if not box.ZMin + TOL < split < box.ZMax - TOL:
        raise ValueError(
            "Place the parting plane inside the product. Try the middle or change the offset."
        )
    pins = v.select("pins", ("Split", "Core", "Cavity"))
    mx, my = v.positive("end_margin"), v.positive("side_margin")
    xmin, ymin = box.XMin - mx, box.YMin - my
    length, width = box.XLength + 2 * mx, box.YLength + 2 * my
    dims.update(
        offset=((x, y, reference), (x, y, split)),
        end_margin=((xmin, y, split), (box.XMin, y, split)),
        side_margin=((x, ymin, split), (x, box.YMin, split)),
    )
    plane = Part.makePlane(length, width, Vector(xmin, ymin, split))
    outside, patches, lines, extensions = _section(body, box, plane, split, pins)
    report.update(
        split=split,
        line_count=len(lines),
        parting_length=sum(w.Length for w in lines),
        shutoffs=len(patches),
        size=(length, width),
        parting_area=sum(f.Area for f in outside + patches),
    )
    if output == "Parting lines":
        return _pack(lines), report
    if output == "Parting surface":
        return _pack(outside + patches), report
    if output == "Shutoffs":
        if not patches:
            raise ValueError("No enclosed openings intersect the parting plane")
        return _pack(patches), report
    zmin = box.ZMin - v.positive("core_stock")
    zmax = box.ZMax + v.positive("cavity_stock")
    core_stock = Part.makeBox(length, width, split - zmin, Vector(xmin, ymin, zmin))
    cavity_stock = Part.makeBox(length, width, zmax - split, Vector(xmin, ymin, split))
    try:
        core = solid(core_stock.cut(body).removeSplitter())
        cavity = solid(cavity_stock.cut(body).removeSplitter())
        if extensions:
            receiving, other = (core, cavity) if pins == "Core" else (cavity, core)
            receiving = solid(receiving.fuse(tuple(extensions)).removeSplitter())
            other = solid(other.cut(tuple(extensions)).removeSplitter())
            core, cavity = (receiving, other) if pins == "Core" else (other, receiving)
    except ValueError as exc:
        raise ValueError(
            "An insert would contain a detached island. Move the parting plane or change the product."
        ) from exc
    total = length * width * (zmax - zmin)
    if not isclose(core.Volume + cavity.Volume + body.Volume, total, rel_tol=1e-8, abs_tol=1e-6):
        raise ValueError("The split does not preserve the closed stock volume")
    for half in (core, cavity):
        half.check(True)
    if _overlap(core, cavity) > 1e-6:
        raise ValueError("The inserts overlap at closure")
    opening = v.nonnegative("opening") if output == "Pair" else 0
    dims.update(
        core_stock=((x, y, zmin), (x, y, box.ZMin)),
        cavity_stock=((x, y, box.ZMax + opening), (x, y, zmax + opening)),
    )
    report.update(
        stock_volume=total, core_volume=core.Volume, cavity_volume=cavity.Volume, opening=opening
    )
    if output == "Core":
        return core, report
    if output == "Cavity":
        return cavity, report
    dims["opening"] = ((xmin, ymin, split), (xmin, ymin, split + opening))
    if opening:
        delta = Vector(0, 0, opening)
        cavity = cavity.translated(delta)
        if _overlap(core, cavity) > 1e-6:
            raise ValueError("The inserts overlap at the specified opening")
        report["cavity_overlap"] = _overlap(cavity, body)
        report["core_overlap"] = _overlap(core.translated(-delta), body)
    return Part.makeCompound([core, cavity]), report
