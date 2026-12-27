"""Section sweep adapter. Resolve authoring limits on a disposable argument copy."""

from math import degrees
import Part

from core.feature_inputs import section_source, extrude_inputs as basic_extrude
from core.frames import along, sub
from .fields import DEFAULTS
from .kernel import build as standard, _boolean, _solid
from .sections import Inputs

SELECTED = ("Until Selected", "Until Extended", "Offset from Selected")
STOPS = ("Value", "From Start", "Symmetric", "Until Selected")
LINEAR = (*STOPS, "Through All", "Until Next", "Until Extended", "Offset from Selected")
STARTS = ("Value", "Until Selected", "Through All", "Until Next", "Until Extended", "Offset from Selected")
REGIONS = ("All", "Outer only", "Inside point", "Datum point")
OFFSETS = ("Single", "Single-Sided", "Two-Sided", "Symmetric per side", "Symmetric", "Two offsets")
DRAFTS = ("Section", "Start", "End", "Symmetric", "Matched ends", "Independent")
EXTENSIONS = dict(
    sections=[],
    section_keys=[],
    section_rule="",
    section_intents=[],
    angle="0.5 deg",
    point_refs=[],
    start_limit="Value",
    start_offset=0,
    start_ref="",
    limit="Value",
    limit_offset=0,
    end_plane="",
    targets=[],
    tools=[],
    reverse=False,
    reverse_section=False,
    offset_follows_vector=False,
    origin="",
    bounded_limits=False,
    tolerance="",
    section_offset=0,
    closure="As drawn",
    region="All",
    region_x=0,
    region_y=0,
    region_points=[],
    region_guards=[],
    position="",
    offset_mode="Single",
    thickness=2,
    first_offset=-1,
    second_offset=1,
    draft_from="Section",
    draft_angle=0,
    back_angle=0,
    draft_sense="Outward",
    match_reference="Positive",
    angle_option="Single",
    chain_angles=[],
)


def profile_source(args, shapes, q=None):
    """Resolve one primary section, optional edges on it and further curve features."""
    if "section_intents" in args:
        from .curve.section_intent import section_profile

        return section_profile(args, shapes, q)
    ref = args["section"]
    keys = args.get("section_keys", [])
    extras = args.get("sections", [])
    section = section_source(ref, shapes)
    if args.get("section_rule") and not keys:
        raise ValueError("Choose an edge seed for the section rule")
    if keys:
        from core.geometry_datums import edge_by_token

        if not isinstance(keys, (list, tuple)) or len(keys) > 512 or not all(
                isinstance(key, str) and key for key in keys):
            raise ValueError("Choose up to 512 identified edges")
        if section.Faces and not args.get("keep_inputs"):
            raise ValueError("Keep the source body when using its edges as the section")
        if args.get("section_rule"):
            from .extents.limits_edges import grown_edges

            edges = grown_edges(section, args, q)
        else:
            edges = [edge_by_token(section, key) for key in keys]
            if any(any(e.isSame(other) for other in edges[:i]) for i, e in enumerate(edges)):
                raise ValueError("An edge occurs twice in the section")
        section = Part.makeCompound(edges)
    if extras:
        if (not isinstance(extras, (list, tuple)) or len(extras) > 100
                or not all(isinstance(k, str) and k in shapes and shapes[k].Edges
                           and not shapes[k].Faces for k in extras)
                or len(set([ref, *extras])) != 1 + len(extras)):
            raise ValueError("Choose distinct sketch or curve features for additional sections")
        section = Part.makeCompound([section, *(shapes[k] for k in extras)])
    return section


