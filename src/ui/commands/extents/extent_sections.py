"""Exact section picks for Extrude and Revolve. Batches remain editable on reopen."""

from collections import ChainMap, defaultdict
import json
from math import degrees

from PySide6.QtCore import QObject, QSignalBlocker
from PySide6.QtGui import QCursor
import Part

from core.dimension_inputs import declare
from core.units import Quantities
from modeling.curve.path_selection import tangent_limit
from modeling.curve.section_intent import (
    FACE, FLAGS, GROW, MAX_EDGES, RULES, combine_intents, replay_intent, resolve_intent,
    retarget_intent, split_intents,
)
from modeling.extents.limits_edges import SIDE, edge_names, expand
from modeling.sections import TOL
from ui.selection.selections import ObjectList

ERRORS = (ValueError, IndexError, KeyError, RuntimeError, Part.OCCError)
BASIC = ("Single", *GROW)
OPTIONS = {
    "within_feature": "Chain within Feature",
    "boundary_only": "Boundary Edges Only",
    "follow_fillet": "Follow Fillet",
    "chain_between": "Chain Between",
    "stop_at_intersection": "Stop at Intersection",
    "reverse": "Reverse Direction",
}


def internal_id(p):
    if p.kind == "extrude" and not p.uid and p.nested and not p.applied:
        return p.nested["id"]
    return None


def entry(p, owner):
    return p.nested if owner == internal_id(p) else p.entries[owner]


def source_shapes(p):
    """Expose the staged sketch to the section resolver, never to the live document."""
    shapes = p.d.active.shapes
    owner = internal_id(p)
    if owner and p.edge_hover.internal:
        item = p.edge_hover.internal[1]
        if item["id"] == owner:
            return ChainMap({owner: item["shape"]}, shapes)
    return shapes


def _source(p, owner):
    box = p.fields["section"]
    if box.findData(owner) < 0:
        box.addItem("Edges · " + entry(p, owner)["name"], owner)
    p.set_value("section", owner)


def _angle(p):
    values = p.linked_values.parameters()
    args, params, _ = declare(values, p.kind, {"angle": p.value("angle")})
    q = Quantities(p.d.units, params if params is not None else values)
    return degrees(q.read(args["angle"], "angle"))


def _row(data):
    return data["section_intents"][0]


def _key(data):
    # UI-only key, with stable geometry operands. One angle expression belongs
    # to the feature and is collected separately at acceptance.
    content = {k: v for k, v in data.items() if k not in ("angle", "keep_inputs")}
    return "@" + json.dumps(content, sort_keys=True, separators=(",", ":"))


def _keep(p, data):
    scope = [data["section"], *data.get("sections", ())]
    if (_row(data).get("stop_at_intersection")
            or any(p.d.active.shapes[k].Faces for k in scope if k != internal_id(p))):
        data["keep_inputs"] = True
    return data


def _basic(p, owner, token, rule="Single"):
    row = dict(owners=[0], seed=token, rule=rule)
    return _keep(p, dict(section=owner, section_intents=[row]))


def _records(p, rule=None):
    rule = rule or p.value("extent_rule")
    current = rule if rule in GROW else "Single"
    return [_keep(p, json.loads(key[1:])) if key.startswith("@")
            else _basic(p, p.extent_owner, key, current) for key in p.value("section_keys")]


def _label(p, data):
    owner, row = data["section"], _row(data)
    title = entry(p, owner)["name"]
    if row.get("seed"):
        seed = next(edge_names(source_shapes(p)[owner], [row["seed"]]))
        title += " · " + seed
    elif row.get("boundary"):
        title += " · " + ", ".join(edge_names(source_shapes(p)[owner], row["boundary"]))
    if row.get("end"):
        scope = [owner, *data.get("sections", ())]
        other = scope[row["end_owner"]]
        edge = next(edge_names(source_shapes(p)[other], [row["end"]]))
        title += " → " + entry(p, other)["name"] + " · " + edge
    return f"{row['rule']} · {title}"


def _labels(p, batches, *, legacy=False):
    if not batches:
        return []
    if legacy:
        owner = batches[0]["section"]
        keys = [_row(data)["seed"] for data in batches]
        return list(zip(keys, edge_names(source_shapes(p)[owner], keys)))
    return [(_key(data), _label(p, data)) for data in batches]


