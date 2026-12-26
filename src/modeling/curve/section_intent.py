"""Section selection on exact part geometry, with replayable feature references.

A selection row stores owner slots into [section, *sections]. This keeps every
dependency visible to ordinary history, package remapping and shared edits.
Edge numbers are transient. Only support tokens, geometric witnesses and
normalized pick stations are retained. No tessellation or UI state is read.
"""

from dataclasses import dataclass
from math import degrees, isfinite

import Part

from core.selection_rules import resolve
from modeling.extents.limits_edges import edge_names, section_token
from modeling.sections import TOL
from .path_selection import DEFAULT_TANGENT_ANGLE, ordered_picks, tangent_limit
from .section_intersections import Boundary, Intersections, fraction


RULES = ("Infer", "Single", "Connected", "Tangent", "Feature", "Loop", "Chain", "Group",
         "Face edges", "Outer edges of faces", "Perimeter", "Sheet edges", "Body edges")
FACE = ("Face edges", "Outer edges of faces", "Perimeter")
GROW = ("Connected", "Tangent")
PATH = (*GROW, "Chain")
MAX_EDGES = 512
FLAGS = ("reverse", "within_feature", "boundary_only", "follow_fillet", "stop_at_intersection")


@dataclass(frozen=True, slots=True)
class SectionIntent:
    picks: tuple[tuple[str, bool], ...]
    shape: Part.Shape
    args: dict

    @property
    def members(self):
        return tuple(item for item, _ in self.picks)


def _shape(shapes, owner):
    if not isinstance(owner, str) or not owner or owner not in shapes:
        raise ValueError("Choose an earlier source in the Work Part")
    shape = shapes[owner]
    if not shape.Edges:
        raise ValueError("Choose a source with curve geometry")
    return shape


def _item(shapes, selection):
    if not isinstance(selection, str):
        raise ValueError("Pick a section curve or edge")
    owner, _, name = selection.partition(":")
    shape = _shape(shapes, owner)
    if not name and not shape.Faces and len(shape.Edges) == 1:
        name = "Edge1"
    return owner, shape, name


def _token(shape, name):
    if not name:
        raise ValueError("Choose an individual edge or use Feature Curves")
    resolve(shape, "Single", name)
    return section_token(shape, name)


def _name(shape, token):
    if not isinstance(token, str) or not token:
        raise ValueError("A section seed needs an edge witness")
    try:
        return next(edge_names(shape, [token]))
    except (TypeError, IndexError, KeyError, AttributeError, StopIteration) as exc:
        raise ValueError("Reselect a missing section edge") from exc


def _whole(shape):
    if shape.Faces:
        raise ValueError("Feature Curves requires a sketch or a curve feature")
    if not shape.Edges or any(e.Degenerated or e.Length <= TOL for e in shape.Edges):
        raise ValueError("Choose a feature producing usable curves")
    return tuple(f"Edge{i}" for i in range(1, len(shape.Edges) + 1))


def _loop(shape, name, reverse):
    """Orient a closed path from the picked edge, including a two-edge loop."""
    seed = shape.getElement(name)
    wire = next((w for w in shape.Wires if any(e.isSame(seed) for e in w.Edges)), None)
    if not shape.Faces and not (wire and wire.isClosed()):
        # A sketch can contain independent exact lines or arcs with coincident
        # endpoints. Restrict the search to this sketch and prove closure.
        pairs, edges, _ = _ordered({"p": shape}, "p", name, "Connected", ("p",),
                                   {"reverse": reverse, "within_feature": True}, 0, "", None)
        if (edges[0].firstVertex(True).Point - edges[-1].lastVertex(True).Point).Length > TOL:
            raise ValueError("Choose a single closed loop")
        return tuple(uid.partition(":")[2] for uid, _ in pairs), edges
    names = resolve(shape, "Loop", name, reverse=reverse).edges
    edges = list(wire.OrderedEdges) if wire else [seed]
    if reverse:
        edges = [edge.reversed() for edge in reversed(edges)]
    start = next(i for i, edge in enumerate(edges) if edge.isSame(seed))
    edges = edges[start:] + edges[:start]
    if len(names) != len(edges) or (wire and not wire.isClosed()):
        raise ValueError("Choose a single closed wire")
    return names, edges


