"""Collect driving values in a work part and change them in a single evaluation."""

from dataclasses import dataclass
from .design import index
from .dimension_inputs import assign, dimension_kind
from .feature_groups import expand
from .feature_inputs import SKETCH_OFFSETS, SKETCH_ROTATIONS
from .options import DISPLAY, FIELDS, fields, key as field_key
from .units import Quantities


@dataclass(frozen=True)
class Driving:
    owner: str
    path: tuple
    kind: str
    name: str
    value: object

    @property
    def key(self):
        return (self.owner, *self.path)


def _datum(record):
    feature = record["kind"]
    for name in fields(feature, record["mode"]):
        attr = field_key(name)
        if name in DISPLAY[feature] or attr not in record:
            continue
        if name == "angle" and record.get("angle_type", "value") != "value":
            continue
        kind, _, label = FIELDS[name]
        value = record[attr]
        if kind in ("angle", "length", "scalar"):
            yield (attr,), kind, label, value
        elif kind in ("xyz", "angles"):
            axes = "XYZ" if kind == "xyz" else record.get("sequence", "XYZ")
            for n, x in enumerate(value):
                axis = axes[n] if n < len(axes) else str(n + 1)
                yield (
                    (attr, n),
                    ("length" if kind == "xyz" else "angle"),
                    name.title() + " " + axis,
                    x,
                )
    for i, motion in enumerate(record.get("motions", ())):
        kind, name = ("angle", "angle") if motion["type"] == "rotate" else ("length", "distance")
        yield ("motions", i, name), kind, f"Move {i + 1} · {motion['axis']}", motion[name]


def _sketch(a):
    from sketching.declarations import dimension
    from sketching.geometry import ELEMENTS

    for name in (*SKETCH_OFFSETS, *SKETCH_ROTATIONS):
        if name in a:
            yield (name,), dimension(name), name.replace("_", " ").title(), a[name]
    for i, r in enumerate(a.get("dimensions", ())):
        if "value" in r and not r.get("reference") and not r.get("suppressed"):
            yield (
                ("dimensions", i, "value"),
                dimension(r["type"]),
                f"D{i + 1} · {r['type']}",
                r["value"],
            )
    # With constraints the raw geometry is solver input, not a driving dimension.
    if any(
        not r.get("reference") and not r.get("suppressed")
        for name in ("dimensions", "relations")
        for r in a.get(name, ())
    ):
        return
    for i, element in enumerate(a.get("elements", ())):
        if "link" in element or element.get("suppressed"):
            continue
        prefix = ("elements", i)
        for name in ELEMENTS.get(element["type"], {}):
            if name not in element or name == "closed":
                continue
            if name == "points":
                for j, point in enumerate(element[name]):
                    for axis, x in enumerate(point):
                        yield (
                            (*prefix, name, j, axis),
                            "length",
                            f"E{i + 1} · P{j + 1} {'XYZ'[axis]}",
                            x,
                        )
            else:
                yield (*prefix, name), dimension(name), f"E{i + 1} · {name}", element[name]


def _primitive(op, a):
    from modeling.primitives import BLOCK, CONE, CYLINDER, SPHERE, METHODS

    mode = a.get("method", METHODS[op][0])
    fixed = a.get("fixed_placement") or a
    if mode in (CONE[-1], SPHERE[-1]):
        return ()
    if mode == CYLINDER[-1]:
        return ("height",)
    sizes = {
        BLOCK[0]: ("length", "width", "height"),
        BLOCK[1]: ("height",),
        BLOCK[2]: (),
        CYLINDER[0]: ("diameter", "height"),
        SPHERE[0]: ("diameter",),
        CONE[0]: ("diameter", "top_diameter", "height"),
        CONE[1]: ("diameter", "top_diameter", "half_angle"),
        CONE[2]: ("diameter", "height", "half_angle"),
        CONE[3]: ("top_diameter", "height", "half_angle"),
    }[mode]
    if not fixed.get("position"):
        sizes += ("x", "y", "z")
    if mode in BLOCK[1:] and not fixed.get("end_ref"):
        sizes += ("x2", "y2") if mode == BLOCK[1] else ("x2", "y2", "z2")
    return sizes


def _sweep(a):
    finish = a.get("limit", "Value")
    start = a.get("start_limit", "Through All" if finish == "Through All" else "Value")
    if finish != "Symmetric":
        yield "start" if start == "Value" else "start_offset"
    yield "end" if finish in ("Value", "From Start", "Symmetric") else "limit_offset"
    for k in (
        "draft_angle",
        "back_angle",
        "first_offset",
        "second_offset",
        "region_x",
        "region_y",
        "thickness",
        "section_offset",
    ):
        if k in a:
            yield k