def mount(p):
    extra = [(uid, name) for uid, name in p.options("section") if uid and "." not in uid]
    old = p.extent
    owner = p.args["section"]
    keys, sections, rule = old["section_keys"], old["sections"], old["section_rule"] or "Single"
    rows, settings = [], {}
    if old.get("section_intents"):
        batches, sections = split_intents({**old, "section": owner})
        rows = _labels(p, batches)
        keys = [key for key, _ in rows]
        last = _row(batches[-1])
        rule = last["rule"]
        settings = {key: last[key] for key in FLAGS if key in last}
        if rule in GROW and last.get("end"):
            settings["chain_between"] = True
    elif keys:
        rows = list(zip(keys, edge_names(source_shapes(p)[owner], keys)))
    p.field("sections", list(sections), widget=ObjectList(extra, sections), text="More curves")
    p.field("extent_rule", rule, RULES, text="Edge rule")
    p.field("angle", old["angle"], text="Tangent limit (°)")
    p.extent_owner = owner if keys else None
    if keys:
        _source(p, owner)
    p.field("section_keys", keys, widget=ObjectList(rows, keys), text="Edge set")
    p.fields["section_keys"].setToolTip(
        "Select one or more edges, sketches or chains. Pick a seed again to remove it. "
        "For a bounded chain select the start, then the end."
    )
    p.edge_hover = EdgeHover(p, settings)
    p.fields["section"].activated.connect(lambda index: choose_section(p, index))
    p.fields["extent_rule"].activated.connect(lambda *_: activate_rule(p))
    p.fields["angle"].textChanged.connect(p.edge_hover.angle_changed)
    picked = p.window.view.selected
    if not p.uid and ":Edge" in picked and picked.partition(":")[0] in p.eligible:
        select(p, picked)


def set_rule(p, rule):
    if rule not in RULES:
        raise ValueError("Choose a supported section rule")
    p.set_value("extent_rule", rule)
    activate_rule(p)


def _retarget(p, previous, options, angle=None):
    """A new modifier can change a saved seed. A new span still needs a real click."""
    rule = p.value("extent_rule")
    if p.edge_hover.pending or rule not in (*BASIC, "Chain", "Loop") or not p.value("section_keys"):
        return None
    if rule == "Tangent" and angle is None:
        angle = _angle(p)
    batches = _records(p, previous)
    changed = False
    for i, data in enumerate(batches):
        row = _row(data)
        if row["rule"] != previous or not row.get("seed"):
            continue
        if options.get("stop_at_intersection") and "station" not in row:
            continue
        if (options.get("chain_between") or rule == "Chain") and not row.get("end"):
            continue
        batches[i] = retarget_intent(data, source_shapes(p), rule, visible=_visible(p),
                                     tangent_angle=angle if rule == "Tangent" else 0.5,
                                     **options).args
        changed = True
    return batches if changed else None


def activate_rule(p):
    """A basic rule change reuses the current seeds, including original U8 projects."""
    h = p.edge_hover
    rule = p.value("extent_rule")
    was_pending = bool(h.pending)
    h.pending = ""
    if rule != h.rule:
        previous, h.rule = h.rule, rule
        if previous not in GROW or rule not in GROW:
            h.settings.clear()
        if previous in BASIC and rule in BASIC:
            try:
                batches = _retarget(p, previous, h.settings)
                if batches:
                    _assign(p, batches, legacy=_legacy(p, batches))
            except ERRORS as exc:
                h.rule = previous
                p.set_value("extent_rule", previous)
                p.window.prompt.setText(str(exc))
                return
        elif previous in BASIC and rule not in BASIC and any(
                not k.startswith("@") for k in p.value("section_keys")):
            _assign(p, _records(p, previous))
    if was_pending:
        p.input_changed()
    if p.value("section_keys") and rule in BASIC and p.change and not p.region_picker.running:
        p.active = "section_keys"
        p.window.set_filter("edge")
        p.window.display(p.change)
        h.sync()
        p.window.prompt.setText(f"{h.count} section edges. Choose Select Section Edges "
                                "to pick more seeds.")
    else:
        begin(p)


