"""Profile regions and exact open or closed thin sections for both sweeps."""

from itertools import combinations
from math import isclose
import Part
from FreeCAD import Vector

from core.cad_values import point, location
from .limits_profile import offset_wire
from modeling.sections import Inputs, TOL


def _loops(section):
    shape = section.copy().makeWires("Boundaries")
    if not 1 <= len(shape.Wires) <= 128:
        raise ValueError("Select between one and 128 connected section loops")
    try:
        shape.check(True)
    except ValueError as exc:
        raise ValueError("Remove touching, overlapping or self-intersecting boundaries") from exc
    return shape.Wires


def _face(wire):
    if not wire.isClosed():
        raise ValueError("Pick a region bounded by closed loops")
    face = Part.Face(wire)
    if not face.isValid() or face.Area <= TOL or not isinstance(face.Surface, Part.Plane):
        raise ValueError("Each boundary must enclose a positive planar area")
    face.check(True)
    return face


def prepare_regions(section, support=None):
    """Build the same exact partition for interactive picks and feature rebuilds."""
    from core.cad_values import axis
    from core.selection_rules import PlanarRegions

    # Keep the sweep's split limits while accepting open cutters. A single
    # closed wire was already supported without the multi-loop edge limit.
    wires = section.Wires
    single = len(wires) == 1 and wires[0].isClosed() and len(wires[0].Edges) == len(section.Edges)
    if sum(w.isClosed() for w in wires) > 32 or (not single and len(section.Edges) > 512):
        raise ValueError("Choose a simpler region source with at most 32 loops and 512 edges")
    profile = PlanarRegions(section)
    if support is not None and axis(profile.plane).cross(Vector(*support.z)).Length > TOL:
        raise ValueError("Choose a sketch or planar face, or use a datum point")
    return profile


def _point_wires(section, v, support, frames):
    if v.raw["region"] == "Inside point":
        if support is None:
            raise ValueError("Choose a sketch or planar face, or use a datum point")
        if v.raw.get("region_points") or v.raw.get("region_guards"):
            from .limits_cells import boundaries, selected

            cells = selected(prepare_regions(section, support), support, v.raw, v.q)
            return cells[0].Wires if len(cells) == 1 else boundaries(cells)
        witness = Vector(*support.point((v.number("region_x"), v.number("region_y"), 0)))
    else:
        anchor = frames.get(v.raw["position"])
        if anchor is None:
            raise ValueError("Select a point inside a region")
        witness = Vector(*anchor.o)
        support = None
    profile = prepare_regions(section, support)
    # A datum can be above the section. Stored local XY can also reference
    # a parallel plane offset from the curves. Preserve normal projection.
    cell = profile.pick(profile.project(witness))
    return cell.Wires


def region(section, v, support, frames):
    """Resolve the section before applying offsets, closure or sweep limits."""
    mode = v.raw["region"]
    if mode == "All":
        return section
    if mode in ("Inside point", "Datum point"):
        # Deliberately partition before assembling wires. Open cutters can
        # intersect the profile and bound a cell using just part of an edge.
        selected = _point_wires(section, v, support, frames)
    elif mode == "Outer only":
        wires = _loops(section)
        faces = [_face(w) for w in wires]
        n = faces[0].normalAt(0, 0)
        samples = [point(w.Vertexes[0]) for w in wires]
        for f, s in zip(faces, samples):
            if n.cross(f.normalAt(0, 0)).Length > TOL or abs((samples[0] - s).dot(n)) > TOL:
                raise ValueError("Choose coplanar loops to select a region")
        selected = [
            w
            for w, s, child in zip(wires, samples, faces)
            if not any(f.Area > child.Area and f.isInside(s, TOL, True) for f in faces)
        ]
    else:
        raise ValueError("Choose a section region method")
    return selected[0] if len(selected) == 1 else Part.makeCompound(selected)


def _lines(wire, normal, offset):
    pts = [point(v) for v in wire.OrderedVertexes]
    directions = [b - a for a, b in zip(pts, pts[1:])]
    for d in directions:
        if d.Length <= TOL or abs(normal.dot(d)) > TOL:
            raise ValueError("Choose a connected path in the section plane")
        d.normalize()
    normals = [normal.cross(d) for d in directions]
    shifts = [normals[0]]
    for a, b in zip(normals, normals[1:]):
        if 1 + a.dot(b) <= TOL:
            raise ValueError("Remove a reversing corner before offsetting")
        shifts.append((a + b) / (1 + a.dot(b)))
    shifts.append(normals[-1])
    rail = [p + displacement * offset for p, displacement in zip(pts, shifts)]
    if any((b - a).dot(d) <= TOL for a, b, d in zip(rail, rail[1:], directions)):
        raise ValueError("The wall offsets collapse a path segment")
    return Part.makePolygon(rail)


def _open_wall_normal(support, args, frames):
    """Plane normal for signed open extrusions. None preserves the original side."""
    if args is None or frames is None:
        return None
    if args.get("offset_mode") not in ("Single-Sided", "Two-Sided") or args.get("axis"):
        return None
    from modeling.limits import vector_frame

    values = Inputs(args, None)
    if not values.flag("offset_follows_vector"):
        return None
    axis = vector_frame(args, support, frames)
    if values.flag("reverse"):
        axis = axis.reversed()
    # The in-plane projection of tangent × extrusion determines the side.
    # Use the support normal to keep the true offset even on an oblique sweep.
    normal = Vector(*support.z)
    projection = normal.dot(Vector(*axis.z))
    if abs(projection) <= 1e-12:
        raise ValueError("Choose an extrusion direction that leaves the open wall's section plane")
    return -normal if projection > 0 else normal


