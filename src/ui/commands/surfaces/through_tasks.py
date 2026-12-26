"""Conditional Through options integrated with the existing ordered sweep collectors."""

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import QComboBox, QLineEdit, QToolButton

from modeling.sweep.sweep_alignment import MESH
from modeling.sweep.sweep_network import CONTROLS
from modeling.loft.through_loft import FLOW, MATCH, PATCHES
from modeling.loft.through_options import DEFAULT, CONSTRUCTION, CONTINUITY, references, rail_keys
from modeling.loft.through_contact import MARK, reference
from modeling.loft.through_rebuild import AXES, MODES
from ui.selection.selection_art import decorate_rule_button


def split(p):
    p.through = {key: p.args.pop(key) for key in DEFAULT if key in p.args}
    if "align_points" in p.through:
        p.through["align_points"] = dict(p.through["align_points"])
    for name, key in references(p.kind == "curve_mesh").items():
        if key in p.args:
            p.through[name] = p.args.pop(key)
    old_body = p.args.pop("mesh_body", "Sheet")
    p.through_output = p.args.get("output", old_body)
    selected = p.window.view.selected
    if not p.uid and ":Face" in selected:
        import Part
        owner, _, sub = selected.partition(":")
        shape = p.d.active.shapes.get(owner)
        if (owner in p.eligible and shape is not None
                and not isinstance(shape.getElement(sub).Surface, Part.Plane)):
            p.args["start_plane"] = reference(owner, shape, sub)
            p.args["sections"] = [uid for uid in p.args["sections"] if uid != owner]
            p.through["start_continuity"] = "G1"
            if p.kind == "curve_mesh":
                p.args["mesh_method"] = MESH[2]
    if p.kind == "through_curves":
        p.network_edges = {}
        p.loft_owners = []
        if p.args.get("section_keys"):
            p.loft_owners = p.args["sections"]
            p.args["sections"] = []
        elif not p.uid and ":Edge" in p.window.view.selected:
            owner = p.window.view.selected.partition(":")[0]
            shape = p.d.active.shapes.get(owner)
            if shape is not None and len(shape.Edges) > 1:
                p.args["sections"] = [k for k in p.args["sections"] if k != owner]


def _loft_edges(p):
    from ui.editor import button
    from .sweep_tasks import _network_key

    def arm():
        p.active = "sections"
        p.window.set_filter("edge")
        p.window.display()
        p.window.prompt.setText("Pick individual section edges in loft order")

    p.pick_sections = button("Pick section edges", arm)
    decorate_rule_button(p.pick_sections, "Single", p.window.tabs.dark)
    i = p.form.getWidgetPosition(p.fields["sections"])[0]
    p.form.insertRow(i+2, p.pick_sections)
    if p.loft_owners:
        keys = p.sweep_opts["section_keys"]
        tokens = [_network_key(p, "section", uid, key) for uid, key in zip(p.loft_owners, keys)]
        p.section_order.flips = {tokens[i-1] for i in p.sweep_opts.get("section_reverse_rows", [])}
        for i, token in enumerate(tokens, 1):
            for mapping in (p.section_order.seams, p.through.get("align_points", {})):
                old = f"@section{i}"
                if old in mapping:
                    mapping[token] = mapping.pop(old)
        p.set_value("sections", tokens)
    elif not p.uid and ":Edge" in p.window.view.selected:
        p.active = "sections"
        take(p, p.window.view.selected)


def _loft_arguments(p, args):
    ids = args["sections"]
    if not any(uid in p.network_edges for uid in ids):
        return
    pairs = [p.network_edges.get(uid, (uid, "")) for uid in ids]
    args["sections"] = [owner for owner, _ in pairs]
    args["section_keys"] = [token for _, token in pairs]
    args["keep_inputs"] = True
    flips = args.pop("section_flips", ())
    if flips:
        args["section_reverse_rows"] = [i for i, uid in enumerate(ids, 1) if uid in flips]
    for key in ("seams", "align_points"):
        if key in args:
            args[key] = {f"@section{i}" if uid in p.network_edges else uid: args[key][uid]
                         for i, uid in enumerate(ids, 1) if uid in args[key]}


