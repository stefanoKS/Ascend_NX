"""Thicken controls for the shared PartTask preview and edit transaction."""

from math import radians

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtWidgets import QCheckBox, QLineEdit

from core.units import Quantities
from modeling.surface.thicken import sources
from modeling.surface.thicken_selection import (
    RULES, boundary_refs, encode_chains, expand, support, token_for,
)
from . import thicken_feedback
from .thicken_chains import Chains
from .surface_picks import pick_row
from ui.editor import button, combo, label, row
from ui.selection.selections import ObjectList


def split(p):
    p.wall_args, p.args = p.args, {}
    p.wall_pick = "source"
    p.wall_pending_seed = False


def _arm(p, mode):
    thicken_feedback.reset_review(p)
    p.wall_pick = mode
    if getattr(p, "collector", None):
        if p.collector.supports_review:
            p.collector.show_result = False
        p.collector.update()
    w = p.window
    w.set_filter({"source": "sheet", "receiver": "solid", "loop": "curve"}.get(mode, "face"))
    if mode in ("region", "loop"):
        p.toggle_dimensions(False)
    thicken_feedback.mark_sources(p)
    w.display()
    if p.uid and not p.collector.supports_review:
        # Local treatment and chain picks do not use the result toggle.
        p.collector.restore_edit_inputs(w.scene_ids)
        w.view.scene.set_items(list(w.scene_ids.values()))
        w.view.update()
    w.prompt.setText({
        "face": "Select a face to add to the wall",
        "source": "Select a sheet to add to the wall",
        "receiver": "Pick the solid to modify",
        "region": "Select a face in the wall, then choose Pierce or an offset set",
        "loop": "Select a closed curve on a source face, then choose its treatment",
        "chain": "Pick edges or curve features around a closed region, then finish the chain",
    }[mode])


def _selected(p):
    if p.uid:
        return [uid + ":" + key for uid, key in sources(p.wall_args)]
    w = p.window
    uid, _, sub = w.view.selected.partition(":")
    if uid in p.wall_shapes and sub.startswith("Face"):
        try:
            return [uid + ":" + token_for(p.wall_shapes[uid], sub)]
        except ValueError as exc:
            w.prompt.setText(str(exc))
            return []
    ids = [k for k in w.selected_ids() if k in p.wall_shapes and not p.wall_shapes[k].Solids]
    if not ids and not uid and len(p.wall_shapes) == 1:
        ids = [k for k, shape in p.wall_shapes.items() if not shape.Solids]
    return [k + ":" for k in ids]


def _title(p, ref):
    uid, _, token = ref.partition(":")
    name = p.entries[uid]["name"]
    if not token:
        return name
    shape = p.wall_shapes[uid]
    face = support(shape, token)
    number = next(i for i, item in enumerate(shape.Faces, 1) if face.isSame(item))
    return f"{name} / {token.split(' ')[0]} (Face {number})"


def _index(box, key):
    # Qt's QVariant comparison does not match equivalent Python tuples.
    return next((i for i in range(box.count()) if box.itemData(i) == key), -1)


def _current(p):
    item = p.wall_sources.list.currentItem()
    return item.data(Qt.UserRole) if item else None


def _selected_rule(p):
    ref = _current(p)
    if ref:
        with QSignalBlocker(p.fields["face_rule"]):
            p.set_value("face_rule", p.wall_rules.get(ref, "Faces"))
        if p.wall_pending_seed and not p.wall_sources.signalsBlocked():
            _sources_changed(p)


def _sources_changed(p):
    p.wall_pending_seed = False
    p.collector.show_result = bool(p.wall_sources.value())
    p.input_changed()


def _change_rule(p):
    ref = _current(p)
    if p.wall_pending_seed:
        p.collector.show_result = True
    p.wall_pending_seed = False
    if ref and ref.partition(":")[2]:
        p.wall_rules[ref] = p.value("face_rule")
    if p.wall_pick in ("face", "source") and p.value("face_rule") != "Faces":
        p.wall_pick = "face"
        p.window.set_filter("face")
        if ref and not ref.partition(":")[2]:
            # A growth rule needs an actual seed. Keep the whole sheet for
            # recovery but never commit it while waiting for this pick.
            p.wall_pending_seed = True
            p.collector.show_result = False
    if hasattr(p, "wall_sets"):
        p.wall_sets.update()


