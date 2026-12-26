"""An editable, six-axis UR10e fixture. Dimensions are in mm, angles in degrees.

The UR base coordinate convention is used throughout. Each hinge uses a
local Z axis. The last link's origin is the flange center.
The measured STEP variant is built in ur10e_step. The small example uses only
original analytic shapes, intended to show the kinematic chain offline.
"""

from math import radians
from core import design as graph
from core.frames import ABS, Frame, X, Y, Z, ZERO
from core.model import Document
from core.rigid import compose, inverse, pose, relative
from .solver import mate


NAMES = ("Base", "Shoulder", "Upper arm", "Forearm", "Wrist 1", "Wrist 2", "Wrist 3")
JOINTS = ("Shoulder pan", "Shoulder lift", "Elbow", "Wrist 1", "Wrist 2", "Wrist 3")
LIMITS = (360, 360, 180, 360, 360, 360)
READY = (12, -78, 102, -114, -87, 15)
AS_SUPPLIED = (0, -90, 0, -90, 0, 0)
STEEL = (.65, .72, .79)
BLUE = (.22, .60, .82)
SLATE = (.12, .23, .32)


def joint_frames(*, shoulder=180.7, upper=612.7, forearm=571.55,
                 wrist=174.15, wrist_distance=119.85, flange=116.55):
    """Parent-local frames, before each hinge rotates. See docs/UR10E.md."""
    return (
        Frame((0, 0, shoulder)),
        Frame(ZERO, X, Z, (0, -1, 0)),
        Frame((-upper, 0, 0)),
        Frame((-forearm, 0, wrist)),
        Frame((0, -wrist_distance, 0), X, Z, (0, -1, 0)),
        Frame((0, flange, 0), X, (0, 0, -1), Y),
    )


def frames(angles, axes):
    frames = [ABS]
    for axis, deg in zip(axes, angles, strict=True):
        frames.append(compose(frames[-1], axis.offset(ZERO, (0, 0, radians(deg)))))
    return frames


def assemble(design, axes, angles, *, placements=(ABS,) * 7):
    """Attach the six incoming hinge drivers in one native edit, on a fresh graph."""
    root = design[graph.ROOT]
    pieces = root["components"]
    if len(pieces) != 7 or root["mates"] or len({c["definition"] for c in pieces}) != 7:
        raise ValueError("Expected seven independent UR10e links")
    nodes = {}
    pieces[0]["fixed"] = True
    for c, name, f, basis in zip(pieces, NAMES, frames(angles, axes), placements, strict=True):
        c.update(name=name, pose=pose(compose(f, basis)))

    def reference(part, name, frame):
        key = graph.token("D")
        nodes[key] = dict(kind="csys", mode="frozen", capture=pose(frame),
                          name=name, scale=1.25, grid=0)
        design[part["definition"]]["datums"].append(key)
        return key + ".Z"

    for i, (axis, angle, limit, name) in enumerate(zip(axes, angles, LIMITS, JOINTS, strict=True)):
        parent, child = pieces[i:i + 2]
        joint = f"J{i + 1} · {name}"
        remote = reference(parent, joint, relative(placements[i], axis))
        local = "ABS.Z" if placements[i+1] == ABS else reference(
            child, joint + " · Link", inverse(placements[i+1]))
        drive = dict(kind="Driver", value=angle, minimum=-limit, maximum=limit)
        root["mates"].append(mate("Hinge", child["id"], parent["id"],
                                  local, remote, name=joint, motion=drive))
    doc = Document()
    try:
        doc.commit(doc.plan_design(design, nodes=nodes))
        doc.host.clearUndos()
        return doc
    except Exception:
        doc.close()
        raise


def example(angles=READY):
    """Small analytic surrogate for regression tests and an offline training aid."""
    import Part
    from FreeCAD import Vector

    design = graph.empty()
    root = design[graph.ROOT]
    root["name"] = "UR10e · Kinematic example"
    links = []
    for name in NAMES:
        key = graph.token("P")
        design[key] = graph.part(name)
        root["components"].append(graph.component(key, name))
        links.append(design[key]["features"])

    def drum(i, label, start, end, radius, rgb=STEEL, bore=0):
        a, b = Vector(*start), Vector(*end)
        v = b - a
        shape = Part.makeCylinder(radius, v.Length, a, v)
        if bore:
            shape = shape.cut(Part.makeCylinder(bore, v.Length, a, v))
        links[i].append(graph.feature("imported", label, {"brep": graph.packed_shape(shape)},
                                      color=list(rgb)))

    def z(i, label, x, lo, hi, r, rgb=STEEL, bore=0):
        drum(i, label, (x, 0, lo), (x, 0, hi), r, rgb, bore)

    def y(i, label, lo, hi, r, rgb=STEEL):
        drum(i, label, (0, lo, 0), (0, hi, 0), r, rgb)

    z(0, "Mount", 0, 0, 15, 95, SLATE)
    z(0, "Pedestal", 0, 15, 92, 77)
    z(0, "Pan ring", 0, 92, 99, 72, BLUE)
    z(1, "Turret", 0, -81.7, 0, 68)
    y(1, "Lift axle", -94, 70, 74)
    y(1, "Pan cap", 70, 78, 65, BLUE)
    for i, x, h, a, b, radius, radius2, tube in (
        (2, -612.7, 176, 94, 112, 75, 58, 50),
        (3, -571.55, 38.8, 112, 95, 58, 45, 38),
    ):
        sign = 1 if i == 2 else -1
        for label, dx, z0, r in (("Input", 0, a, radius), ("Output", x, b, radius2)):
            end = h + sign * (r + 9)
            z(i, label + " drum", dx, z0, end, r)
            z(i, label + " cap", dx, end, end + sign * 7, r * .91, BLUE)
        drum(i, "Arm", (0, 0, h), (x, 0, h), tube)
    z(4, "Wrist pivot", 0, -79.15, 37, 45)
    z(4, "Pivot cap", 0, 37, 43, 39, BLUE)
    y(4, "Elbow", -57, 0, 43)
    z(5, "Pitch", 0, -62.85, 38, 45)
    z(5, "Pitch cap", 0, 38, 44, 39, BLUE)
    y(5, "Roll shaft", 0, 57, 43)
    z(6, "Roll", 0, -59.55, -16, 44)
    z(6, "Tool ring", 0, -16, -11, 41, BLUE)
    z(6, "Tool flange", 0, -11, 0, 32, SLATE, 14)
    doc = assemble(design, joint_frames(), angles)
    doc.saved = doc.state()
    return doc