def transversal_axis(section, plane, frames):
    """Use a principal direction only when the default would make a zero-area wall."""
    from core.cad_values import axis
    from core.frames import dot

    default = frames[plane].z
    surface = section.findPlane()
    if surface is not None:
        normal = tuple(axis(surface))
        if abs(dot(normal, default)) > 1.e-9:
            return ""
        return max(("ABS.X", "ABS.Y", "ABS.Z"), key=lambda k: abs(dot(normal, frames[k].z)))
    tangents = [tuple(e.tangentAt(e.FirstParameter)) for e in section.Edges if isinstance(e.Curve, Part.Line)]
    # Separate closed loops can have their own planes. A direction along
    # one of those planes would fold the sheet back over itself.
    normals = []
    for wire in section.copy().makeWires("Direction").Wires:
        if wire.isClosed() and (support := wire.findPlane()) is not None:
            normals.append(tuple(axis(support)))

    def valid(direction):
        return (all(abs(dot(t, direction)) < 1 - 1.e-12 for t in tangents)
                and all(abs(dot(n, direction)) > 1.e-9 for n in normals))

    if valid(default):
        return ""
    choices = [k for k in ("ABS.X", "ABS.Y", "ABS.Z") if valid(frames[k].z)]
    if not choices:
        if normals:
            raise ValueError("Choose an oblique vector across each closed profile and away from the section edges")
        raise ValueError("Select a direction that is not parallel to a section edge")

    def clearance(key):
        direction = frames[key].z
        return min([1 - dot(t, direction)**2 for t in tangents]
                   + [dot(n, direction)**2 for n in normals])

    return max(choices, key=clearance)


def inferred_body(args, shapes, q):
    """Choose once from the actual section, after resolving its saved edge rules.

    Regions and wall/closure tools supply their own closed outlines. Never turn
    a failed solid operation into a sheet by swallowing its construction error.
    """
    values = Inputs({**DEFAULTS["extrude"], **EXTENSIONS, **args}, q)
    data = values.raw
    if (data["boolean"] != "New" or data["region"] != "All"
            or data["offset_mode"] != "Single" or data["closure"] != "As drawn"
            or values.number("section_offset")):
        return "Solid"
    section = profile_source(args, shapes, q)
    if data["tolerance"] != "":
        from .extents.limits_tolerance import prepare

        # Only an explicitly dimensioned, resolvable return may close a gap.
        section = prepare(section, Inputs({**data, "output": "Solid"}, q))
    wires = section.copy().makeWires("Section").Wires
    if not wires or not all(wire.isClosed() for wire in wires):
        return "Sheet"
    return "Solid" if section.findPlane() is not None else "Sheet"


def _section_shapes(args, shapes, section):
    # An edge's owner can also be the Boolean target. Never replace it with wires.
    key = "__extent_profile" if args.get("section_keys") or args.get("section_intents") else args["section"]
    return {**shapes, key: section}


def bodies(args, shapes):
    more = args.get("targets", [])
    if not isinstance(more, (list, tuple)) or not all(isinstance(k, str) for k in more):
        raise ValueError("Select a list of additional bodies")
    ids = ([args["target"]] if args.get("target") else []) + list(more)
    if len(ids) != len(set(ids)) or len(ids) > 100:
        raise ValueError("Select each target once, up to 100 bodies")
    if not ids or any(k not in shapes or not shapes[k].Solids for k in ids):
        raise ValueError("Select at least one earlier solid as a target")
    return [shapes[k] for k in ids]


