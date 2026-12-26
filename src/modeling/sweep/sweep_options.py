"""Options for the existing pipe, guide network, tube and section loft features."""

import Part

from core.feature_inputs import section_source
from modeling.curves import parameter, wire, endpoint
from modeling.detail.edge_selections import _resolve, midpoint
from modeling.fields import DEFAULTS
from modeling.kernel import _boolean
from modeling.extents.limits_profile import offset_wire
from modeling.picks import picked_edges
from modeling.sections import Inputs, TOL
from modeling.surfaces import _guide, _offset, _tube, _pipe, _stations
from .sweep_profiles import _variable
from .sweep_alignment import OPTIONS, loft, mesh, orient

OPERATIONS = ("sweep", "swept", "tube", "variational_sweep", "through_curves", "curve_mesh")
EXTRAS = dict(
    **OPTIONS,
    path_start=0,
    path_end=100,
    placement="In place",
    alignment="Transport",
    reverse=False,
    reverse_spine=False,
    axis="ABS.X",
    path="",
    section_offset=0,
    thickness=0,
    symmetric=False,
    size_by="Bore",
    wall=2,
    guide_edges=[],
    guide_refs=[],
    rotation=0,
    twist=0,
    start_scale=1,
    end_scale=1,
    law_points=[],
    stations="",
    scale_by_guide=False,
    transition="Smooth",
    output="Solid",
    boolean="New",
    target="",
)
ALIGNMENTS = ("Transport", "Frenet", "Parallel", "Fixed up", "Spine")


def prepare(op, args, entries):
    """Supply transient support references, never Qt state or stored geometry."""
    if op in ("sweep", "swept") and args.get("placement") == "On guide":
        args["_entries"] = entries


def bind(args, shapes, q, record):
    owner = shapes.get(args["guide"])
    if owner is None or not owner.Faces:
        raise ValueError("Pick the guide edges on one body")
    selected, bound = _resolve(owner, args["guide_edges"], args.pop("guide_refs", []), q)
    if bound:
        record["guide_refs"] = bound
    else:
        record.pop("guide_refs", None)
    args["guide_edges"] = [[f"{c:.16g} mm" for c in midpoint(e)] for e in selected]


def segment(path, start, end):
    """Trim a wire by fractions of its true length, preserving trimmed edge directions."""
    if not 0 <= start < end <= 1:
        raise ValueError("Guide limits require 0 ≤ start < end ≤ 100 percent")
    if start == 0 and end == 1:
        return path
    edges = []
    s = 0
    for edge in path.OrderedEdges:
        a = max(0, start * path.Length - s)
        b = min(edge.Length, end * path.Length - s)
        s += edge.Length
        if b - a <= TOL:
            continue
        u, v = parameter(edge, a), parameter(edge, b)
        piece = edge.Curve.toShape(min(u, v), max(u, v))
        if u > v:
            piece.reverse()
        edges.append(piece)
    if not edges:
        raise ValueError("Increase the guide interval")
    return _guide(Part.Wire(edges))


def path_input(shape, v, auxiliary=False):
    if not auxiliary and v.raw.get("guide_edges"):
        edges = picked_edges(shape, list(v.points("guide_edges", 3)))
        if len(edges) == 1:
            shape = edges[0]
        else:
            shape = Part.makeCompound(edges)
    path = _guide(shape)
    if v.flag("reverse") != (auxiliary and v.flag("reverse_spine")):
        path.reverse()
    return segment(path, v.number("path_start", None) / 100, v.number("path_end", None) / 100)


def _tube_body(path, v):
    outer = v.positive("diameter")
    if v.choice("output") == "Sheet":
        origin, normal = endpoint(path.OrderedEdges[0])
        return _pipe(path, [Part.Wire([Part.makeCircle(outer / 2, origin, normal)])], False)
    if v.raw["size_by"] == "Wall":
        bore = outer - 2 * v.positive("wall")
        if bore <= TOL:
            raise ValueError("Wall must be less than half the tube diameter")
        v = Inputs(dict(v.raw, bore=f"{bore:.16g} mm"), v.q)
    elif v.raw["size_by"] != "Bore":
        raise ValueError("Choose tube bore or wall")
    return _tube(path, v)


def _sections(raw, shapes, v):
    refs = [raw["section"]] if "section" in raw else raw["sections"]
    if not isinstance(refs, (tuple, list)) or not refs:
        raise ValueError("Choose an ordered list of sections")
    offset = v.number("section_offset")
    sections = []
    for i, ref in enumerate(refs, 1):
        profile = wire(section_source(ref, shapes), f"Section {i}")
        sections.append(offset_wire(profile, offset) if offset else profile)
    return refs, orient(sections, refs, raw["section_flips"])


