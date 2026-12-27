"""Selection channels for the two section commands, in work-part coordinates."""

from math import atan2, degrees, tau

from FreeCAD import Vector
import Part
from PySide6.QtCore import QEvent, QObject, QSignalBlocker
from PySide6.QtWidgets import QSizePolicy

from core.feature_inputs import section_center
from core.topology import axis_reference
from core.units import UNITS
from modeling.limits import vector_frame
from modeling.extents.revolution_limits import _radial, _turn, axis_frame
from . import extent_options, extent_sections
from ui.editor import button
from ui.selection.intent_bar import SelectRow
from ui.selection.selection_art import decorate_shortcut, refresh_artwork


_ROLES = {
    "direction": ("type", "direction", "Direction"),
    "axis": ("type", "axis", "Axis"),
    "origin": ("type", "point", "Origin"),
    "position": ("shortcut", "face_point", "Inside point"),
    "start_ref": ("shortcut", "start", "Start"),
    "end_plane": ("shortcut", "end", "End"),
    "target": ("type", "body", "Body"),
    "tools": ("solid", "multiple", "Bodies"),
    "point_refs": ("curve", "Line", "Two points"),
    "targets": ("solid", "multiple", "Pick more bodies"),
}


def _message(p, text):
    p.window.prompt.setText(text)


class _SectionCaption(QObject):
    """Let the caption yield space before the clear, options and pick buttons."""
    def __init__(self, row):
        super().__init__(row)
        self.row = row
        row.select.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        row.select.installEventFilter(self)
        self.sync()

    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Resize, QEvent.Show, QEvent.FontChange):
            self.sync()
        return False

    def sync(self):
        row = self.row
        p, button = row.panel, row.select
        tabs = p.window.tabs
        caption = row.title
        if row.key == "section":
            picker = p.region_picker
            if picker.running:
                rule = "region_toggle" if picker.toggle else "region_pick"
                caption = "Pick inside region"
            else:
                rule = "section_face" if p.active == "section_face" else "section"
            short = "Pick region" if picker.running else "Select Curve"
        elif row.key == "section_keys":
            rule, short = p.value("extent_rule"), "Pick edges"
        elif row.key == "sections":
            rule, short = "Feature", "Feature Curves"
        else:
            rule, short = None, _ROLES[row.key][2]
        if rule and rule != button.property("artKey"):
            # Keep the row's transparent button style even for the cell toggle,
            # whose standalone shortcut has different padding and font metrics.
            button.setProperty("selectionArtwork", "ruleButton")
            button.setProperty("selectionFamily", "section")
            button.setProperty("artKey", rule)
            refresh_artwork(button, tabs.dark)
        space = button.width() - 8 - button.iconSize().width() - 4
        if button.fontMetrics().horizontalAdvance(tabs.caption(caption)) > space:
            caption = short
            if row.key == "sections" and button.fontMetrics().horizontalAdvance(tabs.caption(short)) > space:
                caption = "Curves"
        button.setProperty("sourceCaption", caption)
        button.setText(tabs.caption(caption))
        button.setProperty("sourceTip", row.title)
        button.setToolTip(tabs.caption(row.title))


def _section_options(p):
    """Reveal the secondary inputs when a rule starts to collect there."""
    heading = getattr(p, "section_options", None)
    if heading is None:
        return
    if p.region_picker.running or p.value("region") != "All":
        request = "region"
    elif p.active == "section_keys" and p.value("extent_rule") == "Infer":
        request = ""
    elif p.active in ("section_keys", "sections", "angle", "extent_rule", "position"):
        request = p.active
    else:
        request = ""
    previous = p.last_section_request
    p.last_section_request = request
    if request and request != previous:
        heading.setChecked(True)
        if request == "region":
            # A suggested source is editable even before the first cell pick.
            button = p.extent_rows["section"].details
            with QSignalBlocker(button):
                button.setChecked(True)
            p.show_field("section", True)
    # Keep the actual member input beside the main collector during Infer.
    _edge_row(p)


def _edge_row(p):
    row = p.extent_rows["section_keys"]
    picked = bool(p.value("section_keys"))
    shown = (p.section_options.isChecked() or picked or p.active == "section_keys"
             or p.edge_hover.awaiting == "section_keys")
    p.form.setRowVisible(row, shown)
    p.show_field("section_keys", shown and row.details.isChecked() and picked)


