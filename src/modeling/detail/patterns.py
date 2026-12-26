"""Shared exact feature, body, geometry and recognized-detail patterns."""

from FreeCAD import Vector
import Part

from core.cad_values import center_of_mass, center, bounds
from core.frames import ABS, Frame, add, mul, sub
from core.rigid import compose, mirrored
from core.topology import line_frame, named_axes
from detailing.fields import DEFAULTS as DETAIL
from direct.fields import DEFAULTS as DIRECT
from modeling.fields import DEFAULTS
from modeling.kernel import _boolean, _removed, _solid
from .patterns_layout import OPTIONS, Station, stations, reference_point
from modeling.sections import Inputs, placed

OPERATIONS = (
    "pattern",
    "body_pattern",
    "geometry_pattern",
    "pattern_face",
    "mirror",
    "mirror_face",
)
MIRRORS = ("mirror", "mirror_face")
FEATURES = ("pattern", "mirror")


def _parent(entries, key):
    return entries.get(key, {}).get("args", {}).get("target", "")


def prepare(op, args, entries):
    """Cache only in the private history evaluation arguments, never on disk."""
    args["_pattern"] = {}
    if args.get("layout") == "Reference":
        source = entries.get(args.get("source"), {})
        if source.get("op") not in ("pattern", "body_pattern", "geometry_pattern"):
            raise ValueError("Choose an earlier feature, body or geometry pattern")
        ref = dict(source["args"])
        if ref.get("layout") == "Reference":
            raise ValueError("Choose the original pattern instead of another reference")
        prepare(source["op"], ref, entries)
        args["_pattern"]["source"] = (source["op"], ref)
    if op == "pattern" and args.get("vary", "None") != "None":
        args["_pattern"]["seed"] = entries.get(args.get("target"), {})
    if op not in FEATURES:
        return
    current = args.get("target")
    extra = args.get("targets", [])
    if not isinstance(extra, (tuple, list)) or not all(isinstance(k, str) and k for k in extra):
        raise ValueError("Choose additional features in this feature history")
    if op == "pattern" and not args.get("base"):
        if not args.get("whole_seed"):
            args["base"] = _parent(entries, current)
        if not args.get("base"):
            if extra:
                raise ValueError("Choose Pattern Body to repeat several independent solids")
            args["_pattern"]["whole"] = True
    args["_pattern"]["holes"] = {
        k for k in [current, *extra] if entries.get(k, {}).get("op") in ("hole", "threaded_hole")
    }
    if not extra:
        return
    if not args.get("base") or args["base"] != _parent(entries, current):
        raise ValueError("Use the input body of the final feature as Before cut when grouping")
    if len(set([*extra, current])) != len(extra) + 1:
        raise ValueError("Select each feature only once")
    ancestry = []
    cursor = _parent(entries, current)
    while cursor and cursor not in ancestry:
        ancestry.append(cursor)
        cursor = _parent(entries, cursor)
    if any(k not in ancestry or not _parent(entries, k) for k in extra):
        raise ValueError("Select earlier changes on the same body as the final feature")
    args["_pattern"]["earlier"] = [
        (_parent(entries, k), k) for k in reversed(ancestry) if k in extra
    ]


def _raw(op, args):
    defaults = DEFAULTS.get(op) or DETAIL.get(op) or DIRECT[op]
    return {**OPTIONS, **defaults, **args}


def _seeds(op, raw, shapes):
    ids = list(raw.get("targets", []))
    if op != "geometry_pattern":
        ids.insert(0, raw["target"])
    if not ids or len(ids) > 100 or len(set(ids)) != len(ids):
        raise ValueError("Choose up to 100 distinct seed objects")
    if any(k not in shapes for k in ids):
        raise ValueError("Choose existing seed geometry")
    return ids


def _pivot(items):
    shape = items[0] if len(items) == 1 else Part.makeCompound(items)
    if shape.ShapeType not in ("Solid", "Face"):
        return tuple(center(bounds(shape)))
    return tuple(center_of_mass(shape))


def _changes(raw, shapes):
    earlier = raw.get("_pattern", {}).get("earlier", [])
    if raw.get("targets") and not earlier:
        raise ValueError("Choose earlier features on this body")
    changes = []
    for before, after in [*earlier, (raw["base"], raw["target"])]:
        if before not in shapes or after not in shapes or before == after:
            raise ValueError("Select distinct solid inputs before and after the feature")
        a, b = shapes[before], shapes[after]
        if a.Volume > b.Volume:
            changes.append(
                ("Subtract", _removed(a, b), after in raw.get("_pattern", {}).get("holes", set()))
            )
        else:
            changes.append(("Unite", _removed(b, a), False))
    return changes