def _scope(shapes, owner, visible, *, bodies=False):
    return tuple(dict.fromkeys((owner, *(key for key in visible if key in shapes
                                         and shapes[key].Edges and (bodies or not shapes[key].Faces)))))


def _ordered(shapes, owner, name, rule, scope, flags, angle, end, position):
    stops = Intersections(shapes, scope, position) if position is not None else None
    path = ordered_picks(
        shapes, f"{owner}:{name}", rule, visible=scope, end=end, stops=stops,
        tangent_angle=angle if rule == "Tangent" else DEFAULT_TANGENT_ANGLE,
        **{k: v for k, v in flags.items() if k != "stop_at_intersection"},
    )
    pairs, edges = [], []
    for uid, backwards in path:
        source, shape, detail = _item(shapes, uid)
        edge = shape.getElement(detail)
        pieces = stops.trim(uid, edge) if stops else [edge.copy()]
        if backwards:
            pieces = [part.reversed() for part in reversed(pieces)]
        edges.extend(pieces)
        pairs.append((f"{source}:{detail}", backwards))
    if len(edges) > MAX_EDGES:
        raise ValueError("Choose at most 512 section edges")
    for left, right in zip(edges, edges[1:]):
        if (left.lastVertex(True).Point - right.firstVertex(True).Point).Length > TOL:
            raise ValueError("The chain contains a gap. Reselect connected edges")
    return pairs, edges, stops.boundaries if stops else ()


def _options(rule, flags, end):
    if rule not in RULES:
        raise ValueError("Choose a supported section rule")
    if any(type(v) is not bool for v in flags.values()):
        raise ValueError("Use true or false for section options")
    if rule not in GROW and any(flags.get(k) for k in FLAGS if k != "reverse"):
        raise ValueError("The selected modifiers require Connected Curves or Tangent Curves")
    if end and rule not in PATH:
        raise ValueError("Choose a path rule to specify the end curve")
    if rule == "Chain" and not end:
        raise ValueError("Choose the final edge of the chain")
    if flags.get("reverse") and rule != "Loop" and rule not in PATH:
        raise ValueError("Reverse requires a loop or chain")
    if flags.get("stop_at_intersection") and end:
        raise ValueError("Choose either Chain Between or Stop at Intersection")


def _evaluate(shapes, row, scope, angle):
    """Both the first pick and every rebuild pass through this exact resolver."""
    owner = scope[0]
    shape = _shape(shapes, owner)
    rule = row["rule"]
    end = ""
    if "end" in row:
        target = scope[_slot(row.get("end_owner"), len(scope))]
        end = target + ":" + _name(_shape(shapes, target), row["end"])
    flags = {k: row[k] for k in FLAGS if k in row}
    _options(rule, flags, end)
    pairs, edges, guards = [], [], ()
    if rule in PATH:
        name = _name(shape, row["seed"])
        position = row.get("station")
        if flags.get("stop_at_intersection"):
            if type(position) not in (float, int) or not isfinite(position) or not 0 <= position <= 1:
                raise ValueError("Choose a valid intersection span")
        elif position is not None:
            raise ValueError("A pick station requires Stop at Intersection")
        pairs, edges, guards = _ordered(shapes, owner, name, rule, scope, flags, angle, end, position)
    elif rule == "Loop":
        names, edges = _loop(shape, _name(shape, row["seed"]), flags.get("reverse", False))
        pairs = [(f"{owner}:{name}", shape.getElement(name).Orientation != edge.Orientation)
                 for name, edge in zip(names, edges)]
    else:
        sources = scope if rule == "Group" else (owner,)
        for source in sources:
            target = _shape(shapes, source)
            if rule in ("Feature", "Group"):
                names = _whole(target)
            elif rule in FACE:
                names = tuple(_name(target, token) for token in row["boundary"])
            else:
                name = _name(target, row["seed"])
                mode = "Body edges" if rule == "Sheet edges" else rule
                names = resolve(target, mode, name, reverse=flags.get("reverse", False)).edges
                if rule == "Sheet edges":
                    from .path_selection import _boundary

                    names = _boundary(target, names, name)
            for name in names:
                pairs.append((f"{source}:{name}", False))
                edges.append(target.getElement(name))
    if not 1 <= len(edges) <= MAX_EDGES or len(set(k for k, _ in pairs)) != len(pairs):
        raise ValueError("Choose between one and 512 distinct section edges")
    return tuple(pairs), Part.makeCompound(edges), guards


