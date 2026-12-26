"""Evaluate section frames against exact guide geometry in the work part."""

from math import ceil, sqrt

import Part
from FreeCAD import Matrix, Rotation, Vector

from core.feature_inputs import section_center
from core.frames import Frame, along
from core.geometry_datums import face_by_token
from core.rigid import inverse
from modeling.curves import wire
from modeling.surface.network import crossing_parameter
from modeling.sections import Inputs, TOL, placed
from modeling.surfaces import _guide, _stations
from .sweep_alignment import mesh, orient
from .sweep_laws import _check_stations, _flat, _piecewise, _station_law, in_place
from .sweep_options import _sections, path_input, segment
from .sweep_profiles import _station
from .swept_rebuild import rebuild


def _at(path, fraction):
    return _station(path, fraction * path.Length)


def _fraction(path, p):
    vertex = Part.Vertex(p)
    previous = 0
    for edge in path.OrderedEdges:
        if edge.distToShape(vertex)[0] <= TOL:
            u = crossing_parameter(edge, p)
            start = edge.LastParameter if edge.Orientation == "Reversed" else edge.FirstParameter
            if abs(start - u) > 1e-12:
                previous += edge.Curve.length(min(start, u), max(start, u))
            return min(1., max(0., previous / path.Length))
        previous += edge.Length
    raise ValueError("Could not find the section on the guide")


def _pierce(path, origin, normal):
    cross = path.section(Part.Plane(origin, normal).toShape())
    if cross.Edges or len(cross.Vertexes) != 1:
        raise ValueError("Each guide must meet the station plane exactly once")
    return cross.Vertexes[0].Point


def _section_station(path, section):
    center = Vector(*section_center(section))
    plane = section.findPlane(TOL)
    if section.isClosed() or len(section.Edges) > 1:
        from core.cad_values import axis

        if plane is None:
            raise ValueError("Choose a planar section for the guide location")
        return _fraction(path, _pierce(path, center, axis(plane)))
    _, pairs, _ = path.distToShape(Part.Vertex(center))
    if len(pairs) != 1:
        raise ValueError("The section has more than one guide location")
    return _fraction(path, pairs[0][0])


def _location_path(path, sections, v):
    if len(sections) == 1 and v.raw["location_method"] == "Ends of guides":
        fraction = _section_station(path, sections[0])
        if fraction >= 1 - 1e-9:
            return path.reversed()
        return segment(path, fraction, 1.)
    return path


def _location(path, sections, v):
    """Map sections to normalized guide length. Hold the outer profiles to the ends."""
    raw = v.raw
    text = raw["stations"]
    if isinstance(text, str):
        text = text.split(",") if text.strip() else []
    if text:
        fractions = [v.q.read(value, None) / 100 for value in text]
    elif raw["location_method"] == "Anywhere along guides":
        fractions = []
        for section in sections:
            center = Vector(*section_center(section))
            _, pairs, _ = path.distToShape(Part.Vertex(center))
            if len(pairs) != 1:
                raise ValueError("The profile has an ambiguous location. Enter station percentages.")
            fractions.append(_fraction(path, pairs[0][0]))
    else:
        fractions = [i / max(1, len(sections) - 1) for i in range(len(sections))]
    if (len(fractions) != len(sections) or not 0 <= fractions[0] <= fractions[-1] <= 1
            or any(b - a < 1e-7 for a, b in zip(fractions, fractions[1:]))):
        raise ValueError("Enter increasing guide percentages, one per section")
    if raw["location_method"] != "Anywhere along guides" and (
            fractions[0] != 0 or len(sections) > 1 and fractions[-1] != 1):
        raise ValueError("Use 0 and 100 at the ends or select Anywhere along guides")
    return fractions