def update_steps(p):
    _section_options(p)
    picker = p.region_picker
    picking = picker.running
    active = "section" if picking or p.active == "section_face" else p.active
    for key, row in p.extent_rows.items():
        value = p.value(key)
        count = len(value) if isinstance(value, list) else int(bool(value))
        if key == "section":
            # The latest sketch is only a suggestion during interior search.
            # A source name cannot stand in for a confirmed region or face.
            label = p.form.labelForField(p.fields[key])
            title = "Suggested" if picker.search is not None and value else "Section"
            if label:
                label.setText(p.window.tabs.caption(title))
            if picking:
                count = len(picker.chosen)
            elif p.active == "section_face":
                count = 0
        row.details.setText("▾" if row.details.isChecked() else "▸")
        if hasattr(row, "section_caption"):
            row.section_caption.sync()
        row.update_step(active == key, count,
                        key not in ("origin", "direction", "targets", "section_keys", "sections", "tools"))


def arm(p, key):
    """Restore original selectable geometry while collecting a new input."""
    extent_options.cancel_region(p)
    p.edge_hover.clear()
    if p.active == key and key in ("snap_start", "snap_end"):
        p.active = ""
        p.window.set_filter(p.original_filter)
        p.refresh()
        _message(p, "Snap cancelled")
        return
    p.active = key
    mode = "point" if key in ("origin", "position", "point_refs") else "all"
    p.window.set_filter(mode)
    p.window.display()
    update_steps(p)
    if p.change:
        p.window.view.handle = None
    if key == "section_keys":
        p.show_field("extent_rule", True)
        extent_sections.begin(p)
    elif key.startswith("snap_"):
        _message(p, "Pick a point, vertex or limiting plane to set a fixed value. Click Snap again to cancel.")
    elif key in ("start_ref", "end_plane"):
        _message(p, "Pick a planar face, datum plane or limiting body")
    elif key in ("axis", "direction"):
        _message(p, "Choose an axis, a cylindrical face or a plane normal")
    else:
        _message(p, "Select " + p.extent_rows[key].title.lower().removeprefix("select "))
    if getattr(p, "collector", None):
        p.collector.update()


def clear_input(p, key):
    if key == "section":
        extent_sections.reset(p)
    if key == "section_keys":
        extent_sections.reset(p)
        p.set_value("section", "")
    with QSignalBlocker(p.fields[key]):
        if not p.set_value(key, [] if key in ("targets", "tools", "sections", "section_keys", "point_refs") else ""):
            p.fields[key].setCurrentIndex(-1)
    p.input_changed()
    arm(p, key)


def remove(p, uid):
    """Shift removes an actual reference, without ever creating a new pick."""
    key = p.active
    owner, _, _ = uid.partition(":")
    value = p.value(key)
    if isinstance(value, list):
        if owner in value:
            p.set_value(key, [item for item in value if item != owner])
    elif value and (value == uid or value == owner):
        clear_input(p, key)


def _step(p, key, title, *, detail=True):
    step = SelectRow(p, key, title, lambda: arm(p, key))
    if key in _ROLES:
        family, symbol, _ = _ROLES[key]
        decorate_shortcut(step.select, family, symbol, p.window.tabs.dark)
    step.section_caption = _SectionCaption(step)
    step.clear.clicked.disconnect()
    step.clear.clicked.connect(lambda: p.collector.clear(key))
    step.details.toggled.disconnect()
    step.details.setChecked(detail)
    step.details.toggled.connect(lambda *_: p.input_changed())
    step.setToolTip("Pick in the view or navigator. Use the list to review the selection.")
    p.extent_rows[key] = step
    p.form.addRow(step)
    return step


def _visible_bodies(p):
    return [key for key in p.eligible if key in p.window.scene_ids
            and key in p.d.active.shapes and p.d.active.shapes[key].Faces
            and p.window.scene_ids[key].get("pickable", True)]


def _all_limits(p):
    extent_options.cancel_region(p)
    p.window.display()
    keys = _visible_bodies(p)
    if not 1 <= len(keys) <= 100:
        p.refresh()
        _message(p, "Show between one and 100 selectable bodies in the Work Part")
        return
    p.extent_rows["tools"].details.setChecked(True)
    p.set_value("tools", keys)
    _message(p, f"{len(keys)} visible limit bodies captured. Change the list to update the scope.")


