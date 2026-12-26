"""Shared sweep controls. Keep the original curve lists and command caller alive."""

from core.frames import along
from core.picks import midpoints
from modeling.fields import DEFAULTS
from modeling.sections import Inputs
from modeling.sweep.sweep_options import ALIGNMENTS, EXTRAS, OPERATIONS as OPERATIONS, path_input, bind
from modeling.sweep.sweep_profiles import _station
from ui.editor import button, combo, row, label
from ui.selection.selection_art import decorate_rule_button, decorate_rules
from modeling.sweep.sweep_alignment import ANCHORS, MESH, PAIRING
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QLineEdit, QLabel

_PIPES = ("tube", "variational_sweep")
_PROFILES = ("sweep", "swept")


def split(p):
    standards = DEFAULTS[p.kind]
    p.sweep_opts = {
        key: p.args.pop(key) for key in list(p.args) if key in EXTRAS and key not in standards
    }
    # Through Curves and Through Curve Mesh may already have collected a
    # nonplanar starting face. That support is independent of Sketch Section.
    if not p.uid:
        owner, _, sub = p.window.view.selected.partition(":")
        source = p.d.active.shapes.get(owner)
        if sub.startswith("Face") and source is not None:
            import Part
            if isinstance(source.getElement(sub).Surface, Part.Plane):
                p.support = p.window.preselected_plane() or p.support
        else:
            p.support = p.window.preselected_plane() or p.support
    for key in ("output", "boolean", "target"):
        p.args.setdefault(key, p.sweep_opts.get(key, EXTRAS[key]))
    if p.kind == "curve_mesh":
        p.args.pop("output", None)
    if p.kind in ("swept", "curve_mesh") and not p.uid:
        # Both ordered collectors accept the same curve types. Do not double-select.
        p.args["guides"] = []
    if p.kind == "curve_mesh":
        p.network_edges = {}
        p.network_rows = {}
        if not p.uid and ":Edge" in p.window.view.selected:
            # A tree preselection also includes the whole sketch or path.
            # _network_mount adds the picked edge after creating the collectors.
            owner = p.window.view.selected.partition(":")[0]
            shape = p.d.active.shapes.get(owner)
            if shape is not None and len(shape.Edges) > 1:
                p.args["sections"] = [u for u in p.args["sections"] if u != owner]
        for family in ("section", "guide"):
            if p.sweep_opts.get(family + "_keys"):
                p.network_rows[family] = p.args[family + "s"]
                p.args[family + "s"] = []
    if isinstance(p.sweep_opts.get("stations"), (tuple, list)):
        p.sweep_opts["stations"] = ", ".join(map(str, p.sweep_opts["stations"]))
    if p.kind == "sweep" and not p.uid and p.args["guide"] == p.args["section"]:
        alternatives = [k for k, _ in p.options("section") if k and k != p.args["guide"]]
        # An explicit selection takes the section slot, even for an open sheet
        # profile. Retain guide-first authoring when it is the only object.
        if alternatives and p.window.selected_id() == p.args["section"]:
            p.args["guide"] = next(
                (key for key in alternatives if not p.d.active.shapes[key].isClosed()),
                alternatives[0],
            )
        else:
            p.args["section"] = next(iter(alternatives), "")
    if p.kind == "sweep" and not p.uid and p.args["output"] == "Solid":
        guide = p.d.active.shapes.get(p.args["guide"])
        section = p.d.active.shapes.get(p.args["section"])
        if guide is not None and guide.isClosed() and (section is None or not section.isClosed()):
            p.args["guide"], p.args["section"] = p.args["section"], p.args["guide"]
    p.guide_owner = p.args.get("guide")


def _arm(p):
    p.active = "guide_edges"
    if p.kind == "sweep" and getattr(p, "collector", None):
        p.collector.update()
    p.window.set_filter("edge")
    p.window.display()
    p.window.prompt.setText("Pick an edge or tangent chain on one body")


def _arm_network(p, family):
    p.active = family + "s"
    p.window.set_filter("edge")
    p.window.display()
    p.window.prompt.setText(f"Pick {family} edges in crossing order")


