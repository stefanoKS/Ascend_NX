"""Two-wall joints in the tab frame, with the identical blanks used on development."""

from dataclasses import dataclass, replace
from math import cos, sin, pi, sqrt

from FreeCAD import Vector
import Part

from modeling.sections import TOL, placed
from .fields import CORNERS, TREATMENTS, NOTCHES, ENDS


@dataclass(frozen=True)
class Joint:
    treatment: str
    seam: float
    notch: str
    size: float


def set_corner(sheet, name, v):
    if name not in CORNERS or not set(CORNERS[name]) <= set(sheet.branches):
        raise ValueError("Choose two adjacent flanged sides of this tab")
    mode = v.raw["treatment"]
    notch = v.raw["notch"]
    if mode not in TREATMENTS or notch not in NOTCHES:
        raise ValueError("Choose a recognized corner and relief profile")
    seam = v.positive("seam") if mode != "Open" else 0
    size = v.positive("size") if notch != "None" else 0
    if not size and mode == "Open":
        sheet.joints.pop(name, None)
    else:
        sheet.joints[name] = Joint(mode, seam, notch, size)


def rip(sheet, edge, end, gap):
    if end not in ENDS or gap <= TOL:
        raise ValueError("Select a closed end and enter a positive seam width")
    found = False
    for name, joint in sheet.joints.items():
        if joint.treatment == "Open" or edge not in CORNERS[name]:
            continue
        side = "Finish" if edge == CORNERS[name][0] else "Start"
        if end in (side, "Both"):
            sheet.joints[name] = replace(joint, seam=gap)
            found = True
    if not found:
        raise ValueError("Choose an end with a closed corner before changing its seam")


def _joint_limits(sheet, name, joint):
    a, b = (sheet.branches[key] for key in CORNERS[name])
    if len(a.bends) != 1 or len(b.bends) != 1:
        raise ValueError(name + " · Treat adjacent single walls before adding returns")
    first, second = a.bends[0], b.bends[0]
    if abs(first.angle - second.angle) > TOL or abs(first.radius - second.radius) > TOL:
        raise ValueError(name + " · Adjacent bends need matching angle, direction and radius")
    if first.finish_miter or second.start_miter:
        raise ValueError(name + " · Reset the matching end miters before closing this corner")
    angle = abs(first.angle)
    r = first.radius
    t = sheet.rules.thickness
    if joint.treatment == "Miter":
        # Each inner wall is held seam/sqrt(2) back from the bisector.
        # The radius contributes r*sin(angle) and the leg advances cos(angle).
        root = r * sin(angle) - joint.seam / sqrt(2)

        def end(length):
            return root, root + length * cos(angle)

        return end(first.length2), end(second.length)
    if abs(angle - pi / 2) > TOL:
        raise ValueError(name + " · Overlap needs two 90 degree bends")
    full = (r + t, r + t)
    short = (r - joint.seam, r - joint.seam)
    return (full, short) if joint.treatment == "Overlap first" else (short, full)


def limits(sheet):
    """Compute root setbacks and leg extensions independently for each end."""
    offsets = {
        (edge, side): getattr(branch, side)
        for edge, branch in sheet.branches.items()
        for side in ("start", "finish")
    }
    ends = {}
    for name, joint in sheet.joints.items():
        a, b = CORNERS[name]
        keys = ((a, "finish"), (b, "start"))
        for key in keys:
            edge, side = key
            if getattr(sheet.branches[edge], "relief_" + side) and joint.size:
                raise ValueError(name + " · Use one relief per end")
            offsets[key] = max(offsets[key], joint.size)
        if joint.treatment != "Open":
            for key, extension in zip(keys, _joint_limits(sheet, name, joint)):
                ends[key] = tuple(value + offsets[key] for value in extension)
    return offsets, ends


def notch(base, frame, joint, t):
    """Remove a corner of the web inward from the intersection of its two supports."""
    size = joint.size
    if not size:
        return base
    if joint.notch == "Circular":
        tool = Part.makeCylinder(size, 3 * t, Vector(0, 0, -1.5 * t))
        expected = pi * size**2 * t / 4
    elif joint.notch == "V":
        points = [Vector(x, y, -1.5 * t) for x, y in ((0, 0), (-size, 0), (0, -size), (0, 0))]
        tool = Part.Face(Part.makePolygon(points)).extrude(Vector(0, 0, 3 * t))
        expected = size**2 * t / 2
    else:
        tool = Part.makeBox(size, size, 3 * t, Vector(-size, -size, -1.5 * t))
        expected = size**2 * t
    result = base.cut(placed(tool, frame))
    if abs(result.Volume - base.Volume + expected) > max(1e-6, expected * 1e-7):
        raise ValueError("The corner notch crosses an opening or edge of the web")
    return result


def relief(y, width, depth, t, style):
    if style == "Square":
        return Part.makeBox(depth, width, 3 * t, Vector(-depth, y, -1.5 * t))
    if style == "V":
        points = [
            Vector(x, y + u, -1.5 * t) for x, u in ((0, 0), (-depth, width / 2), (0, width), (0, 0))
        ]
        return Part.Face(Part.makePolygon(points)).extrude(Vector(0, 0, 3 * t))
    if style != "Round" or depth < width / 2:
        raise ValueError("For a round relief, use depth at least half the width")
    length = depth - width / 2
    cap = Part.makeCylinder(width / 2, 3 * t, Vector(-length, y + width / 2, -1.5 * t))
    if length <= TOL:
        return cap
    return cap.fuse(
        Part.makeBox(length, width, 3 * t, Vector(-length, y, -1.5 * t))
    ).removeSplitter()