def _schedule(path, sections, v, varying):
    raw = v.raw
    locations = _location(path, sections, v)
    if len(sections) > 1:
        ids = list(range(len(sections)))
        if locations[0] > 1e-7:
            locations.insert(0, 0.)
            ids.insert(0, 0)
        if locations[-1] < 1 - 1e-7:
            locations.append(1.)
            ids.append(ids[-1])
        if len(ids) > 150:
            raise ValueError("Use at most 150 section stations including the guide ends")
        stations = [100 * t for t in locations]
        return ids, _station_law(Inputs(dict(raw, stations=stations), v.q), len(ids),
                                 max_sections=150)
    base = Inputs(dict(raw, stations=""), v.q)
    changing = (varying or raw["scaling_method"] in ("By area law", "By blending function")
                or raw["angle_law"] == "Cubic")
    law = _station_law(base, 1, changing)
    if len(law) == 1:
        law.append((1., *law[0][1:]))
    if 1e-7 < locations[0] < 1 - 1e-7:
        t = locations[0]
        for i, (a, b) in enumerate(zip(law, law[1:])):
            if a[0] + 1e-7 < t < b[0] - 1e-7:
                u = (t - a[0]) / (b[0] - a[0])
                law.insert(i + 1, (t, a[1] + u * (b[1] - a[1]), a[2] + u * (b[2] - a[2])))
                break
    return [0] * len(law), law


def _reference(frames, uid, label):
    if not uid or uid not in frames:
        raise ValueError(f"Select a valid {label}")
    return frames[uid]


def _direction(normal, ref, label):
    x = ref - normal * ref.dot(normal)
    if x.Length <= TOL:
        raise ValueError(f"The {label} has no transverse component at a station")
    return x


def _scale_map(profile, sx, sy, shear=0.):
    if min(sx, sy) <= TOL:
        raise ValueError("A guide crosses or collapses the section")
    if abs(sx - sy) < 1e-12 and abs(shear) < 1e-12:
        result = profile.copy()
        if sx != 1:
            result.scale(sx, Vector())
        return result
    # Use an affine transformation of the exact curves, including conics.
    mat = Matrix()
    mat.A11, mat.A12, mat.A22 = sx, shear, sy
    return wire(profile.transformGeometry(mat), "Scaled section")


def _rails(x, side, spans, base, method):
    if not spans:
        return (1., 1., 0.), base
    width = x.dot(spans[0])
    height, run = (side.dot(spans[1]), x.dot(spans[1])) if len(spans) == 2 else (1., 0.)
    if width <= TOL or abs(height) <= TOL:
        raise ValueError("The guides must define distinct, non-collinear stations")
    if base is None:
        base = width, height, run
    w0, h0, r0 = base
    factor = width / w0
    if method == "Uniform":
        return (factor, factor, 0.), base
    if method in ("Lateral", "Another curve"):
        return (factor, 1., 0.), base
    if method == "Independent":
        # Map the two independent initial rail vectors to the current pair.
        return (factor, height / h0, (run - r0 * factor) / h0), base
    return (1., 1., 0.), base


def _normal(face, center):
    """Evaluate at the nearest point of a bounded supporting face."""
    _, pairs, _ = face.distToShape(Part.Vertex(center))
    if len(pairs) != 1:
        raise ValueError("The closest face normal is ambiguous at a station")
    if isinstance(face.Surface, Part.Cylinder):
        from core.cad_values import axis, center as origin

        if axis(face.Surface).cross(center - origin(face.Surface)).Length <= TOL:
            raise ValueError("The cylinder axis has no unique radial normal")
    return face.normalAt(*face.Surface.parameter(pairs[0][0]))