def _network_key(p, family, uid, key):
    if not key:
        return uid
    existing = next((t for t, pair in p.network_edges.items() if pair == (uid, key)), None)
    token = existing or f"pick{len(p.network_edges) + 1}"
    p.network_edges[token] = (uid, key)
    menu = p.fields[family + "s"]
    if token not in menu.options:
        from ui.selection.station_art import add_reference
        add_reference(p, menu, token, uid, key)
    return token


def _network_mount(p):
    from ui.selection.selection_art import decorate_station

    p.edge_collectors = {}
    for family, caption in (("section", "Primary"), ("guide", "Cross")):
        choices = p.fields[family + "s"]
        p.form.labelForField(choices).setText(caption + " · " + family + "s")
        pick = button(
            "Pick " + caption.lower() + " edges", lambda family=family: _arm_network(p, family)
        )
        decorate_station(pick, caption.lower(), p.window.tabs.dark)
        p.edge_collectors[family] = pick
        p.form.insertRow(p.form.getWidgetPosition(choices)[0] + 2, pick)
        if family in p.network_rows:
            keys = p.sweep_opts[family + "_keys"]
            tokens = [_network_key(p, family, u, k) for u, k in zip(p.network_rows[family], keys)]
            choices.set_value(tokens)
            p.sweep_opts[family + "_flips"] = [
                tokens[i - 1] for i in p.sweep_opts.get(family + "_reverse_rows", [])
            ]
    if not p.uid and ":Edge" in p.window.view.selected:
        p.active = "sections"
        take(p, p.window.view.selected)


def _network_args(p, args):
    for family in ("section", "guide"):
        ids = args[family + "s"]
        pairs = [p.network_edges.get(t, (t, "")) for t in ids]
        keys = [k for owner, k in pairs]
        if any(keys):
            args[family + "s"] = [owner for owner, k in pairs]
            args[family + "_keys"] = keys
            reversed_ids = args.pop(family + "_flips", [])
            if reversed_ids:
                args[family + "_reverse_rows"] = [
                    i for i, t in enumerate(ids, 1) if t in reversed_ids
                ]


class AlignmentRow:
    """Bind changes to the selected feature, independent of list index."""

    def __init__(self, p, key):
        from ui.selection.station_art import StationArt

        self.panel = p
        self.collector = p.fields[key]
        self.list = self.collector.list
        self.art = StationArt(p, self.collector)
        self.flip_key = "section_flips" if key == "sections" else "guide_flips"
        self.flips = set(p.sweep_opts.get(self.flip_key, []))
        self.seams = dict(p.sweep_opts.get("seams", {}))
        self.flip = QCheckBox("Reverse row")
        self.label = QLabel("Seam %")
        self.start = QLineEdit()
        self.start.setMinimumWidth(36)
        self.start.setToolTip(
            "Closed profiles only. Enter 0 to less than 100, or an existing scalar expression."
        )
        self.control = row(self.flip, self.label, self.start)
        i = p.form.getWidgetPosition(self.collector)[0]
        p.form.insertRow(i + 1, self.control)
        self.list.currentRowChanged.connect(self.select)
        self.collector.changed.connect(self.select)
        self.flip.toggled.connect(self.modify)
        self.start.textChanged.connect(self.modify)
        self.select()

    def select(self, *_):
        item = self.list.currentItem()
        self.uid = item.data(Qt.ItemDataRole.UserRole) if item else None
        self.control.setEnabled(bool(self.uid))
        self.flip.blockSignals(True)
        self.start.blockSignals(True)
        self.flip.setChecked(self.uid in self.flips)
        self.start.setText(str(self.seams.get(self.uid, 0)))
        self.flip.blockSignals(False)
        self.start.blockSignals(False)
        self.art.update(self.flips)

    def modify(self, *_):
        if not self.uid:
            return
        if self.flip.isChecked():
            self.flips.add(self.uid)
        else:
            self.flips.discard(self.uid)
        self.seams[self.uid] = self.start.text().strip()
        self.art.update(self.flips)
        self.panel.input_changed()

    def emit(self, args, on, seam=False):
        self.art.update(self.flips, on)
        self.panel.form.setRowVisible(self.control, on)
        self.start.setVisible(on and seam)
        self.label.setVisible(on and seam)
        if on:
            ids = self.collector.value()
            selected = [uid for uid in ids if uid in self.flips]
            if selected:
                args[self.flip_key] = selected
            if seam:
                values = {
                    uid: self.seams[uid]
                    for uid in ids
                    if uid in self.seams and self.seams[uid] not in ("0", 0)
                }
                if values:
                    args["seams"] = values