def tangent_angle(p):
    """Read the form's actual angle, including a named expression, in radians."""
    from core.dimension_inputs import declare

    values = p.linked_values.parameters()
    args, params, _ = declare(values, p.kind, {"angle": p.value("angle")})
    return Quantities(p.d.units, params if params is not None else values).read(args["angle"], "angle")


def _members(p, ref):
    uid, _, key = ref.partition(":")
    shape = p.wall_shapes[uid]
    rule = p.wall_rules.get(ref, "Faces")
    angle = None
    if rule == "Tangent faces":
        try:
            angle = tangent_angle(p)
        except ValueError:
            return []
    try:
        return expand(shape, key, rule, angle)
    except ValueError:
        return []


class _WallSources(ObjectList):
    """Check a proposed group against the actual faces before changing the list."""

    def __init__(self, p, options, selected):
        super().__init__(options, selected)
        self.panel = p

    def validate_order(self, order, rule=None, angle=None):
        # Selection Options stages a rule for the focused seed and an angle
        # shared by all tangent seeds. Whole sheets always mean every face.
        p = self.panel
        revisions = {_current(p): rule} if rule else {}
        self.check_members(order, revisions, radians(angle) if angle is not None else None)

    def check_members(self, order, revisions, angle=None):
        p = self.panel
        seen = set()
        for ref in order:
            owner, _, token = ref.partition(":")
            rule = revisions.get(ref, p.wall_rules.get(ref, "Faces")) if token else "Faces"
            if rule == "Tangent faces" and angle is None:
                angle = tangent_angle(p)
            for number in expand(p.wall_shapes[owner], token, rule, angle):
                if (owner, number) in seen:
                    name = p.entries[owner]["name"]
                    raise ValueError(f"{name} / Face {number} is already selected. "
                                     "Remove the overlapping source or narrow its rule.")
                seen.add((owner, number))

    def add(self, uid):
        if not self.signalsBlocked() and uid in self.options:
            try:
                self.validate_order([*self.value(), uid])
            except ValueError as exc:
                self.panel.window.prompt.setText(str(exc))
                return False
        return super().add(uid)


