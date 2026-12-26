"""Build an associative section from exact feature curves or a picked edge set."""

from PySide6.QtCore import QObject, QSignalBlocker
import Part

from core.dimension_inputs import declare
from core.geometry_datums import edge_token
from core.selection_rules import resolve
from core.units import Quantities
from modeling.extents.limits_edges import GROW, edge_names, expand
from ui.selection.selections import ObjectList


def _source(p, owner):
    box = p.fields["section"]
    if box.findData(owner) < 0:
        box.addItem("Edges · " + p.entries[owner]["name"], owner)
    p.set_value("section", owner)


def _labels(shape, keys):
    return zip(keys, edge_names(shape, keys))


def mount(p):
    extra = [(uid, name) for uid, name in p.options("section") if uid and "." not in uid]
    old = p.extent
    p.field("sections", old["sections"], widget=ObjectList(extra, old["sections"]), text="More curves")
    p.field("extent_rule", old["section_rule"] or "Single", ("Single", "Tangent", "Connected", "Face edges",
                                    "Outer edges of faces"), text="Edge rule")
    p.field("angle", old["angle"], text="Tangent limit (°)")
    keys = old["section_keys"]
    owner = p.args["section"]
    p.extent_owner = owner if keys else None
    labels = []
    if keys:
        _source(p, owner)
        labels = list(_labels(p.d.active.shapes[owner], keys))
    p.field("section_keys", keys, widget=ObjectList(labels, keys), text="Edge set")
    box = p.fields["section_keys"]
    box.setToolTip("Select seeds on one feature. Connected and Tangent grow from these seeds "
                   "on every update. Single uses only the listed edges.")
    p.edge_hover = EdgeHover(p)
    p.fields["extent_rule"].activated.connect(lambda *_: activate_rule(p))
    p.fields["angle"].textChanged.connect(p.edge_hover.angle_changed)
    picked = p.window.view.selected
    if not p.uid and ":Edge" in picked and picked.partition(":")[0] in p.eligible:
        select(p, picked)


def activate_rule(p):
    """Keep a regenerated preview visible when changing a populated seed rule."""
    if (p.value("section_keys") and p.value("extent_rule") in (*GROW, "Single")
            and p.change and not p.region_picker.running):
        p.active = "section_keys"
        p.window.set_filter("edge")
        p.window.display(p.change)
        p.edge_hover.sync()
        p.window.prompt.setText(f"{p.edge_hover.count} section edges. Choose Select Section Edges "
                                "to pick more seeds.")
    else:
        begin(p)


def begin(p):
    from .extent_options import cancel_region

    cancel_region(p)
    p.active = "section_keys"
    p.window.display()
    p.window.view.handle = None
    if p.uid and p.extent_owner:
        w = p.window
        items = [item for uid, item in w.scene_ids.items() if uid != p.uid]
        if p.extent_owner not in w.scene_ids:
            items.append(dict(id=p.extent_owner, shape=p.d.active.shapes[p.extent_owner]))
        w.view.scene.set_items(items)
        w.view.update()
    p.window.set_filter("face" if p.value("extent_rule") in ("Face edges", "Outer edges of faces")
                        else "edge")
    p.show_field("angle", p.value("extent_rule") == "Tangent")
    p.edge_hover.sync()
    p.window.prompt.setText("Hover to inspect the edge set. Pick a seed again to remove it.")


