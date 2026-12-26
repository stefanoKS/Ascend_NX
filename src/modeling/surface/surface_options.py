"""Existing surface history operations and the sheet-region combination feature."""

import Part

from core.cad_values import bounds, center_of_mass
from modeling.fields import DEFAULTS
from modeling.kernel import build as standard
from .patches import _pair, _single, _sheet, _straight_boundary
from modeling.picks import boundaries, boundary_rows
from modeling.sections import Inputs, TOL
from modeling.surfaces import _checked, _sew
from .surface_regions import combine, trim, sew, _merge
from .surface_walls import mid

OPERATIONS = (
    "combine_sheets",
    "mid_surface",
    "trim_sheet",
    "trim_extend",
    "extend_sheet",
    "extend_surface",
    "sew",
    "match_edge",
)
EXTRAS = dict(
    action="Keep",
    regions=[],
    keep_inputs=False,
    merge_faces=False,
    tolerance="0.000001 mm",
    repair_gaps=False,
    projection="Normal",
    axis="ABS.Z",
    separate=False,
    retain_tool=False,
    tools=[],
    ratio=50,
    method="Pair",
    reverse=False,
    mode="Corner",
    limit_offset=0,
    distance=5,
    extension_output="Joined",
    swap=False,
    limit_movement=False,
    max_extension=50,
)


def consumed(op, args):
    if op not in OPERATIONS:
        return None
    if (
        op == "mid_surface"
        or args.get("keep_inputs")
        or args.get("copy")
        or args.get("keep_original")
    ):
        return []
    if op in ("combine_sheets", "sew"):
        return list(args.get("tools", []))
    if op in ("extend_sheet", "extend_surface") and args.get("extension_output") == "Strip only":
        return []
    main, other = args.get("target"), args.get("tool")
    if op == "match_edge" and args.get("swap"):
        main, other = other, main
    hidden = [main]
    if op == "trim_sheet" and not args.get("retain_tool"):
        hidden.extend([other, *args.get("tools", [])])
    if (
        op == "trim_extend"
        and args.get("mode", "Corner") == "Corner"
        and not args.get("retain_tool")
    ):
        hidden.append(other)
    if op == "match_edge" and args.get("combine"):
        hidden.append(other)
    return [item for item in hidden if item]


def _advance(target, tool, v, edge=None):
    """Move one free planar side to a signed offset or the supporting plane of a tool."""
    face = _single(target)
    rows = boundary_rows(v)
    numeric = v.raw["mode"] == "By distance"
    if edge is None:
        if len(rows) == 1:
            edge = boundaries(target, rows, v.q)[0]
        elif not numeric:
            edge = _pair(target, tool, v)[0]
        else:
            raise ValueError("Pick one planar side to trim or extend")
    a, b, direction = _straight_boundary(target, edge)
    if numeric:
        distance = v.number("distance")
        normal = direction
        anchor = a + distance * direction
    else:
        other = _single(tool)
        if not isinstance(other.Surface, Part.Plane):
            raise ValueError("Select a planar sheet to define the end plane")
        normal = other.normalAt(0, 0)
        if direction.dot(normal) < 0:
            normal = -normal
        anchor = center_of_mass(other) + normal * v.number("limit_offset")
    cosine = direction.dot(normal)
    if cosine <= 1e-9:
        raise ValueError("The selected boundary cannot reach the tool plane")
    travel = [(anchor - p).dot(normal) / cosine for p in (a, b)]
    if max(map(abs, travel)) <= TOL:
        if v.raw["mode"] == "Corner":
            return face.copy()
        raise ValueError("The selected boundary already meets this plane")
    if not numeric and max(map(abs, travel)) > v.positive("max_extension") + TOL:
        raise ValueError("The required trim or extension exceeds the maximum travel")
    result = face.copy()
    if max(travel) > TOL:
        # A reversed input boundary can give the strip the opposite normal.
        # Sewing first aligns the face senses before removing the planar seam.
        result = _sew([result, edge.extrude(direction * max(travel))]).removeSplitter()
    if min(travel) < -TOL or abs(travel[0] - travel[1]) > TOL:
        size = bounds(result).DiagonalLength + (center_of_mass(result) - anchor).Length + 1
        cutting = Part.Plane(anchor, normal).toShape(-size, size, -size, size)
        result = result.cut(cutting.extrude(normal * size)).removeSplitter()
    if len(result.Faces) != 1:
        raise ValueError("The limit would remove or split the retained sheet")
    return _checked(result.Faces[0])


