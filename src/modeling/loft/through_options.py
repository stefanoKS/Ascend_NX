"""Construction modes shared by Through Curves and Through Curve Mesh."""

import Part
from FreeCAD import Vector

from core.feature_inputs import section_source
from modeling.curves import wire
from modeling.sections import Inputs, TOL
from modeling.surfaces import _checked, free_edges
from modeling.sweep.sweep_alignment import MESH, mesh, orient, loft
from modeling.sweep.sweep_network import CONTROLS, resolve_edges
from .through_loft import MATCH, PATCHES, FLOW, aligned, soften
from .through_rebuild import AXES, active, rebuild
from .through_mesh import boundary, contact, interpolant, spline_mesh
from . import through_contact


CONSTRUCTION = ("Normal", "Spline points", "Simple")
CONTINUITY = ("G0", "G1", "G2", "G3")


def references(network):
    """Use native history reference fields so editing a parent invalidates its result."""
    return {
        "first_point": "start_ref", "last_point": "end_ref",
        "mesh_spine" if network else "align_spine": "path",
        "align_axis": "axis", "flow_axis": "axis2",
        "u_template": "source", "v_template": "other",
    }


DEFAULT = dict(
    first_point="", last_point="", construction="Normal", patch_type="Automatic",
    align_points={}, align_axis="ABS.X", align_spine="", flow="Not specified",
    flow_axis="ABS.Y", preserve_shape=False, round_corners=False, sample_count=9,
    position_tolerance="0.01 mm", tangent_tolerance="1 deg", curvature_tolerance=0.01,
    keep_inputs=False, mesh_spine="", wrap_rings=False, wrap_origin="",
)
for key, _ in CONTROLS:
    DEFAULT[key.replace("_plane", "_continuity")] = "G0"
for key in AXES:
    DEFAULT.update({key+"_rebuild": "None", key+"_degree": 3,
                    key+"_segments": 4, key+"_template": ""})


def _ends(raw, frames, shapes):
    vertices = []
    for key in ("first_point", "last_point"):
        ref = raw[key]
        if not ref:
            vertices.append(None)
        elif ref in frames:
            vertices.append(Part.Vertex(Vector(*frames[ref].o)))
        elif ref in shapes and not shapes[ref].Edges and len(shapes[ref].Vertexes) == 1:
            vertices.append(shapes[ref].Vertexes[0])
        else:
            raise ValueError("Reselect a unique start or end point")
    if all(p is not None for p in vertices) and vertices[0].distToShape(vertices[1])[0] < TOL:
        raise ValueError("Use distinct end points")
    return vertices


def _planes(v, frames, shapes, count):
    raw = v.raw
    result = []
    for key, label in CONTROLS[:count]:
        ref = raw[key]
        mode = raw[key.replace("_plane", "_continuity")]
        if mode not in CONTINUITY:
            raise ValueError(f"Choose a continuity level for {label}")
        if not ref and mode == "G0":
            result.append((None, 0))
        elif through_contact.MARK in ref:
            order = max(1, CONTINUITY.index(mode))
            result.append((through_contact.resolve(ref, shapes, v, label, order), order))
        else:
            if ref not in frames:
                raise ValueError(f"Select the {label.lower()} support face or plane")
            result.append((frames[ref], max(1, CONTINUITY.index(mode))))
    return result


def _simple(shape, sections, solid):
    if len(sections) == 2 and all(len(s.Edges) == 1 and s.isClosed() for s in sections):
        a, b = [s.Edges[0].Curve for s in sections]
        if isinstance(a, Part.Circle) and isinstance(b, Part.Circle):
            delta = b.Location-a.Location
            if (delta.Length > TOL and delta.cross(a.Axis).Length < TOL
                    and delta.cross(b.Axis).Length < TOL):
                if abs(a.Radius-b.Radius) < TOL:
                    body = Part.makeCylinder(a.Radius, delta.Length, a.Location, delta)
                else:
                    body = Part.makeCone(a.Radius, b.Radius, delta.Length, a.Location, delta)
                if solid:
                    return _checked(body, True)
                return _checked(next(f for f in body.Faces if not isinstance(f.Surface, Part.Plane)))
    if shape.findPlane(TOL) is not None:
        loops = Part.sortEdges(free_edges(shape))
        if len(loops) == 1:
            face = Part.Face(Part.Wire(loops[0]))
            if abs(face.Area-shape.Area) <= 1e-6 * shape.Area:
                return _checked(face)
    raise ValueError("Simple construction needs one planar boundary or two coaxial circles")