def begin(p):
    from .extent_options import cancel_region

    cancel_region(p)
    p.active = "section_keys"
    # A default sketch is a possible owner, not the result of an edge rule.
    # The obligation must survive focus moving to limits, axis or direction.
    if not p.value("section_keys"):
        p.edge_hover.awaiting = "section_keys"
        p.input_changed()
    else:
        p.edge_hover.awaiting = ""
        # Rearming an already valid row restores the source scene below.
        # Retain its values but remove the preview's hit targets as well.
        p.toggle_dimensions(False)
    w = p.window
    w.display()
    w.view.handle = None
    rule = p.value("extent_rule")
    p.edge_hover.rule = rule
    w.set_filter("face" if rule in FACE else "all" if rule in ("Infer", "Feature", "Group") else "edge")
    p.show_field("angle", rule == "Tangent")
    p.edge_hover.sync()
    if p.edge_hover.pending:
        w.prompt.setText("Pick the end edge. Reverse Direction changes the route.")
    elif p.edge_hover.bounded:
        w.prompt.setText("Pick the first edge of the chain, then the last.")
    else:
        w.prompt.setText("Hover to inspect the section. Pick a seed again to remove it.")


def _group(p, owner):
    groups = p.window.view.feature_groups
    if owner in groups:
        members = groups[owner]
    else:
        matches = [group for group in groups.values() if owner in group]
        if not matches:
            raise ValueError("Pick a member of a feature group")
        members = min(matches, key=len)
        if any(set(members) - set(group) for group in matches):
            raise ValueError("Choose one unambiguous feature group")
    shapes = p.d.active.shapes
    curves = [uid for uid in p.eligible if uid in members and uid in shapes
              and not shapes[uid].Faces and shapes[uid].Edges]
    if not curves:
        raise ValueError("Pick a group containing earlier curves or sketches")
    return curves


def _visible(p):
    return tuple(owner for owner in p.eligible if owner in p.window.scene_ids
                 and p.window.scene_ids[owner].get("pickable", True))


def _fresh(p):
    if p.epoch != (p.d.owner, p.d.revision, p.d.work) or p.applied:
        raise ValueError("The Work Part has changed. Start the section selection again.")


def _open_subset(shapes, uid):
    """Infer only a disjoint, open component. Keep closed profiles and their holes together."""
    owner, _, name = uid.partition(":")
    shape = shapes[owner]
    edges = shape.Edges
    if len(edges) < 2 or shape.getElement(name).isClosed():
        return None
    path = resolve_intent(shapes, uid, "Connected", within_feature=True)
    if len(path.members) == len(edges):
        return None
    ordered = path.shape.Edges
    if (ordered[0].firstVertex(True).Point - ordered[-1].lastVertex(True).Point).Length <= TOL:
        return None
    # Connected follows endpoints. A crossing or a tangency can also touch the
    # middle of an excluded edge. Never detach one side of that contact.
    members = set(path.members)
    rest = [e for i, e in enumerate(edges, 1) if f"{owner}:Edge{i}" not in members]
    if path.shape.distToShape(Part.makeCompound(rest))[0] <= TOL:
        return None
    return resolve_intent(shapes, uid, "Single") if len(members) == 1 else path


def select_open(p, uid):
    """Promote an inferred sketch detail to an ordinary, editable set of section edges."""
    _fresh(p)
    h = p.edge_hover
    hit = h.open_subset(uid)
    if hit is None:
        return False
    _assign(p, [hit.args], notify=False)
    with QSignalBlocker(p.fields["extent_rule"]):
        p.set_value("extent_rule", "Infer")
    p.active = "section_keys"
    h.rule = "Infer"
    h.settings.clear()
    h.last = (_key(hit.args),)
    p.input_changed()
    return True


