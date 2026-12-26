"""Vertical exact supports under trimmed planar faces in build coordinates."""

from math import floor, pi
import Part
from FreeCAD import Vector

from .frames import EPS, boundary


def overlap(first, second):
    a, b = boundary(first), boundary(second)
    if any(
        min(getattr(a, k + "Max"), getattr(b, k + "Max"))
        - max(getattr(a, k + "Min"), getattr(b, k + "Min"))
        <= EPS
        for k in "XYZ"
    ):
        return False
    common = first.common(second)
    if common.isNull():
        return False
    if not common.isValid():
        raise ValueError("Failed to check build intersections")
    return any(s.Volume > 1e-7 for s in common.Solids)


def envelope(face, gap):
    top = face.translated(Vector(0, 0, -gap))
    b = boundary(top)
    if b.ZMin <= EPS:
        raise ValueError("Lift the part higher than the contact gap at this face")
    prism = top.extrude(Vector(0, 0, -b.ZMax - 1))
    block = Part.makeBox(
        b.XLength + 2, b.YLength + 2, b.ZMax + 1, Vector(b.XMin - 1, b.YMin - 1, 0)
    )
    result = prism.common(block)
    n = top.normalAt(0, 0)
    from core.cad_values import center_of_mass

    expected = top.Area * abs(n.z) * center_of_mass(top).z
    if (
        len(result.Solids) != 1
        or not result.isValid()
        or abs(result.Volume - expected) > 1e-6 * expected
    ):
        raise ValueError("Could not extend the selected face to the bed")
    return result.Solids[0]


def columns(solid, face, gap, round_post, diameter, pitch):
    # Keep only pillars with an entire footprint inside the trimmed region.
    from core.cad_values import center_of_mass

    b = boundary(solid)
    nx, ny = (floor((v - diameter) / pitch) + 1 for v in (b.XLength, b.YLength))
    if nx <= 0 or ny <= 0 or nx * ny > 256:
        raise ValueError("Use a smaller post or larger pitch. Allow 1 to 256 grid sites per face")
    area = (pi / 4 if round_post else 1) * diameter**2
    n = face.normalAt(0, 0)
    p = center_of_mass(face)
    posts = []
    for i in range(nx):
        x = (b.XMin + b.XMax + (2 * i + 1 - nx) * pitch) / 2
        for j in range(ny):
            y = (b.YMin + b.YMax + (2 * j + 1 - ny) * pitch) / 2
            height = p.z - gap - ((x - p.x) * n.x + (y - p.y) * n.y) / n.z
            if height <= EPS:
                continue
            stock = (
                Part.makeCylinder(diameter / 2, b.ZMax + 1, Vector(x, y, 0))
                if round_post
                else Part.makeBox(
                    diameter, diameter, b.ZMax + 1, Vector(x - diameter / 2, y - diameter / 2, 0)
                )
            )
            clipped = solid.common(stock)
            if not clipped.Solids or abs(clipped.Volume - area * height) > 1e-7 * area * height:
                continue
            if not clipped.isValid() or len(clipped.Solids) != 1:
                raise ValueError("Invalid support column at a boundary")
            posts.append(clipped.Solids[0])
    if not posts:
        raise ValueError(
            "No complete post fits this region. Reduce the diameter or use a solid block"
        )
    return Part.makeCompound(posts)


def supports(items, faces, v):
    out = []
    style = v.raw["style"]
    gap = v.number("clearance")
    if gap < 0:
        raise ValueError("Contact gap cannot be negative")
    if style != "Block":
        diameter, pitch = v.positive("diameter"), v.positive("pitch")
        if pitch <= diameter + EPS:
            raise ValueError("Pitch must exceed the post diameter or width")
    for face in faces:
        solid = envelope(face, gap)
        if style != "Block":
            solid = columns(solid, face, gap, style == "Round", diameter, pitch)
        if sum(len(old.Solids) for old in out) + len(solid.Solids) > 512:
            raise ValueError("Use at most 512 support solids per tray")
        if any(overlap(solid, body) for body in items):
            raise ValueError("A support crosses model geometry. Pick another face or orientation")
        if any(overlap(solid, other) for other in out):
            raise ValueError("Overlapping supports. Deselect one of the faces")
        out.append(solid)
    return out
