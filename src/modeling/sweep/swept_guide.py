"""Sweep Along Guide input chains, nested loops and signed wall offsets."""

import Part

from core.feature_inputs import section_source
from modeling.curve.path_token import JOINED_PREFIX, indices, station
from modeling.curve.station_path import resolve_joined
from modeling.curves import endpoint
from modeling.extents.limits_profile import offset_wire
from modeling.sections import Inputs, TOL
from modeling.surfaces import _checked


def chain_shape(shape, more, shapes, ref):
    if not more:
        return shape
    if len(more) > 127 or ref in more or len(set(more)) != len(more):
        raise ValueError("Choose at most 128 distinct curves in a chain")
    items = [shape, *(shapes[i] for i in more)]
    if any(s.Faces or not s.Edges for s in items):
        raise ValueError("Add curves or single sketch strings to the chain")
    return Part.makeCompound(items)


def _selected(shape, keys, role):
    """Old edge picks and new ordered subpaths are both relative to one owner."""
    if not keys:
        return shape
    if (not isinstance(keys, (list, tuple)) or not all(isinstance(k, str) and k for k in keys)
            or len(keys) != len(set(keys))):
        raise ValueError(f"Choose distinct {role} edges")
    if len(keys) == 1:
        return station(shape, keys[0])
    used = set()
    for token in keys:
        edges = indices(shape, token)
        if used.intersection(edges):
            raise ValueError(f"Two {role} paths share an edge")
        used.update(edges)
    return Part.makeCompound([station(shape, token) for token in keys])


def _reserve(used, picks):
    if used.intersection(picks):
        raise ValueError("Section and guide paths share an edge")
    used.update(picks)


def _input(raw, shapes, role, used):
    """Resolve a singular Sweep Along Guide role without sorting a bounded chain."""
    ref = raw[role]
    keys = raw.get(role + "_keys") or ()
    more = raw.get(role + "s")
    if any(isinstance(k, str) and k.startswith(JOINED_PREFIX) for k in keys):
        if more or len(keys) != 1:
            raise ValueError("Choose a joined station or whole-curve continuations")
        path, picks = resolve_joined(shapes, ref, keys[0], raw.get("station_sources", ()))
        if used is not None:
            _reserve(used, picks)
        rows = raw.get(role + "_reverse_rows")
        if rows:
            if (not isinstance(rows, (tuple, list)) or len(rows) != 1
                    or type(rows[0]) is not int or rows[0] != 1 or raw.get(role + "_flips")):
                raise ValueError("Choose just the joined row to reverse")
            path.reverse()
        return path
    if used is not None:
        rows = [(ref, key) for key in keys or [""]]
        rows.extend((uid, "") for uid in more or ())
        for uid, key in rows:
            if uid not in shapes or shapes[uid].Faces:
                continue  # Whole face or body-edge input cannot be a joined free curve.
            _reserve(used, tuple(f"{uid}:Edge{i}" for i in indices(shapes[uid], key)))
    source = section_source(ref, shapes) if role == "section" else shapes[ref]
    return chain_shape(_selected(source, keys, role), more, shapes, ref)


def guide_path(raw, shapes, gap, distance, *, used=None):
    """The callouts and sweep use the same primary guide and whole-curve continuations."""
    ref = raw.get("guide")
    if not ref or ref not in shapes:
        raise ValueError("Choose an existing guide")
    if raw.get("guide_edges") or raw.get("guide_refs"):
        raise ValueError("Use either the body edge picker or a guide chain")
    guide = _input(raw, shapes, "guide", used)
    paths = _chains(guide, gap, distance)
    if len(paths) != 1:
        raise ValueError("Use a single connected guide within chaining tolerance")
    return paths[0]