def _resolve(p, uid, pick=None, *, first=False, visible=None):
    _fresh(p)
    h = p.edge_hover
    rule = "Single" if first else p.value("extent_rule")
    owner = uid.partition(":")[0]
    if rule == "Infer":
        hit = h.open_subset(uid)
        if hit is not None:
            return hit
    group = ()
    if rule == "Group":
        group = _group(p, owner)
        if owner in p.window.view.feature_groups:
            uid = owner = group[0]
    if owner == internal_id(p):
        if owner not in p.window.scene_ids or owner not in source_shapes(p):
            raise ValueError("Pick a section edge in the Work Part")
    elif owner not in p.eligible or owner not in p.d.active.shapes:
        raise ValueError("Pick a section edge in the Work Part")
    options = {} if first else {k: v for k, _, v in h.selection_options() if k != "chain_between"}
    if rule == "Tangent":
        # A placeholder in the settings dialog is not a valid model tolerance.
        options["tangent_angle"] = _angle(p)
    if options.get("stop_at_intersection") and pick is None:
        raise ValueError("Pick a position between the intersections in the graphics view")
    start, end = (h.pending, uid) if h.pending and not first else (uid, "")
    return resolve_intent(source_shapes(p), start, rule, end=end,
                          visible=_visible(p) if visible is None else visible,
                          group=group, pick=pick, **options)


def _assign(p, batches, *, legacy=False, notify=True):
    """Validate and replace the object list as one reversible command edit."""
    if len(batches) > MAX_EDGES:
        raise ValueError("Select up to 512 section edges")
    rows = _labels(p, batches, legacy=legacy)
    if batches:
        combined = combine_intents(batches, extras=p.value("sections"))
        if internal_id(p) in combined.get("sections", ()):
            p.edge_hover.sync()
            raise ValueError("Pick the internal sketch first or clear the section.")
    box = p.fields["section_keys"]
    with QSignalBlocker(p.fields["section"]), QSignalBlocker(box):
        if batches:
            p.extent_owner = batches[0]["section"]
            _source(p, p.extent_owner)
        box.replace_options(rows)
        box.set_value([key for key, _ in rows])
    p.edge_hover.pending = ""
    p.edge_hover.awaiting = "" if batches else "section_keys"
    if not batches:
        p.extent_owner = None
    if notify:
        p.input_changed()
        p.edge_hover.sync()


def _legacy(p, batches, mode=None):
    if not batches or len({item["section"] for item in batches}) > 1:
        return False
    mode = mode or p.value("extent_rule")
    rule = mode if mode in GROW else "Single"
    return mode in (*BASIC, "Face edges", "Outer edges of faces") and all(
        _row(item)["rule"] == rule and set(_row(item)) == {"rule", "owners", "seed"}
        and not _row(item)["seed"].startswith(SIDE)
        and not item.get("sections") for item in batches
    )


def _apply(p, additions, append, toggle):
    existing = _records(p) if append else []
    items = {_key(data): data for data in existing}
    changes = {_key(data): data for data in additions}
    if toggle and changes.keys() <= items.keys():
        for key in changes:
            items.pop(key)
        p.edge_hover.last = ()
    else:
        p.edge_hover.last = tuple(changes.keys() - items.keys())
        items.update(changes)
    batches = list(items.values())
    _assign(p, batches, legacy=_legacy(p, batches))


def select(p, uid, *, pick=None):
    try:
        h = p.edge_hover
        if h.bounded and not h.pending:
            first = _resolve(p, uid, first=True)
            h.pending = first.members[0]
            p.input_changed()
            begin(p)
            return True
        result = _resolve(p, uid, pick)
        if (p.kind == "extrude" and not p.uid and not p.nested and h.rule == "Infer"
                and p.entries[result.args["section"]]["op"] == "sketch"
                and _key(result.args) not in p.value("section_keys")
                and not set(h.member_ids).isdisjoint(result.members)):
            # A different seed on an inferred path cannot add the same path twice.
            # Leave the actual seed and preview intact. Re-picking that seed removes it.
            h.sync()
            raise ValueError("Section selections share an edge. Remove the overlapping pick")
        # A boundary is one editable collection. Its member count is shown on
        # the row. Expanding here into unrelated picks loses its rule on edit.
        _apply(p, [result.args], append=True, toggle=True)
        amount = f"{h.count} section " + ("edge" if h.count == 1 else "edges")
        p.window.prompt.setText(p.window.tabs.caption(amount) if p.value("section_keys")
                                else "Pick a section edge or clear the selection channel")
    except ERRORS as exc:
        p.window.prompt.setText(str(exc))
    return True


