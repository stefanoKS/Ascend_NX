"""Reusable component arrays in the frame of the owning assembly.

The persistent slots identify occurrences. The presentation numbers identify
stations in the *current* layout. They can change independently.
"""

from dataclasses import dataclass
from functools import lru_cache

from core.design import index
from core.frames import ABS
from core.rigid import compose, inverse, mirrored, relative, unpack
from core.topology import named_axes
from modeling.detail.patterns_layout import OPTIONS, PART_LAYOUTS, stations
from modeling.sections import Inputs

LAYOUTS = (*PART_LAYOUTS, "Reference", "Mirror")
DEFAULTS = {
    **{
        k: v
        for k, v in OPTIONS.items()
        if k not in ("layout", "count", "pitch", "angle", "axis", "skip")
    },
    "carrier": [],
    "feature": "",
    "origin": "",
    "mount": True,
    "local": "ABS.Z",
    "reverse_axis": False,
    "height": 0,
    "twist": 0,
    "plane": "ABS.YZ",
    "taper": 0,
}


def copy_formulas(record, visit):
    """Keep station keys and layout names literal when project parameters are renamed."""
    copied = dict(record)
    for field in ("count", "spacing", "retired"):
        copied[field] = visit(record[field])
    if record.get("layout"):
        opts = dict(record["options"])
        for field in (
            "height",
            "twist",
            "overrides",
            "span",
            "sweep_angle",
            "count2",
            "pitch2",
            "taper",
            "per_side",
            "radial_pitch",
            "rise",
        ):
            if field in opts:
                opts[field] = visit(opts[field])
        copied["options"] = opts
        copied["edits"] = [[key, *visit(row)] for key, *row in record["edits"]]
    return copied


def rekey_target(design, cid, mapping):
    """Detach just those reference paths which traverse the occurrence made unique."""
    for part in design.values():
        for rule in part.get("patterns", []):
            if rule.get("layout") != "Reference":
                continue
            opts = rule["options"]
            if cid in opts["carrier"]:
                opts["carrier"] = [mapping.get(k, k) for k in opts["carrier"]]
                opts["feature"] = mapping.get(opts["feature"], opts["feature"])
            if cid == rule["seed"]:
                uid, sep, child = opts["local"].partition(".")
                opts["local"] = mapping.get(uid, uid) + sep + child


def reference_axes(p, state, parts, design, settings):
    """Resolve an explicit path inside the work part. Defer its first solved pose."""
    path = settings["carrier"]
    if not isinstance(path, list) or len(path) > 60:
        raise ValueError("Select the component path of the reference pattern")
    basis = ABS
    for depth, cid in enumerate(path):
        c = index(p["components"]).get(cid)
        if not c or c.get("suppressed"):
            raise ValueError("Restore the missing or suppressed reference component")
        if depth:
            if cid not in state.poses:
                raise ValueError("Restore the reference component in its subassembly")
            basis = compose(basis, state.poses[cid])
        p = design[c["definition"]]
        state = getattr(state, "installed", {}).get(cid, parts[c["definition"]])
    feature = settings["feature"]
    if feature not in index(p["features"]):
        raise ValueError("Choose a feature with named hole axes in this component")
    axes = {
        key.partition(".")[2]: compose(basis, frame) for key, frame in named_axes(state, feature)
    }
    if not 2 <= len(axes) <= 1000:
        raise ValueError("Restore a reference feature with 2 to 1000 active named axes")
    return dict(sorted(axes.items(), key=lambda row: int(row[0][4:] or 1)))


def _layout(r):
    opts = r["options"]
    return dict(
        OPTIONS | opts,
        layout=r["layout"],
        count=r["count"],
        axis=r["axis"],
        pitch=r["spacing"],
        angle=r["spacing"],
        skip=r.get("exclude", []),
    )


