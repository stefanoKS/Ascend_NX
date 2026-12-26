"""Selection steps and field order shared with the native sweep panels."""

from PySide6.QtCore import Qt, QSize
from PySide6.QtWidgets import QApplication, QPushButton, QToolButton

from core.geometry_datums import edge_token
from ui.editor import combo
from ui.selection.intent_bar import SelectRow
from ui.selection.selection_art import decorate_rule_button, decorate_station, refresh_artwork
from ui.selection.selections import ObjectList
from .sweep_tasks import _network_key


def split(p):
    p.swept_lists = {}
    p.network_edges = {}
    if p.kind == "swept":
        for k in ("section", "guide"):
            if p.args.get(k + "_keys"):
                p.swept_lists[k] = p.args[k + "s"]
                p.args[k + "s"] = []
    else:
        for k in ("sections", "guides"):
            p.swept_lists[k] = p.args.pop(k, [])
    p.swept_outline = p.args.get("section")
    p.swept_keys = list(p.args.get("section_keys", []))
    if p.kind == "sweep":
        p.swept_guide_owner = p.args.get("guide")
        p.swept_guide_keys = list(p.args.get("guide_keys", []))


def _arm(p, key):
    p.arm_list(key)
    if key in ("section", "guide", "sections", "guides"):
        p.window.prompt.setText("Select curves or edges for " + key)
    if key == "plane":
        p.window.set_filter("face")
    elif key == "direction":
        p.window.set_filter("axis")
    elif key in ("start_ref", "end_ref", "point_refs"):
        p.window.set_filter("point")
    p.window.display()
    sync(p)


def _clear(p, key):
    if getattr(getattr(p, "station_edit", None), "replacing", None):
        p.window.prompt.setText("Finish or cancel the current replacement.")
        return
    if key == "section":
        p.swept_keys.clear()
    if key == "guide":
        p.swept_guide_keys.clear()
        p.set_value("guide_edges", [])
    if key in p.swept_chains:
        p.set_value("chain_" + key, [])
    if not p.set_value(key, [] if key in ("sections", "guides", "point_refs") else ""):
        p.fields[key].setCurrentIndex(-1)
    _arm(p, key)


def _row(p, key, title, original=None, show=True):
    row = SelectRow(p, key, title, lambda: _arm(p, key), button=original)
    if key in ("guide", "guides"):
        decorate_station(row.select, "guide", p.window.tabs.dark)
    elif key in ("section", "sections"):
        decorate_rule_button(row.select, "Feature", p.window.tabs.dark)
    if original:
        original.clicked.connect(lambda: _arm(p, key))
    row.clear.clicked.disconnect()
    row.clear.clicked.connect(lambda: _clear(p, key))
    row.details.toggled.disconnect()
    row.details.setChecked(show)
    row.details.toggled.connect(lambda *_: p.input_changed())
    row.setToolTip("Select geometry in the work part. Expand the row to use the list.")
    p.swept_rows[key] = row
    return row


def _outline_item(p, owner):
    box = p.fields["section"]
    if box.findData(owner) < 0:
        box.addItem("Edges · " + p.entries[owner]["name"], owner)
    p.set_value("section", owner)


class Origins:
    def __init__(self, p, family):
        self.p = p
        self.family = family
        self.order = getattr(p, family + "_order")
        self.selected = dict(p.swept_inputs[family + "_origins"])
        self.menu = combo([])
        self.menu.setAccessibleName("Origin curve on closed " + family)
        self.menu.activated.connect(self.change)
        self.order.list.currentRowChanged.connect(self.refresh)

    def refresh(self, *_):
        item = self.order.list.currentItem()
        self.ref = item.data(Qt.UserRole) if item else None
        shape = self.p.d.active.shapes.get(self.ref)
        if self.ref in self.p.network_edges:
            from modeling.curve.station_path import station

            owner, key = self.p.network_edges[self.ref]
            try:
                shape = station(self.p.d.active.shapes, owner, key,
                                station_sources=getattr(self.p, "station_sources", ()))
            except (KeyError, ValueError, RuntimeError):
                # The ordinary feature evaluation reports an invalid support.
                shape = None
        enabled = False
        self.menu.clear()
        if shape and len(shape.Edges) > 1:
            from modeling.curves import wire

            try:
                loop = wire(shape)
                if loop.isClosed():
                    enabled = True
                    if self.ref in self.order.flips:
                        loop.reverse()
                    self.menu.addItem("Original start", 0)
                    for i, e in enumerate(loop.OrderedEdges, 1):
                        self.menu.addItem(f"Curve {i} · {e.Length:.5g} mm", i)
                    self.menu.setCurrentIndex(self.menu.findData(self.selected.get(self.ref, 0)))
            except (RuntimeError, ValueError):
                pass
        self.p.form.setRowVisible(self.menu, enabled and self.p.swept_rows[
            self.family + "s"].details.isChecked())

    def change(self, *_):
        if self.ref:
            self.selected[self.ref] = self.menu.currentData()
            self.p.input_changed()