def _hole(a):
    if a.get("fastener", "Custom") == "Custom":
        if a.get("drill_size", "Custom") == "Custom":
            yield "diameter"
        yield from ("pitch", "thread_depth")
    if not any(a.get(k) for k in ("position", "source", "centers", "point_refs")):
        yield from ("x", "y")
    mode = a.get("termination", "Through or depth")
    if mode == "Symmetric" or (mode == "Through or depth" and not a.get("through", True)):
        yield "depth"
    if a.get("style", "Simple") != "Simple":
        yield "head_diameter"
        if a["style"] in ("Counterbore", "Stepped") and not a.get("head_plane"):
            yield "head_depth"
        elif a["style"] == "Countersink":
            yield "angle"
    if a.get("thread_span") == "Length":
        yield "length"
    yield from ("clearance", "start_offset", "end_offset", "tip_angle", "taper", "start")
    for key in (
        "entry_diameter",
        "middle_diameter",
        "step_depth",
        "step_diameter",
        "head_offset",
        "start_chamfer",
        "end_chamfer",
        "neck_chamfer",
        "runout",
        "chamfer_angle",
        "starts",
        "turns",
        "pitch_multiplier",
    ):
        if key in a:
            yield key


def _model(record):
    from modeling.fields import DEFAULTS

    op, a = record["op"], record["args"]
    if op == "sketch":
        yield from _sketch(a)
        return
    values = a
    if op in ("block", "cylinder", "cone", "sphere"):
        values = DEFAULTS[op] | a
        names = _primitive(op, a)
    elif op in ("extrude", "revolve"):
        values = DEFAULTS[op] | a
        names = _sweep(a)
    elif op in ("hole", "threaded_hole"):
        values = DEFAULTS.get(op, {}) | a
        names = _hole(a)
    else:
        # Expose only typed persisted scalars. Never offer a pick token, list or flag.
        names = a
    for name in names:
        kind = dimension_kind(op, name)
        if kind and name in values:
            yield (name,), kind, name.replace("_", " ").capitalize(), values[name]
    if op == "move_body":
        for i, step in enumerate(a.get("motions", ())):
            kind, field = ("angle", "angle") if step["type"] == "rotate" else ("length", "distance")
            yield ("motions", i, field), kind, f"Move {i + 1} · {step['axis']}", step[field]
    if op in ("hole", "threaded_hole"):
        for i, row in enumerate(a.get("centers", ())):
            for j, x in enumerate(row):
                yield ("centers", i, j), "length", f"P{i + 1} · {'XYZ'[j]}", x


class DimensionSet:
    """A fixed edit scope. Coordinates, units and references belong to the document."""

    def __init__(self, doc, selection=()):
        self.doc = doc
        self.epoch = (doc.owner, doc.revision, doc.work)
        part = doc.design[doc.target]
        nodes = doc.local_nodes
        features = index(part["features"])
        self.selection = tuple(selection)
        ids = (
            set(expand(index(part["groups"]), self.selection))
            if self.selection
            else set(nodes) | set(features)
        )
        self.names = {}
        self.entries = {}
        self.skipped = []
        self.datums = set(nodes)
        q = doc.result.quantities
        for uid, record in {**nodes, **features}.items():
            if uid not in ids:
                continue
            ids.remove(uid)
            name = record["name"]
            rows = []
            if not record.get("suppressed"):
                source = _datum(record) if uid in nodes else _model(record)
                for path, kind, title, value in source:
                    if type(value) not in (float, int, str):
                        continue
                    try:
                        q.read(value, kind)
                    except ValueError:
                        continue
                    rows.append(Driving(uid, path, kind, title, value))
            if not rows:
                self.skipped.append(name)
                continue
            self.names[uid] = name
            self.entries.update((row.key, row) for row in rows)
        if ids:
            raise ValueError("Select features, datums or groups in the work part")
        if not self.entries:
            raise ValueError(
                "No driving dimensions in scope. Select an active feature or edit its definition."
            )

    def stage(self, edits, parameters=None, *, focus=""):
        doc = self.doc
        if (doc.owner, doc.revision, doc.work) != self.epoch:
            raise ValueError("The work part changed. Reopen Edit Dimensions.")
        table = (doc.meta["parameters"] if parameters is None else parameters).copy()
        design = doc.design
        features = index(design[doc.target]["features"])
        nodes = doc.nodes
        changes = {}
        for k, text in edits.items():
            if k not in self.entries:
                raise ValueError("Choose a driving field from the current selection")
            r = self.entries[k]
            if str(r.value) == str(text):
                continue
            if type(text) not in (int, float, str):
                raise ValueError("Enter a numeric expression")
            try:
                changes[k] = assign(table, text, r.kind)
            except ValueError as exc:
                raise ValueError(f"{self.names[r.owner]} · {r.name} · {exc}") from exc
        q = Quantities(doc.units, table)
        for k, value in changes.items():
            r = self.entries[k]
            try:
                q.read(value, r.kind)
            except ValueError as exc:
                raise ValueError(f"{self.names[r.owner]} · {r.name} · {exc}") from exc
            target = nodes[r.owner] if r.owner in nodes else features[r.owner]["args"]
            for component in r.path[:-1]:
                target = target[component]
            target[r.path[-1]] = value
        if focus and focus not in self.names:
            raise ValueError("Active feature is outside the selected work part")
        return doc.plan_design(design, focus, nodes=nodes, parameters=table), changes