def _match(target, tool, v):
    from .surface_jets import match

    first, second = _pair(target, tool, v)
    if v.flag("swap"):
        target, tool = tool, target
        first, second = second, first
    if v.flag("limit_movement"):
        budget = v.positive("max_extension")
        for a, b in ((first, second), (second, first)):
            if any(
                b.distToShape(Part.Vertex(p))[0] > budget + TOL for p in a.discretize(Number=33)
            ):
                raise ValueError("The sampled boundary gap exceeds the movement limit")
    face = match(
        _single(target),
        _single(tool),
        first,
        second,
        v.choice("continuity"),
        v.number("influence", None),
        v.flag("reverse_second"),
    )
    if v.flag("combine"):
        return _sew([face, *tool.Faces], False, v.positive("tolerance"))
    return _checked(face)


def _extend(op, raw, v, frames, shapes, target):
    if op == "extend_sheet" and raw["end_plane"]:
        ref = raw["end_plane"]
        if ref not in frames:
            raise ValueError("Choose an end plane")
        limit = frames[ref]
        frames = {**frames, ref: limit.offset((0, 0, v.number("limit_offset")), (0, 0, 0))}
    result = standard(op, raw, v.q, frames, shapes)
    if raw["extension_output"] == "Strip only":
        pieces = result.cut(target)
        if not pieces.Faces:
            raise ValueError("The extension does not produce a separate strip")
        result = _checked(pieces.Faces[0] if len(pieces.Faces) == 1 else pieces)
    elif raw["extension_output"] != "Joined":
        raise ValueError("Choose Joined or Strip only")
    return _merge(result) if v.flag("merge_faces") else result


def build(op, args, q, frames, shapes):
    try:
        raw = {**EXTRAS, "combine": op == "trim_extend", **DEFAULTS[op], **args}
        v = Inputs(raw, q)
        v.flag("keep_inputs")
        v.flag("retain_tool")

        def shape(ref):
            if not ref or ref not in shapes:
                raise ValueError("Choose an existing source for this operation")
            return shapes[ref]

        def many(refs):
            if not isinstance(refs, (list, tuple)) or not refs or len(set(refs)) != len(refs):
                raise ValueError("Select distinct input bodies or boundaries")
            return [shape(ref) for ref in refs]

        if op == "combine_sheets":
            return combine(many(raw["tools"]), v)
        if op == "sew":
            sheets = many(raw["tools"])
            return sew([f for s in sheets for f in _sheet(s).Faces], v)
        target = shape(raw["target"])
        if op == "mid_surface":
            return mid(target, shape(raw["base"]) if raw["base"] else target, v)
        _sheet(target)
        if op == "trim_sheet":
            refs = ([raw["tool"]] if raw["tool"] else []) + list(raw["tools"])
            if raw["target"] in refs:
                raise ValueError("Choose a separate cutting tool")
            return trim(target, many(refs), frames, v)
        if op in ("extend_sheet", "extend_surface"):
            return _extend(op, raw, v, frames, shapes, target)
        if op == "trim_extend" and raw["mode"] == "By distance":
            return _advance(target, None, v)
        if raw["tool"] == raw["target"]:
            raise ValueError("Choose two distinct sheets")
        tool = _sheet(shape(raw["tool"]))
        if op == "match_edge":
            return _match(target, tool, v)
        if op != "trim_extend":
            raise ValueError("Unsupported surface operation")
        if raw["mode"] == "Target only":
            return _advance(target, tool, v)
        if raw["mode"] != "Corner":
            raise ValueError("Choose Corner, Target only or By distance")
        if v.number("limit_offset") != 0:
            raise ValueError("Choose Target only to offset the limiting plane")
        first, second = _pair(target, tool, v)
        joined = _sew([_advance(target, tool, v, first), _advance(tool, target, v, second)])
        seams = [e for e in joined.Edges if len(joined.ancestorsOfType(e, Part.Face)) == 2]
        if len(seams) != 1 or seams[0].Length <= TOL:
            raise ValueError("Choose sides meeting along one shared seam")
        return joined if v.flag("combine") else _checked(Part.makeCompound(joined.Faces))
    except (Part.OCCError, RuntimeError, TypeError, ArithmeticError, IndexError, KeyError) as exc:
        raise ValueError(f"Check the selected sheets, regions and limits · {exc}") from exc