def _keys(r, q, axes):
    layout = r["layout"]
    if layout not in LAYOUTS:
        raise ValueError("Choose a component layout")
    opts = r["options"]
    if not isinstance(opts, dict) or opts.keys() - DEFAULTS.keys():
        raise ValueError("Unknown component layout option")
    if layout == "Reference":
        if not opts["origin"]:
            opts["origin"] = next(iter(axes))
        origin = opts["origin"]
        if origin not in axes:
            raise ValueError("The seed axis is missing. Restore it or choose another seed axis")
        return [origin, *(key for key in axes if key != origin)]
    if layout == "Mirror":
        return [1, 2]
    v = Inputs(_layout(r), q)
    n = v.count("count", maximum=1000)
    rows = v.count("count2", minimum=1, maximum=1000) if layout in ("Linear", "Axial") else 1
    sides = v.count("per_side", minimum=1, maximum=333) if layout == "Polygon" else 1
    if n * rows * sides > 1000:
        raise ValueError("Use up to 1000 stations per component pattern")
    # Same row/column and side/subdivision identities as modeling.patterns_layout.
    return [
        1000 * (row + pos) + col + 1
        for row in range(rows)
        for col in range(n)
        for pos in range(sides)
    ]


def _settings(r, q, keys, exclusions, adjustments):
    from assembly.configuration import _exclusions

    if exclusions is not None:
        skip = _exclusions(exclusions)
        if any(i < 2 or i > len(keys) for i in skip):
            raise ValueError(f"Exclude instances from 2 through {len(keys)}")
        dormant = [key for key in r.get("skips", []) if key not in keys]
        r["skips"] = dormant + [keys[i - 1] for i in skip]
    if adjustments is None:
        return
    if not isinstance(adjustments, list):
        raise ValueError("Enter one adjustment per row")
    retained = [row for row in r.get("edits", []) if row[0] not in keys]
    edited = set()
    for row in adjustments:
        if not isinstance(row, (list, tuple)) or len(row) != 5:
            raise ValueError("Enter instance, X, Y, Z and rotation on each adjustment row")
        number = q.read(row[0], None)
        if not number.is_integer() or not 2 <= number <= len(keys) or number in edited:
            raise ValueError("Adjust each valid instance once, excluding the seed")
        edited.add(number)
        retained.append([keys[int(number) - 1], *row[1:]])
    r["edits"] = retained


def configure(r, q, axes=None, *, exclusions=None, adjustments=None):
    """Allocate slots before materialization and remap exclusions to current rows."""
    keys = _keys(r, q, axes)
    if len(keys) != len(set(keys)):
        raise ValueError("Duplicate component station identifiers")
    if exclusions is not None or adjustments is not None:
        _settings(r, q, keys, exclusions, adjustments)
    slots = r.setdefault("slots", list(range(2, len(r["members"]) + 2)))
    lookup = {key: i for i, key in enumerate(slots, 2)}
    if len(lookup) != len(slots) or len(slots) < len(r["members"]):
        raise ValueError("Invalid component station history")
    for key in keys[1:]:
        if key not in lookup:
            slots.append(key)
            lookup[key] = len(slots) + 1
    if len(slots) > 4095:
        raise ValueError("Component pattern history exceeds 4095 stations")
    skip = set(r["skips"])
    edits = {key: rest for key, *rest in r["edits"]}
    if not (skip | set(edits)) <= lookup.keys() or len(edits) != len(r["edits"]):
        raise ValueError("Unknown or duplicate component station adjustment")
    r["order"] = keys
    r["exclude"] = [i for i, k in enumerate(keys[1:], 2) if k in skip]
    r["options"]["overrides"] = [
        [i, *edits[key]] for i, key in enumerate(keys[1:], 2) if key in edits
    ]
    r["active"] = [lookup[k] for k in keys[1:] if k not in skip]
    if not r["active"]:
        raise ValueError("The exclusions remove every new component")
    if r["layout"] in ("Reference", "Mirror"):
        r["count"] = len(keys)


def synchronize(p, result, parts, design, q):
    """Refresh exported feature stations once child geometry and poses exist."""
    from assembly.configuration import prepare

    result.array_axes = {}
    changed = False
    for r in p.get("patterns", []):
        if not r.get("layout"):
            continue
        try:
            axes = None
            if r["layout"] == "Reference":
                axes = reference_axes(p, result, parts, design, r["options"])
                result.array_axes[r["id"]] = axes
            before = r["active"]
            configure(r, q, axes)
            changed |= before != r["active"]
        except ValueError as exc:
            raise ValueError(r["name"] + " · " + str(exc)) from exc
    if changed:
        prepare({"assembly": p}, q)