def _moves(op, raw, v, frames, shapes, items):
    if op in MIRRORS:
        plane = frames.get(raw["plane"])
        if plane is None:
            raise ValueError("Choose the mirror plane")
        return [Station(1, 1, ABS), Station(2, 2, plane)]
    if raw["layout"] == "Reference":
        source = raw["_pattern"].get("source")
        if not source or raw.get("source") not in shapes:
            raise ValueError("Select an earlier reference pattern")
        mode, data = source
        parent = _raw(mode, data)
        if mode == "pattern" and not data["_pattern"].get("whole"):
            seeds = [item for _, item, _ in _changes(parent, shapes)]
        else:
            seeds = [shapes[k] for k in _seeds(mode, parent, shapes)]
        raw["_pattern"]["reference"] = stations(
            Inputs(parent, v.q), frames, shapes, _pivot(seeds))
    return stations(v, frames, shapes, _pivot(items))


def _variance(op, v, moves, frames, shapes):
    """Increment by original station number. An explicit value takes precedence."""
    raw = v.raw
    mode = raw.get("vary", "None")
    edits = raw.get("variances", [])
    if mode == "None":
        if edits:
            raise ValueError("Choose a quantity to vary")
        return {}
    if mode == "Scale" and (op in ("geometry_pattern", "body_pattern")
                            or raw.get("_pattern", {}).get("whole")):
        base = 1.
        dim = None
    elif mode in ("Diameter", "Depth") and op == "pattern":
        rec = raw["_pattern"].get("seed", {})
        if rec.get("op") != "hole" or raw.get("targets"):
            raise ValueError("Use one Hole feature to vary its diameter or depth")
        hole = dict(rec["args"])
        if mode == "Depth" and hole.get("through", True):
            raise ValueError("Choose a blind hole to vary its depth")
        if hole.get("source") or hole.get("source_points"):
            raise ValueError("Use a directly located hole for variance")
        dim = "length"
        base = Inputs(hole, v.q).positive(mode.lower())
    else:
        raise ValueError("Choose a supported pattern variance")
    increment = v.q.read(raw.get("increment", 0), dim)
    numbers = {m.number for m in moves[1:]}
    values = {}
    for row in edits:
        if not isinstance(row, (list, tuple)) or len(row) != 2:
            raise ValueError("Enter the instance and its new value on each variance row")
        number = v.q.read(row[0], None)
        if number not in numbers or number in values:
            raise ValueError("Set one variance per active copy")
        values[number] = v.q.read(row[1], dim)
    result = {}
    for number in sorted(numbers):
        val = values.get(number, base + (number - 1) * increment)
        if val <= 1e-7:
            raise ValueError(f"Instance {number} needs a positive {mode.lower()}")
        if mode == "Scale":
            result[number] = val
        else:
            from core.feature_inputs import resolve_hole
            from machining.kernel import build as machine
            args = dict(hole, **{mode.lower(): f"{val:.16g} mm"})
            resolve_hole(args, frames)
            before = shapes[raw["base"]]
            result[number] = _removed(before, machine("hole", args, v.q, frames, shapes))
    return result


def _apply(op, move, item):
    if op in MIRRORS:
        return item.mirror(Vector(*move.frame.o), Vector(*move.frame.z))
    return placed(item.copy(), move.frame)


def _details(raw, shapes):
    from direct.reuse import capture
    from direct.seeds import resolve
    from direct.kernel import _solid as closed

    solid = closed(shapes[raw["target"]].copy())
    refs = raw["face"]
    if isinstance(refs, str):
        refs = [refs]
    if not isinstance(refs, (tuple, list)) or not refs:
        raise ValueError("Select a complete bore, boss or slot wall")
    faces = [resolve(solid, k) for k in refs]
    return solid, faces, capture(solid, faces)