class AlignmentPoints:
    """Store correspondence on the selected section, even after reordering it."""

    def __init__(self, p):
        self.panel = p
        self.values = dict(p.through.get("align_points", {}))
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("25, 50, 75")
        self.edit.setAccessibleName("Section alignment points in percent")
        self.edit.setToolTip("Select each section row and enter increasing percentages along it.")
        p.form.addRow("Row points (%)", self.edit)
        self.list = p.fields["sections"].list
        self.origin = QComboBox()
        self.origin.setAccessibleName("Origin curve on closed section")
        self.origin.setToolTip("Move the seam to the start of a curve on the selected closed section.")
        p.form.addRow("Origin curve", self.origin)
        self.origin.activated.connect(self.choose_origin)
        self.list.currentRowChanged.connect(self.select)
        self.edit.textEdited.connect(self.modify)
        self.select()

    def select(self, *_):
        item = self.list.currentItem()
        self.uid = item.data(Qt.ItemDataRole.UserRole) if item else None
        self.edit.setEnabled(bool(self.uid))
        values = self.values.get(self.uid, "")
        self.edit.setText(values if isinstance(values, str) else ", ".join(map(str, values)))
        self.origins()

    def origins(self, *_):
        from modeling.curves import wire

        p = self.panel
        match = p.value("section_match")
        section = p.d.active.shapes.get(self.uid)
        if self.uid in p.network_edges:
            from modeling.curve.station_path import station

            owner, token = p.network_edges[self.uid]
            try:
                section = station(p.d.active.shapes, owner, token,
                                  station_sources=p.station_sources)
            except (KeyError, ValueError, RuntimeError):
                section = None
        enabled = (match in ("Segments", "Arc length", "By points")
                   and p.value("construction") == "Normal" and section is not None
                   and len(section.Edges) > 1 and section.isClosed())
        self.origin.clear()
        if enabled:
            try:
                loop = wire(section, "Section")
                if self.uid in p.section_order.flips:
                    loop = loop.reversed()
                self.origin.addItem("Use seam percentage", None)
                start = 0.
                edges = loop.OrderedEdges
                for i, edge in enumerate(edges):
                    fraction = i/len(edges) if match == "Segments" else start/loop.Length
                    self.origin.addItem(f"Curve {i+1}", 100*fraction)
                    start += edge.Length
                try:
                    seam = float(p.section_order.start.text())
                    for index in range(1, self.origin.count()):
                        if abs(self.origin.itemData(index)-seam) < 1e-8:
                            self.origin.setCurrentIndex(index)
                except ValueError:
                    pass
            except (ValueError, RuntimeError):
                enabled = False
        p.form.setRowVisible(self.origin, enabled)

    def choose_origin(self, index):
        mark = self.origin.itemData(index)
        if mark is not None:
            self.panel.section_order.start.setText(f"{mark:.14g}")
        else:
            self.panel.section_order.start.setFocus()

    def modify(self, text):
        if self.uid:
            self.values[self.uid] = text
            self.panel.input_changed()


def _move_before(p, field, target):
    item = p.form.takeRow(field)
    index = p.form.getWidgetPosition(target)[0]
    if item.labelItem:
        p.form.insertRow(index, item.labelItem.widget(), field)
    else:
        p.form.insertRow(index, field)


def _arm_face(p, key, label):
    p.active = key
    p.window.set_filter("face")
    p.window.display()
    p.window.prompt.setText(f"Pick the face containing the {label.lower()} boundary")


def _pick_label(p, key, title, callback):
    """Fit the pick action beside its reference without adding another row."""
    from ui.editor import button
    field = p.fields[key]
    index = p.form.getWidgetPosition(field)[0]
    existing = p.form.takeRow(field)
    existing.labelItem.widget().hide()
    existing.labelItem.widget().deleteLater()
    pick = button(title, callback)
    p.form.insertRow(index, pick, field)
    return pick


def _arm_origin(p):
    p.active = "wrap_origin"
    # Detach the station menu and restore consumed parents on an edit.
    # A result edge is never a reference to the original crossing rail.
    p.collector.preview(False)
    p.window.set_filter("edge")
    p.window.prompt.setText("Pick an open crossing rail already in this network")


def _choose_origin(p):
    # A choice from the list can complete a viewport pick, even if the
    # selected item is unchanged and the combo does not emit an index change.
    if p.window.editor is p and p.active == "wrap_origin" and not p.applied:
        if p.change and not p.collector.show_result:
            p.collector.preview(True)
        p.window.prompt.setText(p.feedback.text())


def _face_choice(p, key, ref):
    owner, _, token = ref.partition(MARK)
    box = p.fields[key]
    if box.findData(ref) < 0:
        title = p.entries.get(owner, {}).get("name", "Missing support")
        box.addItem(f"{title} / {token}", ref)


