"""Construct an open shell at a tangent lip without dropping its cylindrical wall."""

import Part

from core.cad_values import bounds, center_of_mass, point
from direct.seeds import cylinder_kind
from .solids import panel, solid, volume


def lips(body, face):
    """Find cylindrical rounds tangent along the edge of a planar opening."""
    found = []
    n = face.normalAt(0, 0)
    for edge in face.Edges:
        if not isinstance(edge.Curve, Part.Line):
            continue
        for other in body.ancestorsOfType(edge, Part.Face):
            if not isinstance(other.Surface, Part.Cylinder):
                continue
            uv = other.Surface.parameter(center_of_mass(edge))
            if other.normalAt(*uv).dot(n) > 1 - 1e-9:
                found.append(other)
    return found


def collapsed(body, amount, tolerance):
    return [f for f in body.Faces if isinstance(f.Surface, Part.Cylinder)
            and cylinder_kind(f) == "Round" and f.Surface.Radius <= amount + tolerance]


def patch(body, rounds):
    # Replace only convex quarter rounds which disappear on the inside.
    try:
        sharp = solid(body.defeaturing(rounds))
        if (sharp.Volume <= body.Volume or len(sharp.Faces) != len(body.Faces) - len(rounds)
                or body.cut(sharp).Solids):
            raise ValueError("The blend cannot be replaced by its neighboring supports")
        return sharp
    except (Part.OCCError, RuntimeError, ValueError) as exc:
        raise ValueError("The collapsing rounds require a smaller thickness") from exc


def _cap(shape, normal, level, tolerance):
    candidates = [f for f in shape.Faces if isinstance(f.Surface, Part.Plane)
                  and f.normalAt(0, 0).dot(normal) > 1 - 1e-9
                  and abs(center_of_mass(f).dot(normal) - level) <= tolerance]
    if len(candidates) != 1:
        raise ValueError("The opening has no unique matching offset face")
    return candidates[0]


def hollow_lip(body, cap, inside, outside, tolerance, mode, repair):
    """Extend an opening through its offset cap or trim an outward offset flush."""
    n = cap.normalAt(0, 0)
    origin = center_of_mass(cap)
    level = origin.dot(n)
    if any(n.dot(point(v)) > level + tolerance for v in body.Vertexes):
        raise ValueError("Choose an outermost opening for a tangent lip")
    if mode == "Extend tangent face" and inside:
        raise ValueError("Extend tangent face requires outward walls at a convex lip")
    outer = solid(body.makeOffsetShape(outside, tolerance, join=2)) if outside else body
    cavity = body
    if inside:
        failed = collapsed(body, inside, tolerance)
        if failed and not repair:
            raise ValueError("Thickness consumes the round. Enable patch repair or reduce thickness")
        source = patch(body, failed) if failed else body
        cavity = solid(source.makeOffsetShape(-inside, tolerance, join=2))
        if not 0 < cavity.Volume < body.Volume or cavity.cut(body).Solids:
            raise ValueError("The offset has breached the original wall")
    opening = _cap(cavity, n, level - inside, tolerance)
    if mode == "Extend tangent face":
        # At an outward offset the new arc intersects the original opening plane.
        clip = panel(outer, origin, n).extrude(n * (bounds(outer).DiagonalLength + 1))
        outer = solid(outer.cut(clip))
        result = solid(outer.cut(cavity).removeSplitter())
        return volume(result, outer.Volume - cavity.Volume)
    travel = inside + outside
    pierce = opening.extrude(n * travel)
    cutout = solid(cavity.fuse(pierce))
    result = solid(outer.cut(cutout).removeSplitter())
    if not result.Volume < outer.Volume - cavity.Volume:
        raise ValueError("Could not pierce the shell opening")
    return volume(result, outer.Volume - cavity.Volume - opening.Area * travel)
