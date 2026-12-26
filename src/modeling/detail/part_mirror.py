"""Mirror part geometry or replay a selection of body changes in history order."""

from math import isclose

import Part
from FreeCAD import Vector

from core.cad_values import bounds
from core.frames import Frame, add, dot, mul, sub
from core.rigid import mirrored
from core.topology import line_frame, named_axes, same_line

from modeling.kernel import _solid
from .part_mirror_geometry import datum_supports, geometry, placement
from modeling.sections import Inputs

METHODS = ("Features", "Bodies", "Geometry")
JOINS = ("None", "Unite", "Sew")


def seeds(args):
    extra = args.get("targets", [])
    if not isinstance(extra, (list, tuple)):
        raise ValueError("Select a list of features or bodies")
    keys = [args.get("target"), *extra]
    if args.get("method") == "Geometry":
        keys = ([args["target"], *extra] if args.get("target") else list(extra))
        refs = args.get("point_refs", [])
        if not isinstance(refs, (list, tuple)):
            raise ValueError("Reselect the mirror datum references")
        keys.extend(refs)
        if not keys:
            raise ValueError("Select geometry to mirror")
    if not all(isinstance(k, str) and k for k in keys):
        raise ValueError("Select a feature or body to mirror")
    if len(set(keys)) != len(keys) or len(keys) > 100:
        raise ValueError("Select up to 100 distinct features or bodies")
    return keys


def _slots(args, keys):
    values = args.get("axis_slots", list(range(len(keys))))
    limit = args.get("next_slot", len(keys))
    if (
        not isinstance(values, (list, tuple))
        or len(values) != len(keys)
        or type(limit) is not int
        or not 0 < limit <= 1_000_000
        or any(type(x) is not int or not 0 <= x < limit for x in values)
        or len(set(values)) != len(values)
    ):
        raise ValueError("Invalid mirror axis identities. Reselect the seeds")
    return dict(zip(keys, values)), limit


def bind(args, previous):
    """Retain semantic names on reorder. Never reuse slots of removed seeds."""
    slots, next_slot = _slots(previous, seeds(previous)) if previous else ({}, 0)
    keys = seeds(args)
    for key in keys:
        if key not in slots:
            slots[key] = next_slot
            next_slot += 1
    return dict(args, axis_slots=[slots[k] for k in keys], next_slot=next_slot)


def consumed(args):
    if args["method"] == "Features":
        return [args.get("source") or args["target"]]
    if args.get("join", "None") == "None":
        return []
    return [args["source"]] if args.get("source") else seeds(args)


def parent(record):
    data = record.get("args", {})
    if data.get("boolean") == "New" or data.get("copy") or data.get("keep_original"):
        return ""
    if record.get("op") == "mirror":
        return data.get("source") or (
            data.get("target") if data.get("base") or data.get("method") == "Features" else ""
        )
    return data.get("target", "")


def prepare(op, args, entries, built):
    keys = seeds(args)
    for key in consumed(args):
        if key in built.consumed:
            raise ValueError("Select the current result as Receiving body to preserve later edits")
    for private in ("_helices", "_hand", "_shift", "_point", "_modeled_threads", "_seed_order"):
        args.pop(private, None)
    if args.get("maintain_helix"):
        if args["method"] != "Geometry":
            raise ValueError("Select a complete helix in Geometry")
        whole = [k for k, kind, _ in args["geometry"] if kind == "whole"] if "geometry" in args else keys
        args["_helices"] = {k: entries[k]["args"] for k in whole
                            if entries.get(k, {}).get("op") == "helix"}
        if not args["_helices"]:
            raise ValueError("Select a complete helix to maintain handedness")
    if args["method"] != "Features":
        return
    if args.get("maintain_thread"):
        from machining.holes import bind_source
        if args.get("before_after"):
            raise ValueError("Select the thread feature directly to maintain handedness")
        hand = {}
        for uid in keys:
            op = entries[uid]["op"]
            if op not in ("threaded_hole", "thread"):
                continue
            raw = dict(entries[uid]["args"])
            if raw.get("targets"):
                raise ValueError("Choose a thread on one solid")
            if op == "threaded_hole":
                bind_source(raw, built)
            raw["hand"] = "Right" if raw.get("hand") == "Left" else "Left"
            hand[uid] = (op, raw)
        if not hand:
            raise ValueError("Select a thread feature to maintain handedness")
        args["_hand"] = hand
    if args.get("start_plane"):
        if len(keys) != 1 or entries[keys[0]]["args"].get("plane") != args["start_plane"]:
            raise ValueError("Reuse the placement plane of a single source feature")
    explicit = args.get("before_after", False)
    if type(explicit) is not bool or (explicit and (len(keys) != 1 or not args.get("base"))):
        raise ValueError("Choose one feature and one explicit input solid for Before and after")
    args["_modeled_threads"] = {k for k in keys if entries[k]["op"] in ("threaded_hole", "thread")
                                and entries[k]["args"].get("representation", "Modeled") == "Modeled"}
    order = []
    for uid, record in entries.items():
        if uid not in keys:
            continue
        before = parent(record)
        if uid == keys[0] and args.get("base"):
            if not explicit and before != args["base"]:
                raise ValueError("Before feature must be the selected feature's direct input")
            before = args["base"]
        if not before or before not in built.shapes or before == uid:
            raise ValueError(f"{record['name']} has no input solid. Use Bodies for a new body")
        order.append((before, uid, record["op"] in ("hole", "threaded_hole")))
    if len(order) != len(keys):
        raise ValueError("A selected mirror feature is missing")
    args["_seed_order"] = order