@dataclass(frozen=True)
class Driver:
    """Occurrence dependencies, followed by a pure transformation of solved poses."""

    sources: tuple
    place: object

    def solved(self, poses, external=None):
        return self.place(*(poses[k] if k in poses else external[k] for k in self.sources))


def _reference_drivers(out, p, result, parts, r, q):
    from .deform import component_state

    opts = r["options"]
    v = Inputs(opts, q)
    path = opts["carrier"]
    carrier = tuple(path[:1])
    seed = r["seed"]
    if carrier and (carrier[0] in r["members"] or carrier[0] == seed):
        raise ValueError("Choose a reference outside the seed and its pattern")
    axes = result.array_axes[r["id"]]
    if len(path) == 1 and path[0] in getattr(result, "installed", {}):
        # Installed geometry is evaluated after station counts have been reconciled.
        installed = result.installed[path[0]]
        actual = {k.partition(".")[2]: f for k, f in named_axes(installed, opts["feature"])}
        if actual.keys() != axes.keys():
            raise ValueError("Installed reference geometry must preserve the nominal station keys")
        axes = actual
    base = axes[opts["origin"]]
    if v.flag("mount"):
        c = index(p["components"])[seed]
        if (
            seed in out
            or c.get("fixed")
            or c.get("pattern")
            or c.get("placement_rule")
            or c.get("hand_driver")
        ):
            raise ValueError(
                "The seed placement is already controlled. Keep its existing placement"
            )
        mates = [m["name"] for m in p["mates"] if m["moving"] == seed and not m.get("suppressed")]
        if mates:
            raise ValueError("Keep existing seed placement or resolve " + ", ".join(mates))
        local = component_state(result, parts, c).frames.get(opts["local"])
        if local is None:
            raise ValueError("Choose an existing mounting frame in the seed")
        seat = base.offset((0, 0, v.number("height")), (0, 0, v.number("twist", "angle")))
        placement = compose(seat.reversed() if v.flag("reverse_axis") else seat, inverse(local))
        out[seed] = Driver(carrier, lambda parent=ABS: compose(parent, placement))
    edits = {k: row for k, *row in r["edits"]}
    seen = set()
    for slot in [1, *r["active"]]:
        key = opts["origin"] if slot == 1 else r["slots"][slot - 2]
        target = axes[key]
        if key in edits and slot != 1:
            adjust = edits[key]
            target = target.offset(
                tuple(q.read(x, "length") for x in adjust[:3]), (0, 0, q.read(adjust[3], "angle"))
            )
        sig = tuple(round(x, 7) for row in (target.o, target.x, target.y) for x in row)
        if sig in seen:
            raise ValueError("The reference pattern repeats a station")
        seen.add(sig)
        if slot != 1:

            def place(current, parent=ABS, *, station=target):
                return compose(compose(parent, station), relative(compose(parent, base), current))

            out[r["members"][slot - 2]] = Driver((seed, *carrier), place)


def drivers(out, p, result, parts, r, q):
    """Install rules for one advanced layout without storing shape or UI objects."""
    if r["layout"] == "Reference":
        _reference_drivers(out, p, result, parts, r, q)
        return
    frames = result.frames
    basis = unpack(r["axis_basis"]) if "axis_basis" in r else ABS
    if r["layout"] == "Mirror":
        plane = frames.get(r["options"]["plane"])
        if not plane:
            raise ValueError("Choose the plane of symmetry")
        plane = compose(basis, plane)
        out[r["members"][r["active"][0] - 2]] = Driver((r["seed"],), lambda f: mirrored(f, plane))
        return
    raw = _layout(r)
    if basis != ABS:
        frames = {key: compose(basis, value) for key, value in frames.items()}
    raw["overrides"] = [row for row in raw["overrides"] if row[0] not in raw["skip"]]
    v = Inputs(raw, q)

    @lru_cache(maxsize=1)
    def moves(pivot):
        return {m.identity: m.frame for m in stations(v, frames, result.shapes, pivot)}

    for slot in r["active"]:

        def place(seed, *, key=r["slots"][slot - 2]):
            return compose(moves(seed.o)[key], seed)

        out[r["members"][slot - 2]] = Driver((r["seed"],), place)