def mount(p):
    def add(k, text=None, choices=None):
        return p.field(k, p.sweep_opts.get(k, EXTRAS[k]), choices, text=text)

    p.field(
        "sketch_support", p.support, p.window.frame_options("plane", p.uid), text="Sketch plane"
    )
    if p.begin_section is None:
        p.begin_section = button(
            "Sketch Guide…" if p.kind in _PIPES else "Sketch Section…", p.start_section
        )
        p.form.addRow(p.begin_section)

    if "guide" in p.fields:
        picks = [button("Pick guide", lambda: p.arm_list("guide"))]
        if "section" in p.fields:
            picks.insert(0, button("Pick section", lambda: p.arm_list("section")))
        for pick in picks:
            decorate_rule_button(pick, "Feature", p.window.tabs.dark)
        p.form.insertRow(p.form.getWidgetPosition(p.fields["guide"])[0] + 1, row(*picks))
        ids = [
            k for k in reversed(p.eligible) if k in p.d.active.shapes and p.d.active.shapes[k].Faces
        ]
        guide = p.fields["guide"]
        for k in ids:
            guide.addItem("Edges · " + p.entries[k]["name"], k)
        if p.guide_owner in ids:
            p.set_value("guide", p.guide_owner)
        p.guide_rule = combo([(k, k) for k in ("Single", "Tangent")])
        decorate_rules(p.guide_rule, p.window.tabs.dark, family="edge")
        p.pick_guide = button("Pick edge", lambda: _arm(p))
        decorate_rule_button(p.pick_guide, "Single", p.window.tabs.dark)
        guide_row = row(p.guide_rule, p.pick_guide, button("Clear", lambda: p.set_value("guide_edges", [])))
        guide_row.layout().setStretch(0, 1)
        p.form.addRow(guide_row)
        add("guide_edges", "Edge points")
    if p.kind == "tube":
        add("size_by", "Inside", ("Bore", "Wall"))
        add("wall")
    if p.kind in _PROFILES:
        add("placement", "Placement", ("In place", "On guide"))
        add("anchor", "Attach", ANCHORS)
        add("position", "Point", p.options("position"))
        add("parameter", "Attach %")
        add("x", "Local X")
        add("y", "Local Y")
        if "orientation" in p.fields:
            for choice in ALIGNMENTS[2:]:
                p.fields["orientation"].addItem(choice, choice)
            p.set_value("orientation", p.sweep_opts.get("alignment", p.args["orientation"]))
        else:
            add("alignment", "Orientation", ALIGNMENTS)
        add("axis", "Up axis", p.options("axis"))
        add("path", "Spine", p.options("path"))
        add("reverse_spine", "Reverse spine")
        add("scale_by_guide", "Scale by guide separation")
        add("transition", "Transition", ("Smooth", "Intervals"))
        if p.kind == "swept":
            add("stations", "Stations (%)").setPlaceholderText("Equal or 0, 35, 100")
        add("rotation", "Start angle")
        add("twist", "Total twist")
        add("start_scale", "Start scale")
        add("end_scale", "End scale")
        rows = add("law_points", "Law points")
        rows.setPlaceholderText("%, scale, angle\n50, 1.5, 45")
        rows.setToolTip("Interior law points in order, e.g. 50, 1.5, 45. Angles are absolute.")
        p.law_hint = label(
            "On guide attaches each section to the path. Local X and Y shift it after scaling. Enter interior percentage, scale and absolute angle per law row."
        )
        p.form.addRow(p.law_hint)
    if p.kind == "curve_mesh":
        _network_mount(p)
    if "sections" in p.fields:
        p.section_order = AlignmentRow(p, "sections")
    if "guides" in p.fields:
        p.guide_order = AlignmentRow(p, "guides")
        add("auto_orient", "Orient by crossings")
    if p.kind == "curve_mesh":
        from modeling.sweep.sweep_network import CONTROLS, EMPHASIS, ORDERS, SPACING

        add("mesh_method", "Build", MESH)
        add("emphasis", "Emphasis", EMPHASIS)
        add("mesh_order", "Degree", ORDERS)
        add("mesh_spacing", "Station spacing", SPACING)
        add("intersection_tolerance", "Intersection tolerance")
        add("fit_tolerance", "Fit tolerance")
        planes = [("", "Free boundary"), *p.window.frame_options("plane", p.uid)]
        p.tangent_planes = []
        for key, text in CONTROLS:
            p.tangent_planes.append(key)
            add(key, text + " G1", planes)
        p.mesh_hint = label(
            "Through crossings fits only the intersections. Curves between them may depart from the new surface."
        )
        p.form.addRow(p.mesh_hint)
    if p.kind == "through_curves":
        add("section_match", "Match", PAIRING)
        add("count", "Bands")
        add("normal_to_ends", "Normal to ends")
        add("closed_v", "Close in loft direction")
        p.match_hint = label(
            "Select a section row to change its direction or the seam of a closed curve. Bands add equal arc-length stations."
        )
        p.form.addRow(p.match_hint)
    if p.kind not in ("through_curves", "curve_mesh"):
        if "reverse" not in p.fields:
            add("reverse", "Reverse guide")
        add("path_start", "Start (%)")
        add("path_end", "End (%)")
    if p.kind not in _PIPES:
        add("section_offset", "Profile offset")
    add("thickness", "Thickness")
    add("symmetric", "Symmetric thickness")
    if "guide" in p.fields and not p.uid and ":Edge" in p.window.view.selected:
        take(p, p.window.view.selected)