def _frames(path, rails, spine, orient_curve, scale_curve, frames, v, law, face=None):
    raw = v.raw
    mode = raw["orientation_method"]
    scale_mode = raw["scaling_method"]
    method = raw["rail_scale"]
    if method == "Automatic" and len(rails) == 2:
        method = "Independent"
    if method == "Automatic" and v.flag("scale_by_guide"):
        method = "Uniform"
    if method != "Automatic" and not rails:
        raise ValueError("Select the second guide for rail scaling")
    if method == "Independent" and len(rails) != 2:
        raise ValueError("Independent scaling requires three guides")
    if len(rails) == 2 and method != "Independent":
        raise ValueError("Use independent rail scaling for three guides")
    if rails and mode != "Automatic":
        raise ValueError("Guide orientation and an explicit orientation cannot be combined")
    if mode == "Automatic" and not rails:
        mode = {"Fixed up": "Up", "Parallel": "Fixed"}.get(raw["alignment"], mode)
    if spine is not None and mode in ("Fixed", "By forced direction"):
        raise ValueError("Use a projected direction or turn off the spine normal")
    origin, z0 = _at(path, 0)
    x = Vector(*along(tuple(origin), tuple(z0)).x)
    previous, previous_z, base, initial = 0., z0, None, None
    for fraction, scale, angle in law:
        center, z = _at(path, fraction)
        if spine is not None:
            _, pairs, _ = spine.distToShape(Part.Vertex(center))
            if len(pairs) != 1:
                raise ValueError("The section has no unique normal plane on the spine")
            p = pairs[0][0]
            z = _at(spine, _fraction(spine, p))[1]
            if abs(z.dot(center - p)) > TOL:
                raise ValueError("Extend the spine to reach the guide stations")
            if abs(z.dot(_at(path, fraction)[1])) <= TOL:
                raise ValueError("A section normal to the spine is tangent to the path")
        spans = [(_pierce(rail, center, z) if spine is not None else _at(rail, fraction)[0])
                 - center for rail in rails]
        if spans:
            x = _direction(z, spans[0], "second guide")
        elif mode == "Fixed":
            z = z0
        elif mode == "By a point":
            delta = Vector(*_reference(frames, raw["start_ref"], "orientation point").o) - center
            x = _direction(z, delta, "orientation point")
        elif mode == "By another curve":
            x = _direction(z, _at(orient_curve, fraction)[0] - center, "orientation curve")
        elif mode in ("By face normals", "By vector direction", "By forced direction", "Up"):
            key = {"By face normals": "plane", "Up": "axis"}.get(mode, "direction")
            if mode == "By vector direction" and raw["vector_xyz"]:
                xyz = raw["vector_xyz"]
                if len(xyz) != 3 or not all(isinstance(c, (float, int)) for c in xyz):
                    raise ValueError("Choose a valid fixed vector")
                direction = Vector(*xyz)
            else:
                direction = (_normal(face, center) if face is not None else
                             Vector(*_reference(frames, raw[key], "orientation reference").z))
            if mode == "By forced direction":
                x = direction
                z = _direction(x, z, "guide").normalize()
            else:
                x = _direction(z, direction, "direction")
        else:
            steps = max(1, ceil(64 * (fraction - previous)))
            for j in range(1, steps + 1):
                t = previous + (fraction - previous) * j / steps
                tangent = _at(spine if spine is not None else path, t)[1]
                x = Rotation(previous_z, tangent).multVec(x)
                previous_z = tangent
        previous = fraction
        y = z.cross(x)
        if y.Length <= TOL:
            raise ValueError("The orientation collapses at this station")
        y.normalize()
        x = y.cross(z).normalize()
        factors, base = _rails(x, y, spans, base, method)
        if method == "Another curve":
            if scale_mode != "Automatic":
                raise ValueError("Use one scaling method for the second guide")
            control = (_pierce(scale_curve, center, z) if spine is not None else
                       _at(scale_curve, fraction)[0])
            height = y.dot(control - center)
            initial = height if initial is None else initial
            if abs(initial) <= TOL or height / initial <= TOL:
                raise ValueError("Keep the scaling curve on one side of the guide plane")
            factors = factors[0], height / initial, 0.
        elif scale_mode in ("By a point", "By another curve"):
            p = (Vector(*_reference(frames, raw["end_ref"], "scaling point").o)
                 if scale_mode == "By a point" else _at(scale_curve, fraction)[0])
            distance = (p - center).Length
            if distance <= TOL:
                raise ValueError("The scaling reference meets the guide")
            initial = initial or distance
            scale *= distance / initial
        elif scale_mode == "By area law":
            scale = sqrt(scale)
        elif scale_mode == "By blending function" and raw["blend_law"] == "Cubic":
            u = fraction**2 * (3 - 2 * fraction)
            scale = (1 - u) * law[0][1] + u * law[-1][1]
        if raw["angle_law"] == "Cubic":
            u = fraction**2 * (3 - 2 * fraction)
            angle = (1 - u) * law[0][2] + u * law[-1][2]
        elif raw["angle_law"] == "Constant":
            angle = law[0][2]
        frame = Frame(tuple(center), tuple(x), tuple(y), tuple(z))
        yield frame.offset((0, 0, 0), (0, 0, angle)), tuple(k * scale for k in factors)