def _snap(p, key, uid):
    """A snap writes a literal once. It never creates a dependency on the pick."""
    from ui.parameters.dimension_inputs import set_number

    model = p.d.active
    owner, _, sub = uid.partition(":")
    if owner not in p.eligible and owner in p.entries:
        raise ValueError("Choose an earlier object")
    if sub.startswith("Vertex") and owner in model.shapes:
        point = model.shapes[owner].getElement(sub).Point
        stop = None
    else:
        ref = p.window.face_support(uid) if sub.startswith("Face") else uid
        if ref not in model.frames:
            raise ValueError("Choose a point, vertex or planar face")
        point = Vector(*model.frames[ref].o)
        if ref in dict(p.window.frame_options("point", p.uid)):
            stop = None
        elif ref in dict(p.window.frame_options("plane", p.uid)):
            stop = Vector(*model.frames[ref].z)
        else:
            raise ValueError("Choose a point or plane for the limit")
    plane, profile = extent_options._support(p)
    linear = p.kind == "extrude"
    if linear:
        values = ({"point_refs": p.value("point_refs")} if p.value("vector_method") == "Two Points"
                  else {"direction": p.value("direction")})
        if "point_refs" in values and len(values["point_refs"]) != 2:
            raise ValueError("Choose both direction points first")
        base = vector_frame(values, plane, model.frames)
    else:
        base = axis_frame(dict(axis=p.value("axis"), origin=p.value("origin")), model.frames)
    if p.value("reverse"):
        base = base.reversed()
    z = Vector(*base.z)
    if linear:
        delta = point - Vector(*section_center(profile))
        n = z if stop is None else stop
        if abs(n.dot(z)) < 1e-8:
            raise ValueError("The selected plane is parallel to the direction")
        value = delta.dot(n) / n.dot(z) / UNITS[p.d.units][0]
    else:
        delta = point - Vector(*base.o)
        r, t = _radial(profile, base)
        sign = 1 if key == "end" else -1
        if stop is None:
            if delta.cross(z).Length <= 1e-7:
                raise ValueError("Choose a point off the axis")
            theta = (sign * atan2(delta.dot(t), delta.dot(r))) % tau
        else:
            if abs(stop.dot(z)) > 1e-8 or abs(stop.dot(delta)) > 1e-7:
                raise ValueError("Choose a plane through the rotation axis")
            theta = _turn(stop, r, t, sign)
        value = sign * degrees(theta)
    p.active = key
    p.window.set_filter(p.original_filter)
    p.refresh()
    set_number(p, key, value)


def take(p, uid):
    key = p.active
    snap = key in ("snap_start", "snap_end")
    if not snap and key not in p.extent_rows:
        return False
    if not snap and p.extent_rows[key].isHidden():
        # Never let the generic part picker redirect a stale row to Section.
        _message(p, "Activate a visible selection row before picking")
        return True
    owner, _, sub = uid.partition(":")
    if "@" in owner or p.epoch != (p.d.owner, p.d.revision, p.d.work):
        _message(p, "Choose current geometry in the Work Part")
        return True
    try:
        if snap:
            _snap(p, key[5:], uid)
            return True
        if (key in ("section", "section_keys") and p.kind == "extrude"
                and p.collector.rule == "Infer" and sub.startswith("Face")
                and not p.value("section_keys") and not p.uid and not p.nested):
            if owner not in p.eligible:
                raise ValueError("Choose an earlier face in the Work Part")
            # Infer Curves on a planar face starts an internal sketch. Keep the
            # explicit Planar Face Boundary route separate, including on Cancel.
            face = p.window.face_support(uid)
            if not face or p.fields["section"].findData(face) < 0:
                raise ValueError("Select a planar face for the sketch")
            p.start_section(support=face)
            return True
        if (key == "section" and p.collector.inferring and sub.startswith("Edge")
                and extent_sections.select_open(p, uid)):
            return True
        if key == "section_keys":
            if p.value("extent_rule") == "Infer" and sub.startswith("Face"):
                key = "section"
            else:
                from .section_bar import pick_edge
                return pick_edge(p, uid)
        if key == "point_refs":
            if len(p.value(key)) >= 2 or not p.fields[key].add(uid):
                raise ValueError("Choose two distinct points. Clear the list to start again.")
            return True
        if key in ("tools", "targets", "sections"):
            if key == "targets" and owner == p.value("target"):
                raise ValueError("This body is already the primary target")
            if not p.fields[key].add(owner):
                raise ValueError("Choose a different eligible body")
            return True
        ref = uid
        if key == "target":
            ref = owner
            if owner in p.value("targets"):
                raise ValueError("Remove the additional target before making it primary")
        elif key == "section":
            if sub.startswith("Edge") and owner in p.d.active.shapes and p.d.active.shapes[owner].Faces:
                from .section_bar import pick_edge
                return pick_edge(p, uid)
            ref = p.window.face_support(uid) if sub.startswith("Face") else owner
        elif sub.startswith("Face"):
            if key in ("direction", "axis") and owner in p.d.active.shapes:
                face = p.d.active.shapes[owner].getElement(sub)
                if isinstance(face.Surface, (Part.Cylinder, Part.Cone)):
                    ref = axis_reference(p.d.active, owner, face)
                else:
                    ref = p.window.face_support(uid)
            elif key in ("start_ref", "end_plane"):
                ref = p.window.face_support(uid)
        if key == "section" and ref and p.fields[key].findData(ref) >= 0:
            extent_sections.reset(p)
            p.active = "section"
        if not ref or not p.set_value(key, ref):
            raise ValueError("Choose an earlier object for this input")
        if key == "section" and "." in ref:
            p.support = ref
            if "plane" in p.fields:
                p.set_value("plane", ref)
        p.window.set_filter(p.original_filter)
        p.refresh()
    except (ValueError, KeyError, IndexError, RuntimeError, Part.OCCError) as exc:
        _message(p, str(exc))
    return True