def _origins(p, args):
    """Preserve the chosen rail through reorders, and expose stale choices."""
    from modeling.curve.station_path import station
    from ui.selection.collectors import PICK_ERRORS

    box = p.fields["wrap_origin"]
    value = box.currentData()
    items = [("", "First crossing rail")]
    p.origin_rails = {}
    for family in ("section", "guide"):
        keys = rail_keys(args, family)
        if not keys:
            continue
        choices = p.fields[family+"s"]
        for uid, key in zip(p.value(family+"s"), keys):
            owner, _, token = key.partition(":")
            try:
                path = station(p.d.active.shapes, owner, token, station_sources=p.station_sources)
            except PICK_ERRORS:
                # Let the normal feature evaluation report a missing support.
                continue
            # Wrapped meshes accept only open, single-edge rails. A station
            # token can also describe a closed ring or a multi-edge chain.
            edges = path.Edges
            if len(edges) == 1 and not edges[0].isClosed():
                p.origin_rails[key] = edges[0]
                items.append((key, choices.options.get(uid, uid)))
    if value and value not in dict(items):
        items.append((value, "Missing rail - reselect"))
    if items != [(box.itemData(i), box.itemText(i)) for i in range(box.count())]:
        with QSignalBlocker(box):
            box.clear()
            for key, title in items:
                box.addItem(title, key)
            box.setCurrentIndex(max(0, box.findData(value)))


def _origin_key(p, uid):
    """Return the existing rail key, including its original rule and stops."""
    from modeling.curve.path_token import read
    from modeling.curve.station_path import members

    p.collector.fresh()
    owner, _, sub = uid.partition(":")
    if owner not in p.eligible or owner not in p.d.active.shapes:
        raise ValueError("Choose a crossing rail in the Work Part")
    if not sub and len(p.d.active.shapes[owner].Edges) != 1:
        raise ValueError("Pick one edge of the crossing rail")
    matches = []
    for key, rail in p.origin_rails.items():
        source, _, token = key.partition(":")
        if source != owner:
            continue
        if sub and uid not in members(p.d.active.shapes, owner, token, station_sources=p.station_sources):
            continue
        record = read(token)
        if record and record["row"].get("stop_at_intersection"):
            import Part
            from modeling.sections import TOL
            from ui.commands.extents.section_bar import edge_point

            point = edge_point(p, uid, getattr(p.window.selection, "active_point", None))
            if point is None or rail.distToShape(Part.Vertex(*point))[0] > TOL:
                continue
        matches.append(key)
    if len(matches) != 1:
        raise ValueError("Pick one open crossing rail on its selected span")
    return matches[0]