def mount(p):
    """Reorder complete existing rows once. Caller widgets keep their connections."""
    f, form = p.fields, p.form
    swept = p.kind == "swept"
    p.swept_rows = {}
    p.swept_origins = {}
    p.swept_chains = {}
    p.swept_enabled = {}
    if swept:
        for family in ("section", "guide"):
            if family in p.swept_lists:
                ids = p.swept_lists[family]
                keys = p.sweep_opts[family + "_keys"]
                tokens = [_network_key(p, family, uid, key) for uid, key in zip(ids, keys)]
                order = getattr(p, family + "_order")
                order.flips = {tokens[i-1] for i in p.sweep_opts.get(family + "_reverse_rows", [])}
                origins = dict(p.swept_inputs[family + "_origins"])
                for i, token in enumerate(tokens, 1):
                    saved = f"@{family}{i}"
                    if saved in origins:
                        origins[token] = origins.pop(saved)
                    if family == "section" and saved in order.seams:
                        order.seams[token] = order.seams.pop(saved)
                p.swept_inputs[family + "_origins"] = origins
                p.set_value(family + "s", tokens)
    elif p.swept_keys:
        _outline_item(p, p.swept_outline)
    labels = {}
    while form.rowCount():
        item = form.takeRow(0)
        labels[item.fieldItem.widget()] = item.labelItem.widget() if item.labelItem else None

    groups = []

    def append(widget):
        label = labels.pop(widget, None)
        if label is not None:
            form.addRow(label, widget)
        else:
            form.addRow(widget)

    def group(title, keys, expanded=True):
        widgets = [f[k] if isinstance(k, str) else k for k in keys
                   if not isinstance(k, str) or k in f]
        if widgets:
            groups.append((widgets[0], title, expanded))
            for w in widgets:
                append(w)

    def select(key, text):
        return [_row(p, key, text), key]

    singles = {}
    for w in list(labels):
        if isinstance(w, QPushButton) and w.text().lower() in ("pick sections", "pick guides"):
            singles[w.text().split()[-1].lower()] = w
            labels.pop(w)
        elif not swept and w not in f.values() and w != p.begin_section:
            buttons = w.findChildren(QPushButton)
            if any(b.text() == "Pick section" for b in buttons):
                for b in buttons:
                    singles[b.text().split()[-1].lower()] = b
                labels.pop(w)
                w.hide()
                w.deleteLater()

    for family in ("section", "guide"):
        key = family + "s" if swept else family
        heading = "Guides (3 maximum)" if key == "guides" else key.capitalize()
        step = _row(p, key, "Pick " + key, singles.get(key))
        if swept:
            # The step already labels this list. Span both columns so the
            # station controls fit even beside a wide sketch support label.
            label = labels.pop(f[key], None)
            if label is not None:
                f[key].setAccessibleName(label.text())
                label.hide()
                label.deleteLater()
        group(heading, [step, key])
        if swept:
            f[key].list.setFixedHeight(68)
            append(getattr(p, family + "_order").control)
            origins = Origins(p, family)
            p.swept_origins[family] = origins
            form.addRow("Origin curve", origins.menu)
        else:
            ids = p.swept_lists[key + "s"]
            members = ObjectList(p.options(key + "s"), ids)
            members.list.setFixedHeight(48)
            # Nested Sketch routes to the main section through the presence
            # of its field. Keep extra curve members separate from that key.
            p.field("chain_" + key, ids, widget=members, text="Continue chain")
            toggle = QToolButton()
            toggle.setText("Chain")
            toggle.setAccessibleName("Chain more " + key + " curves")
            toggle.setToolTip("Add connected curves to the current " + key)
            toggle.setToolButtonStyle(Qt.ToolButtonIconOnly)
            toggle.setFixedSize(25, 23)
            toggle.setIconSize(QSize(18, 18))
            decorate_rule_button(toggle, "Connected", p.window.tabs.dark)
            toggle.setCheckable(True)
            toggle.setChecked(bool(ids))
            p.swept_chains[key] = toggle
            step.layout().insertWidget(2, toggle)
            toggle.toggled.connect(lambda _on, k=key: _chain_mode(p, k))
        if family == "section":
            append(f["sketch_support"])
            append(p.begin_section)
        elif not swept:
            append(p.pick_guide.parentWidget())
            append(f["guide_edges"])
    if swept:
        group("Spine", ["guide_spine", *select("source", "Select spine")], bool(p.value("guide_spine")))
        group("Section options", ["placement", "location_method", "interpolation_method", "stations",
                                  "anchor", "position", "parameter", "x", "y"])
        group("Alignment method", ["section_alignment", "align_bands",
                                   *select("point_refs", "Specify match points"), "align_points"])
    else:
        group("Offsets", ["first_offset", "second_offset"])
        group("Boolean", ["boolean", "target"])
        group("Settings", ["output", "chaining_tolerance", "distance_tolerance", "keep_inputs"])
        group("Section placement", ["placement", "anchor", "position", "parameter", "x", "y"])
        group("Location and alignment", ["interpolation_method", "section_alignment", "align_bands",
                                        *select("point_refs", "Specify match points"),
                                        "align_points", "guide_spine", *select("source", "Select spine")],
              bool(p.uid))
    orient = ["orientation_method", "orientation", "alignment", "axis", "path",
              *select("plane", "Select support face"), *select("direction", "Specify vector"),
              *select("second", "Select orientation curve"), *select("start_ref", "Specify aim point"),
              "angle_law", "rotation", "twist"]
    scale = ["rail_scale", "scale_by_guide", "scaling_method", *select("profile", "Select scale curve"),
             *select("end_ref", "Specify scale point"), "blend_law", "start_scale", "end_scale",
             "law_points", p.law_hint]
    if swept:
        group("Orientation method", orient, bool(p.uid))
        group("Scaling method", scale, bool(p.uid))
        group("Settings", ["output", "split_output", "preserve_shape", "keep_inputs"])
    else:
        group("Orientation and scaling", orient + scale, bool(p.uid))
    group("Rebuild and tolerance", ["section_rebuild", "section_degree", "section_segments",
                                     "guide_rebuild", "guide_degree", "guide_segments",
                                     *(["distance_tolerance"] if swept else []), "angle_tolerance"],
          any(p.value(k + "_rebuild") != "None" for k in ("section", "guide")))
    group("Guide limits and additional options", ["reverse", "reverse_spine", "reverse_third",
          "auto_orient", "path_start", "path_end", "transition", "section_offset", "thickness",
          "symmetric"], bool(p.uid))
    if swept:
        group("Boolean", ["boolean", "target"], p.value("boolean") != "New")
    for widget in list(labels):
        append(widget)
    form.split_sections(groups)
    if not p.active or p.active not in p.swept_rows:
        p.active = "sections" if swept else "section"


