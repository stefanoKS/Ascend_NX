"""Exact pocket, slot, boss and groove tools in the work part's coordinates."""

from math import atan2, pi, tan
import Part
from FreeCAD import Vector

from core.cad_values import center_of_mass, location, point
from core.frames import ABS
from core.rigid import inverse
from modeling.extents.extrusion_draft import draft
from modeling.sections import Inputs, TOL, placed

from .fields import CUT_CHOICES, CUT_OPTIONS
from .profiles import _boolean, _contact, footprint
from .slot_shapes import groove, straight_slot
from .solids import solid


def values(op, raw, q):
    settings = CUT_OPTIONS[op] | raw
    if op == "pocket" and "pocket_type" not in raw and raw.get("profile"):
        settings["pocket_type"] = "Profile"
    for key, allowed in CUT_CHOICES.items():
        if key in settings and settings[key] not in allowed:
            raise ValueError("Choose a valid " + key.replace("_", " "))
    return Inputs(settings, q)


def plane_coordinate(plane, ref, coordinate):
    """Offsets follow positive support X/Y even if two side faces point apart."""
    i = 0 if coordinate == "x_plane" else 1
    if abs(plane.local_vector(ref.z)[i]) < 1 - 1e-10:
        name = "X" if i == 0 else "Y"
        raise ValueError(f"Choose a reference perpendicular to the entry plane's {name} direction")
    return plane.local_point(ref.o)[i]


def placement(body, plane, v, position, direction, profile=None, x_plane=None, y_plane=None):
    """Retain profile coordinates for old projects. Point placement locates its centroid."""
    x, y = v.number("x"), v.number("y")
    if position:
        origin = position.o
    elif v.flag("center_on_body"):
        origin = tuple(center_of_mass(body))
    elif profile is not None:
        origin = tuple(center_of_mass(profile))
    else:
        origin = plane.o
    u, w, _ = plane.local_point(origin)
    if x_plane:
        u = plane_coordinate(plane, x_plane, "x_plane")
    if y_plane:
        w = plane_coordinate(plane, y_plane, "y_plane")
    center = Vector(*plane.point((x + u, y + w, 0)))
    displacement = _contact(body, center, Vector(*plane.z))
    if v.raw["plane"].startswith(v.raw["target"] + ".") and displacement.Length > TOL:
        raise ValueError("The footprint must lie on the selected entry face")
    angle = v.number("rotation", "angle") if "rotation" in v.raw else 0
    if direction:
        a, b, _ = plane.local_vector(direction.z)
        if a * a + b * b <= 1e-14:
            raise ValueError("Project a direction that is not normal to the entry plane")
        angle += atan2(b, a)
    height = displacement.dot(Vector(*plane.z))
    return plane.offset((x + u, y + w, height), (0, 0, angle))


def _edge_radius(shape, z, r, limit):
    if r < 0 or r >= limit - TOL:
        raise ValueError(
            "Use a nonnegative edge radius smaller than the feature depth and available width"
        )
    if r == 0:
        return shape
    if r <= TOL:
        raise ValueError("Enter zero or a larger edge radius")
    edges = [
        e
        for e in shape.Edges
        if all(abs(point(p).z - z) <= TOL for p in e.Vertexes)
        and abs(center_of_mass(e).z - z) <= TOL
    ]
    if not edges:
        raise ValueError("No planar end rim to round")
    result = solid(shape.makeFillet(r, edges))
    if not any(
        isinstance(f.Surface, Part.Plane) and abs(center_of_mass(f).z - z) <= TOL
        for f in result.Faces
    ):
        raise ValueError("Reduce the radius to leave a planar end")
    return result


def _taper(v):
    a = v.number("taper", "angle")
    if abs(a) >= pi / 2 - 1e-5:
        raise ValueError("Taper must be between −90° and 90°")
    return a


def _tapered_rectangle(x, y, d, a, floor):
    """Cross two prisms so OCCT retains analytic planar supports for edge blends."""
    r = d * tan(a)
    if min(x, y) - r <= TOL:
        raise ValueError("Taper collapses the floor of the pocket")

    def slab(w, span, swap):
        p = 1 + max(span, span - r)
        front = [
            Vector(-p, u, z) if swap else Vector(u, -p, z)
            for u, z in ((-w, 0), (w, 0), (w - r, -d), (-w + r, -d))
        ]
        body = Part.Face(Part.makePolygon(front + front[:1])).extrude(
            Vector(2 * p, 0, 0) if swap else Vector(0, 2 * p, 0)
        )
        if floor:
            # Blend each flank independently before the intersection. This
            # leaves analytic cylindrical floors under sharp plan corners.
            rims = []
            for edge in body.Edges:
                mid = center_of_mass(edge)
                if abs(mid.z + d) < TOL and abs(mid.x if swap else mid.y) < TOL:
                    rims.append(edge)
            if len(rims) != 2:
                raise ValueError("Could not identify the two parallel floor edges")
            return solid(body.makeFillet(floor, rims))
        return body

    return solid(slab(x, y, False).common(slab(y, x, True)))