def mount(p):
    network = p.kind == "curve_mesh"
    f = p.fields
    values = DEFAULT | p.through
    axes = p.window.frame_options("axis", p.uid)
    points = [("", "None"), *p.window.frame_options("point", p.uid)]
    for uid in p.eligible:
        shape = p.d.active.shapes.get(uid)
        if shape and not shape.Edges and len(shape.Vertexes) == 1 and uid not in dict(points):
            points.append((uid, p.entries[uid]["name"]))
    curves = [("", "Choose curve"), *p.options("sections")]

    def add(key, title, choices=None):
        return p.field(key, values[key], choices, text=title)

    for key, text in (("first_point", "Start point"), ("last_point", "End point")):
        add(key, text, points).setToolTip(
            "Use a datum or sketch point as the outermost section. All rails must meet there."
            if network else "Add a point before or after the ordered curve sections.")
    add("construction", "Construction", CONSTRUCTION)
    if network:
        p.field("output", p.through_output, ("Sheet", "Solid"), text="Body type")
        add("wrap_rings", "Wrap closed rings").setToolTip(
            "Join the last rail back to the first around circular or elliptic sections.")
        add("wrap_origin", "Origin rail", [(values["wrap_origin"], "First crossing rail")])
        p.pick_origin = _pick_label(p, "wrap_origin", "Origin rail", lambda: _arm_origin(p))
        p.pick_origin.setAccessibleName("Select origin rail")
        p.fields["wrap_origin"].activated.connect(lambda: _choose_origin(p))
        add("mesh_spine", "Cross spine", [("", "None"), *p.options("sections")]).setToolTip(
            "Choose a curve crossing every primary once, normal to the first and last.")
        _move_before(p, f["mesh_spine"], p.mesh_hint)
        _move_before(p, f["output"], f["boolean"])
    else:
        _loft_edges(p)
        match = f["section_match"]
        for option in MATCH:
            match.addItem(option, option)
        p.set_value("section_match", p.sweep_opts.get("section_match", "Automatic"))
        add("align_axis", "Alignment axis", axes)
        add("align_spine", "Spine curve", curves)
        p.align_rows = AlignmentPoints(p)
        add("patch_type", "Patches", PATCHES).setToolTip(
            "Single uses up to 25 rows in one loft span. Multiple splits at each section. "
            "Match string pairs corresponding segments.")
        values["preserve_shape"] = not values["round_corners"]
        add("preserve_shape", "Preserve shape").setToolTip(
            "Keep exact profile corners. Clear to round polyline corners within position tolerance.")
        add("flow", "End flow", FLOW)
        add("flow_axis", "Flow vector", axes)
    add("sample_count", "Samples per span" if network else "Samples per row")
    p.through_sides = CONTROLS[:4 if network else 2]
    p.field("apply_all", False, text="Apply to all").setToolTip(
        "Use the same continuity order on all boundaries. Select each support independently.")
    p.syncing_sides = False
    p.support_picks = {}
    for key, title in p.through_sides:
        order = key.replace("_plane", "_continuity")
        if p.sweep_opts.get(key) and order not in p.through:
            values[order] = "G1"
        add(order, title if network else title.replace("primary", "section"), CONTINUITY)
        if not network:
            planes = [("", "Choose face or plane"), *p.window.frame_options("plane", p.uid)]
            p.field(key, p.sweep_opts.get(key, ""), planes, text="Support")
        else:
            p.form.labelForField(f[key]).setText("Support")
            _move_before(p, f[order], f[key])
        label = title if network else title.replace("primary", "section")
        f[key].setAccessibleName(label + " support face or plane")
        pick = _pick_label(p, key, "Select face", lambda k=key, t=label: _arm_face(p, k, t))
        pick.setAccessibleName("Select face for " + label.lower())
        pick.setToolTip("Pick one face along this boundary. Set G0 to clear the support.")
        p.support_picks[key] = pick
        saved = p.sweep_opts.get(key, "")
        if MARK in saved:
            _face_choice(p, key, saved)
            p.set_value(key, saved)
        # Picking a support directly is also the historical G1 workflow.
        f[key].currentIndexChanged.connect(lambda _, k=key, o=order: _sync_order(p, k, o))
        f[order].currentIndexChanged.connect(lambda _, k=key, o=order: _clear_plane(p, k, o))
        f[order].currentIndexChanged.connect(lambda _, o=order: _share_order(p, o))
    f["apply_all"].toggled.connect(lambda _: _share_order(p, "start_continuity"))
    if network:
        _move_before(p, f["apply_all"], f["start_continuity"])
    for key in AXES:
        choices = [(m, "Auto Fit" if m == "Advanced" else m) for m in MODES]
        add(key+"_rebuild", "Method", choices).setToolTip(
            "Fit a rectangular sheet in this direction. Auto Fit searches within the limits. "
            "Keep parameterization raises the degree without changing the shape.")
        add(key+"_degree", "Degree")
        add(key+"_segments", "Segments")
        name = ("Primary" if key == "u" else "Cross") if network else ("Section" if key == "u" else "Loft")
        add(key+"_template", name + " template", curves)
        _move_before(p, f[key+"_template"], f["sample_count"])
    add("position_tolerance", "Position tolerance")
    add("tangent_tolerance", "Tangent angle")
    add("curvature_tolerance", "Curvature (1/mm)")
    add("keep_inputs", "Keep input curves visible")
    # Preserve all earlier form handles and the caller's sketch row.
    groups = [(f["sections"], "Primary curves" if network else "Sections", True)]
    if network:
        groups.append((f["guides"], "Cross curves", True))
    groups += [
        (f.get("ruled", f["output"]), "Body and Boolean", True),
        (f["sketch_support"], "Sketch input", False),
        (f["auto_orient" if network else "section_match"],
         "Curve network" if network else "Alignment", True),
        (f["section_offset"], "Offsets and thickness", bool(p.sweep_opts.get("thickness"))),
        (f["first_point"], "Point ends and construction", True),
    ]
    if not network:
        # Put the alignment controls next to the section method.
        for field in (f["align_axis"], f["align_spine"], p.align_rows.edit, p.align_rows.origin):
            _move_before(p, field, p.match_hint)
    groups += [
        (f["u_rebuild"], "Rebuild primary" if network else "Rebuild sections",
         values["u_rebuild"] != "None"),
        (f["v_rebuild"], "Rebuild cross" if network else "Rebuild loft",
         values["v_rebuild"] != "None"),
        (f["position_tolerance"], "Settings", True),
    ]
    p.form.split_sections(groups)
    p.rebuild_buttons = [b for b in p.findChildren(QToolButton) if b.text().startswith("Rebuild ")]