def _reflect(s, plane):
    return s.mirror(Vector(*plane.o), Vector(*plane.z))


def _transferred(shape, plane, args):
    result = _reflect(shape, plane)
    if args.get("_shift"):
        result.translate(Vector(*args["_shift"]))
    return result


def _bodies(shapes, keys, v, plane):
    from modeling.surfaces import _sew

    join = v.raw.get("join", "None")
    if join not in JOINS:
        raise ValueError("Choose an available mirror join method")
    originals = [shapes[k] for k in keys]
    if any(not s.Faces for s in originals):
        raise ValueError("Choose solids or sheets to mirror")
    copies = [_reflect(s, plane) for s in originals]
    receiver = v.raw.get("source")
    if join == "None":
        if receiver:
            raise ValueError("Choose a join to specify a receiving body")
        # Two independent bodies may intentionally share an unsewn boundary.
        # A compound-wide Boolean check mistakes that contact for a self-cut.
        for item in copies:
            item.check(True)
        return copies[0] if len(copies) == 1 else Part.makeCompound(copies)
    inputs = [shapes[receiver]] if receiver else originals
    items = inputs + copies
    if join == "Sew":
        if any(s.Solids or not s.Faces for s in items):
            raise ValueError("Sew requires sheet inputs only")
        tol = v.positive("tolerance") if "tolerance" in v.raw else 1e-6
        return _sew([f for s in items for f in s.Faces], tolerance=tol)
    for s in items:
        if not s.Solids or sum(len(x.Faces) for x in s.Solids) != len(s.Faces):
            raise ValueError("Unite requires only solids")
    result = _solid(items[0].fuse(items[1:]).removeSplitter(), "Unite")
    if len(result.Solids) != 1 or result.Volume <= sum(s.Volume for s in inputs) + 1e-8:
        raise ValueError("Unite requires connected solids and new material across the plane")
    return result


def _one(s):
    if len(s.Solids) != 1 or len(s.Faces) != len(s.Solids[0].Faces):
        raise ValueError("Choose a feature on one continuous solid")
    return _solid(s, "Feature")


def _features(shapes, keys, v, plane, frames):
    args = v.raw
    if args.get("join", "None") != "None":
        raise ValueError("Join applies only to whole bodies")
    order = args.get("_seed_order")
    if not order:
        if not args.get("base") or len(keys) != 1:
            raise ValueError("Supply a single before/after pair or use a document history")
        order = [(args["base"], keys[0], False)]
    receiver = args.get("source") or keys[0]
    result = _one(shapes[receiver])
    allow = v.flag("allow_partial")
    for i, (before, after, hole) in enumerate(order, 1):
        a, b = _one(shapes[before]), _one(shapes[after])
        if after in args.get("_hand", {}):
            # Recut the original input with opposite helicity before reflecting the difference.
            # This also handles multi-center holes without reflecting their layout twice.
            from machining.kernel import build as machine
            op, data = args["_hand"][after]
            if data.get("representation") != "Symbolic":
                b = _one(machine(op, data, v.q, frames, shapes))
        # A single edit can remove AND add material at equal total volume.
        removed, added = a.cut(b), b.cut(a)
        if not removed.Solids and not added.Solids:
            raise ValueError(f"Seed {i} does not change material")
        tolerance = 1e-5 if after in args.get("_modeled_threads", ()) else 1e-7
        if not isclose(
            b.Volume - a.Volume, added.Volume - removed.Volume, abs_tol=1e-6, rel_tol=tolerance
        ):
            raise ValueError(f"Seed {i} has inconsistent solid differences")
        for change, subtract in ((removed, True), (added, False)):
            if not change.Solids:
                continue
            if args.get("reference_point") and "_point" not in args:
                args["_point"] = tuple(bounds(change).Center)
            tool = _transferred(_solid(change, "Feature change"), plane, args)
            original = result
            old = result.Volume
            new = result.cut(tool) if subtract else result.fuse(tool)
            result = _one(new.removeSplitter())
            delta = (old - result.Volume) if subtract else (result.Volume - old)
            if delta <= 1e-8:
                raise ValueError(f"Seed {i} misses material or coincides with existing geometry")
            if (hole or not allow) and not isclose(delta, tool.Volume, rel_tol=1e-7, abs_tol=1e-7):
                # OCC integrates trimmed helical faces numerically. For small residuals,
                # verify the missing material directly before accepting the operation.
                if after in args.get("_modeled_threads", ()) and isclose(
                    delta, tool.Volume, rel_tol=1e-5, abs_tol=1e-7
                ):
                    omitted = tool.cut(original) if subtract else tool.common(original)
                    if not omitted.Solids:
                        continue
                raise ValueError(f"Seed {i} would transfer only part of the selected material")
    return result