def _spline_loft(sections, v):
    from modeling.sweep.sweep_network import Path
    from modeling.surface.surface_fit import _guard
    from modeling.sweep.sweep_alignment import _strip

    count = v.count("sample_count", 3, 65)
    if not 2 <= len(sections) <= 48:
        raise ValueError("Choose 2 to 48 sections for a spline-point loft")
    curves = []
    for i, section in enumerate(sections, 1):
        path = Path(section, f"Section {i}")
        curves.append(interpolant(path, 0, section.Length, count, v.positive("position_tolerance")))
    face = _strip(curves, False, [])
    _guard(face.Surface)
    return face


def _loft(refs, sections, ends, planes, v, frames, shapes, solid):
    raw = v.raw
    mode, patch = raw["construction"], raw["patch_type"]
    if patch not in PATCHES or raw["flow"] not in FLOW:
        raise ValueError("Choose a supported patch type and flow direction")
    contact_on = any(p for p, _ in planes)
    if any(p is not None for p in ends):
        if (contact_on or raw["closed_v"] or raw["normal_to_ends"] or raw["seams"]
                or mode != "Normal" or patch != PATCHES[0] or raw["section_match"] != "Automatic"):
            raise ValueError("Point ends need automatic open lofting without plane constraints")
        profiles = [p for p in (ends[0], *sections, ends[1]) if p is not None]
        if solid and not all(w.isClosed() for w in sections):
            raise ValueError("Use closed sections between point ends for a solid")
        return _checked(Part.makeLoft(profiles, solid, v.flag("ruled"), False), solid)
    if mode != "Normal":
        if (raw["section_match"] != "Automatic" or raw["normal_to_ends"] or raw["closed_v"]
                or contact_on or patch != PATCHES[0] or raw["seams"] or raw["section_flips"]):
            raise ValueError("Choose automatic, unconstrained open lofting for this construction")
        if mode == "Simple":
            if active(raw):
                return aligned(refs, sections, v, frames, shapes, planes, solid)
            return _simple(_checked(Part.makeLoft(sections, solid, raw["ruled"]), solid), sections, solid)
        if solid or raw["ruled"]:
            raise ValueError("Use smooth Sheet output with spline points")
        return _spline_loft(sections, v)
    if patch == "Match string":
        if raw["section_match"] not in ("Automatic", "Segments"):
            raise ValueError("Match string requires segment alignment")
        v = Inputs(raw | {"section_match": "Segments"}, v.q)
    return aligned(refs, sections, v, frames, shapes, planes, solid)


def _mesh(sections, ends, planes, v, frames, shapes, solid):
    raw = v.raw
    ids = raw["guides"]
    if not isinstance(ids, (tuple, list)) or len(ids) < 2 or set(ids).intersection(raw["sections"]):
        raise ValueError("Choose at least two separate cross curves")
    paths = [section_source(uid, shapes) for uid in ids]
    if raw["mesh_method"] not in MESH:
        raise ValueError("Choose a supported mesh method")
    wrapped = all(s.isClosed() for s in sections)
    if solid or wrapped or v.flag("wrap_rings") or raw["wrap_origin"] or any(p is not None for p in ends):
        if raw["construction"] != "Normal" or raw["mesh_method"] != MESH[0]:
            raise ValueError("Use normal boundary patches for wrapped or pointed networks")
        guides = orient([wire(p, "Guide") for p in paths], ids, raw["guide_flips"])
        if raw["auto_orient"] and (raw["section_flips"] or raw["guide_flips"]):
            raise ValueError("Use either automatic orientation or row reversals")
        rail_ids = ids
        if all(g.isClosed() for g in guides) and not wrapped and not any(p is not None for p in ends):
            sections, guides = guides, sections
            rail_ids = raw["sections"]
        if (raw["wrap_rings"] or raw["wrap_origin"]) and not all(s.isClosed() for s in sections):
            raise ValueError("Select closed circular or elliptic sections to wrap")
        if raw["wrap_origin"]:
            origin = raw["wrap_origin"]
            if rail_ids.count(origin) != 1:
                raise ValueError("Choose one of the open crossing rails as the origin")
            start = rail_ids.index(origin)
            guides = guides[start:] + guides[:start]
        return boundary(sections, guides, ends, v.flag("auto_orient"), solid)
    curved = {key: "" for (key, _), (p, _) in zip(CONTROLS, planes)
              if isinstance(p, through_contact.Support)}
    if curved:
        if raw["construction"] != "Normal":
            raise ValueError("Choose normal construction for support faces")
        v = Inputs(raw | curved, v.q)
        through_contact.crossings(sections, paths, planes, v)
    if raw["construction"] == "Spline points" or raw["mesh_spine"]:
        if raw["auto_orient"] and (raw["section_flips"] or raw["guide_flips"]):
            raise ValueError("Use either automatic orientation or row reversals")
        guides = orient([wire(p, "Guide") for p in paths], ids, raw["guide_flips"])
        if raw["construction"] == "Spline points":
            return spline_mesh(sections, guides, v)
        from modeling.sweep.sweep_network import surface
        if raw["mesh_method"] != MESH[2] or len(sections) < 3:
            raise ValueError("Choose a fitted network with three or more rows for the spine")
        result = surface(sections, guides, v, frames, wire(section_source(raw["mesh_spine"], shapes)))
    else:
        result = mesh(sections, paths, v, frames)
    if raw["construction"] == "Simple" and not active(raw):
        return _simple(result, [], False)
    flat = [(None, 0) if isinstance(p, through_contact.Support) else (p, k) for p, k in planes]
    planar_edit = any(order > 1 for _, order in flat)
    # A mixed constraint spends one displacement budget across both edits.
    if planar_edit:
        result = contact(result, flat, v.positive("position_tolerance") / (2 if curved else 1))
    if curved:
        result = through_contact.fitted(result, planes, v.positive("position_tolerance") / (2 if planar_edit else 1))
    return result