def _share_order(p, key):
    if p.syncing_sides or not p.value("apply_all"):
        return
    p.syncing_sides = True
    try:
        selected = p.value(key)
        for plane, _ in p.through_sides:
            order = plane.replace("_plane", "_continuity")
            with QSignalBlocker(p.fields[order]):
                p.set_value(order, selected)
            if selected == "G0":
                with QSignalBlocker(p.fields[plane]):
                    p.set_value(plane, "")
    finally:
        p.syncing_sides = False
    p.input_changed()


def _sync_order(p, key, order):
    if p.value(key) and p.value(order) == "G0":
        p.set_value(order, "G1")
    elif not p.value(key):
        p.set_value(order, "G0")


def _clear_plane(p, key, order):
    if p.value(order) == "G0" and p.value(key):
        p.set_value(key, "")


def take(p, uid):
    key = p.active
    if p.kind == "through_curves" and key == "sections" and ":Edge" in uid:
        from ui.commands.curves.curve_inputs import _pick_key
        from .sweep_tasks import _network_key
        try:
            body = uid.partition(":")[0]
            shape = p.d.active.shapes[body]
            if not shape.Faces and len(shape.Edges) == 1:
                return False
            token = _network_key(p, "section", *_pick_key(p, uid))
            if token in p.value("sections"):
                raise ValueError("This section edge is already selected")
            p.fields["sections"].add(token)
        except (KeyError, ValueError, RuntimeError, AttributeError) as exc:
            p.window.prompt.setText(str(exc))
        return True
    if key not in ("first_point", "last_point", "align_spine", "mesh_spine", "u_template", "v_template", "wrap_origin",
                   "flow_axis", "align_axis", *(k for k, _ in p.through_sides)):
        return False
    if key not in p.fields or not p.form.isRowVisible(p.fields[key]):
        return False
    try:
        ref = uid
        if key == "wrap_origin":
            ref = _origin_key(p, uid)
            p.collector.show_result = True
        if key.endswith("_plane") and ":Face" in uid:
            owner, _, sub = uid.partition(":")
            shape = p.d.active.shapes.get(owner)
            if owner not in p.eligible or shape is None:
                raise ValueError("Select an earlier support face in the Work Part")
            try:
                ref = p.window.face_support(uid)
            except ValueError:
                ref = reference(owner, shape, sub)
                _face_choice(p, key, ref)
        unchanged = ref == p.value(key)
        if not p.set_value(key, ref):
            raise ValueError("Choose a compatible reference from the active list")
        if (key.endswith("_plane") or key == "wrap_origin") and ref:
            if unchanged:
                p.input_changed()
            p.window.prompt.setText(p.feedback.text())
    except (ValueError, RuntimeError, IndexError, AttributeError) as exc:
        p.window.prompt.setText(str(exc))
    return True


