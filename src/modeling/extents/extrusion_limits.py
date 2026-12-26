"""Resolve through allowances and planar contacts in the extrusion coordinate system."""

from math import isclose, degrees
from FreeCAD import Vector, Rotation
import Part

from core.cad_values import center_of_mass, axis as rotation_axis
from core.feature_inputs import section_center
from core.frames import along
from core.topology import all_planes
from modeling.limits import LINEAR, SELECTED, STARTS, bodies
from modeling.sections import TOL


def sheet_stops(args, frames, shapes):
    """Expose a single planar sheet as a bounded plane, even when inclined."""
    stops = {}
    for key in ("start_ref", "end_plane"):
        uid = args.get(key)
        shape = shapes.get(uid)
        if shape is not None and len(shape.Faces) == 1:
            face = shape.Faces[0]
            if isinstance(face.Surface, Part.Plane):
                stops[uid] = along(tuple(center_of_mass(face)), tuple(face.normalAt(0, 0)))
    return {**frames, **stops} if stops else frames


def _scope(raw, shapes):
    """A picked limit scope is independent of the Boolean receiver list."""
    refs = raw.get("tools", [])
    if not refs:
        return bodies(raw, shapes)
    if (not isinstance(refs, (list, tuple)) or len(refs) > 100
            or not all(isinstance(k, str) and k in shapes and shapes[k].Faces for k in refs)
            or len(refs) != len(set(refs))):
        raise ValueError("Select up to 100 distinct solid or sheet bodies for the limits")
    return [shapes[k] for k in refs]


def _first_plane(bodies, section, direction):
    """Find the frontmost complete plane of an exact solid travel envelope."""
    origin = Vector(*section_center(section))
    reach = max(projected(body, origin, direction)[1] for body in bodies)
    if reach <= TOL:
        raise ValueError("No limiting body ahead of the section")
    wires = section.copy().makeWires("Limit").Wires
    if not wires or not all(w.isClosed() for w in wires):
        raise ValueError("Close the profile before selecting a solid limit")
    profile = Part.makeFace(wires, "Part::FaceMakerBullseye")
    prism = profile.extrude(direction * (reach + max(1e-4, reach * 1e-5)))
    contacts = []
    for body in bodies:
        for face in body.Faces:
            planar = isinstance(face.Surface, Part.Plane)
            if planar and abs(face.normalAt(0, 0).dot(direction)) <= 1e-8:
                continue
            clipped = prism.common(face)
            if not clipped.Faces or clipped.Area <= TOL:
                continue
            first, last = projected(clipped, origin, direction)
            if last > TOL:
                contacts.append((first, face, clipped))
    if not contacts:
        raise ValueError("The limiting bodies do not cross the section")
    first, face, patch = min(contacts, key=lambda item: item[0])
    if first <= TOL or not isinstance(face.Surface, Part.Plane):
        raise ValueError("Choose a complete planar crossing ahead of the section")
    n = face.normalAt(0, 0)
    if n.dot(direction) < 0:
        n = -n
    if not isclose(patch.Area * n.dot(direction), profile.Area, rel_tol=1e-8, abs_tol=1e-7):
        raise ValueError("The first crossing only covers part of the section")
    point = center_of_mass(face)
    if any(projected(other, point, n)[0] < -1e-6 for _, _, other in contacts if other is not patch):
        raise ValueError("Another surface intervenes before the complete stop")
    return along(tuple(point), tuple(n))


def body_stops(v, section, axis, frames, shapes):
    """Resolve body selections locally. Keep the stored owner IDs for the next edit."""
    from .limits_inclined import SIDES
    from modeling.sections import Inputs

    raw = dict(v.raw)
    if raw["output"] != "Solid" or raw["limit"] == "Symmetric":
        return v, frames
    for i, (mode, key, _) in enumerate(SIDES):
        if raw[mode] == "Until Next" and raw["tools"]:
            selected = _scope(raw, shapes)
        elif (raw[mode] in ("Until Selected", "Offset from Selected")
              and raw[key] in shapes and raw[key] not in frames and shapes[raw[key]].Faces):
            selected = [shapes[raw[key]]]
        else:
            continue
        if (v.number("draft_angle", "angle") or v.number("back_angle", "angle")
                or raw["angle_option"] == "Multiple"):
            raise ValueError("Choose a specific limiting face or plane for a drafted extrusion")
        z = Vector(*axis.z) * (1 if i else -1)
        low, high = projected(section, Vector(*section_center(section)), z)
        if high - low > 1e-6:
            raise ValueError("Body limits need a section normal to the direction")
        ref = "__body_stop" + str(i)
        frames = {**frames, ref: _first_plane(selected, section, z)}
        raw[mode], raw[key] = "Until Selected", ref
    return Inputs(raw, v.q), frames


def projected(section, origin, direction):
    """Tight bounds in the direction of travel, including arcs and inclined planes."""
    copy = section.copy()
    copy.translate(-origin)
    rotation = Rotation(direction, Vector(0, 0, 1))
    if rotation.Angle > 1e-10:
        copy.rotate(Vector(), rotation_axis(rotation), degrees(rotation.Angle))
    box = copy.optimalBoundingBox(False)
    return box.ZMin, box.ZMax