def take(p, uid):
    if (
        "position" in p.fields
        and p.form.isRowVisible(p.fields["position"])
        and p.set_value("position", uid)
    ):
        return True
    body, _, detail = uid.partition(":")
    if (
        p.kind == "curve_mesh"
        and p.active in getattr(p, "tangent_planes", ())
        and p.form.isRowVisible(p.fields[p.active])
    ):
        try:
            ref = p.window.face_support(uid) if detail.startswith("Face") else uid
            if not p.set_value(p.active, ref):
                raise ValueError("Select a datum plane or a planar face for tangency")
        except (ValueError, RuntimeError) as exc:
            p.window.prompt.setText(str(exc))
        return True
    if p.kind == "curve_mesh" and detail.startswith("Edge") and p.active in ("sections", "guides"):
        from ui.commands.curves.curve_inputs import _pick_key

        try:
            shape = p.d.active.shapes[body]
            if not shape.Faces and len(shape.Edges) == 1:
                return False
            token = _network_key(p, p.active[:-1], *_pick_key(p, uid))
            if token in p.value("sections") + p.value("guides"):
                raise ValueError("This edge is already in the network")
            p.fields[p.active].add(token)
        except (ValueError, RuntimeError, KeyError, AttributeError) as exc:
            p.window.prompt.setText(str(exc))
        return True
    if "guide" in p.fields and detail.startswith("Edge") and body in p.d.active.shapes:
        shape = p.d.active.shapes[body]
        if not shape.Faces or body not in p.eligible:
            return False
        try:
            picks = midpoints(shape, detail, p.guide_rule.currentData())
        except (ValueError, RuntimeError) as exc:
            p.window.prompt.setText(str(exc))
            return True
        rows = p.value("guide_edges") if body == p.value("guide") else []
        for xyz in picks:
            row = [f"{n:.16g} mm" for n in xyz]
            if row not in rows:
                rows = rows + [row]
        was_building = p.building
        p.building = True
        if p.kind == "sweep":
            p.swept_guide_keys.clear()
        p.guide_owner = body
        p.set_value("guide", body)
        p.set_value("guide_edges", rows)
        p.building = was_building
        p.input_changed()
        return True
    return False


