"""Carry exact cylindrical selections through local dimensions in a regeneration.

Each tracked output retains the defining input and an analytically predicted
cylindrical support. Only the resolved geometric selection goes into the file.
"""

from math import degrees
import json
from modeling.sections import Inputs
from . import face_rules
from .driving import OPERATIONS as DIMENSIONS, span
from .face_edit import _delta, _turn
from .fields import DEFAULTS
from .planes import datum
from .seeds import _encode, _same, key, resolve

TRACKED = (*DIMENSIONS, "resize_hole", "move_face", "pull_face", "offset_region")


def round_wall(seed):
    return isinstance(seed, str) and seed.startswith(("Bore ", "Outer "))


def _resolve_origin(support, lookup):
    for origin, current in lookup.items():
        if current == support:
            return origin
    return None


def reconnect(op, fid, args, record, built, old):
    """Apply an existing reference only if the caller did not explicitly change it."""
    if old is None or fid not in old.signatures or old.signatures[fid][0] != op:
        return
    if args.get("face_rule", "Selected") != "Selected":
        return
    prior = json.loads(old.signatures[fid][1])
    for name in ("face", "face2", "companions"):
        if name not in args or args[name] != prior.get(name):
            continue
        base = args.get("base") if name == "face2" else ""
        owner = base or args.get("target")
        previous = prior.get("base") if name == "face2" else ""
        if not owner or owner != (previous or prior.get("target")):
            continue
        was = old.dimension_walls.get(owner)
        if not was or old.versions.get(owner) is built.versions.get(owner):
            continue
        current = built.dimension_walls.get(owner, {})

        def remap(seed):
            if not round_wall(seed):
                return seed
            origin = _resolve_origin(seed, was)
            if origin is None:
                # Serializations can differ slightly while describing the same wall.
                kind, *parts = seed.split()
                descriptor = (kind, tuple(map(float, parts)))
                candidates = []
                for token, data in was.items():
                    label, *vals = data.split()
                    if _same(descriptor, (label, tuple(map(float, vals)))):
                        candidates.append(token)
                if len(candidates) != 1:
                    return seed
                origin = candidates[0]
            if origin not in current:
                raise ValueError(
                    "The driving dimension lost a selected cylinder. Reselect the face."
                )
            return current[origin]

        raw = args[name]
        mapped = [remap(v) for v in raw] if isinstance(raw, (tuple, list)) else remap(raw)
        if mapped != raw:
            args[name] = record[name] = mapped


def _changed(op, args, q, built):
    raw = {**face_rules.EXTRAS, **DEFAULTS[op], **args}
    vals = Inputs(raw, q)
    body = built.shapes[raw["target"]]
    frames = built.frames
    primary = face_rules.seeds(raw)
    seeds = primary + list(raw.get("companions", [])) + raw.get("linked_faces", {}).get("faces", [])
    if not any(round_wall(seed) for seed in seeds):
        return {}
    changes = {}
    first = resolve(body, primary[0])
    if op == "linear_dimension":
        ref = resolve(built.shapes[raw.get("base") or raw["target"]], raw["face2"])
        s = span(first, ref, vals, frames)
        travel = s.direction * (vals.positive("distance") - s.distance)
    mode = {"pull_face": "Along axis", "offset_region": "Normal"}.get(op, raw["motion"])
    for i, seed in enumerate(seeds):
        if not round_wall(seed):
            continue
        f = resolve(body, seed)
        before = key(f)
        shape, nums = before
        if op == "linear_dimension":
            expected = key(f.translated(travel))
        elif op in ("resize_hole", "radial_dimension") or mode == "Normal":
            if op in ("resize_hole", "radial_dimension"):
                diameter = op == "resize_hole" or raw.get("size_type") == "Diameter"
                r = vals.positive("diameter") / 2 if diameter else vals.positive("radius")
            else:
                r = nums[0] + vals.number("distance") * (-1 if vals.flag("reverse") else 1) * (
                    -1 if shape == "Bore" else 1
                )
            expected = shape, (r, *nums[1:])
        else:
            mirror = (
                datum(frames, vals, "end_plane")
                if raw["face_rule"] == "Mirror" and i >= len(primary)
                else None
            )
            if mode == "Rotate":
                pivot, axis, angle = _turn(first, vals, frames)
                if mirror:
                    from FreeCAD import Vector

                    pivot = Vector(*mirror.reflect(tuple(pivot)))
                    axis = face_rules.reflected(axis, mirror)
                    angle = -angle
                expected = key(f.rotated(pivot, axis, degrees(angle)))
            else:
                delta = _delta(first, vals, frames, mode)
                expected = key(
                    f.translated(face_rules.reflected(delta, mirror) if mirror else delta)
                )
        changes[_encode(before)] = expected
    return changes


def remember(built, old, op, fid, args, q, shape, reuse):
    if reuse:
        if fid in old.dimension_walls:
            built.dimension_walls[fid] = old.dimension_walls[fid]
        return
    owner = args.get("target")
    inherited = built.dimension_walls.get(owner, {})
    changed = _changed(op, args, q, built)
    if not (inherited or changed):
        return
    # There is no closest-face fallback. If two walls share a support,
    # neither can stand in for an unambiguous parent selection.
    previous = {v: k for k, v in inherited.items()}
    stationary = {v for v in previous if v not in changed}
    actual = [key(f) for f in shape.Faces]
    found = {}
    for old_seed, expected in changed.items():
        matched = [pair for pair in actual if _same(pair, expected)]
        if len(matched) == 1:
            found[previous.get(old_seed, (owner, old_seed))] = _encode(matched[0])
    for ident in stationary:
        label, *vals = ident.split()
        matched = [pair for pair in actual if _same((label, tuple(map(float, vals))), pair)]
        if len(matched) == 1:
            found[previous[ident]] = _encode(matched[0])
    if found:
        built.dimension_walls[fid] = found