def _chain_mode(p, key):
    _arm(p, key)
    p.input_changed()


def sync(p):
    from ui.selection.station_art import decorate_controls

    for key, row in p.swept_rows.items():
        visible = p.swept_enabled.get(key, True)
        value = p.value(key)
        count = len(value) if isinstance(value, list) else int(bool(value))
        if key == "section" and p.swept_keys:
            count = len(p.swept_keys)
        if key == "guide":
            count = len(p.swept_guide_keys) or len(p.value("guide_edges")) or count
        if key in p.swept_chains and p.swept_chains[key].isChecked():
            count += len(p.value("chain_" + key))
        row.update_step(key == p.active, count)
        row.details.setText("−" if row.details.isChecked() else "+")
        p.form.setRowVisible(row, visible)
        p.show_field(key, visible and row.details.isChecked())
        if key in p.swept_chains:
            toggle = p.swept_chains[key]
            chain = p.fields["chain_" + key]
            if not chain.add_button.property("selectionArtwork"):
                decorate_controls(chain, p.window.tabs.dark, continuation=True)
            active = key == p.active
            if toggle.property("keepContrast") != active:
                toggle.setProperty("keepContrast", active)
                refresh_artwork(toggle, p.window.tabs.dark)
                toggle.setStyleSheet("QToolButton {color:#162933; padding:0;}"
                                     "QToolButton:checked {background:#ffeb9b; border:1px solid #947200;}"
                                     if active else "QToolButton {padding:0;}"
                                     "QToolButton:checked {border:2px solid #00958d;}")
            p.show_field("chain_" + key, toggle.isChecked())
        if key in ("sections", "guides"):
            order = getattr(p, key[:-1] + "_order")
            if not row.details.isChecked():
                p.form.setRowVisible(order.control, False)
            p.swept_origins[key[:-1]].refresh()