def _contact(section, paths, refs, v, frames, solid):
    """One modeled section meeting two or three rail ends, in its own coordinates."""
    paths = orient(paths, refs, v.raw["guide_flips"])
    for path in paths:
        if path.isClosed():
            raise ValueError("Use open contact guides")
        if v.flag("auto_orient") and section.distToShape(Part.Vertex(_at(path, 1)[0]))[0] <= TOL:
            path.reverse()
        if section.distToShape(Part.Vertex(_at(path, 0)[0]))[0] > TOL:
            raise ValueError("Each guide must start on the section. Reverse its row or use On guide.")
    # Preserve the chosen reference whenever possible. If it is oblique,
    # locate a normal guide in the remaining rows instead of requiring a
    # particular pick order for the same contact geometry.
    points = section.discretize(Number=33)
    for i, candidate in enumerate(paths):
        origin, tangent = _at(candidate, 0)
        if all(abs((p - origin).dot(tangent)) <= TOL for p in points):
            paths = [candidate, *paths[:i], *paths[i + 1:]]
            break
    else:
        raise ValueError("Choose a guide normal to the contact section")
    path, *rails = paths
    if any(p.distToShape(q)[0] <= TOL for i, p in enumerate(paths) for q in paths[:i]):
        raise ValueError("Contact guides must not cross")
    sense = "Independent" if len(rails) == 2 else "Lateral"
    opts = Inputs(dict(v.raw, rail_scale=sense), v.q)
    law = _station_law(opts, 1, True)
    stations = list(_frames(path, rails, None, None, None, frames, opts, law))
    local = placed(section.copy(), inverse(stations[0][0]))
    profiles = [placed(_scale_map(local, *scale), frame) for frame, scale in stations]
    result = in_place(path, profiles, opts, frames, solid)
    _check_stations(result, profiles)
    boundary = Part.makeCompound(result.Faces)
    for guide in paths:
        if any(boundary.distToShape(Part.Vertex(p))[0] > 1e-4
               for p in guide.discretize(Number=33)):
            raise ValueError("The swept surface lost rail contact. Check section and guide stations.")
    return result


def _origin(loop, number):
    if type(number) is not int or not loop.isClosed() or not 1 <= number <= len(loop.Edges):
        raise ValueError("Select the start edge of a closed loop")
    i = number - 1
    return Part.Wire(loop.OrderedEdges[i:] + loop.OrderedEdges[:i])