def _section(op, args, q, frames, shapes, support, axis=None):
    v = Inputs({**DEFAULTS[op], **EXTENSIONS, **args}, q)
    section = profile_source(args, shapes, q)
    if v.raw["tolerance"] != "":
        from .extents.limits_tolerance import prepare

        section = prepare(section, v)
    if v.raw["region_points"] and v.raw["region"] != "Inside point":
        raise ValueError("Additional region points require Inside point")
    guards = v.raw["region_guards"]
    if not isinstance(guards, list):
        raise ValueError("Supply a list of region references")
    if guards and v.raw["region"] != "Inside point":
        raise ValueError("Region references require Inside point")
    if v.raw["region"] not in REGIONS:
        raise ValueError("Choose a section region method")
    if v.raw["region"] != "All":
        from .extents.limits_wall import region

        # An unresolved picked region must fail the whole pending edit.
        # Always use the returned wires, even for a sheet or a thin wall.
        section = region(section, v, support, frames)
    mode = v.raw["offset_mode"]
    thin = mode != "Single"
    if v.raw["closure"] in ("Inside radius", "Outside radius") and (thin or v.number("section_offset")):
        raise ValueError("Turn off section offsets before extending the axial line")
    if mode in ("Single-Sided", "Two-Sided", "Symmetric per side") and v.raw["output"] != "Solid":
        raise ValueError("Choose Solid for a wall offset or turn the offset off for a sheet")
    offset = 0 if thin else v.number("section_offset") * (-1 if v.flag("reverse_section") else 1)
    if offset or v.raw["closure"] != "As drawn":
        from .extents.limits_profile import modify

        section = modify(op, section, v, axis or support, offset, shapes)
    if thin:
        from .extents.limits_wall import thin_section

        if v.raw["closure"] in ("Left of line", "Right of line"):
            raise ValueError("Choose As drawn to form a thin wall around a line")
        if support is None:
            raise ValueError("Choose a planar section for the wall")
        section = thin_section(section, v, support, frames=frames if op == "extrude" else None)
        if axis is not None:
            from .extents.revolution_limits import _radial

            _radial(section, axis)
    return v, section


def vector_frame(args, plane, frames):
    """Use the explicit vector construction even when the section changes."""
    points = args.get("point_refs", [])
    if not points:
        return frames[args["direction"]] if args.get("direction") else plane
    if not isinstance(points, (tuple, list)) or len(points) != 2 or args.get("direction"):
        raise ValueError("Select two points in order for the extrusion direction")
    a, b = (frames[key].o for key in points)
    if a == b:
        raise ValueError("Choose two different points for the direction")
    return along(a, sub(b, a))


def extrude_inputs(args, plane, frames, shapes, q):
    from .extents.limits_inclined import inclined, stations
    from .extents.extrusion_limits import sheet_stops

    axis = vector_frame(args, plane, frames)
    frames = sheet_stops(args, frames, shapes)
    slope = inclined(args, axis, frames)
    if (
        not any(
            k in args
            for k in (
                "start_limit",
                "targets",
                "reverse",
                "section_offset",
                "closure",
                "draft_angle",
                "region",
                "region_points",
                "region_guards",
                "offset_mode",
                "draft_from",
                "back_angle",
            )
        )
        and not slope
        and not any(k in args for k in ("tolerance", "tools", "angle_option", "reverse_section",
                                        "sections", "section_keys", "section_rule", "section_intents", "point_refs"))
        and args.get("end_plane") not in shapes
        and args.get("limit", "Value") in ("Value", "Symmetric", "Through All", "Until Selected")
    ):
        return basic_extrude(args, plane, frames, shapes, q)
    from .extents.extrusion_limits import body_stops, extent

    v, section = _section("extrude", args, q, frames, shapes, plane)
    if v.flag("reverse"):
        axis = axis.reversed()
    v, frames = body_stops(v, section, axis, frames, shapes)
    slope = inclined(v.raw, axis, frames)
    if v.raw["draft_from"] not in DRAFTS:
        raise ValueError("Choose a draft reference")
    if v.raw["draft_sense"] not in ("Inward", "Outward"):
        raise ValueError("Choose a positive draft direction")
    if v.raw["angle_option"] not in ("Single", "Multiple"):
        raise ValueError("Choose Single or Multiple draft angles")
    if v.raw["angle_option"] == "Multiple":
        if slope or "Until Next" in (v.raw["start_limit"], v.raw["limit"]):
            raise ValueError("Use parallel, fixed limits for individual draft angles")
        if v.raw["draft_from"] == "Start":
            raise ValueError("Choose a section reference for individual draft angles")
    if v.number("back_angle", "angle") and v.raw["draft_from"] != "Independent":
        raise ValueError("Choose Independent for a separate back angle")
    if v.number("back_angle", "angle") and "Until Next" in (v.raw["start_limit"], v.raw["limit"]):
        raise ValueError("Use a fixed plane or distance with draft")
    cuts = {}
    if slope:
        start, end, cuts = stations(v, section, axis, frames, shapes)
    else:
        start, end = extent(args, v, section, axis, frames, shapes)
    args.update(start=f"{start:.16g} mm", end=f"{end:.16g} mm", plane="__extrusion")
    return {**frames, "__extrusion": axis, **cuts}, _section_shapes(args, shapes, section)