def build(op, v, frames, shapes):
    """Return None for existing settings to keep historical projects on their builder."""
    from modeling.sweep.sweep_options import _sections

    network = op == "curve_mesh"
    raw = DEFAULT | v.raw
    for name, key in references(network).items():
        if v.raw.get(key):
            raw[name] = v.raw[key]
    if raw["construction"] not in CONSTRUCTION:
        raise ValueError("Choose a supported construction method")
    custom = (raw["construction"] != "Normal" or active(raw) or raw["first_point"]
              or raw["last_point"] or raw["patch_type"] != "Automatic" or raw["preserve_shape"]
              or raw["mesh_spine"] or raw["wrap_origin"] or raw["round_corners"]
              or raw["section_match"] in MATCH
              or any(raw[k] != "G0" for k in DEFAULT if k.endswith("_continuity")))
    if network:
        if raw.get("mesh_body", "Sheet") not in ("Solid", "Sheet"):
            raise ValueError("Choose Sheet or Solid for the mesh body")
        solid = raw.get("mesh_body", "Sheet") == "Solid"
        if not custom and not solid and not raw.get("wrap_rings"):
            return None
        origin = raw["wrap_origin"]
        if origin:
            owners = [(family, i) for family in ("section", "guide")
                      for i, item in enumerate(rail_keys(raw, family)) if item == origin]
            if len(owners) != 1:
                raise ValueError("Reselect the origin rail from the network")
        raw, shapes = resolve_edges(raw, shapes)
        if origin:
            family, i = owners[0]
            raw["wrap_origin"] = raw[family+"s"][i]
    else:
        solid = v.choice("output") == "Solid"
        if raw["section_match"] == "Automatic" and raw["normal_to_ends"]:
            custom = True
        keyed = raw["section_keys"] or raw["section_reverse_rows"]
        if keyed:
            raw, shapes = resolve_edges(raw | {"guides": []}, shapes)
        if not custom and not raw["start_plane"] and not raw["end_plane"]:
            if keyed:
                v = Inputs(raw, v.q)
                refs, sections = _sections(raw, shapes, v)
                return loft(refs, sections, v, solid)
            return None
    v = Inputs(raw, v.q)
    if raw["construction"] == "Simple" and any(raw[k+"_rebuild"] not in ("None","Template") for k in AXES):
        raise ValueError("Use template curves or turn off rebuild for simple surfaces")
    if v.flag("preserve_shape") and (active(raw) or raw["construction"] != "Normal"):
        raise ValueError("Preserve shape requires normal construction without approximation")
    refs, sections = _sections(raw, shapes, v)
    if v.flag("round_corners"):
        if (network or raw["preserve_shape"] or raw["section_match"] not in ("Parameter", "By points")
                or raw["construction"] != "Normal" or active(raw)):
            raise ValueError("Round corners only with Parameter or By points and without rebuild")
        sections = [soften(path, v.positive("position_tolerance")) for path in sections]
    ends = _ends(raw, frames, shapes)
    planes = _planes(v, frames, shapes, 4 if network else 2)
    if network:
        if any(p for p, _ in planes) and raw["mesh_method"] != MESH[2]:
            raise ValueError("Face or plane continuity needs a fitted network")
        result = _mesh(sections, ends, planes, v, frames, shapes, solid)
    else:
        result = _loft(refs, sections, ends, planes, v, frames, shapes, solid)
    return rebuild(result, v, shapes, planes)


def rail_keys(raw, family):
    """Identify a rail by owner and optional edge witness, independent of row order."""
    ids = raw[family+"s"]
    keys = raw.get(family+"_keys") or [""]*len(ids)
    return [uid+":"+key if key else uid for uid, key in zip(ids, keys)]