def resolve_intent(shapes, selection, rule, *, visible=(), group=(), end="", reverse=False,
                   tangent_angle=0.5, within_feature=False, boundary_only=False,
                   follow_fillet=False, stop_at_intersection=False, pick=None):
    """Select in current part coordinates. Angle is in degrees, pick is XYZ in mm."""
    owner, shape, name = _item(shapes, selection)
    flags = dict(reverse=reverse, within_feature=within_feature, boundary_only=boundary_only,
                 follow_fillet=follow_fillet, stop_at_intersection=stop_at_intersection)
    _options(rule, flags, end)
    tangent_limit(tangent_angle)
    if rule == "Infer":
        rule = "Single" if shape.Faces else "Feature"
    row = {"rule": rule, **{k: v for k, v in flags.items() if v}}
    scope = (owner,)
    if rule == "Group":
        group = tuple(group)
        if owner not in group or len(set(group)) != len(group):
            raise ValueError("Pick a curve or sketch in a feature group")
        scope = tuple(dict.fromkeys((owner, *group)))
    elif rule in FACE:
        names = resolve(shape, rule, name).edges
        row["boundary"] = [_token(shape, sub) for sub in names]
    elif rule != "Feature":
        row["seed"] = _token(shape, name)
    if rule in PATH:
        if stop_at_intersection or not (shape.Faces or within_feature):
            scope = _scope(shapes, owner, visible, bodies=stop_at_intersection)
        if end:
            other, target, sub = _item(shapes, end)
            if other not in scope:
                raise ValueError("Pick the end on a visible eligible source")
            row.update(end_owner=scope.index(other), end=_token(target, sub))
        if stop_at_intersection:
            row["station"] = fraction(shape.getElement(name), pick)
    pairs, result, guards = _evaluate(shapes, row, scope, tangent_angle)
    # Keep the relevant owners only. New visible neighbors must not become parents.
    touched = {item.partition(":")[0] for item, _ in pairs}
    touched.update(ref.source for side in guards for ref in side)
    required = [key for key in scope if key in touched]
    if len(required) > 101:
        raise ValueError("Choose up to 101 section sources")
    if "end" in row:
        row["end_owner"] = required.index(other)
    if stop_at_intersection:
        row["stops"] = _stop_owners(required, guards)
        row["stop_edges"] = [
            sorted([required.index(ref.source), _token(shapes[ref.source], ref.edge),
                    ref.crossing, ref.count] for ref in side)
            for side in guards
        ]
    row["owners"] = list(range(len(required)))
    args = dict(section=owner, section_intents=[row])
    if len(required) > 1:
        args["sections"] = required[1:]
    if any(shapes[key].Faces for key in required) or stop_at_intersection:
        args["keep_inputs"] = True
    if rule == "Tangent":
        args["angle"] = f"{tangent_angle:.17g} deg"
    return SectionIntent(pairs, result, args)


def _slot(value, size):
    if type(value) is not int or not 0 <= value < size:
        raise ValueError("Invalid section source reference")
    return value


def _stop_owners(scope, boundaries):
    return [sorted({scope.index(ref.source) for ref in side}) for side in boundaries]