def _chains(shape, gap, distance):
    """Close only unique free-end gaps, without introducing a bridge edge."""
    if shape.Faces or not shape.Edges:
        raise ValueError("Pick a curve string or individual edges")
    if shape.ShapeType == "Wire":
        return [shape.copy()]
    wires = [Part.Wire(edges) for edges in Part.sortEdges(shape.copy().Edges)]
    if sum(len(w.Edges) for w in wires) != len(shape.Edges):
        raise ValueError("Check for repeated or branching curves")
    if not gap or all(w.isClosed() for w in wires):
        return wires
    ends = {}
    pieces = [w.OrderedEdges for w in wires]
    for i, w in enumerate(wires):
        if not w.isClosed():
            for side in (0, -1):
                ends[i, side] = endpoint(pieces[i][side], side == -1)[0]
    if len(ends) > 256:
        raise ValueError("Use fewer open strings for chaining")
    pairs = {}
    for key, p in ends.items():
        matches = [other for other, q in ends.items() if key != other and (p - q).Length <= gap]
        if len(matches) > 1:
            raise ValueError("The chaining tolerance includes ambiguous endpoints")
        if matches:
            pairs[key] = matches[0]
    if not pairs:
        return wires
    for (i, side), (j, end) in pairs.items():
        if (i, side) > (j, end):
            continue
        starts = [(i, side), (j, end)]
        movable = [(k, n) for k, n in starts if isinstance(pieces[k][n].Curve, Part.Line)]
        if not movable:
            raise ValueError("Close a gap between two curved endpoints before sweeping")
        point = ((ends[i, side] + ends[j, end]) * .5
                 if len(movable) == 2 else ends[next(k for k in starts if k not in movable)])
        for k, n in movable:
            if (point - ends[k, n]).Length > distance:
                raise ValueError("Closing the chain exceeds distance tolerance")
            e = pieces[k][n]
            a, b = endpoint(e)[0], endpoint(e, True)[0]
            a, b = (point, b) if n == 0 else (a, point)
            if (b - a).Length <= TOL:
                raise ValueError("Closing the chain collapses a segment")
            pieces[k][n] = Part.makeLine(a, b)
    return [Part.Wire(row) for row in Part.sortEdges([e for chain in pieces for e in chain])]


def _nested(wires):
    if len(wires) == 1:
        return wires
    if not all(w.isClosed() for w in wires):
        raise ValueError("Use one connected section or closed outer and inner loops")
    region = Part.makeFace(wires, "Part::FaceMakerBullseye")
    if not region.isValid() or len(region.Faces) != 1 or len(region.Wires) != len(wires):
        raise ValueError("Use one outer section and disjoint holes inside it")
    region.check(True)
    return sorted(wires, key=lambda w: -Part.Face(w).Area)


def build(v, frames, shapes):
    from .swept_geometry import construct

    raw = v.raw.copy()
    data = shapes.copy()
    gap = v.number("chaining_tolerance")
    distance = v.positive("distance_tolerance")
    if gap < 0:
        raise ValueError("Enter a nonnegative chaining tolerance")
    ref = raw["section"]
    used = set() if raw.get("station_sources") else None
    shape = _input(raw, data, "section", used)
    if raw["section_keys"]:
        entries = raw.get("_entries", {})
        if ref in entries:
            raw["_entries"] = {**entries, "@sweep_outline": entries[ref]}
        ref = raw["section"] = "@sweep_outline"
    wires = _nested(_chains(shape, gap, distance))
    if (raw.get("guides") or raw.get("guide_keys")) and raw["guide_edges"]:
        raise ValueError("Use a guide edge chain or curve chain")
    if not raw["guide_edges"]:
        path = guide_path(raw, data, gap, distance, used=used)
        if raw.get("guide_keys"):
            raw["guide"] = "@sweep_guide"
        data[raw["guide"]] = path
    first, second = v.number("first_offset"), v.number("second_offset")
    offsets = bool(first or second)
    if offsets and (abs(first - second) <= TOL or len(wires) != 1 or v.number("thickness")
                    or v.number("section_offset") or raw["output"] != "Solid"):
        raise ValueError("Use two distinct offsets on one section with Solid and no other offset")
    if len(wires) > 1 and (v.number("section_offset") or raw["scaling_method"] in
                           ("By area law", "By perimeter law")):
        raise ValueError("Use one outer loop for section offset or area and perimeter laws")
    outer = wires[0]
    raw["_anchor_wire"] = outer

    def pipe(wire, output):
        data[ref] = wire
        return construct("sweep", Inputs(dict(raw, output=output), v.q), frames, data)

    if offsets:
        lo, hi = sorted((first, second))
        if not outer.isClosed():
            sheet = pipe(outer, "Sheet")
            start = sheet.makeOffsetShape(lo, TOL) if lo else sheet
            return _checked(start.makeOffsetShape(hi - lo, TOL, fill=True), True)
        wires = [offset_wire(outer, hi), offset_wire(outer, lo)]
    result = pipe(wires[0], raw["output"])
    if len(wires) == 1:
        return result
    inner = [pipe(w, raw["output"]) for w in wires[1:]]
    if raw["output"] == "Sheet":
        return _checked(Part.makeCompound([result, *inner]))
    cut = result.cut(inner)
    if len(cut.Solids) != 1 or abs(result.Volume - cut.Volume - sum(i.Volume for i in inner)) > max(
            1e-5, 1e-6 * result.Volume):
        raise ValueError("An inner sweep intersects the outer wall or another opening")
    return _checked(cut.Solids[0], True)