def _reuse(args, plane, frames):
    # Return the reflected placement to its original parent plane along its normal.
    support = frames[args["start_plane"]]
    n = support.z
    reflected = sub(n, mul(plane.z, 2 * dot(n, plane.z)))
    if abs(dot(n, reflected)) < 1 - 1e-9:
        raise ValueError("Reuse requires parallel original and reflected supports")
    args["_shift"] = mul(n, dot(n, sub(support.o, plane.reflect(support.o))))


def build(op, args, q, frames, shapes):
    keys = seeds(args)
    _slots(args, keys)
    method = args.get("method")
    if method not in METHODS:
        raise ValueError("Choose Features, Bodies or Geometry")
    if method != "Features" and args.get("base"):
        raise ValueError("Before feature applies only to Features")
    v = Inputs(args, q)
    for option in ("copy_threads", "maintain_thread", "maintain_helix", "reference_point"):
        v.flag(option)
    if args.get("associative") is False or args.get("separate"):
        raise ValueError("Use the mirror creation panel for independent or separate results")
    plane = placement(v, frames)
    try:
        if method == "Geometry":
            result = geometry(shapes, keys, v, plane, frames)
        elif method == "Features":
            if args.get("start_plane"):
                _reuse(args, plane, frames)
            if args.get("position"):
                args["_point"] = frames[args["position"]].o
            result = _features(shapes, keys, v, plane, frames)
        else:
            result = _bodies(shapes, keys, v, plane)
    except KeyError as exc:
        raise ValueError("Reselect the missing mirror input") from exc
    if result.isNull() or not result.isValid() or any(s.Volume <= 0 for s in result.Solids):
        raise ValueError("The mirrored geometry is invalid")
    if method == "Features" or args.get("join", "None") != "None":
        result.check(True)
    return result


def anchors(built, fid, op, args, q, shape):
    """Keep existing Guide .Axis convention and stable group member slots."""
    plane = placement(Inputs(args, q), built.frames)
    keys = seeds(args)
    slots, _ = _slots(args, keys)
    wires = []
    if args.get("plane_method", "Existing") != "Existing":
        built.anchors[fid + ".MirrorPlane"] = plane
    if args["method"] == "Geometry":
        keys = datum_supports(built, fid, args, plane, slots, wires)
    if "_point" in args:
        pos = add(plane.reflect(args["_point"]), args.get("_shift", (0, 0, 0)))
        built.anchors[fid + ".Point1"] = Frame(pos)
    holes = {uid for _, uid, hole in args.get("_seed_order", ()) if hole}
    axes = (
        [
            line_frame(f.Surface)
            for f in shape.Faces
            if isinstance(f.Surface, (Part.Cylinder, Part.Cone))
        ]
        if holes
        else []
    )
    for uid in keys:
        slot = slots[uid]
        for key, frame in list(named_axes(built, uid)):
            n = key.partition(".")[2][4:] or "1"
            if slot:
                n = f"99{slot:03d}0{n}"
            name = fid + ".Axis" + ("" if n == "1" else n)
            if name in built.anchors:
                raise ValueError("Ambiguous mirrored axis identity")
            value = mirrored(frame, plane)
            if args.get("_shift"):
                value = Frame(add(value.o, args["_shift"]), value.x, value.y, value.z)
            if uid in holes and not any(same_line(value, axis) for axis in axes):
                raise ValueError(
                    "A later seed removed the mirrored hole. Check the selected features"
                )
            built.anchors[name] = value
        if uid in built.decorations and args.get("copy_threads", True):
            wire = built.decorations[uid]
            if uid in args.get("_hand", {}):
                from machining.kernel import symbolic_curve
                op, data = args["_hand"][uid]
                wire = symbolic_curve(op, data, q, built.frames, built.shapes)
            wires.append(_transferred(wire, plane, args))
    for uid in set(consumed(args)) | (set(keys) if args["method"] == "Features" else set()):
        if uid in built.decorations and uid in built.consumed:
            wires.append(built.decorations[uid].copy())
    if wires:
        built.decorations[fid] = Part.makeCompound(wires)