def arguments(p, args):
    network = p.kind == "curve_mesh"

    def field(key, on=True):
        p.show_field(key, on)
        if on:
            value = p.value(key)
            if value != DEFAULT.get(key):
                args[key] = value
            return value
        return None

    mode = field("construction")
    normal = mode == "Normal"
    field("first_point", normal)
    field("last_point", normal)
    field("keep_inputs")
    field("sample_count", mode == "Spline points")
    solid = p.value("output") == "Solid"
    if network:
        args["output"] = p.value("output")
        if solid:
            for key in ("thickness", "symmetric"):
                args.pop(key, None)
                p.show_field(key, False)
        wrapped = field("wrap_rings", normal and not solid and args["mesh_method"] == MESH[0])
        show_origin = normal and args["mesh_method"] == MESH[0] and (solid or wrapped)
        if show_origin:
            _origins(p, args)
        field("wrap_origin", bool(show_origin))
        field("mesh_spine", normal and args["mesh_method"] == MESH[2])
        p.show_field("mesh_method", normal)
        if not normal:
            args["mesh_method"] = MESH[0]
            for key in ("mesh_order", "mesh_spacing", "emphasis", "fit_tolerance",
                        "intersection_tolerance"):
                args.pop(key, None)
                p.show_field(key, False)
            p.form.setRowVisible(p.mesh_hint, False)
    else:
        match = args["section_match"]
        if match in MATCH:
            p.match_hint.setText({
                "By points": "Select each row and enter the same number of percentages per row.",
                "Spine curve": "Each station plane on the spine must cut every section once.",
                "Angle": "Select an axis about which the section angles increase or decrease.",
                "Distance": "Choose an axis along which each section runs in one direction.",
                "Parameter": "Match equal steps of each edge's native parameter.",
                "Spline points": "Select spline sections with matching knot interval counts.",
                "Developable": "Choose two rows. A twisting ruling prevents construction.",
            }[match])
        else:
            p.match_hint.setText("Select a row to reverse it or adjust its closed seam. "
                                 "Arc length adds equally spaced bands.")
        if match == "Developable" and normal:
            args["ruled"] = True
        p.show_field("ruled", normal and match != "Developable")
        p.show_field("section_match", normal)
        if not normal:
            args["ruled"] = False
            args["section_match"] = match = "Automatic"
            p.section_order.emit(args, False)
            p.form.setRowVisible(p.match_hint, False)
            for key in ("section_flips", "seams", "count", "normal_to_ends", "closed_v"):
                args.pop(key, None)
            for key in ("count", "normal_to_ends", "closed_v"):
                p.show_field(key, False)
        if match in MATCH and match != "Developable":
            if match in ("Parameter", "Distance", "Angle", "Spine curve"):
                args["count"] = p.value("count")
                p.show_field("count", True)
            p.show_field("closed_v", True)
            args["closed_v"] = p.value("closed_v")
        field("align_axis", match in ("Distance", "Angle"))
        field("align_spine", match == "Spine curve")
        p.align_rows.origins()
        p.form.setRowVisible(p.align_rows.edit, match == "By points")
        if match == "By points":
            args["align_points"] = {k: p.align_rows.values.get(k, "") for k in args["sections"]}
        field("patch_type", normal)
        ends = normal and not (args["ruled"] or args.get("closed_v")
                               or args.get("first_point") or args.get("last_point"))
        p.show_field("normal_to_ends", ends)
        if ends and p.value("normal_to_ends"):
            args["normal_to_ends"] = True
        else:
            args.pop("normal_to_ends", None)
    constraints = (args["mesh_method"] == MESH[2] if network else
                   ends and not args.get("normal_to_ends"))
    orders = []
    p.show_field("apply_all", constraints)
    for key, _ in p.through_sides:
        order = field(key.replace("_plane", "_continuity"), constraints)
        p.show_field(key, constraints and (network or order != "G0"))
        if constraints and order != "G0":
            args[key] = p.value(key)
            orders.append(order)
        else:
            args.pop(key, None)
    if not network:
        field("flow_axis", field("flow", bool(orders)) == "Vector")
    rebuilding = False
    for button in p.rebuild_buttons:
        button.setVisible(normal)
    for key in AXES:
        method = field(key+"_rebuild", normal)
        manual = method in ("Manual", "Advanced")
        field(key+"_degree", manual or method in ("Keep parameterization", "Degree and Tolerance"))
        field(key+"_segments", manual)
        template = field(key+"_template", mode == "Simple" or method == "Template")
        if mode == "Simple" and template:
            args[key+"_rebuild"] = "Template"
        for suffix in ("degree", "segments"):
            label = p.form.labelForField(p.fields[key+"_"+suffix])
            label.setText("Maximum " + suffix if method == "Advanced" else suffix.title())
        rebuilding |= normal and method != "None"
    faces = any(MARK in args.get(key, "") for key, _ in p.through_sides)
    if not network:
        composite = any(uid in p.d.active.shapes and len(p.d.active.shapes[uid].Edges) > 1
                        for uid in args["sections"])
        corners = (normal and not rebuilding and
                   ((match in ("Parameter", "By points") and composite)
                    or (p.through.get("preserve_shape", False) and match in ("Automatic", "Segments"))))
        if field("preserve_shape", corners) is False:
            args["round_corners"] = True
    field("position_tolerance", rebuilding or mode == "Spline points" or faces or bool(args.get("round_corners"))
          or (network and any(o in ("G2", "G3") for o in orders)))
    field("tangent_tolerance", rebuilding or faces)
    field("curvature_tolerance", rebuilding or (faces and any(o in ("G2","G3") for o in orders)))
    for name, key in references(network).items():
        if name in args:
            args[key] = args.pop(name)
    if not network:
        _loft_arguments(p, args)
        p.show_field("keep_inputs", not args.get("section_keys"))
    return args
