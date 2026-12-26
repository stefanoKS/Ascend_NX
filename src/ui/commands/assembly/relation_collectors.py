"""Two graphics collectors for the named constraints, backed by the full reference lists."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QLabel, QSizePolicy, QVBoxLayout, QWidget

from assembly.constraints.constraint_refs import picked, edge_kind
from assembly.constraints.relations import category

from ui.task import _Section


PAIRED = {"Touch", "Distance", "Parallel", "Perpendicular", "Concentric",
          "Coaxial", "Coincident", "Auto Align", "Angle"}


class RelationCollectors:
    """Keep a single source for work-part references, edge keys and conflict repair."""

    def __init__(self, panel, route):
        self.panel = panel
        self.route = route
        # Parallel and Perpendicular support the explicit Work Part Z shortcut.
        # Other newly opened pairs require a deliberate target. A preselected
        # component retains the existing work-part placement workflow.
        self.require_pick = not panel.value("moving") and route not in ("Parallel", "Perpendicular")
        panel.steps["reference"].empty_valid = not self.require_pick
        panel.window_key = "constraint/" + route
        panel.heading.setText(route)
        panel.allow_quick_delay = True
        panel.graphics_candidates = self.graphics_candidates
        panel.selection_types = self.selection_types
        panel.target.setVisible(len(panel.d.model.uses(panel.d.target)) > 1)
        panel.layout_main.setContentsMargins(6, 3, 6, 6)
        panel.layout_main.setSpacing(3)
        form = panel.form
        form.setHorizontalSpacing(4)
        form.setVerticalSpacing(3)
        form.setRowVisible(panel.fields["kind"], False)
        # A component and its local face must be picked together. Move the
        # same selector widgets into the primary group, keeping their combo
        # boxes available for explicit selections, including the Work Part.
        group = QWidget()
        layout = QVBoxLayout(group)
        layout.setContentsMargins(2, 0, 0, 2)
        layout.setSpacing(2)
        self.hints = {}
        for key, label, pick in (("moving", "Motion Object", "Select Motion Object"),
                                 ("reference", "Stationary Object", "Select Stationary Object")):
            box = panel.fields[key]
            row = form.getWidgetPosition(box)[0]
            step = form.takeRow(row).labelItem.widget()
            step.setText(pick)
            step.pick.setStyleSheet("QToolButton{text-align:left;}")
            layout.addWidget(step)
            hint = QLabel()
            hint.setObjectName("referenceSummary")
            hint.setTextFormat(Qt.PlainText)
            hint.setIndent(18)
            hint.setMinimumWidth(0)
            hint.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            layout.addWidget(hint)
            self.hints[key] = hint
            form.insertRow(row, label, box)
        self.geometry = _Section("Geometry to Constrain", group, True)
        self.prefer = None
        if route == "Auto Align":
            self.prefer = QCheckBox("Prefer Center/Axis Over Object")
            self.prefer.setChecked(True)
            self.prefer.setToolTip("Use the center or axis of a round face or edge for the next pick.")
            layout.addWidget(self.prefer)
            panel.drag_pair = self.drag
            panel.fields["reverse"].setText("Reverse Last Constraint")
        else:
            panel.fields["reverse"].setText("Reverse Direction")
        form.insertRow(0, self.geometry)
        form.insertRow(1, group)
        # Keep name, driving values and a conflict resolution choice in view.
        # A collapsed list does not remove references from the solved model.
        form.split_sections([(panel.fields["moving"], "References by Name", False)],
                            panel.fields["reverse"])
        self.details = next(s for s in panel.findChildren(_Section)
                            if s.text() == "References by Name")
        self.refresh()

    def can_reverse(self):
        if not self.prefer:
            return True
        p = self.panel
        support = category(p.nodes, p.value("local"))
        return bool((p.value("reference") or p.steps["reference"].empty_valid)
                    and p.value("moving") and support in ("plane","axis")
                    and category(p.nodes, p.value("remote")) == support)

    def refresh(self):
        p = self.panel
        if self.prefer:
            p.fields["reverse"].setEnabled(self.can_reverse())
        for member, ref in (("moving", "local"), ("reference", "remote")):
            hint = self.hints[member]
            caption = p.fields[member].currentText() + "  ·  " + p.fields[ref].currentText()
            hint.setToolTip(caption)
            hint.setText(hint.fontMetrics().elidedText(caption, Qt.ElideMiddle, 264))
            hint.setVisible(p.steps[member].complete)

    def confirm_reference(self):
        step = self.panel.steps["reference"]
        if not step.empty_valid:
            step.empty_valid = True
            self.panel.input_changed()

    def pick_kind(self):
        if self.prefer and not self.prefer.isChecked():
            return "Align"
        return self.route

    def drag_target(self, hits):
        p = self.panel
        if not hits:
            raise ValueError("Drag from one object onto the other object")
        if len(hits) != 1:
            raise ValueError("Several references overlap here. Select the two objects individually.")
        cid, item, state = p._resolve_pick(hits[0])
        fid, sep, suffix = item.partition(":")
        key = picked(state, fid, suffix, self.pick_kind()) if sep else item
        if not key or (not edge_kind(key) and key not in state.frames):
            raise ValueError("Drag between two faces, edges or datums")
        return cid, key, category(p.nodes, key)

    def drag(self, source, target):
        """Resolve both ends against the same model before replacing either collector."""
        p = self.panel
        try:
            moving, local, family = self.drag_target(source)
            reference, remote, dest_family = self.drag_target(target)
            if not moving or moving == reference:
                raise ValueError("Drag from a moving component to a different component or the Work Part")
            if family != dest_family or family not in ("plane","axis","point","csys"):
                raise ValueError("Select two compatible planes, axes, points or coordinate systems")
            for cid,key in ((moving,local),(reference,remote)):
                if edge_kind(key):
                    p.picked_edges.setdefault(cid,set()).add(key)
            sources = p.anchors(moving)
            targets = p.anchors(reference)
            if local not in dict(sources) or remote not in dict(targets):
                raise ValueError("The selected reference is unavailable. Pick the objects separately.")
            p.building = True
            try:
                p.set_value("moving", moving)
                p.set_value("reference", reference)
                p.reset_options("local", sources, local, {"local": local})
                p.reset_options("remote", targets, remote, {"remote": remote})
                p.steps["reference"].empty_valid = True
                p.set_value("reverse", False)
            finally:
                p.building = False
            p.arm("moving")
            p.input_changed()
        except (ValueError, RuntimeError, ArithmeticError, KeyError) as exc:
            p.invalid(exc)

    def clear_reference(self):
        p = self.panel
        p.steps["reference"].empty_valid = False
        p.set_value("reference", "")
        p.input_changed()
        p.arm("reference")

    def arm(self, key):
        if key in self.hints:
            self.geometry.setChecked(True)
        elif key in ("local", "remote"):
            self.details.setChecked(True)

    def selection_types(self, key):
        if self.route in ("Distance", "Touch"):
            return ("face", "plane", "component")
        if self.prefer and not self.prefer.isChecked():
            return ("face","plane","axis","point","csys")
        if self.route in ("Coaxial", "Concentric") or key == "about":
            return ("face", "edge", "axis", "component")
        return ("face", "edge", "plane", "point", "axis", "component")

    def graphics_candidates(self, candidates, pos):
        view = self.panel.window.view
        if view.pick_filter not in ("all", "face", "edge"):
            return candidates
        if view.pick_filter != "all":
            return view.scene.hits(view, pos, view.pick_filter, front_only=True)
        faces = view.scene.hits(view, pos, "face", front_only=True)
        edges = (view.scene.hits(view, pos, "edge", front_only=True)
                 if "edge" in self.selection_types(self.panel.active) else [])
        datums = [uid for uid in candidates if uid in view.result.frames]
        # A concentric constraint uses the rim center. Keep the edge ahead
        # of its adjacent end face when the operator is on the rim.
        hits = edges + faces if self.route in ("Coaxial", "Concentric") else faces + edges
        return list(dict.fromkeys(hits + datums)) or candidates