def offset_guide(section, support, *, args=None, frames=None):
    """Dimension an ordinary profile at its circle radius or a straight edge midpoint."""
    wire = section.copy().makeWires("Wall guide").Wires[0]
    edges = wire.OrderedEdges
    if len(edges) == 1 and isinstance(edges[0].Curve, Part.Circle) and wire.isClosed():
        edge = edges[0]
        a = edge.valueAt(edge.FirstParameter)
        return a, (a - location(edge.Curve)) / edge.Curve.Radius
    side = None if wire.isClosed() else _open_wall_normal(support, args, frames)
    if side is not None and len(edges) == 1 and isinstance(edges[0].Curve, Part.Circle):
        edge = edges[0]
        t = sum(edge.ParameterRange) / 2
        tangent = edge.tangentAt(t)
        if edge.Orientation == "Reversed":
            tangent = -tangent
        center, n = edge.valueAt(t), side.cross(tangent)
    else:
        if not all(isinstance(e.Curve, Part.Line) for e in edges):
            return None
        pts = [point(v) for v in wire.OrderedVertexes]
        a, b = max(zip(pts, pts[1:]), key=lambda pair: (pair[1] - pair[0]).Length)
        center = (a + b) / 2
        n = (side if side is not None else Vector(*support.z)).cross(b - a)
    if n.Length <= TOL:
        return None
    n.normalize()
    if wire.isClosed() and Part.Face(wire).isInside(center + n * 1e-5, TOL, True):
        n = -n
    return center, n


def _arc(edge, normal, offset):
    center = location(edge.Curve)
    a, b = edge.ParameterRange
    pts = [edge.valueAt(t) for t in (a, (a + b) / 2, b)]
    if edge.Orientation == "Reversed":
        pts.reverse()
    turn = (pts[0] - center).cross(pts[1] - center).dot(normal)
    radius = edge.Curve.Radius
    r = radius - offset if turn > 0 else radius + offset
    if r <= TOL or any(abs((p - center).dot(normal)) > TOL for p in pts):
        raise ValueError("The arc offset must keep a positive radius in the section plane")
    return Part.Wire(Part.Arc(*(center + (p - center) * (r / radius) for p in pts)).toShape())


def _open(wire, normal, offset):
    edges = wire.OrderedEdges
    if all(isinstance(e.Curve, Part.Line) for e in edges):
        return _lines(wire, normal, offset)
    if len(edges) == 1 and isinstance(edges[0].Curve, Part.Circle):
        return _arc(edges[0], normal, offset)
    raise ValueError(
        "Choose a line, a connected chain of straight edges or one arc for an open wall"
    )


def _ribbon(wire, normal, low, high):
    near, far = [_open(wire, normal, d) for d in (low, high)]
    a, b = near.OrderedVertexes, far.OrderedVertexes
    caps = [Part.makeLine(point(a[i]), point(b[i])) for i in (0, -1)]
    boundary = Part.makeCompound(near.Edges + far.Edges + caps).makeWires("Ribbon")
    if len(boundary.Wires) != 1:
        raise ValueError("Offsets must produce a single connected ribbon")
    return boundary.Wires[0]


def _band(wire, normal, low, high):
    if not wire.isClosed():
        boundary = _ribbon(wire, normal, low, high)
        return _face(boundary), [boundary]
    inner, outer = [offset_wire(wire, d) for d in (low, high)]
    small, large = _face(inner), _face(outer)
    if inner.distToShape(outer)[0] <= TOL:
        raise ValueError("The two offsets intersect")
    band = Part.makeFace([outer, inner], "Part::FaceMakerBullseye")
    if len(band.Faces) != 1 or not isclose(
        band.Area, large.Area - small.Area, rel_tol=1e-8, abs_tol=1e-7
    ):
        raise ValueError("The offsets must be nested and preserve the selected loop")
    band.check(True)
    return band, [inner, outer]


def thin_section(section, v, support, *, frames=None):
    mode = v.raw["offset_mode"]
    if mode == "Symmetric":
        high = v.positive("thickness") / 2
        low = -high
    elif mode == "Symmetric per side":
        high = v.positive("second_offset")
        low = -high
    elif mode in ("Single-Sided", "Two-Sided"):
        start = 0 if mode == "Single-Sided" else v.number("first_offset")
        low, high = sorted((start, v.number("second_offset")))
        if high - low <= TOL:
            raise ValueError("The wall offsets must be different")
    elif mode == "Two offsets":
        low, high = v.number("first_offset"), v.number("second_offset")
        if high - low <= TOL:
            raise ValueError("The second wall offset must exceed the first")
    else:
        raise ValueError("Choose a profile offset method")
    if v.flag("reverse_section"):
        low, high = -high, -low
    normal = Vector(*support.z)
    wires = _loops(section)
    open_normal = None if all(w.isClosed() for w in wires) else _open_wall_normal(support, v.raw, frames)
    bands, rails = [], []
    for wire in wires:
        side = normal if wire.isClosed() or open_normal is None else open_normal
        band, paths = _band(wire, side, low, high)
        bands.append(band)
        rails.extend(paths)
    if any(first.distToShape(second)[0] <= TOL for first, second in combinations(bands, 2)):
        raise ValueError("Thin walls overlap or touch. Reduce offsets or choose one region")
    profile = Part.makeCompound(rails)
    profile.check(True)
    return profile