def _same_stops(row, shapes, scope, boundaries):
    """A different edge in the same sketch cannot take over a saved cut."""
    refs = row.get("stops")
    if (not isinstance(refs, (list, tuple)) or len(refs) != 2
            or any(not isinstance(side, (list, tuple)) for side in refs)
            or [[_slot(i, len(scope)) for i in side] for side in refs]
            != _stop_owners(scope, boundaries)):
        return False
    # The owner's current edge count cannot prove it had only one edge at pick time.
    saved = row.get("stop_edges")
    if not isinstance(saved, (list, tuple)) or len(saved) != 2:
        return False
    for entries, actual in zip(saved, boundaries):
        if not isinstance(entries, (list, tuple)) or len(entries) != len(actual):
            return False
        restored = set()
        for entry in entries:
            if not isinstance(entry, (list, tuple)) or len(entry) != 4:
                return False
            slot, token, crossing, count = entry
            if type(count) is not int or type(crossing) is not int or not 0 <= crossing < count:
                return False
            source = scope[_slot(slot, len(scope))]
            try:
                restored.add(Boundary(source, _name(shapes[source], token), crossing, count))
            except ValueError:
                return False
        if restored != actual:
            return False
    return True


def _row(row, count):
    if not isinstance(row, dict) or row.get("rule") not in RULES[1:]:
        raise ValueError("Invalid section selection rule")
    rule = row["rule"]
    allowed = {"rule", "owners"}
    if rule in FACE:
        keys = row.get("boundary")
        if not isinstance(keys, (list, tuple)) or not 1 <= len(keys) <= MAX_EDGES:
            raise ValueError("Choose a valid face boundary")
        allowed.add("boundary")
    elif rule not in ("Feature", "Group"):
        if not row.get("seed"):
            raise ValueError("A section seed is missing")
        allowed.add("seed")
    if rule in PATH or rule == "Loop":
        allowed.add("reverse")
    if rule in PATH and "end" in row:
        allowed.update(("end", "end_owner"))
    if rule in GROW:
        allowed.update(FLAGS)
    if row.get("stop_at_intersection"):
        allowed.update(("station", "stops", "stop_edges"))
    if set(row) - allowed:
        raise ValueError("Unexpected section selection settings")
    ids = row.get("owners")
    if (not isinstance(ids, (list, tuple)) or not 1 <= len(ids) <= count
            or (rule not in (*PATH, "Group") and len(ids) != 1)):
        raise ValueError("Choose the sources for the section rule")
    slots = [_slot(i, count) for i in ids]
    if len(set(slots)) != len(slots):
        raise ValueError("Choose each section source only once")
    return slots


def split_intents(args):
    """Return one independent argument set per batch plus any supplemental curves."""
    parts = args.get("sections", [])
    rows = args.get("section_intents")
    if (args.get("section_keys") or args.get("section_rule")
            or not isinstance(parts, (list, tuple)) or len(parts) > 100
            or not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= MAX_EDGES):
        raise ValueError("Use either a section intent list or legacy section seeds")
    owners = [args.get("section"), *parts]
    if not all(isinstance(k, str) and k for k in owners) or len(set(owners)) != len(owners):
        raise ValueError("Choose distinct section owners")
    used, selections = set(), []
    additional = 0
    for index, row in enumerate(rows):
        if index == 0 and isinstance(row, dict):
            row = row.copy()
            additional = row.pop("additional", 0)
            if type(additional) is not int or not 0 <= additional <= 100:
                raise ValueError("Invalid additional curve count")
        slots = _row(row, len(owners))
        used.update(slots)
        local = {**row, "owners": list(range(len(slots)))}
        data = dict(section=owners[slots[0]], section_intents=[local])
        if len(slots) > 1:
            data["sections"] = [owners[i] for i in slots[1:]]
        selections.append(data)
    if (used != set(range(len(used))) or rows[0]["owners"][0] != 0
            or len(used) + additional != len(owners)):
        raise ValueError("A section source is missing or out of order")
    return tuple(selections), tuple(owners[len(used):])