def _remaining(p, ids):
    """Shift-removal discards a matching batch, never grows a new selection."""
    old = _records(p)
    wanted = set(ids)
    keep = []
    for data in old:
        angle = _angle(p) if _row(data)["rule"] == "Tangent" else 0.5
        selected = replay_intent(data, source_shapes(p), angle)
        if not any(key in wanted or key.partition(":")[0] in wanted for key in selected.members):
            keep.append(data)
    if len(keep) == len(old):
        raise ValueError("Choose an existing section edge or feature to remove")
    return keep


def batch(p, ids, *, append, remove):
    _fresh(p)
    if p.value("extent_rule") != "Single" or not ids or p.edge_hover.pending:
        raise ValueError("Area selection requires Single Curve and at least one edge")
    if remove:
        keep = _remaining(p, ids)
        _assign(p, keep, legacy=_legacy(p, keep))
    else:
        incoming = [_resolve(p, uid, visible=()).args for uid in dict.fromkeys(ids)]
        _apply(p, incoming, append=append, toggle=False)
    return True


def remove(p, uid):
    _fresh(p)
    if p.edge_hover.pending == uid:
        return remove_last(p)
    keep = _remaining(p, [uid])
    _assign(p, keep, legacy=_legacy(p, keep))
    return True


def remove_last(p):
    h = p.edge_hover
    if h.pending:
        h.pending = ""
        p.input_changed()
        begin(p)
        return True
    current = _records(p)
    if not current:
        return False
    keep = [item for item in current if _key(item) not in h.last]
    if len(current) == len(keep):
        keep.pop()
    h.last = ()
    _assign(p, keep, legacy=_legacy(p, keep))
    p.window.prompt.setText(f"{h.count} section edges" if keep else "Pick a section edge")
    return True


def accept_source(p):
    """Release a transient pick only after an explicit source or cell choice."""
    p.edge_hover.pending = ""
    p.edge_hover.awaiting = ""
    if not p.value("section_keys"):
        p.extent_owner = None


def reset(p):
    p.edge_hover.clear()
    accept_source(p)
    p.edge_hover.last = ()
    p.edge_hover.count = 0
    p.extent_owner = None
    p.fields["section_keys"].replace_options([])


def choose_section(p, index=None):
    """An explicit whole-section choice, including reselecting the same owner."""
    if p.building or p.region_picker.running or p.window.editor is not p or p.applied:
        return
    box = p.fields["section"]
    if index is not None and (index != box.currentIndex() or not box.isVisibleTo(p)
                              or p.collector.another_input()):
        return
    reset(p)
    p.active = "section"
    p.window.set_filter(p.original_filter)
    p.input_changed()


def clear(p):
    reset(p)
    with QSignalBlocker(p.fields["section"]):
        p.set_value("section", "")
    p.input_changed()
    begin(p)


def inputs(p, ref):
    """The region picker, preview, handles and accept all read this exact membership."""
    h = p.edge_hover
    # Preparing a partition reads the source only. The region picker disables
    # preview and acceptance until the operator supplies an interior witness.
    if not p.region_picker.reading_parameters:
        if h.pending:
            raise ValueError("Choose the final edge of the chain")
        if h.awaiting == "section_face":
            raise ValueError("Pick a planar face or choose Complete Section")
        if h.awaiting == "section_keys" and not p.value("section_keys"):
            raise ValueError("Pick section edges or choose Complete Section")
    values = {"section": ref}
    if p.value("sections"):
        values["sections"] = p.value("sections")
    if ref and ref == p.extent_owner:
        keys = p.value("section_keys")
        if not keys:
            if p.region_picker.reading_parameters:
                return values
            raise ValueError("Pick section edges or choose another profile")
        if keys[0].startswith("@"):
            data = combine_intents(_records(p), extras=p.value("sections"), angle=p.value("angle"))
            if data["section"] != ref:
                with QSignalBlocker(p.fields["section"]):
                    p.extent_owner = data["section"]
                    _source(p, p.extent_owner)
            return data
        values["section_keys"] = keys
        if p.value("extent_rule") in GROW:
            values["section_rule"] = p.value("extent_rule")
            if values["section_rule"] == "Tangent":
                values["angle"] = p.value("angle")
        if ref != internal_id(p) and p.d.active.shapes[ref].Faces:
            values["keep_inputs"] = True
    return values