def arguments(p, args):
    p.support = p.value("sketch_support")

    def field(key, on=True):
        p.show_field(key, on)
        if on:
            args[key] = p.value(key)
        else:
            args.pop(key, None)

    if "guide" in p.fields:
        owner = args["guide"]
        if owner != p.guide_owner:
            p.guide_owner = owner
            p.fields["guide_edges"].blockSignals(True)
            p.set_value("guide_edges", [])
            p.fields["guide_edges"].blockSignals(False)
        shape = p.d.active.shapes.get(owner)
        keyed = (p.kind == "sweep" and owner == p.swept_guide_owner and p.swept_guide_keys)
        field("guide_edges", not keyed and shape is not None and bool(shape.Faces))
        if args.get("guide_edges") and owner == p.original.get("args", {}).get("guide"):
            if p.sweep_opts.get("guide_refs"):
                args["guide_refs"] = p.sweep_opts["guide_refs"]

    if p.kind == "tube":
        field("size_by", args["output"] == "Solid")
        field("wall", args.get("size_by") == "Wall")
        field("bore", args.get("size_by") == "Bore")
    network = False
    on = False
    if p.kind in _PROFILES:
        field("placement")
        on = args["placement"] == "On guide"
        field("anchor", on)
        field("position", on and args["anchor"] == "Datum")
        field("parameter", on and args["anchor"] == "At percent")
        field("x", on)
        field("y", on)
        second = len(args.get("guides", [])) > 1
        network = second and not on
        k = "orientation" if p.kind == "sweep" else "alignment"
        field(k, not second)
        mode = args.get(k)
        if k == "orientation" and mode not in ("Transport", "Frenet"):
            args["alignment"] = args.pop("orientation")
        field("axis", mode == "Fixed up")
        field("path", mode == "Spine")
        spine = (second and on) or mode == "Spine"
        field("reverse_spine", spine)
        field("scale_by_guide", on and spine)
        if p.kind == "swept":
            field("stations", on and len(args["sections"]) > 1)
        for key in ("transition", "rotation", "twist", "start_scale", "end_scale", "law_points"):
            field(key, on)
        p.form.setRowVisible(p.law_hint, on)
    if p.kind == "curve_mesh":
        network = True
        field("mesh_method")
        fitted = args["mesh_method"] == MESH[2]
        for key in (
            "emphasis",
            "mesh_order",
            "mesh_spacing",
            "intersection_tolerance",
            "fit_tolerance",
        ):
            field(key, fitted)
        for key in p.tangent_planes:
            field(key, fitted)
            if not args.get(key):
                args.pop(key, None)
        p.mesh_hint.setText(
            "Primary follows sections. Cross follows guides. Both splits gaps. Fit tolerance checks the sampled curves before gap correction."
            if fitted
            else "Through crossings fits only the intersections. Curves between them may depart from the new surface."
        )
        p.form.setRowVisible(p.mesh_hint, args["mesh_method"] != MESH[0])
    if p.kind == "through_curves":
        field("section_match")
        match = args["section_match"] != PAIRING[0]
        field("count", args["section_match"] == PAIRING[2])
        field("closed_v", not match)
        field("normal_to_ends", match and not args["ruled"])
        p.section_order.emit(args, match, True)
        p.form.setRowVisible(p.match_hint, match)
    elif p.kind in ("curve_mesh", "swept"):
        field("auto_orient", network)
        manual = network and not args["auto_orient"]
        p.guide_order.emit(args, manual)
        p.section_order.emit(
            args, manual or (not network and on and args["anchor"] in ("At percent", "Start"))
        )
        if p.kind == "curve_mesh":
            _network_args(p, args)
    if p.kind not in ("through_curves", "curve_mesh"):
        for key in ("reverse", "path_start", "path_end"):
            field(key, not network)
    if p.kind not in _PIPES:
        field("section_offset")
    field("thickness", args.get("output", "Sheet") == "Sheet")
    field("symmetric", args.get("output", "Sheet") == "Sheet")
    field("target", args["boolean"] != "New")
    return args