def infer(p):
    """Resolve an explicit operation and receiver; never guess between several."""
    if not p.change or p.value("boolean") != "New" or p.proposed["output"] != "Solid":
        _message(p, "Preview a new solid before inferring its target")
        return
    tool = p.change.model.parts[p.d.target].shapes[p.change.uid]
    matches = []
    try:
        for key in _visible_bodies(p):
            if key not in p.d.active.outputs:
                continue
            body = p.d.active.shapes.get(key)
            if body is None or not body.Solids or not body.BoundBox.intersect(tool.BoundBox):
                continue
            if body.common(tool).Volume > 1e-7:
                matches.append((key, "Subtract"))
            elif len(body.fuse(tool).Solids) < len(body.Solids) + len(tool.Solids):
                matches.append((key, "Unite"))
        if len(matches) != 1:
            raise ValueError("Several contacts. Choose the target explicitly." if matches
                             else "No contacting solid found. Keeping a new body.")
        key, mode = matches[0]
        if p.value("limit") in ("Until Next", "Through All") or p.value("start_limit") in (
                "Until Next", "Through All"):
            if not p.value("tools") and (p.value("target") != key or p.value("targets")):
                raise ValueError("Select the limit bodies separately before changing the receiver")
        with QSignalBlocker(p.fields["targets"]), QSignalBlocker(p.fields["target"]):
            if not p.set_value("target", key):
                raise ValueError("Choose an earlier receiver")
            p.set_value("targets", [])
        p.set_value("boolean", mode)
        _message(p, mode + " · " + p.entries[key]["name"] if p.change else p.feedback.text())
    except (ValueError, Part.OCCError) as exc:
        _message(p, str(exc))


