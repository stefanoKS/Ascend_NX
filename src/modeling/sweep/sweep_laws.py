"""Evaluate ordered section stations and build one OCCT shell along an exact wire."""

from math import ceil, pi

from FreeCAD import Vector, Rotation
import Part

from core.cad_values import axis
from core.feature_inputs import section_center, section_plane
from core.frames import ABS, Frame, along, dot, sub, cross, unit, mul
from core.rigid import inverse
from modeling.curves import endpoint
from modeling.sections import TOL, placed
from modeling.surfaces import _checked, _pipe, _sew
from .sweep_profiles import _station


def _up(frames, ref):
    if ref not in frames:
        raise ValueError("Choose a fixed up axis")
    return Vector(*frames[ref].z)


def in_place(path, sections, v, frames, solid):
    mode = v.raw["alignment"]
    if mode in ("Transport", "Frenet"):
        return _pipe(path, sections, solid, mode == "Frenet")
    if solid and not all(w.isClosed() for w in sections):
        raise ValueError("Close the sections for a solid")
    pipe = Part.BRepOffsetAPI.MakePipeShell(path)
    origin, direction = endpoint(path.OrderedEdges[0])
    if mode == "Fixed up":
        up = _up(frames, v.raw["axis"])
        for k in range(33):
            if _station(path, k * path.Length / 32)[1].cross(up).Length <= 1e-7:
                raise ValueError("The fixed up axis is tangent to the guide")
        pipe.setBiNormalMode(up)
    else:
        pipe.setTrihedronMode(origin, direction)
    for section in sections:
        pipe.add(section)
    pipe.build()
    if solid and not pipe.makeSolid():
        raise ValueError("Unable to enclose the section ends")
    return _checked(pipe.shape(), solid)


def _station_law(v, n, spine=False, *, max_sections=48):
    raw = v.raw
    start = v.number("rotation", "angle")
    end = start + v.number("twist", "angle")
    lo = v.number("start_scale", None)
    hi = v.number("end_scale", None)
    rows = raw["law_points"]
    if not isinstance(rows, (tuple, list)):
        raise ValueError("Enter law points as rows")
    law = [(0, lo, start)]
    for row in rows:
        if not isinstance(row, (tuple, list)) or len(row) != 3:
            raise ValueError("Each law row needs a percentage, scale and angle")
        t, s, a = row
        law.append((v.q.read(t, None) / 100, v.q.read(s, None), v.q.read(a, "angle")))
    law.append((1, hi, end))
    if any(s <= 1e-7 for _, s, _ in law):
        raise ValueError("Each scale must be positive")
    if any(b[0] - a[0] <= 1e-7 for a, b in zip(law, law[1:])):
        raise ValueError("Use increasing interior law percentages between 0 and 100")
    if len(law) > 32:
        raise ValueError("Use at most 30 interior law points")

    if n == 1:
        if raw["stations"]:
            raise ValueError("Use law points for a single profile")
        if len(law) == 2 and hi == lo and start == end:
            if not spine:
                return [law[0]]
        expanded = []
        for a, b in zip(law, law[1:]):
            # Bound the rotation between profiles for OCCT seam correspondence.
            count = max(1, ceil(abs(b[2] - a[2]) / (pi / 12)), 8 if spine else 1)
            if count + len(expanded) > 48:
                raise ValueError("Reduce the twist or the number of law stations")
            for i in range(count):
                expanded.append(tuple(u + (w - u) * i / count for u, w in zip(a, b)))
        return expanded + [law[-1]]

    if n > max_sections:
        raise ValueError(f"Use at most {max_sections} station sections")
    if raw["stations"]:
        positions = raw["stations"]
        if isinstance(positions, str):
            positions = positions.split(",")
        if not isinstance(positions, (tuple, list)) or len(positions) != n:
            raise ValueError("Give one percentage for each section including both ends")
        fractions = [v.q.read(t, None) / 100 for t in positions]
        if (
            fractions[0] != 0
            or fractions[-1] != 1
            or any(b - a <= 1e-7 for a, b in zip(fractions, fractions[1:]))
        ):
            raise ValueError("Order the section stations from 0 to 100 percent")
    else:
        fractions = [i / (n - 1) for i in range(n)]
    if any(not any(abs(t - f) < 1e-7 for f in fractions) for t, _, _ in law[1:-1]):
        raise ValueError("Place each law point at an existing section station")
    stations = []
    for f in fractions:
        a, b = next((a, b) for a, b in zip(law, law[1:]) if a[0] <= f <= b[0])
        t = (f - a[0]) / (b[0] - a[0])
        stations.append((f, a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])))
    if any(abs(b[2] - a[2]) > pi / 4 + 1e-8 for a, b in zip(stations, stations[1:])):
        raise ValueError("Add intermediate sections to keep the twist within 45° per interval")
    return stations