def construct(op, v, frames, shapes):
    raw = v.raw
    refs, sections = _sections(raw, shapes, v)
    guides = raw.get("guides") if op == "swept" else [raw["guide"]]
    if (not isinstance(guides, (tuple, list)) or not 1 <= len(guides) <= 3
            or len(set(guides)) != len(guides) or set(guides).intersection(refs)):
        raise ValueError("Use one to three distinct guides separate from the sections")
    for key, ids in (("section_origins", refs), ("guide_origins", guides)):
        if not isinstance(raw[key], dict) or any(ref not in ids for ref in raw[key]):
            raise ValueError("Reselect the origin curve on a selected loop")
    for i, ref in enumerate(refs):
        if ref in raw["section_origins"]:
            sections[i] = _origin(sections[i], raw["section_origins"][ref])
    sections = [rebuild(section, "section", v) for section in sections]
    if raw["point_refs"]:
        if (raw["align_points"] or raw["section_alignment"] != "Points"
                or len(raw["point_refs"]) % len(sections)):
            raise ValueError("Pick one point per section for each row or enter percentages")
        marks = []
        for index, key in enumerate(raw["point_refs"]):
            point = Vector(*_reference(frames, key, "alignment point").o)
            section = sections[index % len(sections)]
            gap, pairs, _ = section.distToShape(Part.Vertex(point))
            if gap > v.positive("distance_tolerance") or len(pairs) != 1:
                raise ValueError("Each alignment point must lie on its corresponding section")
            if index % len(sections) == 0:
                marks.append([])
            marks[-1].append(100 * _fraction(section, pairs[0][0]))
        raw = dict(raw, align_points=marks)
        v = Inputs(raw, v.q)
    solid = v.choice("output") == "Solid"
    if solid and not all(s.isClosed() for s in sections):
        raise ValueError("Close every section to make a solid")
    if v.flag("split_output") and (len(guides) != 1 or len(sections) != 1):
        raise ValueError("Split output requires one section and one guide")

    def source(ref):
        if not ref or ref not in shapes:
            raise ValueError("Select a valid reference curve")
        return shapes[ref]

    def rail(ref, extra=False, third=False, token=""):
        values = v
        if third:
            values = Inputs(dict(raw, reverse_spine=v.flag("reverse_third")), v.q)
        shape = source(ref)
        if token:
            from core.geometry_datums import edge_by_token

            shape = edge_by_token(shape, token)
        if ref in raw["guide_origins"]:
            shape = _origin(wire(shape), raw["guide_origins"][ref])
        path = path_input(shape, values, extra)
        return _guide(rebuild(path, "guide", v))

    if raw["placement"] == "In place":
        if any(raw[k] != "Automatic" for k in (
            "orientation_method", "scaling_method", "rail_scale",
        )) or v.flag("guide_spine"):
            raise ValueError("Use On guide placement for section laws and spine control")
        if (raw["alignment"] == "Spine" or raw["stations"] or raw["law_points"]
                or raw["transition"] != "Smooth" or v.flag("scale_by_guide")
                or v.number("start_scale", None) != 1 or v.number("end_scale", None) != 1
                or v.number("rotation", "angle") or v.number("twist", "angle")):
            raise ValueError("Use On guide placement for station transforms")
        if len(guides) > 1:
            if any(raw[k] != "Automatic" for k in
                   ("location_method", "section_alignment", "interpolation_method")):
                raise ValueError("Use a single guide or On guide for section options")
            if (v.flag("reverse") or v.number("path_start", None) != 0
                    or v.number("path_end", None) != 100 or raw["alignment"] != "Transport"):
                raise ValueError("Use complete guides for the in-place network")
            paths = [rebuild(wire(source(i)), "guide", v) for i in guides]
            if len(sections) == 1:
                return _contact(sections[0], [_guide(w) for w in paths], guides, v, frames, solid)
            if solid:
                raise ValueError("Select Sheet for a network or On guide for a rail sweep")
            return mesh(sections, paths, v, frames)
        path = _location_path(rail(guides[0]), sections, v)
        if raw["section_alignment"] != "Automatic" or raw["interpolation_method"] != "Automatic":
            from .swept_alignment import interpolate

            if len(sections) < 2:
                raise ValueError("Use On guide or select multiple sections for alignment")
            locations = [_section_station(path, s) for s in sections]
            if (locations[0] > TOL or locations[-1] < 1 - TOL
                    or any(b - a <= TOL for a, b in zip(locations, locations[1:]))):
                raise ValueError("Position sections in order including both guide ends")
            return interpolate(path, sections, list(range(len(sections))), locations, v, solid)
        if len(sections) > 1:
            _stations(path, sections)
        result = in_place(path, sections, v, frames, solid)
        return result if v.flag("split_output") else result.removeSplitter()
    if raw["placement"] != "On guide":
        raise ValueError("Choose the placement of the supplied sections")
    path = _location_path(rail(guides[0]), sections, v)
    if path.isClosed():
        if (len(sections) == len(guides) == 1 and not raw["guide_spine"]
                and raw["alignment"] != "Spine"
                and all(raw[k] == "Automatic" for k in
                        ("orientation_method", "scaling_method", "interpolation_method",
                         "section_alignment", "location_method"))):
            from .sweep_laws import placed_sections

            return placed_sections(path, refs, sections, None, v, frames, solid)
        raise ValueError("Use an open guide for a station-controlled sweep")
    rails = [rail(uid, True, i == 2) for i, uid in enumerate(guides[1:], 1)]
    if len(guides) == 1 and raw["alignment"] == "Spine":
        rails.append(rail(raw["path"], True))
    for i, guide in enumerate(rails):
        if any(guide.distToShape(other)[0] <= TOL for other in [path, *rails[:i]]):
            raise ValueError("Keep the guide rails separated")
    spine = rail(raw["source"], True, token=raw["source_key"]) if v.flag("guide_spine") else None
    oc = (rail(raw["second"], True, token=raw["second_key"])
          if raw["orientation_method"] == "By another curve" else None)
    sc = (rail(raw["profile"], True, token=raw["profile_key"]) if raw["scaling_method"] == "By another curve"
          or raw["rail_scale"] == "Another curve" else None)
    if raw["scaling_method"] == "Constant" and (v.number("start_scale", None) != v.number("end_scale", None)
                                                or raw["law_points"]):
        raise ValueError("Use one constant scale or choose a scaling law")
    if raw["scaling_method"] == "By blending function" and raw["law_points"]:
        raise ValueError("Use only the start and end scale for a blending function")
    if raw["angle_law"] != "Linear" and raw["law_points"]:
        raise ValueError("Use linear interpolation to specify intermediate law angles")
    if raw["scaling_method"] == "By area law" and not all(w.isClosed() for w in sections):
        raise ValueError("Use closed sections for scaling by area")
    varying = bool(rails or spine is not None or oc is not None or sc is not None or
                   raw["orientation_method"] in ("By a point", "By forced direction",
                                                 "By face normals", "By vector direction") or
                   raw["scaling_method"] == "By a point")
    ids, law = _schedule(path, sections, v, varying)
    flats = [_flat(w, ref, raw, frames, v.q) for ref, w in zip(refs, sections)]
    shift = Vector(v.number("x"), v.number("y"), 0)
    profiles = []
    face = None
    if raw["orientation_method"] == "By face normals" and raw["base"]:
        if raw["plane"] or not raw["normal_face"]:
            raise ValueError("Select one face for orientation")
        face = face_by_token(source(raw["base"]), raw["normal_face"])
    poses = _frames(path, rails, spine, oc, sc, frames, v, law, face)
    for i, (frame, factors) in zip(ids, poses, strict=True):
        # Each area or perimeter value is relative to the original first
        # profile, regardless of the size of the other input sections.
        if raw["scaling_method"] == "By area law":
            ratio = sqrt(Part.Face(flats[0]).Area / Part.Face(flats[i]).Area)
            factors = tuple(x * ratio for x in factors)
        elif raw["scaling_method"] == "By perimeter law":
            factors = tuple(x * flats[0].Length / flats[i].Length for x in factors)
        profile = _scale_map(flats[i], *factors)
        if shift.Length:
            profile.translate(shift)
        profiles.append(placed(profile, frame))
    if (raw["section_alignment"] != "Automatic" or raw["interpolation_method"] != "Automatic"
            or len(path.Edges) > 1 and not v.flag("split_output") and len(refs) == 1
            and raw["transition"] == "Smooth" and not rails):
        from .swept_alignment import interpolate

        return interpolate(path, profiles, ids, [t for t, _, _ in law], v, solid)
    mode = raw["alignment"] if raw["orientation_method"] == "Automatic" else "Transport"
    if rails or mode == "Spine":
        mode = "Transport"
    settings = Inputs(dict(raw, alignment=mode), v.q)
    if raw["transition"] == "Intervals" and len(law) > 2:
        result = _piecewise(path, profiles, law, settings, frames, solid)
    elif raw["transition"] in ("Smooth", "Intervals"):
        result = in_place(path, profiles, settings, frames, solid)
    else:
        raise ValueError("Choose a valid transition")
    _check_stations(result, profiles)
    return result