def accept(p, rec):
    if rec is None:
        p.input_changed()
        return True
    p.building = True
    p.nested = rec
    p.support = rec["args"]["plane"]
    p.set_value("sketch_support", p.support)
    key = "guide" if p.kind in _PIPES else "sections" if "sections" in p.fields else "section"
    box = p.fields[key]
    uid = rec["id"]
    title = rec["name"] + " · internal"
    if key == "sections":
        if uid not in box.options:
            box.options[uid] = title
            box.menu.addItem(title, uid)
        box.add(uid)
    else:
        if box.findData(uid) < 0:
            box.insertItem(0, title, uid)
        p.set_value(key, uid)
    p.begin_section.setText("Edit Sketch Guide…" if key == "guide" else "Edit Sketch Section…")
    p.building = False
    p.input_changed()
    return True


def nested(p, args):
    if p.nested and p.nested["id"] in (
        args.get("section"),
        args.get("guide"),
        *args.get("sections", []),
    ):
        return p.nested
    return None


def _guide(model, args, q):
    raw = {**EXTRAS, **args}
    if raw["guide_edges"]:
        bind(raw, model.shapes, q, {})
    return path_input(model.shapes[args["guide"]], Inputs(raw, q))


def dimensions(p, args, dims, v, model, uid, q):
    if p.kind == "curve_mesh" and args.get("mesh_method") == MESH[2]:
        from core.cad_values import point

        pos = tuple(point(model.shapes[uid].Vertexes[0]))
        dims["fit_tolerance"] = (pos, pos, 100, -45)
        dims["intersection_tolerance"] = (pos, pos, 100, 45)
    if p.kind in _PROFILES and args.get("placement") == "On guide":
        from .swept_tasks import dimension_guide
        path = dimension_guide(model,args,q)
        center = tuple(_station(path, 0)[0])
        for k, dx, dy in (("x", -120, 45), ("y", 115, 45), ("parameter", -105, -58)):
            if k in args:
                dims[k] = (center, center, dx, dy)
    if p.kind not in _PIPES:
        return
    path = _guide(model, args, q)
    for key, f in (
        ("diameter", 0),
        ("mid_diameter", 0.5),
        ("end_diameter", 1),
        ("bore", 0),
        ("wall", 0),
    ):
        if key not in args:
            continue
        point, z = _station(path, f * path.Length)
        frame = along(tuple(point), tuple(z))
        d = q.read(args[key], "length")
        a, b = -d / 2, d / 2
        if key == "wall":
            b = q.read(args["diameter"], "length") / 2
            a = b - d
        dims[key] = (
            frame.point((a, 0, 0)),
            frame.point((b, 0, 0)),
            30,
            50 if key in ("bore", "wall") else -53,
        )


def status(p, c):
    s = c.model.parts[p.d.target].shapes[c.uid]
    metric = f"{s.Volume:.7g} mm³" if s.Solids else f"{s.Area:.7g} mm²"
    if p.kind == "swept":
        return f"{len(p.proposed['sections'])} sections · {len(p.proposed['guides'])} guides · {metric}"
    if p.kind == "curve_mesh":
        if p.proposed.get("mesh_method") == MESH[2] and not s.Solids:
            from modeling.sweep.sweep_network import report

            return report(p.proposed, c.result.quantities, c.model.parts[p.d.target].shapes, s)
        return f"{len(p.proposed['sections'])} × {len(p.proposed['guides'])} crossings · {metric}"
    if p.kind == "tube":
        q = c.result.quantities
        args = p.proposed
        path = _guide(c.model.parts[p.d.target], args, q)
        od = q.read(args["diameter"], "length")
        msg = f"Path {path.Length:.6g} mm · Ø{od:.6g} mm"
        if args["output"] == "Solid":
            bore = (
                od - 2 * q.read(args["wall"], "length")
                if args["size_by"] == "Wall"
                else q.read(args["bore"], "length")
            )
            msg += f" · Bore {bore:.6g} mm"
        curvature = max(
            abs(edge.curvatureAt(a + (b - a) * i / 24))
            for edge in path.Edges
            for a, b in [edge.ParameterRange]
            for i in range(25)
        )
        if curvature > 1e-10:
            msg += f"\nSampled bend clearance {1 / curvature - od / 2:.6g} mm"
        return msg + " · " + metric
    return f"{len(s.Faces)} faces · {metric}"