class _Sets:
    """Bind overrides to source identities while the ordered input list changes."""

    def __init__(self, p, selected):
        self.p = p
        a = p.wall_args
        self.assigned = {}
        self.limits = []
        self.strings = {}
        self.loops = {k: p.entries[k]["name"] for k in p.eligible
                      if k in p.d.active.shapes and k not in p.wall_shapes
                      and p.d.active.shapes[k].Edges}
        boundaries = []
        for chain in boundary_refs(a):
            boundaries.append(chain[0][0] if len(chain) == 1 and not chain[0][1]
                              else self.add_chain(chain))
        for i, group in enumerate([{"faces": a.get("pierce", [])}, *a.get("regions", [])]):
            for slot, token in group["faces"]:
                if slot == "boundary":
                    self.assigned["boundary", boundaries[token]] = i
                else:
                    ref = selected[slot]
                    uid, _, key = ref.partition(":")
                    if (key and p.wall_rules.get(ref, "Faces") == "Faces") or len(p.wall_shapes[uid].Faces) == 1:
                        token = ""
                    self.assigned[ref, token] = i
            if i:
                self.limits.append([group.get("first_offset", group.get("distance")),
                                    group.get("second_offset", 0), group.get("reverse", False)])
        self.face = combo([])
        self.face.setAccessibleName("Face or closed boundary")
        self.face.setToolTip("Select a face, sheet or closed curve lying on a face.")
        self.role = combo([])
        self.role.setAccessibleName("Region treatment")
        self.first, self.second = QLineEdit(), QLineEdit()
        for i, box in enumerate((self.first, self.second)):
            box.setAccessibleName(f"Set offset {i+1}")
            box.setMinimumWidth(40)
            box.textChanged.connect(self.changed)
        self.remove = button("Delete set", self.delete)
        self.clear = button("Remove region", self.clear_region)
        self.clear.setToolTip("Use the main offsets here. Keep other members of the set.")
        self.add = button("New set", self.create)
        self.pick = button("Pick face", lambda: _arm(p, "region"))
        self.pick_loop = button("Pick boundary", lambda: _arm(p, "loop"))
        self.pick_loop.setEnabled(bool(self.loops))
        self.values = row(self.first, self.second)
        self.reverse = QCheckBox("Reverse this set")
        self.reverse.toggled.connect(self.changed)
        p.form.addRow(self.face)
        p.form.addRow(row(self.pick, self.pick_loop))
        self.chains = Chains(p, self)
        p.form.addRow(label("Choose a source or a closed curve on it, then assign a treatment."))
        p.form.addRow("Treatment", self.role)
        p.form.addRow(self.clear)
        p.form.addRow(row(self.add, self.remove))
        p.form.addRow("Offsets 1 / 2", self.values)
        p.form.addRow(self.reverse)
        self.face.currentIndexChanged.connect(self.show)
        self.role.currentIndexChanged.connect(self.assign)
        self.update()

    def add_chain(self, members):
        n = 1
        while f"chain_{n}" in self.strings or f"chain_{n}" in self.loops:
            n += 1
        key = f"chain_{n}"
        self.strings[key] = tuple(members)
        return key

    def update(self):
        selected = self.p.wall_sources.value()
        current = self.face.currentData()
        marks = []
        self.assigned = {k: v for k, v in self.assigned.items()
                         if k[0] in selected or k[0] == "boundary"}
        with QSignalBlocker(self.face):
            self.face.clear()
            for row_index, ref in enumerate(selected):
                uid, _, key = ref.partition(":")
                name = _title(self.p, ref)
                members = _members(self.p, ref)
                if members and key:
                    marks.append((uid, "seed", (members[0],), ()))
                related = members[1:] if key else members
                if related:
                    marks.append((uid, "related" if key else "picked", tuple(related), ()))
                rule = self.p.wall_rules.get(ref, "Faces")
                if rule != "Faces":
                    name = f"{name} · {rule} ({len(members)})"
                self.p.wall_sources.list.item(row_index).setText(name)
                self.face.addItem(name, (ref, ""))
                shape = self.p.wall_shapes[uid]
                if (not key or rule != "Faces") and len(shape.Faces) > 1:
                    for number in members:
                        try:
                            token = token_for(shape, f"Face{number}")
                        except ValueError:
                            continue
                        self.face.addItem(name + f" / Face {number}", (ref, token))
            for uid, name in self.loops.items():
                self.face.addItem("Boundary / " + name, ("boundary", uid))
            for i, (uid, members) in enumerate(self.strings.items(), 1):
                self.face.addItem(f"Chain {i} · {len(members)} picks", ("boundary", uid))
            # Narrowing a rule may exclude an existing override. Expose it
            # for removal rather than dropping it or redirecting the set.
            for ref in self.assigned:
                if _index(self.face, ref) < 0:
                    self.face.addItem("Previous face · clear or restore the rule", ref)
            self.face.setCurrentIndex(max(0, _index(self.face, current)))
        self.p.wall_marks = tuple(marks)
        thicken_feedback.mark_sources(self.p)
        self.show()

    def show(self):
        current = self.face.currentData()
        enabled = current is not None
        index = self.assigned.get(current, -1)
        with QSignalBlocker(self.role):
            self.role.clear()
            self.role.addItem("Main offsets", -1)
            self.role.addItem("Pierce", 0)
            for i in range(1, len(self.limits) + 1):
                self.role.addItem(f"Set {i}", i)
            self.role.setCurrentIndex(index + 1)
        self.role.setEnabled(enabled)
        self.add.setEnabled(enabled)
        self.remove.setEnabled(index > 0)
        self.chains.edit.setEnabled(not self.chains.active and index >= 0 and current[0] == "boundary")
        self.p.form.setRowVisible(self.clear, index >= 0)
        self.p.form.setRowVisible(self.values, index > 0)
        self.p.form.setRowVisible(self.reverse, index > 0)
        self.titles()
        if index > 0:
            with QSignalBlocker(self.reverse):
                self.reverse.setChecked(self.limits[index-1][2])
            for box, value in zip((self.first, self.second), self.limits[index-1]):
                with QSignalBlocker(box):
                    box.setText(str(value))

    def titles(self):
        for i in range(self.face.count()):
            title = self.face.itemText(i).split("  →  ")[0]
            group = self.assigned.get(self.face.itemData(i))
            if group == 0:
                title += "  →  Pierce"
            elif group:
                first, second, reverse = self.limits[group-1]
                title += f"  →  Set {group} ({first}, {second})"
                if reverse:
                    title += " reversed"
            self.face.setItemText(i, title)
            self.face.setItemData(i, title, Qt.ToolTipRole)

    def changed(self):
        index = self.role.currentData()
        if index > 0:
            self.limits[index-1] = [self.first.text().strip(), self.second.text().strip(),
                                    self.reverse.isChecked()]
            self.titles()
            self.p.input_changed()

    def assign(self):
        key = self.face.currentData()
        index = self.role.currentData()
        if index == -1:
            self.assigned.pop(key, None)
            self.update()
        else:
            self.assigned[key] = index
            self.show()
        self.p.input_changed()

    def clear_region(self):
        key = self.face.currentData()
        self.assigned.pop(key, None)
        if key and key[0] == "boundary":
            self.strings.pop(key[1], None)
        self.update()
        self.p.input_changed()

    def create(self):
        from core.dimension_inputs import reference

        first = reference(self.p.value("distance"))
        second = reference(self.p.value("second_offset"))
        if self.p.value("symmetric"):
            first, second = f"({first}) / 2", f"-({first}) / 2"
        self.limits.append([first, second, False])
        self.assigned[self.face.currentData()] = len(self.limits)
        self.show()
        self.first.selectAll()
        self.first.setFocus()
        self.p.input_changed()

    def delete(self):
        index = self.role.currentData()
        self.limits.pop(index-1)
        self.assigned = {k: v - (v > index) for k, v in self.assigned.items() if v != index}
        self.update()
        self.p.input_changed()

    def arguments(self, selected):
        groups = {}
        boundaries = []
        for (ref, token), index in self.assigned.items():
            if ref == "boundary":
                region = ["boundary", len(boundaries)]
                boundaries.append(token)
            else:
                region = [selected.index(ref), token]
            groups.setdefault(index, []).append(region)
        regions = [dict(faces=groups[i], distance=pair[0], second_offset=pair[1], reverse=pair[2])
                   for i, pair in enumerate(self.limits, 1) if i in groups]
        if not any(key in self.strings for key in boundaries):
            return groups.get(0, []), regions, boundaries, []
        owners, chains = encode_chains(self.strings.get(key, ((key, ""),)) for key in boundaries)
        return groups.get(0, []), regions, owners, chains