def _surface(op, v, frames, shapes):
    from .sweep_laws import placed_sections, in_place

    if op in ("through_curves", "curve_mesh", "sweep", "swept"):
        if op in ("sweep", "swept"):
            from .swept_options import build as specialized
        else:
            from modeling.loft.through_options import build as specialized
        result = specialized(op, v, frames, shapes)
        if result is not None:
            return result

    raw = v.raw
    if op == "curve_mesh" and any(
        raw[k] for k in ("section_keys", "guide_keys", "section_reverse_rows", "guide_reverse_rows")
    ):
        from .sweep_network import resolve_edges

        raw, shapes = resolve_edges(raw, shapes)
        v = Inputs(raw, v.q)

    def source(ref):
        if ref not in shapes:
            raise ValueError("Choose an existing guide or spine")
        return shapes[ref]

    if op in ("tube", "variational_sweep"):
        path = path_input(source(raw["guide"]), v)
        return _tube_body(path, v) if op == "tube" else _variable(path, v)

    refs, sections = _sections(raw, shapes, v)
    solid = op != "curve_mesh" and v.choice("output") == "Solid"
    if op == "through_curves":
        return loft(refs, sections, v, solid)

    guides = raw["guides"] if op in ("swept", "curve_mesh") else [raw["guide"]]
    if not isinstance(guides, (list, tuple)) or not guides:
        raise ValueError("Select at least one guide")
    if set(guides).intersection(refs):
        raise ValueError("Choose separate sections and guides")
    if op == "curve_mesh":
        return mesh(sections, [source(uid) for uid in guides], v, frames)
    if raw["placement"] not in ("In place", "On guide"):
        raise ValueError("Choose section placement")
    if raw["alignment"] not in ALIGNMENTS:
        raise ValueError("Choose guide alignment")
    if raw["placement"] == "In place":
        if (
            raw["alignment"] == "Spine"
            or v.flag("scale_by_guide")
            or raw["stations"]
            or raw["law_points"]
            or raw["transition"] != "Smooth"
            or v.number("start_scale", None) != 1
            or v.number("end_scale", None) != 1
            or v.number("rotation", "angle")
            or v.number("twist", "angle")
        ):
            raise ValueError("Choose On guide to orient by a spine or apply a station law")
    if raw["placement"] == "In place" and len(guides) > 1:
        if (
            raw["alignment"] != "Transport"
            or v.flag("reverse")
            or v.number("path_start", None) != 0
            or v.number("path_end", None) != 100
        ):
            raise ValueError("Use complete crossing guides for the in-place network")
        if solid:
            raise ValueError(
                "Use Sheet for an open guide network or a single path for a closed-section solid"
            )
        return mesh(sections, [source(uid) for uid in guides], v, frames)
    path = path_input(source(guides[0]), v)
    auxiliary = None
    if len(guides) > 2:
        raise ValueError("Use a center guide and one orientation rail or an in-place network")
    if len(guides) == 2 and raw["alignment"] not in ("Spine", "Transport"):
        raise ValueError("The second guide already determines the orientation")
    if len(guides) == 2 or raw["alignment"] == "Spine":
        ref = guides[1] if len(guides) == 2 else raw["path"]
        if ref == guides[0]:
            raise ValueError("Choose a separate spine")
        auxiliary = path_input(source(ref), v, True)
    if raw["placement"] == "In place":
        if len(sections) > 1:
            _stations(path, sections)
        return in_place(path, sections, v, frames, solid)
    return placed_sections(path, refs, sections, auxiliary, v, frames, solid)


def build(op, args, q, frames, shapes):
    try:
        raw = {**EXTRAS, **DEFAULTS[op], **args}
        if "station_sources" in raw or raw.get("section_keys") or raw.get("guide_keys"):
            from modeling.curve.station_path import validate_sources

            validate_sources(op, raw, shapes)
        if op == "curve_mesh":
            # Older mesh features have no body-type field and always made a sheet.
            raw["output"] = args.get("output",args.get("mesh_body","Sheet"))
            raw["mesh_body"] = raw["output"]
        if "alignment" not in args and "orientation" in raw:
            raw["alignment"] = raw["orientation"]
        v = Inputs(raw, q)
        result = _surface(op, v, frames, shapes)
        thickness = v.number("thickness")
        if thickness:
            if result.Solids:
                raise ValueError("Use Sheet before adding thickness")
            result = _offset(
                result,
                Inputs(dict(distance=raw["thickness"], symmetric=v.flag("symmetric")), q),
                True,
            )
        if v.choice("boolean") != "New":
            if not result.Solids:
                raise ValueError("Create a solid or add sheet thickness before combining")
            if raw["target"] not in shapes:
                raise ValueError("Choose a Boolean target")
            result = _boolean(shapes[raw["target"]], result, raw["boolean"])
        return result
    except (Part.OCCError, RuntimeError, TypeError, ArithmeticError, IndexError, KeyError) as exc:
        raise ValueError(f"Check the sections, guides and dimensions · {exc}") from exc