def _cover(section, face, direction, station, solid):
    shape = section.copy().makeWires("Section")
    if solid:
        if not all(w.isClosed() for w in shape.Wires):
            raise ValueError("Close the profile before selecting a solid limit")
        shape = Part.makeFace(shape.Wires, "Part::FaceMakerBullseye")
    shape.translate(direction * station)
    common = shape.common(face)
    actual = common.Area if solid else common.Length
    expected = shape.Area if solid else shape.Length
    return isclose(expected, actual, abs_tol=1e-6, rel_tol=1e-8), actual


def _next(targets, section, origin, direction, sign, solid):
    """Choose the nearest full planar crossing, refusing a stepped partial stop."""
    candidates = []
    for body in targets:
        for face in body.Faces:
            if (
                isinstance(face.Surface, Part.Plane)
                and abs(face.normalAt(0, 0).dot(direction)) > 1 - 1e-9
            ):
                level = (center_of_mass(face) - origin).dot(direction)
                if sign * level > TOL:
                    candidates.append((level, face))
    for station, face in sorted(candidates, key=lambda pair: sign * pair[0]):
        covers, overlap = _cover(section, face, direction, station, solid)
        if not covers and overlap > TOL:
            raise ValueError(
                "The next face only covers part of the section. Select a complete plane"
            )
        if covers:
            # Reject prior nonplanar / inclined crossings rather than passing over them.
            test = section.copy().makeWires("Test")
            if solid:
                test = Part.makeFace(test.Wires, "Part::FaceMakerBullseye")
            tool = test.extrude(direction * station)
            for body in targets:
                touched = tool.common(body)
                measure = "Volume" if solid else "Area"
                amount = getattr(touched, measure)
                if amount > TOL and not isclose(
                    getattr(tool, measure), amount, abs_tol=1e-6, rel_tol=1e-8
                ):
                    raise ValueError(
                        "The next crossing is stepped or inclined. Select a limiting plane"
                    )
            return station
    raise ValueError("No complete planar face ahead of the section")


def _selected(raw, key, section, origin, direction, frames, shapes, mode, sign):
    ref = raw[key]
    plane = frames.get(ref)
    if not plane and ref in shapes and shapes[ref].Faces and mode != "Until Extended":
        if raw["draft_angle"] or raw["back_angle"] or raw["angle_option"] == "Multiple":
            raise ValueError("Choose a specific limiting face or plane for a drafted extrusion")
        return _next([shapes[ref]], section, origin, direction, sign, raw["output"] == "Solid")
    if not plane:
        raise ValueError("Choose the limiting face or datum plane")
    normal = Vector(*plane.z)
    cosine = normal.dot(direction)
    if abs(cosine) < 1 - 1e-9:
        raise ValueError("The limiting plane must be normal to the extrusion direction")
    station = normal.dot(Vector(*plane.o) - origin) / cosine
    owner, _, name = ref.partition(".")
    if mode != "Until Extended" and owner in shapes and shapes[owner].Faces:
        face = (shapes[owner].Faces[0] if not name else
                next((face for tag, _, face in all_planes(shapes[owner]) if tag == name), None))
        if (
            face is not None
            and not _cover(section, face, direction, station, raw["output"] == "Solid")[0]
        ):
            raise ValueError("The selected face does not cover the section. Choose Until Extended")
    return station


def extent(args, v, section, axis, frames, shapes):
    raw = v.raw
    start_mode = raw["start_limit"]
    limit = raw["limit"]
    if limit not in LINEAR or start_mode not in STARTS:
        raise ValueError("Choose valid start and end limits")
    if limit == "Symmetric":
        end = v.number("end") / 2
        return -end, end
    origin = Vector(*section_center(section))
    direction = Vector(*axis.z)
    legacy = "start_limit" not in args and limit == "Through All"
    if legacy:
        start_mode = "Through All"
    if any(mode in (*SELECTED, "Until Next") for mode in (start_mode, limit)):
        low, high = projected(section, origin, direction)
        if high - low > 1e-6:
            raise ValueError(
                "A selected or next limit needs a section normal to the extrusion direction"
            )

    def side(mode, sign):
        if mode == "Value":
            return v.number("start" if sign == -1 else "end")
        offset = v.number("start_offset" if sign == -1 and not legacy else "limit_offset")
        if mode in SELECTED:
            return (
                _selected(
                    raw,
                    "start_ref" if sign == -1 else "end_plane",
                    section,
                    origin,
                    direction,
                    frames,
                    shapes,
                    mode,
                    sign,
                )
                + offset
            )
        targets = _scope(raw, shapes)
        if mode == "Until Next":
            if v.number("draft_angle", "angle"):
                raise ValueError("Use a fixed plane or distance with draft")
            return (
                _next(targets, section, origin, direction, sign, raw["output"] == "Solid") + offset
            )
        if offset < 0:
            raise ValueError("Through All allowance cannot be negative")
        positions = [projected(body, origin, direction) for body in targets]
        low = min(a for a, b in positions)
        high = max(b for a, b in positions)
        bottom, top = projected(section, origin, direction)
        margin = max(1e-4, (high - low) * 1e-5) + offset
        return low - top - margin if sign == -1 else high - bottom + margin

    start = side(start_mode, -1)
    end = start + v.number("end") if limit == "From Start" else side(limit, 1)
    return start, end