def mount(p, linear):
    p.extent_rows = {}
    p.snap_start = button("Snap Start to Object", lambda: arm(p, "snap_start"))
    p.snap_end = button("Snap End to Object", lambda: arm(p, "snap_end"))
    decorate_shortcut(p.snap_start, "shortcut", "start", p.window.tabs.dark)
    decorate_shortcut(p.snap_end, "shortcut", "end", p.window.tabs.dark)
    p.form.addRow(p.snap_start)
    p.form.addRow(p.snap_end)
    compact = linear and not p.uid
    if compact:
        p.opening_height = 620
    curve = _step(p, "section", "Select Curve", detail=not compact or bool(p.value("section")))
    _step(p, "sections", "Add Curve Features", detail=bool(p.value("sections")))
    _step(p, "section_keys", "Select Section Edges", detail=bool(p.value("section_keys")))
    direction = _step(p, "direction" if linear else "axis", "Specify Vector",
                      detail=not compact or bool(p.value("direction")))
    if not linear:
        _step(p, "origin", "Specify Point", detail=bool(p.value("origin")))
    for key, title in (("position", "Inside Point"), ("start_ref", "Select Start Object"),
                       ("end_plane", "Select End Object"), ("target", "Select Body")):
        _step(p, key, title)
    if linear:
        p.infer_boolean = button("Infer Boolean and Target", lambda: infer(p))
        p.form.addRow(p.infer_boolean)
        p.all_limits = button("Use All Visible Limit Bodies", lambda: _all_limits(p))
        p.form.addRow(p.all_limits)
        _step(p, "tools", "Select Limit Bodies", detail=bool(p.value("tools")))
        _step(p, "point_refs", "Select From and To Points")
    p.pick_targets = _step(p, "targets", "Select Additional Bodies", detail=bool(p.value("targets"))).select
    # The shared task already supplies the direction and symmetric shortcuts.
    shortcuts = p.form.itemAt(p.form.getWidgetPosition(p.fields["end"])[0] + 1,
                              p.form.ItemRole.SpanningRole).widget()
    selections = (["section", "section_keys", p.begin_section, "sections"] if compact else
                  ["section", p.begin_section, "sections", "section_keys"])
    limits = (["start_limit", "start", "start_ref", "start_offset",
               "limit", "end", "end_plane", "limit_offset", p.snap_start, p.snap_end] if compact else
              ["start_limit", "start", p.snap_start, "start_ref", "start_offset",
               "limit", "end", p.snap_end, "end_plane", "limit_offset"])
    order = [
        *selections, "extent_rule", "angle",
        p.pick_boundary, p.pick_region, "region", "position",
        p.region_cells.actions, p.region_cells.list, "region_x", "region_y", p.region_cells.xy,
        *(["vector_method", "direction", "point_refs"] if linear else ["reverse_section", "axis"]),
        "reverse", *([] if linear else ["origin"]),
        *limits, shortcuts,
        *(["tools", p.all_limits] if linear else ["bounded_limits"]), "closure",
        "boolean", *([p.infer_boolean] if linear else []), "target", "targets",
        *(["draft_from", "draft_sense", "match_reference", "angle_option", "draft_angle", "back_angle",
           "chain_angles"] if linear else []),
        "offset_mode", "section_offset", "thickness", "first_offset", "second_offset",
        *(["reverse_section"] if linear else []),
        "output", "tolerance",
    ]
    row = 1
    for key in order:
        widgets = [p.fields[key]] if isinstance(key, str) else [key]
        if key in p.extent_rows:
            widgets.insert(0, p.extent_rows[key])
        for widget in widgets:
            item = p.form.takeRow(widget)
            if item.labelItem:
                p.form.insertRow(row, item.labelItem.widget(), widget)
            else:
                p.form.insertRow(row, widget)
            row += 1
    groups = [(curve, "Section", True)]
    if compact:
        # The normal route is Select Curve → Specify Vector → Limits. Keep
        # alternate collectors accessible without five extra rows at entry.
        groups.append((p.extent_rows["sections"], "Section Options", False))
    groups.extend([(p.fields["vector_method"] if linear else direction, "Direction" if linear else "Axis", True),
              (p.fields["start_limit"], "Limits", True), (p.fields["boolean"], "Boolean", True)])
    if linear:
        groups.append((p.fields["draft_from"], "Draft", bool(p.uid)))
    groups.extend([(p.fields["offset_mode"], "Offset", bool(p.uid)),
                   (p.fields["output"], "Settings", True)])
    p.form.split_sections(groups, p.extent_note)
    if compact:
        p.section_options = p.form.section_heading(p.extent_rows["sections"])
        p.last_section_request = ""
        p.section_options.toggled.connect(lambda _: _edge_row(p))


def sync(p, visible):
    for key, row in p.extent_rows.items():
        enabled = visible.get(key, True)
        p.form.setRowVisible(row, enabled)
        p.show_field(key, enabled and row.details.isChecked()
                     and (key != "section_keys" or bool(p.value(key))))
    p.form.setRowVisible(p.snap_start, visible["start"])
    p.form.setRowVisible(p.snap_end, p.value("limit") == "Value")
    if p.kind == "extrude":
        p.form.setRowVisible(p.all_limits, visible["tools"])
        p.form.setRowVisible(p.infer_boolean, p.value("output") == "Solid" and p.value("boolean") == "New")
    if p.active in ("snap_start", "snap_end") and not p.form.isRowVisible(getattr(p, p.active)):
        p.active = ""
    update_steps(p)
    p.edge_hover.sync()