def mount(p):
    a = p.wall_args
    shapes = p.d.active.shapes
    p.wall_shapes = {k: shapes[k] for k in p.eligible if k in shapes and shapes[k].Faces}
    selected = _selected(p)
    if not selected:
        p.wall_pick = "face"
    p.wall_rules = dict(zip(selected, a.get("face_rules", ["Faces"] * len(selected))))
    options = {k + ":": p.entries[k]["name"] for k, s in p.wall_shapes.items() if not s.Solids}
    options.update((ref, _title(p, ref)) for ref in selected)
    p.wall_sources = _WallSources(p, options.items(), selected)
    p.wall_sources.list.setFixedHeight(54)
    p.wall_sources.list.setAccessibleName("Selected sheets and faces")
    p.wall_sources.menu.setAccessibleName("Add sheet")
    p.wall_sources.menu.setToolTip("Choose a sheet or a previously picked face, then click +.")
    p.form.addRow(p.wall_sources)
    initial = p.wall_rules.get(selected[-1], "Faces") if selected else "Faces"
    titles = {"Faces": "Single Face", "Adjacent faces": "Face and Adjacent Faces"}
    rules = combo([(key, titles.get(key, key)) for key in RULES], initial)
    rules.currentIndexChanged.connect(lambda: _change_rule(p))
    p.field("face_rule", initial, widget=rules, text="Face rule")
    rules.setToolTip("Select a face row to change its rule. Whole sheets always use every face.")
    p.wall_sources.list.currentRowChanged.connect(lambda *_: _selected_rule(p))
    p.field("angle", a.get("angle", "0.5 deg"), text="Tangent angle (°)")
    p.pick_sheet = button("Pick sheet", lambda: _arm(p, "source"))
    # Share the row with the face picker without pushing its target offscreen.
    p.pick_sheet.setStyleSheet("QPushButton {padding:3px 2px; font-size:12px;}")
    p.pick_face = button("Pick face", lambda: _arm(p, "face"))
    p.wall_step = pick_row(p, "wall", "Select Face or Sheet", p.pick_face,
                           lambda: _arm(p,"source" if p.wall_pick == "source" else "face"),
                           values=p.wall_sources)
    p.wall_step.layout().insertWidget(2,p.pick_sheet)
    p.form.addRow(p.wall_step)
    p.review_faces = button("Review faces", lambda: thicken_feedback.review_faces(p))
    p.review_faces.setCheckable(True)
    p.form.addRow(p.review_faces)
    p.field("distance", a.get("first_offset", a["distance"]), text="Offset 1")
    p.field("second_offset", a.get("second_offset", 0), text="Offset 2")
    p.field("reverse", a.get("reverse", False), text="Reverse normal")
    p.field("symmetric", a["symmetric"], text="Symmetric total thickness")
    p.form.addRow(label("Both offsets start at the face. Negative values go against the normal."))
    p.wall_sets = _Sets(p, selected)
    p.fields["angle"].textChanged.connect(p.wall_sets.update)
    p.wall_sources.changed.connect(p.wall_sets.update)
    p.wall_sources.changed.connect(lambda: _sources_changed(p))
    p.field("boolean", a.get("boolean", "New"), ("New", "Unite", "Subtract", "Intersect"),
            text="Operation")
    solids = [(k, p.entries[k]["name"]) for k, s in p.wall_shapes.items() if s.Solids]
    p.field("tool", a.get("tool", ""), [("", "Choose a solid"), *solids], text="Target")
    p.pick_receiver = button("Pick target solid", lambda: _arm(p, "receiver"))
    p.receiver_step = pick_row(p,"tool","Pick target solid",p.pick_receiver,
                               lambda: _arm(p,"receiver"), values=p.fields["tool"])
    p.form.addRow(p.receiver_step)
    p.field("tolerance", a.get("tolerance", "0.000001 mm"), text="Tolerance")
    p.field("heal_gaps", a.get("heal_gaps", False), text="Heal gaps within tolerance")
    p.field("extend_repair", a.get("extend_repair", False), text="Allow up to 10 × tolerance")
    p.repair_hint = label("Only matching, free straight edges on aligned planes can move to "
                          "their midline. Inspect each join before accepting.")
    p.form.addRow(p.repair_hint)
    p.form.split_sections([
        (p.wall_sources, "Faces and sheets", True),
        (p.fields["distance"], "Offsets", True),
        (p.wall_sets.face, "Piercing and variable offsets", bool(a.get("regions") or a.get("pierce"))),
        (p.fields["boolean"], "Boolean", True),
        (p.fields["tolerance"], "Settings", bool(a.get("heal_gaps"))),
    ])
    p.wall_sets.show()
    p.wall_sets.chains.refresh()
    thicken_feedback.mount(p)
    p.show_failure = button("Show failure data", lambda: thicken_feedback.report(p))
    p.layout_main.insertWidget(p.layout_main.indexOf(p.feedback), p.show_failure)
    p.show_failure.hide()