def build(op, args, q, frames, shapes):
    if op=="pattern_face" and args.get("layout")=="Mirror":
        op="mirror_face"
    raw = _raw(op, args)
    memo = raw.get("_pattern", {})
    v = Inputs(raw, q)
    ids = _seeds(op, raw, shapes)
    target = shapes[ids[0]]
    face_op = op in ("pattern_face", "mirror_face")
    feature = (op == "pattern" and not memo.get("whole")) or (op == "mirror" and raw["base"])
    if face_op:
        target, faces, details = _details(raw, shapes)
        items = [d.tool for d in details]
        memo["walls"] = [line_frame(f.Surface) for f in faces]
    elif feature:
        changes = _changes(raw, shapes)
        items = [item for _, item, _ in changes]
    else:
        items = [shapes[k] for k in ids]
        if op == "body_pattern" or memo.get("whole"):
            for item in items:
                _solid(item, "Body")
    moves = _moves(op, raw, v, frames, shapes, items)
    memo["placements"] = moves
    variants = _variance(op, v, moves, frames, shapes)
    if variants and not feature:
        memo["scales"] = variants
        memo["pivot"] = reference_point(v, frames, _pivot(items))
    if op == "mirror" and not feature:
        if len(items) != 1:
            raise ValueError("Set Before cut when mirroring multiple features")
        result = _apply(op, moves[1], target)
    elif feature or face_op:
        from direct.reuse import attach

        if face_op and len(items) * (len(moves) - 1) > 512:
            raise ValueError("Use 512 or fewer detail placements")
        if len(items) * (len(moves) - 1) > 1000:
            raise ValueError("Use 1000 or fewer feature placements")
        result = target
        for move in moves[1:]:
            try:
                if face_op:
                    for detail in details:
                        result = attach(result, detail, _apply(op, move, detail.tool))
                else:
                    for mode, tool, hole in changes:
                        tool = variants.get(move.number, tool)
                        before = result.Volume if hole else 0
                        result = _boolean(result, _apply(op, move, tool), mode)
                        if hole and abs(before - result.Volume - tool.Volume) > max(
                            1e-6, tool.Volume * 1e-7
                        ):
                            raise ValueError(
                                "A repeated bore misses material or intersects another opening"
                            )
            except ValueError as exc:
                raise ValueError(f"Instance {move.number} · {exc}") from exc
        result.check(True)
    else:
        if len(moves) * len(items) > 4000:
            raise ValueError("Use up to 4000 individual geometry items")
        def instance(move, item):
            if move.number in variants:
                item = item.copy().scale(variants[move.number], Vector(*memo["pivot"]))
            return _apply(op, move, item)
        result = Part.makeCompound([instance(move, shape) for move in moves for shape in items])
    if result.isNull() or not result.isValid():
        raise ValueError("Check the pattern placements and input geometry")
    return result


def _name(i):
    return "Axis" if i == 1 else f"Axis{i}"


def anchors(built, fid, op, args, q, shape):
    """Persistent names reserve slots for suppressed cells and every row of a grid."""
    memo = args["_pattern"]
    if op=="pattern_face" and args.get("layout")=="Mirror":
        op="mirror_face"
    raw = _raw(op, args)
    if "walls" in memo:
        seeds = [(0, i, axis) for i, axis in enumerate(memo["walls"], 1)]
    else:
        seeds = []
        wires = []
        for group, owner in enumerate(_seeds(op, raw, built.shapes)):
            for key, frame in named_axes(built, owner):
                suffix = key.partition(".")[2][4:]
                seeds.append((group, int(suffix or "1"), frame))
            if owner in built.decorations:
                # Symbolic thread wires follow each occurrence of their feature
                # but stay outside the material B-rep and STEP geometry.
                wire = built.decorations[owner]
                if op != "mirror" or raw.get("base"):
                    wires.append(wire.copy())
                wires.extend(_apply(op, m, wire) for m in memo["placements"][1:])
        if wires:
            built.decorations[fid] = Part.makeCompound(wires)
    for move in memo["placements"]:
        if op in MIRRORS and move.number == 1:
            continue
        for group, idx, seed in seeds:
            if op in MIRRORS:
                axis = mirrored(seed, move.frame)
                number = idx
            else:
                if move.number in memo.get("scales", {}):
                    pivot = memo["pivot"]
                    origin = add(pivot, mul(sub(seed.o, pivot), memo["scales"][move.number]))
                    seed = Frame(origin, seed.x, seed.y, seed.z)
                axis = compose(move.frame, seed)
                number = (idx - 1) * 1_000_000 + move.identity
                if move.identity >= 1_000_000:
                    number = int(f"98{idx:06d}0{move.identity}")
            if group:
                number = int(f"99{group:03d}0{number}")
            key = fid + "." + _name(number)
            if key in built.anchors:
                raise ValueError("Ambiguous pattern axis identity")
            built.anchors[key] = axis