def revolve_inputs(args, frames, shapes, q, *, support=None):
    if not EXTENSIONS.keys() & args.keys():
        return frames, {**shapes, args["section"]: section_source(args["section"], shapes)}
    from .extents.revolution_limits import angles, axis_frame

    base = axis = axis_frame(args, frames)
    v, section = _section("revolve", args, q, frames, shapes, support, axis)
    if v.flag("reverse"):
        axis = axis.reversed()
    start, end = angles(v, section, axis, frames, shapes)
    if v.flag("reverse"):
        start, end = -start, -end
    if args.get("origin"):
        frames = {**frames, args.get("axis", "ABS.Z"): base}
    args.update(start=f"{degrees(start):.16g} deg", end=f"{degrees(end):.16g} deg")
    return frames, _section_shapes(args, shapes, section)


def _combine(tool, args, shapes, tolerance=0):
    mode = args.get("boolean", "New")
    if mode == "New":
        return tool
    if args.get("output", "Solid") != "Solid":
        raise ValueError("Use New for sheet output")
    targets = bodies(args, shapes)
    boolean = _boolean
    if tolerance:
        from .extents.limits_tolerance import combine

        def boolean(target, cutter, operation):
            return combine(target, cutter, operation, tolerance)

    if len(targets) == 1:
        return boolean(targets[0], tool, mode)
    if mode == "Unite":
        for target in targets:
            boolean(target, tool, mode)
        result = tool.fuse(targets, tolerance).removeSplitter()
        if len(result.Solids) != 1:
            raise ValueError("The union must join all selected bodies")
    else:
        pieces = []
        for i, target in enumerate(targets, 1):
            try:
                cut = boolean(target, tool, mode)
            except ValueError as exc:
                raise ValueError(f"Target {i} · {exc}") from exc
            if any(cut.common(other).Volume > 1e-7 for other in pieces):
                raise ValueError("Multiple target results overlap")
            pieces.append(cut)
        result = Part.makeCompound(pieces)
    result.check(True)
    return _solid(result, mode)


def build(op, args, q, frames, shapes):
    if args.get("section_keys") or args.get("section_intents"):
        args = {**args, "section": "__extent_profile"}
    angle = q.read(args.get("draft_angle", 0), "angle")
    back = q.read(args.get("back_angle", 0), "angle")
    multiple = args.get("angle_option") == "Multiple"
    tolerance = q.read(args["tolerance"], "length") if args.get("tolerance", "") != "" else 0
    trim = "__trim0" in frames or "__trim1" in frames
    if not (angle or back or multiple or args.get("targets") or trim or tolerance):
        return standard(op, args, q, frames, shapes)
    if angle or back or multiple:
        if op != "extrude":
            raise ValueError("Draft angle applies to Extrude")
        from .extents.limits_draft import regional_draft

        tool = regional_draft(
            Inputs({**DEFAULTS[op], **EXTENSIONS, **args}, q),
            shapes[args["section"]],
            frames[args["plane"]],
        )
    else:
        tool = standard(op, {**args, "boolean": "New"}, q, frames, shapes)
    if trim or angle or back or multiple:
        from .extents.limits_inclined import clip, check_caps

        v = Inputs({**DEFAULTS[op], **EXTENSIONS, **args}, q)
        tool = clip(tool, frames, v.raw["output"] == "Solid")
        check_caps(tool, v, frames, shapes)
    return _combine(tool, args, shapes, tolerance)