def take(p, uid):
    if p.epoch != (p.d.owner, p.d.revision, p.d.work):
        p.window.prompt.setText("The model changed. Cancel and reopen Thicken.")
        return True
    if p.wall_sets.chains.active:
        return p.wall_sets.chains.take(uid)
    owner, _, sub = uid.partition(":")
    if p.wall_pick == "loop" and owner in p.wall_sets.loops:
        box = p.wall_sets.face
        box.setCurrentIndex(_index(box, ("boundary", owner)))
        return True
    shape = p.wall_shapes.get(owner)
    try:
        if p.wall_pick == "loop":
            raise ValueError("Pick a closed curve in the work part")
        if not shape:
            raise ValueError("Select an earlier body in the work part")
        if p.wall_pick == "receiver":
            if not shape.Solids:
                raise ValueError("Pick a solid Boolean target")
            p.collector.show_result = True
            p.set_value("tool", owner)
            return True
        if sub and not sub.startswith("Face"):
            raise ValueError("Pick a face or sheet")
        key = token_for(shape, sub) if sub else ""
        if (p.wall_pick == "region" or (p.wall_pick == "face" and p.window.filter.currentData() != "sheet")) and not key:
            raise ValueError("Pick a face in the view")
        ref = owner + ":" + key
        if p.wall_pick == "region":
            box = p.wall_sets.face
            members = [(item, key) for item in p.wall_sources.value()
                       if item.partition(":")[0] == owner and p.wall_rules.get(item) != "Faces"]
            for entry in (*members, (ref, ""), (owner + ":", key), (owner + ":", "")):
                if entry == (owner + ":", "") and len(shape.Faces) > 1:
                    continue
                index = _index(box, entry)
                if index >= 0:
                    box.setCurrentIndex(index)
                    return True
            raise ValueError("Pick a face belonging to the current selection")
        if not key and shape.Solids:
            raise ValueError("Pick an individual face on a solid")
        items = p.wall_sources
        if ref in items.value():
            raise ValueError("That source is already selected")
        whole = owner + ":"
        rows = items.value()
        replacing = key and whole in rows
        if replacing:
            if any(source == whole for source, _ in p.wall_sets.assigned):
                raise ValueError("Remove the whole sheet's region treatments before picking a seed")
            index = rows.index(whole)
            rows[index] = ref
        else:
            rows.append(ref)
        rule = p.value("face_rule") if key else "Faces"
        items.check_members(rows, {ref: rule})
        p.wall_rules[ref] = rule
        if ref not in items.options:
            items.options[ref] = _title(p, ref)
            items.menu.addItem(items.options[ref], ref)
        items.set_value(rows)
        if replacing:
            items.list.setCurrentRow(index)
    except (ValueError, RuntimeError, IndexError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    thicken_feedback.schedule(p, args)
    if p.wall_sets.chains.active:
        thicken_feedback.mark_sources(p)
        raise ValueError("Finish the region chain or cancel its selection")
    symmetric = p.value("symmetric")
    p.show_field("second_offset", not symmetric)
    p.form.labelForField(p.fields["distance"]).setText("Thickness" if symmetric else "Offset 1")
    boolean = p.value("boolean")
    p.show_field("tool", boolean != "New")
    p.form.setRowVisible(p.receiver_step, boolean != "New")
    if boolean == "New" and p.wall_pick == "receiver":
        p.wall_pick = "face" if any(ref.partition(":")[2] for ref in p.wall_sources.value()) else "source"
        p.window.set_filter("face" if p.wall_pick == "face" else "sheet")
    thicken_feedback.mark_sources(p)
    selected = p.wall_sources.value()
    rules = [p.wall_rules.get(ref, "Faces") for ref in selected]
    p.form.setRowVisible(p.review_faces, len(selected) > 1 or any(r != "Faces" for r in rules))
    p.show_field("angle", "Tangent faces" in rules or p.value("face_rule") == "Tangent faces")
    heal = p.value("heal_gaps")
    p.show_field("extend_repair", heal)
    p.form.setRowVisible(p.repair_hint, heal and p.value("extend_repair"))
    if not selected:
        raise ValueError("Select at least one face or sheet")
    if p.wall_pending_seed:
        raise ValueError("Pick a seed face for this rule, or choose Single Face to keep the sheet")
    owners, keys = zip(*(ref.split(":", 1) for ref in selected))
    args.update(target=owners[0], distance=p.value("distance"), symmetric=symmetric)
    pierce, regions, boundaries, chains = p.wall_sets.arguments(selected)
    p.show_field("reverse", not symmetric or bool(regions))
    second = 0 if symmetric else p.value("second_offset")
    if (len(selected) == 1 and not keys[0] and not pierce and not regions
            and not p.value("reverse") and second == 0 and boolean == "New"
            and not p.value("heal_gaps") and p.value("tolerance") == "0.000001 mm"):
        return args
    args.update(tools=list(owners[1:]), face_keys=list(keys), second_offset=second,
                reverse=p.value("reverse"), pierce=pierce, regions=regions,
                tolerance=p.value("tolerance"), heal_gaps=p.value("heal_gaps"), boolean=boolean)
    if boundaries:
        args["targets"] = boundaries
    if chains:
        args["boundary_chains"] = chains
    if any(rule != "Faces" for rule in rules):
        args["face_rules"] = rules
    if "Tangent faces" in rules:
        args["angle"] = p.value("angle")
    if heal and p.value("extend_repair"):
        args["extend_repair"] = True
    if boolean != "New":
        args["tool"] = p.value("tool")
    return args