def _flat(profile, ref, raw, frames, q):
    support = section_plane(
        dict(section=ref), raw.get("_entries", {}), {"ABS.XY": ABS, **frames}, q
    )
    # All loops of a perforated section travel about the same attachment.
    anchor = raw.get("_anchor_wire", profile)
    origin = section_center(anchor)
    # Honor a sketch's horizontal axis. Standalone curves can lie on any plane.
    if any(
        abs(dot(sub(tuple(p), origin), support.z)) > 1e-6 for p in profile.discretize(Number=17)
    ):
        plane = profile.findPlane(TOL)
        if plane is None:
            if len(profile.Edges) != 1 or not isinstance(profile.Edges[0].Curve, Part.Line):
                raise ValueError("Use planar sections for On guide placement")
            direction = tuple(endpoint(profile.Edges[0])[1])
            normal = along(origin, direction).x
            support = Frame(origin, direction, cross(normal, direction), normal)
        else:
            support = along(origin, tuple(axis(plane)))
    mode = raw["anchor"]
    if mode in ("Start", "At percent"):
        f = 0 if mode == "Start" else q.read(raw["parameter"], None) / 100
        if not 0 <= f <= 1:
            raise ValueError("Choose a section attachment from 0 to 100 percent")
        origin = tuple(_station(anchor, f * anchor.Length)[0])
    elif mode == "Sketch origin":
        if raw.get("_entries", {}).get(ref, {}).get("op") != "sketch":
            raise ValueError("Choose a sketch section to anchor its sketch origin")
        origin = support.o
    elif mode == "Datum":
        if raw["position"] not in frames:
            raise ValueError("Choose a point datum for the section attachment")
        pt = frames[raw["position"]].o
        origin = sub(pt, mul(support.z, dot(sub(pt, origin), support.z)))
    elif mode != "Center":
        raise ValueError("Choose a section attachment")
    return placed(profile.copy(), inverse(Frame(origin, support.x, support.y, support.z)))


def _check_stations(shape, sections):
    # Include interior points to catch a section mapped to the wrong seam or plane.
    boundary = Part.makeCompound(shape.Faces) if shape.Solids else shape
    for i, profile in enumerate(sections, 1):
        for p in profile.discretize(Number=9):
            if Part.Vertex(p).distToShape(boundary)[0] > 1e-4:
                raise ValueError(
                    f"Section {i} missed its station. Check orientation and guide curvature."
                )


def _piecewise(path, sections, law, v, frames, solid):
    from .sweep_options import segment

    result = []
    for i, (a, b) in enumerate(zip(law, law[1:])):
        local = segment(path, a[0], b[0])
        result.append(in_place(local, sections[i : i + 2], v, frames, solid))
    if solid:
        shape = result[0].fuse(result[1:]).removeSplitter()
        if len(shape.Solids) != 1:
            raise ValueError("The station intervals did not meet across a face")
        return _checked(shape.Solids[0], True)
    return _sew([face for sheet in result for face in sheet.Faces])


def placed_sections(path, refs, sections, auxiliary, v, frames, solid):
    raw = v.raw
    scale_by_guide = v.flag("scale_by_guide")
    if scale_by_guide and auxiliary is None:
        raise ValueError("Choose a second guide for scaling by separation")
    if raw["transition"] not in ("Smooth", "Intervals"):
        raise ValueError("Choose a transition type")
    law = _station_law(v, len(sections), auxiliary is not None)
    if auxiliary is not None and auxiliary.distToShape(path)[0] <= TOL:
        raise ValueError("Separate the spine from the guide")
    if path.isClosed() and len(law) > 1:
        raise ValueError("Use an open guide for changing sections")
    flats = [_flat(w, ref, raw, frames, v.q) for w, ref in zip(sections, refs)]
    local_offset = Vector(v.number("x"), v.number("y"), 0)
    o, z0 = endpoint(path.OrderedEdges[0])
    x = Vector(*along(tuple(o), tuple(z0)).x)
    previous = 0
    previous_z = z0
    placed_wires = []
    for i, (fraction, scale, angle) in enumerate(law):
        center, z = _station(path, fraction * path.Length)
        if auxiliary is not None:
            delta = _station(auxiliary, fraction * auxiliary.Length)[0] - center
            x = z.cross(delta.cross(z))
            if x.Length <= TOL:
                raise ValueError("Spine has no projected separation at a station")
            if i == 0:
                initial = x.Length
            if scale_by_guide:
                scale *= x.Length / initial
        elif raw["alignment"] == "Fixed up":
            up = _up(frames, raw["axis"])
            x = z.cross(up.cross(z))
        elif raw["alignment"] == "Parallel":
            z = z0
        else:
            # Parallel transport the untwisted frame before applying each law angle.
            count = max(1, ceil(64 * (fraction - previous)))
            for j in range(1, count + 1):
                f = previous + (fraction - previous) * j / count
                tangent = _station(path, f * path.Length)[1]
                x = Rotation(previous_z, tangent).multVec(x)
                previous_z = tangent
        previous = fraction
        side = unit(tuple(z.cross(x)), "Section direction relative to guide")
        frame = Frame(tuple(center), cross(side, tuple(z)), side, tuple(z))
        destination = frame.offset((0, 0, 0), (0, 0, angle))
        w = flats[i if len(sections) > 1 else 0].copy()
        if scale != 1:
            w.scale(scale, Vector())
        if local_offset.Length:
            w.translate(local_offset)
        placed_wires.append(placed(w, destination))
    if auxiliary is not None:
        # These station frames already follow the projected rail. Applying the
        # auxiliary pipe trihedron again can twist the section twice.
        v = type(v)(dict(raw, alignment="Transport"), v.q)
    if raw["transition"] == "Intervals" and len(law) > 2:
        shape = _piecewise(path, placed_wires, law, v, frames, solid)
    else:
        shape = in_place(path, placed_wires, v, frames, solid)
    _check_stations(shape, placed_wires)
    return shape
