"""Panel details in a right-handed frame on a selected planar face."""

from math import isclose

from FreeCAD import Vector
import Part

from core.frames import Frame
from core.rigid import inverse
from modeling.sections import TOL, placed
from .profiles import _boolean, footprint as profile_face
from .solids import plane_normal, solid


def nonnegative(v, key):
    d = v.number(key)
    if d < 0:
        raise ValueError(f"Enter a nonnegative {key}")
    return d


def outside_clearance(tool, body, face, wall):
    """The closest non-entry face can be an interior bore or cavity."""
    other = Part.makeCompound([f for f in body.Faces if not f.isSame(face)])
    distance = tool.distToShape(other)[0]
    if distance < TOL or distance + TOL < wall:
        raise ValueError(
            f"Remaining wall {distance:.6g} mm. Keep at least {wall:.6g} mm clear of other faces"
        )


def _frame(face):
    z = plane_normal(face)
    x = Vector(1, 0, 0)
    if x.cross(z).Length < TOL:
        x = Vector(0, 1, 0)
    y = z.cross(x).normalize()
    x = y.cross(z)
    return Frame(tuple(face.CenterOfMass), tuple(x), tuple(y), tuple(z))


def _slab(length, width, height, top=0):
    return Part.makeBox(length, width, height, Vector(-length / 2, -width / 2, top - height))


def _flange(length, v):
    thickness = v.positive("thickness")
    left, right = v.positive("height"), v.positive("end_height")
    relief = nonnegative(v, "relief")
    if relief >= min(left, right, length / 2) - TOL:
        raise ValueError("Keep the relief smaller than both end heights and half the flange length")
    a = Vector(-length / 2, -thickness / 2, 0)
    b = a + Vector(length, 0, 0)
    edges = Part.makePolygon([a, b, b + Vector(0, 0, right), a + Vector(0, 0, left), a])
    tool = Part.Face(edges).extrude(Vector(0, thickness, 0))
    if relief > TOL:
        cuts = [Part.makeCylinder(relief, thickness, center, Vector(0, 1, 0)) for center in (a, b)]
        tool = solid(tool.cut(tuple(cuts)).removeSplitter())
    return tool, (length - 2 * relief) * thickness


def _rib(length, v):
    height, thickness = v.positive("height"), v.positive("thickness")
    count = v.count("count", 0, 250)
    tool = _slab(length, thickness, height, height)
    if count:
        diameter = v.positive("diameter")
        wall = v.positive("minimum_wall")
        # Divide the unused length equally between adjacent holes and ends.
        gap = (length - count * diameter) / (count + 1)
        if min(gap, (height - diameter) * 0.5) + TOL < wall:
            raise ValueError("Reduce the opening diameter or count to maintain the minimum wall")
        tools = []
        for i in range(count):
            x = -length / 2 + gap + diameter / 2 + i * (diameter + gap)
            axis = Vector(x, -thickness / 2, height / 2)
            tools.append(Part.makeCylinder(diameter / 2, thickness, axis, Vector(0, 1, 0)))
        tool = solid(tool.cut(tuple(tools)).removeSplitter())
    return tool, length * thickness


def _shelf(length, v):
    thickness, web = v.positive("thickness"), v.positive("web")
    width, height = v.positive("width"), v.positive("height")
    if 2 * web >= length - TOL:
        raise ValueError("Separate the two shelf webs")
    # The projection runs along +Z. Both triangular braces reach the outer edge.
    root = (height - thickness) / 2
    plate = Part.makeBox(length, thickness, width, Vector(-length / 2, root, 0))
    supports = []
    for x in (-length / 2, length / 2 - web):
        p = Vector(x, root, 0)
        outline = Part.makePolygon([p, p - Vector(0, height, 0), p + Vector(0, 0, width), p])
        supports.append(Part.Face(outline).extrude(Vector(web, 0, 0)))
    tool = solid(plate.fuse(tuple(supports)).removeSplitter())
    return tool, length * thickness + 2 * web * height


def _step(length, v):
    width, ledge = v.positive("width"), v.positive("ledge")
    upper, lower = v.positive("depth"), v.positive("floor_depth")
    if lower <= upper + TOL or 2 * ledge >= min(length, width) - TOL:
        raise ValueError("Use an inset smaller than half the footprint and a deeper floor")
    first = _slab(length, width, upper)
    second = _slab(length - 2 * ledge, width - 2 * ledge, lower - upper, -upper)
    return solid(first.fuse(second).removeSplitter()), length * width


def _blended(length, v):
    width, depth = v.positive("width"), v.positive("depth")
    corner, floor = v.positive("corner_radius"), v.positive("floor_radius")
    if 2 * corner >= min(length, width) - TOL or floor >= min(corner, depth) - TOL:
        raise ValueError(
            "Use a smaller corner radius and a floor radius below both depth and corner radius"
        )
    block = _slab(length, width, depth)
    vertical = [e for e in block.Edges if e.BoundBox.ZLength > TOL]
    outline = solid(block.makeFillet(corner, vertical))
    return _floor(outline, depth, floor)


def _floor(outline, depth, floor):
    if floor >= depth - TOL:
        raise ValueError("Keep the floor radius smaller than the depth")
    bottom = [e for e in outline.Edges if e.BoundBox.ZMax < -depth + TOL]
    tool = solid(outline.makeFillet(floor, bottom))
    plans = [
        f for f in tool.Faces if isinstance(f.Surface, Part.Plane) and f.normalAt(0, 0).z > 1 - TOL
    ]
    if len(plans) != 1:
        raise ValueError("The floor blend changes the opening. Reduce the radius")
    return tool, plans[0].Area


_TOOLS = {
    "aerospace_flange": _flange,
    "aerospace_rib": _rib,
    "aerospace_shelf": _shelf,
    "aerospace_step": _step,
    "blended_pocket": _blended,
}


def detail(op, body, face, v, section=None):
    anchor = _frame(face)
    frame = anchor.offset((v.number("x"), v.number("y"), 0), (0, 0, v.number("rotation", "angle")))
    clearance = nonnegative(v, "clearance")
    if section is None:
        tool, expected = _TOOLS[op](v.positive("length"), v)
    else:
        outline = profile_face(placed(section, inverse(anchor)), Vector(0, 0, 1))
        outline.translate(Vector(0, 0, -outline.CenterOfMass.z))
        depth = v.positive("depth")
        tool, expected = _floor(
            solid(outline.extrude(Vector(0, 0, -depth))), depth, v.positive("floor_radius")
        )
    placed(tool, frame)
    footprint = face.common(tool)
    if not footprint.Faces or not isclose(footprint.Area, expected, rel_tol=1e-8, abs_tol=1e-7):
        raise ValueError("The full footprint must lie on the chosen face without crossing openings")
    gap = footprint.distToShape(Part.makeCompound(face.Edges))[0]
    if gap + TOL < clearance:
        raise ValueError(f"Face boundary clearance {gap:.6g} mm is below {clearance:.6g} mm")
    add = op not in ("aerospace_step", "blended_pocket")
    if not add:
        outside_clearance(tool, body, face, v.positive("minimum_wall"))
    return _boolean(body, tool, add)
