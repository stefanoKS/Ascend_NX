"""Exact inclined planar terminations for straight, undrafted extrusion."""

import Part
from FreeCAD import Vector

from core.cad_values import bounds, center_of_mass
from core.feature_inputs import section_center
from core.frames import along, dot
from core.topology import all_planes
from .extrusion_limits import extent, projected
from modeling.limits import SELECTED
from modeling.sections import Inputs, TOL


SIDES = (("start_limit", "start_ref", "start_offset"), ("limit", "end_plane", "limit_offset"))


def inclined(raw, axis, frames):
    if raw.get("limit") == "Symmetric":
        return False
    for mode, key, _ in SIDES:
        ref = frames.get(raw.get(key, ""))
        if raw.get(mode) in SELECTED and ref and abs(dot(ref.z, axis.z)) < 1 - 1e-9:
            return True
    return False


def _range(section, origin, base, gradient):
    length = gradient.Length
    if length <= 1e-12:
        return base, base
    low, high = projected(section, origin, gradient / length)
    return base + length * low, base + length * high


def stations(v, section, axis, frames, shapes):
    """Compute exact extrema of affine heights and their difference on every boundary."""
    if v.number("draft_angle", "angle") or v.number("back_angle", "angle"):
        raise ValueError(
            "Choose parallel limits with draft or remove the draft for an inclined stop"
        )
    origin = Vector(*section_center(section))
    z = Vector(*axis.z)
    a, b = projected(section, origin, z)
    if b - a > 1e-6:
        raise ValueError("Use a section normal to the extrusion direction for inclined limits")
    raw = dict(v.raw)
    gradients = [Vector(), Vector()]
    for i, (mode, key, offset) in enumerate(SIDES):
        if raw[mode] not in SELECTED:
            continue
        plane = frames.get(raw[key])
        if plane is None:
            raise ValueError("Choose a limiting face or datum plane")
        n = Vector(*plane.z)
        cos = n.dot(z)
        if abs(cos) <= 1e-6:
            raise ValueError("The extrusion direction runs parallel to the stop")
        if abs(cos) >= 1 - 1e-9:
            continue
        gradients[i] = z - n / cos
        base = n.dot(Vector(*plane.o) - origin) / cos + v.number(offset)
        raw[mode] = "Value"
        raw["end" if i else "start"] = f"{base:.16g} mm"
    if raw["limit"] == "From Start":
        gradients[1] = gradients[0]
    bases = extent(raw, Inputs(raw, v.q), section, axis, frames, shapes)
    gap = _range(section, origin, bases[1] - bases[0], gradients[1] - gradients[0])
    if gap[0] <= TOL and gap[1] >= -TOL:
        raise ValueError("The two stops meet or cross within the section")
    sign = 1 if gap[0] > TOL else -1
    cut_planes = {}
    envelope = list(bases)
    for i, (base, g) in enumerate(zip(bases, gradients)):
        if g.Length <= 1e-12:
            continue
        keep = sign if i == 0 else -sign
        # A frame's normal points into the retained volume.
        cut_planes["__trim" + str(i)] = along(tuple(origin + z * base), tuple((z - g) * keep))
        low, high = _range(section, origin, base, g)
        margin = max(1e-4, (high - low) * 1e-5)
        envelope[i] = low - margin if keep == 1 else high + margin
    return *envelope, cut_planes


def _half_space(tool, plane):
    # The prism reaches beyond every corner of the oversized sweep's own bounds.
    box = bounds(tool)
    origin = Vector(*plane.o)
    far = Vector(box.XMin, box.YMin, box.ZMin)
    r = (origin - far).Length + box.DiagonalLength + 1
    a, b = Vector(*plane.x) * r, Vector(*plane.y) * r
    ring = Part.makePolygon(
        [origin - a - b, origin + a - b, origin + a + b, origin - a + b, origin - a - b]
    )
    return Part.Face(ring).extrude(Vector(*plane.z) * r)


def clip(tool, frames, solid):
    for key in ("__trim0", "__trim1"):
        if key in frames:
            tool = tool.common(_half_space(tool, frames[key]))
            if tool.isNull() or not tool.Faces or not tool.isValid() or bool(tool.Solids) != solid:
                raise ValueError("The inclined stop does not retain a valid body")
            tool.check(True)
    return tool


def check_caps(tool, v, frames, shapes):
    """A bounded selected face must cover the real cap, including any draft."""
    z = Vector(*frames[v.raw["plane"]].z)
    solid = v.raw["output"] == "Solid"
    for mode, key, offset in SIDES:
        if v.raw[mode] not in ("Until Selected", "Offset from Selected") or v.raw["limit"] == "Symmetric":
            continue
        owner, _, tag = v.raw[key].partition(".")
        if owner not in shapes:
            continue
        if not tag and len(shapes[owner].Faces) > 1:
            # Whole-body stops were already checked by the full crossing test.
            continue
        face = (shapes[owner].Faces[0] if not tag else
                next((f for name, _, f in all_planes(shapes[owner]) if name == tag), None))
        if face is None:
            raise ValueError("Reselect a unique planar face")
        support = face.copy()
        support.translate(z * v.number(offset))
        origin, n = center_of_mass(support), support.normalAt(0, 0)
        if solid:
            cap = [
                f
                for f in tool.Faces
                if isinstance(f.Surface, Part.Plane)
                and f.normalAt(0, 0).cross(n).Length <= TOL
                and abs((center_of_mass(f) - origin).dot(n)) <= 1e-6
            ]
            measure = "Area"
        else:
            cap = [e for e in tool.Edges if max(map(abs, projected(e, origin, n))) <= 1e-6]
            measure = "Length"
        if not cap:
            raise ValueError("The selected face does not stop the extrusion")
        for piece in cap:
            # Comparing independently integrated ellipse lengths is unreliable.
            # A complete face leaves no uncovered boundary or area.
            if getattr(piece.cut(support), measure) > 1e-7:
                raise ValueError("The face does not cover the end profile. Choose Until Extended")