class EdgeHover(QObject):
    """Command-local angle, endpoint and pick state. Never mutate committed geometry."""

    def __init__(self, p, settings):
        super().__init__(p)
        self.p = p
        self.count = 0
        self.pending = ""
        self.awaiting = ""
        self.last = ()
        self.marks = ()
        self.member_ids = ()
        self.cache = {}
        self.internal = None
        self.generation = 0
        self.rule = p.value("extent_rule")
        self.settings = settings
        p.window.view.hovered.connect(self.hover)

    @property
    def bounded(self):
        rule = self.p.value("extent_rule")
        return rule == "Chain" or (rule in GROW and self.settings.get("chain_between", False))

    def selection_options(self, rule=None):
        rule = rule or self.p.value("extent_rule")
        keys = tuple(OPTIONS) if rule in GROW else ("reverse",) if rule in ("Chain", "Loop") else ()
        options = [(k, OPTIONS[k], self.settings.get(k, False)) for k in keys]
        if rule == "Tangent":
            try:
                angle = _angle(self.p)
            except ValueError:
                angle = 0.5
            options.insert(0, ("tangent_angle", "Tangent Angle (Degrees)", angle))
        return tuple(options)

    def set_selection_options(self, values):
        p = self.p
        if not isinstance(values, dict) or set(values) - {k for k, _, _ in self.selection_options()}:
            raise ValueError("Choose settings for the active section rule")
        flags = {key: value for key, value in values.items() if key != "tangent_angle"}
        if any(type(flag) is not bool for flag in flags.values()):
            raise ValueError("Use true or false for section switches")
        if "tangent_angle" in values:
            tangent_limit(values["tangent_angle"])
        settings = {**self.settings, **flags}
        if settings.get("chain_between") and settings.get("stop_at_intersection"):
            raise ValueError("Clear Stop at Intersection before choosing Chain Between")
        batches = _retarget(p, p.value("extent_rule"), settings, values.get("tangent_angle"))
        if batches:
            _assign(p, batches, legacy=_legacy(p, batches), notify=False)
        self.settings = settings
        if not self.bounded:
            self.pending = ""
        if "tangent_angle" in values:
            with QSignalBlocker(p.fields["angle"]):
                p.set_value("angle", f"{values['tangent_angle']:.14g} deg")
        self.cache.clear()
        p.input_changed()
        self.sync()

    def angle_changed(self):
        p = self.p
        if (not p.building and p.window.editor is p and p.value("extent_rule") == "Tangent"
                and not p.region_picker.running and p.value("section_keys")):
            try:
                batches = _retarget(p, "Tangent", self.settings)
                if batches and [_key(row) for row in batches] != [_key(row) for row in _records(p)]:
                    _assign(p, batches, legacy=_legacy(p, batches))
            except ERRORS as exc:
                p.window.prompt.setText(str(exc))
        if (not p.building and p.window.editor is p and p.active in ("angle", "section_keys")
                and not p.region_picker.running and not p.value("section_keys")):
            begin(p)

    def display(self, groups):
        view = self.p.window.view
        if groups != self.marks or groups != getattr(view, "selection_marks", ()):
            view.selection_marks = self.marks = groups
            view.update()

    def clear(self):
        self.display(())

    def _current(self):
        p = self.p
        keys = p.value("section_keys")
        if not p.extent_owner or not keys:
            return [], []
        shapes = source_shapes(p)
        owner = p.extent_owner
        if not keys[0].startswith("@"):
            shape = shapes[owner]
            seeds = tuple(edge_names(shape, keys))
            rule = p.value("extent_rule")
            angle = tangent_limit(_angle(p)) if rule == "Tangent" else None
            names = expand(shape, rule, seeds, angle) if rule in GROW else seeds
            return [owner + ":" + k for k in seeds], [owner + ":" + k for k in names]
        seeds, names = [], []
        for data in _records(p):
            row = _row(data)
            angle = _angle(p) if row["rule"] == "Tangent" else 0.5
            selection = replay_intent(data, shapes, angle)
            names.extend(selection.members)
            if row.get("seed"):
                sub = next(edge_names(shapes[data["section"]], [row["seed"]]))
                seeds.append(data["section"] + ":" + sub)
            else:
                seeds.extend(selection.members)
        return seeds, names

    def sync(self):
        p = self.p
        self.member_ids = ()
        try:
            seeds, names = self._current()
        except ERRORS:
            self.count = 0
            self.clear()
            return
        self.member_ids = tuple(dict.fromkeys(names))
        self.count = len(self.member_ids)
        if "section_keys" in getattr(p, "extent_rows", {}):
            p.extent_rows["section_keys"].update_step(p.active == "section_keys", self.count, False)
        if self.pending:
            seeds.append(self.pending)
            names.append(self.pending)
        if p.active == "section_keys":
            self.mark(seeds, names)
        else:
            self.clear()

    def mark(self, seeds, names):
        primary = set(seeds)
        grouped = defaultdict(list)
        for key in dict.fromkeys(names):
            owner, _, name = key.partition(":")
            if name.startswith("Edge") and name[4:].isdecimal():
                grouped[owner, "seed" if key in primary else "related"].append(int(name[4:]))
        self.display(tuple((owner, role, (), tuple(indices))
                           for (owner, role), indices in grouped.items()))

    def open_subset(self, uid):
        p = self.p
        owner, _, name = uid.partition(":")
        if (p.kind != "extrude" or p.uid or p.nested or not name.startswith("Edge")
                or p.entries.get(owner, {}).get("op") != "sketch"):
            return None
        key = ("open", p.epoch, uid)
        if key not in self.cache:
            if len(self.cache) >= 64:
                self.cache.clear()
            try:
                self.cache[key] = _open_subset(p.d.active.shapes, uid)
            except ERRORS:
                # An ambiguous fork, missed token or degenerate curve is never a partial pick.
                self.cache[key] = None
        return self.cache[key]

    def sketch_hits(self, owners, pos):
        # Retain alternative supports in QuickPick, even for two paths in one
        # sketch. Adjacent segments of the same path are a single choice.
        w = self.p.window
        sketches = {key for key in owners if self.p.entries.get(key, {}).get("op") == "sketch"}
        if not sketches:
            return owners
        hits = defaultdict(dict)
        for uid in w.view.scene.hits(w.view, pos, "edge"):
            owner = uid.partition(":")[0]
            if owner not in sketches:
                continue
            choices = hits[owner]
            if w.view.pick_filter == "curve" and not w.selection.accepts(uid):
                continue
            path = self.open_subset(uid)
            if path is None:
                choices[owner] = owner
            else:
                choices.setdefault(frozenset(path.members), uid)
        return [uid for owner in owners
                for uid in (hits[owner].values() if owner in hits else (owner,))]

    def hover(self, uid, pick=None):
        p = self.p
        if p.window.editor is not p:
            return
        if p.active == "section" and p.collector.inferring and not p.applied:
            path = self.open_subset(uid)
            if path is not None:
                self.mark((uid,), path.members)
                return
        if p.active != "section_keys" or p.applied:
            self.clear()
            return
        if not uid:
            self.sync()
            return
        try:
            _fresh(p)
            rule = p.value("extent_rule")
            options = self.selection_options()
            visible = _visible(p)
            if self.settings.get("stop_at_intersection") and pick is None:
                from .section_bar import edge_point

                pick = edge_point(p, uid, p.window.view.mapFromGlobal(QCursor.pos()))
            key = (p.epoch, uid, rule, options, self.pending, visible,
                   tuple(pick) if pick is not None else None)
            if key not in self.cache:
                if len(self.cache) >= 64:
                    self.cache.clear()
                self.cache[key] = _resolve(p, uid, pick, first=self.bounded and not self.pending,
                                           visible=visible)
            result = self.cache[key]
            self.mark((self.pending, uid), result.members)
            p.window.prompt.setText(f"{rule} · {len(result.shape.Edges)} section edges")
        except ERRORS as exc:
            self.clear()
            p.window.prompt.setText(str(exc))