def pocket(body, entry, v, profile=None):
    d = v.positive("depth")
    shape = v.raw["pocket_type"]
    a = _taper(v)
    radius = v.number("floor_radius")
    if radius < 0 or radius >= d - TOL or 0 < radius <= TOL:
        raise ValueError("Use zero or a positive floor radius smaller than the depth")
    if shape == "Profile":
        if profile is None:
            raise ValueError("Choose a closed parallel profile")
        face = profile
    elif shape == "Circular":
        face = Part.Face(Part.Wire(Part.makeCircle(v.positive("diameter") / 2)))
    else:
        x, y = v.positive("length") / 2, v.positive("width") / 2
        corners = [Vector(u * x, w * y, 0) for u, w in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        face = Part.Face(Part.makePolygon(corners + corners[:1]))
    if abs(a) > 1e-9 and shape == "Rectangular":
        blend = radius if not v.number("corner_radius") else 0
        tool = _tapered_rectangle(x, y, d, a, blend)
        if blend:
            radius = 0
    elif abs(a) > 1e-9:
        if len(face.Wires) != 1:
            raise ValueError("Use zero taper with a pocket containing islands")
        height = Inputs(dict(start=0, end=v.raw["depth"], output="Solid"), v.q)
        tool = draft(height, face.OuterWire, ABS.reversed(), -a)
    else:
        tool = face.extrude(Vector(0, 0, -d))
    if shape == "Rectangular":
        r = v.number("corner_radius")
        if r < 0 or r >= min(x, y) - max(0, d * tan(a)) - TOL:
            raise ValueError("Keep the corner radius below half the smaller end dimension")
        if r:
            walls = [
                e for e in tool.Edges if abs(point(e.Vertexes[0]).z - point(e.Vertexes[-1]).z) > TOL
            ]
            tool = solid(tool.makeFillet(r, walls))
    tool = placed(_edge_radius(solid(tool), -d, radius, d), entry)
    # Fillets between drafted walls and the floor add rational patches.
    # Their volume integrals are sensitive to repartitioning by a Boolean.
    # Check containment directly for those cutters instead of subtracting
    # two approximate integrals. Retain the single-solid and BOP checks.
    if radius and abs(a) > 1e-9:
        if tool.cut(body).Solids:
            raise ValueError("Keep the entire tapered pocket inside solid material")
        return _boolean(body, tool, False, full=False)
    return _boolean(body, tool, False)


def boss(body, entry, v):
    h, r = v.positive("height"), v.positive("diameter") / 2
    a = _taper(v)
    top = r - h * tan(a)
    if top <= TOL:
        raise ValueError("Taper collapses the top of the boss")
    tool = Part.makeCone(r, top, h) if abs(a) > 1e-9 else Part.makeCylinder(r, h)
    cap = v.number("radius")
    root = v.number("root_radius")
    if root < 0 or cap + root >= h - TOL:
        raise ValueError("Keep the top and root blends nonnegative with room for a wall")
    tool = _edge_radius(tool, h, cap, min(h, top))
    axis, origin = Vector(*entry.z), Vector(*entry.o)
    if a or root or cap:
        disk = Part.Face(Part.Wire(Part.makeCircle(r, origin, axis)))
        if abs(body.common(disk).Area - disk.Area) > max(TOL, disk.Area * 1e-8):
            raise ValueError("Keep the boss base fully inside the support")
    result = _boolean(body, placed(tool, entry), True)
    if root:
        seam = [
            e
            for e in result.Edges
            if isinstance(e.Curve, Part.Circle)
            and (location(e.Curve) - origin).Length <= TOL
            and abs(e.Curve.Radius - r) <= TOL
        ]
        if len(seam) != 1 or not seam[0].isClosed():
            raise ValueError("Choose an uninterrupted circular base for the root blend")
        result = solid(result.makeFillet(root, seam))
    bore = v.number("bore") / 2
    if bore < 0 or bore >= min(r, top - cap) - TOL:
        raise ValueError("Keep the bore inside the boss wall and top rim")
    if bore > 0:
        depth = v.number("bore_depth") or h
        if depth <= TOL or bore <= TOL:
            raise ValueError("Use a positive bore depth and diameter")
        start = origin + axis * (h - depth)
        result = _boolean(result, Part.makeCylinder(bore, depth, start, axis), False)
    return result


def build(op, body, raw, q, frame, shape):
    v = values(op, raw, q)

    def optional(key):
        return frame(key) if raw.get(key) else None

    if op == "groove":
        return groove(body, frame("axis"), v, optional("end_plane"))
    plane = frame("plane")
    contour = None
    if op == "pocket" and v.raw["pocket_type"] == "Profile":
        if not raw["profile"]:
            raise ValueError("Choose a closed parallel profile")
        contour = footprint(shape(raw["profile"]), Vector(*plane.z))
    entry = placement(
        body,
        plane,
        v,
        optional("position"),
        optional("direction"),
        contour,
        optional("x_plane"),
        optional("y_plane"),
    )
    if op == "slot_cut":
        return straight_slot(body, entry, v, optional("end_plane"))
    if op == "boss":
        return boss(body, entry, v)
    if contour is not None:
        # Preserve the source's direction in the base frame before applying
        # user rotation and translation through the new entry placement.
        placed(contour, inverse(plane))
        contour.translate(-center_of_mass(contour))
    return pocket(body, entry, v, contour)