def combine_intents(selections, *, extras=(), angle=None):
    """Concatenate separate selections, retaining one dependency per owning feature."""
    owners, rows = [], []
    keep = False
    for data in selections:
        local = [data["section"], *data.get("sections", ())]
        for key in local:
            if key not in owners:
                owners.append(key)
        row, = data["section_intents"]
        rows.append({**row, "owners": [owners.index(key) for key in local]})
        keep |= bool(data.get("keep_inputs"))
        if angle is None and row["rule"] == "Tangent":
            angle = data.get("angle", "0.5 deg")
    all_sources = [*owners, *extras]
    if not owners or len(all_sources) > 101 or len(set(all_sources)) != len(all_sources):
        raise ValueError("Choose distinct additional curves and at least one section")
    args = dict(section=owners[0], section_intents=rows)
    # Supplemental whole curves may never silently replace a missing seed owner.
    if len(all_sources) > len(owners):
        rows[0]["additional"] = len(all_sources) - len(owners)
    if len(all_sources) > 1:
        args["sections"] = all_sources[1:]
    if keep:
        args["keep_inputs"] = True
    if angle is not None and any(r["rule"] == "Tangent" for r in rows):
        args["angle"] = angle
    return args


def replay_intent(data, shapes, angle=0.5):
    """Restore the exact shape and current highlighting names for one saved batch."""
    row, = data["section_intents"]
    scope = [data["section"], *data.get("sections", ())]
    pairs, result, guards = _evaluate(shapes, row, scope, angle)
    if row.get("stop_at_intersection") and not _same_stops(row, shapes, scope, guards):
        raise ValueError("An intersection boundary has moved away. Reselect this span")
    return SectionIntent(pairs, result, data)


def retarget_intent(data, shapes, rule, *, visible=(), tangent_angle=0.5, **options):
    """Change direction or growth conditions on an existing seed without repicking."""
    from modeling.curves import parameter

    row, = data["section_intents"]
    sources = [data["section"], *data.get("sections", ())]
    source = sources[0]
    name = _name(shapes[source], row["seed"])
    endpoint = ""
    between = options.pop("chain_between", False)
    if rule == "Chain" or between:
        if not row.get("end"):
            raise ValueError("Select both ends of a chain")
        other = sources[row["end_owner"]]
        endpoint = other + ":" + _name(shapes[other], row["end"])
    point = None
    if options.get("stop_at_intersection"):
        if "station" not in row:
            raise ValueError("Pick a position between intersections")
        edge = shapes[source].getElement(name)
        point = edge.valueAt(parameter(edge, row["station"] * edge.Length))
    return resolve_intent(shapes, source + ":" + name, rule, visible=(*sources, *visible),
                          end=endpoint, tangent_angle=tangent_angle, pick=point, **options)


def section_profile(args, shapes, q):
    """Resolve all selected batches with the same semantics for preview and save."""
    batches, extras = split_intents(args)
    angle = 0.5
    if any(r["rule"] == "Tangent" for r in args["section_intents"]):
        from core.units import Quantities

        angle = degrees((q or Quantities("mm", {})).read(args.get("angle", "0.5 deg"), "angle"))
        tangent_limit(angle)
    bundles, selected = [], set()
    for batch in batches:
        scope = [batch["section"], *batch.get("sections", ())]
        if any(_shape(shapes, owner).Faces for owner in scope) and not args.get("keep_inputs"):
            raise ValueError("Keep all supporting bodies when selecting their edges")
        intent = replay_intent(batch, shapes, angle)
        if selected.intersection(intent.members):
            raise ValueError("Section selections share an edge. Remove the overlapping pick")
        selected.update(intent.members)
        bundles.extend(intent.shape.Edges)
    for owner in extras:
        shape = _shape(shapes, owner)
        _whole(shape)
        bundles.extend(shape.Edges)
    if len(bundles) > MAX_EDGES:
        raise ValueError("Choose up to 512 section edges")
    return Part.makeCompound(bundles)