def take(p, uid):
    key = p.active
    if key not in ("sections", "guides", "section", "guide") or key not in p.swept_rows:
        return False
    owner, _, sub = uid.partition(":")
    shape = p.d.active.shapes.get(owner)
    if owner not in p.eligible or shape is None:
        return False
    edge = sub.startswith("Edge")
    remove = QApplication.keyboardModifiers() & Qt.ShiftModifier
    if (key in p.swept_chains and p.swept_chains[key].isChecked()
            and p.value(key) and owner != p.value(key) and not shape.Faces):
        extra = p.fields["chain_" + key]
        if remove:
            extra.set_value([item for item in extra.value() if item != owner])
        else:
            extra.add(owner)
        return True
    if key == "guide" and edge and shape.Faces:
        return False  # Let the existing tangent guide collector bind its edge references.
    if key in ("sections", "guides"):
        ref = owner
        if edge and shape.Faces:
            ref = _network_key(p, key[:-1], owner, edge_token(shape, sub))
        box = p.fields[key]
        ids = box.value()
        if remove and ref in ids:
            box.set_value([k for k in ids if k != ref])
        elif key == "guides" and len(ids) >= 3 and ref not in ids:
            raise ValueError("Swept accepts up to three guides")
        elif ref not in ids and not box.add(ref):
            raise ValueError("Select a curve or an edge in the work part")
        return True
    if key == "section" and edge and shape.Faces:
        token = edge_token(shape, sub)
        if owner != p.swept_outline:
            p.swept_outline, p.swept_keys = owner, []
        if remove:
            p.swept_keys = [k for k in p.swept_keys if k != token]
        elif token not in p.swept_keys:
            p.swept_keys.append(token)
        if p.swept_keys:
            _outline_item(p, owner)
        else:
            p.set_value(key, "")
        p.input_changed()
        return True
    if not shape.Faces and shape.Edges:
        return p.set_value(key, owner)
    return False


def arguments(p, args):
    if p.kind == "sweep":
        for key, button in p.swept_chains.items():
            if button.isChecked() and p.value("chain_" + key):
                args[key + "s"] = p.value("chain_" + key)
        if args["section"] == p.swept_outline and p.swept_keys:
            args.update(section_keys=p.swept_keys.copy(), keep_inputs=True)
        elif args["section"] != p.swept_outline:
            p.swept_keys.clear()
        if args["guide"] == p.swept_guide_owner and p.swept_guide_keys:
            if args.get("guide_edges"):
                raise ValueError("Clear the body edge points or reselect the guide chain")
            args.update(guide_keys=p.swept_guide_keys.copy(), keep_inputs=True)
        elif args["guide"] != p.swept_guide_owner:
            p.swept_guide_keys.clear()
        return
    for family in ("section", "guide"):
        key = family + "s"
        ids = args[key]
        # The editor follows a pick through row moves. The builder resolves
        # keyed paths by their current position and whole features by owner.
        names = {uid: f"@{family}{i}" if uid in p.network_edges else uid
                 for i, uid in enumerate(ids, 1)}
        values = p.swept_origins[family].selected
        origins = {name: values[uid] for uid, name in names.items() if values.get(uid)}
        if origins:
            args[family + "_origins"] = origins
        if family == "section" and "seams" in args:
            args["seams"] = {names[uid]: value for uid, value in args["seams"].items()}
        pairs = [p.network_edges.get(uid, (uid, "")) for uid in ids]
        if any(token for _, token in pairs):
            args[key] = [owner for owner, _ in pairs]
            args[family + "_keys"] = [token for _, token in pairs]
            args["keep_inputs"] = True
            flips = args.pop(family + "_flips", ())
            if flips:
                args[family + "_reverse_rows"] = [i for i, k in enumerate(ids, 1) if k in flips]