def select(p, uid):
    owner, _, sub = uid.partition(":")
    try:
        if owner not in p.eligible or owner not in p.d.active.shapes:
            raise ValueError("Pick a section edge in the Work Part")
        shape = p.d.active.shapes[owner]
        old = p.value("section_keys")
        if old and owner != p.extent_owner:
            raise ValueError("Clear the edge set before changing its source")
        rule = p.value("extent_rule")
        picked = (sub,) if rule in GROW else resolve(shape, rule, sub).edges
        if rule in GROW:
            expand(shape, rule, picked, _angle(p))
        tokens = [edge_token(shape, name, follow_rim=True) for name in picked]
        if tokens and all(k in old for k in tokens):
            keys = [k for k in old if k not in tokens]
        else:
            keys = list(dict.fromkeys([*old, *tokens]))
        if len(keys) > 512:
            raise ValueError("Select up to 512 edges")
        labels = list(_labels(shape, keys))
        box = p.fields["section_keys"]
        with QSignalBlocker(p.fields["section"]), QSignalBlocker(box):
            p.extent_owner = owner
            _source(p, owner)
            box.replace_options(labels)
            box.set_value(keys)
        p.input_changed()
        p.window.prompt.setText(f"{p.edge_hover.count} section edges on {p.entries[owner]['name']}"
                                if keys else "Pick a section edge or clear the selection channel")
    except (ValueError, IndexError, KeyError, RuntimeError, Part.OCCError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def reset(p):
    p.edge_hover.clear()
    p.extent_owner = None
    with QSignalBlocker(p.fields["section_keys"]):
        p.set_value("section_keys", [])
        p.fields["section_keys"].replace_options([])


def inputs(p, ref):
    """Return the same section membership for preview, point picking and commit."""
    values = {"section": ref}
    if p.value("sections"):
        values["sections"] = p.value("sections")
    if ref and ref == p.extent_owner:
        keys = p.value("section_keys")
        if not keys:
            raise ValueError("Pick section edges or choose another profile")
        values["section_keys"] = keys
        if p.value("extent_rule") in GROW:
            values["section_rule"] = p.value("extent_rule")
            if values["section_rule"] == "Tangent":
                values["angle"] = p.value("angle")
        if p.d.active.shapes[ref].Faces:
            values["keep_inputs"] = True
    return values


def _angle(p):
    if p.value("extent_rule") != "Tangent":
        return None
    values = p.linked_values.parameters()
    args, params, _ = declare(values, p.kind, {"angle": p.value("angle")})
    return Quantities(p.d.units, params if params is not None else values).read(args["angle"], "angle")


class EdgeHover(QObject):
    """Borrow the command's selection marks while the edge channel is armed."""

    def __init__(self, p):
        super().__init__(p)
        self.p = p
        self.count = 0
        self.marks = ()
        self.cache = {}
        p.window.view.hovered.connect(self.hover)

    def angle_changed(self):
        p = self.p
        if (not p.building and p.window.editor is p and p.active in ("angle", "section_keys")
                and not p.region_picker.running and not p.value("section_keys")):
            # The default profile can already be previewing a wall. Editing
            # the cutoff before picking a seed must leave its edges pickable.
            begin(p)

    def display(self, groups):
        view = self.p.window.view
        if groups != self.marks:
            view.selection_marks = self.marks = groups
            view.update()

    def clear(self):
        self.display(())

    def sync(self):
        p = self.p
        self.clear()
        keys = p.value("section_keys")
        self.count = len(keys)
        if not (p.extent_owner and keys):
            return
        rule = p.value("extent_rule")
        try:
            shape = p.d.active.shapes[p.extent_owner]
            seeds = tuple(edge_names(shape, keys))
            names = expand(shape, rule, seeds, _angle(p)) if rule in GROW else seeds
        except (ValueError, KeyError, IndexError, Part.OCCError, RuntimeError):
            return
        self.count = len(names)
        p.extent_rows["section_keys"].update_step(p.active == "section_keys", len(names), False)
        if p.active == "section_keys":
            self.mark(p.extent_owner, seeds, names)

    def mark(self, owner, seeds, names):
        primary = set(seeds)
        groups = []
        for role, members in (("seed", seeds), ("related", (k for k in names if k not in primary))):
            indices = tuple(int(k[4:]) for k in members)
            if indices:
                groups.append((owner, role, (), indices))
        self.display(tuple(groups))

    def hover(self, uid):
        p = self.p
        if p.window.editor is not p:
            return
        if p.active != "section_keys" or p.applied:
            self.clear()
            return
        owner, _, sub = uid.partition(":")
        if (p.epoch != (p.d.owner, p.d.revision, p.d.work)
                or owner not in p.eligible or owner not in p.d.active.shapes
                or (p.extent_owner and owner != p.extent_owner and p.value("section_keys"))):
            self.clear()
            return
        try:
            rule = p.value("extent_rule")
            shape = p.d.active.shapes[owner]
            angle = _angle(p)
            key = (p.epoch, owner, rule, sub, angle)
            if key not in self.cache:
                names = resolve(shape, rule, sub, angle_rad=angle).edges
                if len(names) > 512:
                    raise ValueError("Choose a smaller section with at most 512 edges")
                if len(self.cache) >= 64:
                    self.cache.clear()
                self.cache[key] = names
            names = self.cache[key]
            self.mark(owner, (sub,) if sub.startswith("Edge") else (), names)
            p.window.prompt.setText(f"{rule} · {len(names)} section edges on {p.entries[owner]['name']}")
        except (ValueError, IndexError, KeyError, RuntimeError, Part.OCCError) as exc:
            self.clear()
            p.window.prompt.setText(str(exc))
