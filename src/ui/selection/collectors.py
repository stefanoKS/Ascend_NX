"""Command-local selection state. Only exact, supported input values reach the part."""
from PySide6.QtCore import QSignalBlocker
from PySide6.QtWidgets import QPushButton
import Part

from core.geometry_datums import face_by_token, face_token
from core.selection_rules import resolve, FACE_EDGE_RULES, SelectionResult
from core.units import UNITS
from direct.seeds import face_seed
from modeling.curve.path_selection import DEFAULT_TANGENT_ANGLE, ordered_picks, tangent_limit
from modeling.detail.edge_selections import midpoint, seed_names
from ui.commands.extents import extent_options
from ui.commands.modeling import extract_tasks
from .intent_bar import SelectRow
from .selections import ObjectList


FACES = (
    ("Faces", "Single Face"), ("Tangent faces", "Tangent Faces"),
    ("Connected faces", "Connected Faces"), ("Region", "Region Faces"),
    ("Adjacent only", "Adjacent Faces"), ("Adjacent faces", "Face and Adjacent Faces"),
    ("Face chain", "Face Chain"), ("All faces", "Body Faces"),
    ("Coaxial faces","Coaxial Faces"), ("Coplanar faces","Coplanar Faces"),
    ("Parallel faces","Parallel Faces"), ("Equal radius","Equal Radius"),
    ("Same surface type","Same Surface Type"),
    ("Region boundary faces","Region Boundary Faces"),
)
EDGES = (
    ("Single","Single Curve"), ("Connected","Connected Curves"),
    ("Tangent","Tangent Curves"), ("Chain","Chain Between"),
    ("Loop","Edge Loop"), ("Face edges","Face Edges"),
    ("Perimeter","Outer Loop of Face"), ("Outer edges of faces","Outer Edges of Faces"),
    ("Body edges","Body Edges"), ("Feature","Feature Edges"),
)
SECTIONS = (
    ("section","Feature Curves"), ("section_face","Face Edges"),
    ("region_pick","Region Boundary Curves"),
)
DIRECT = {"move_face", "offset_region", "delete_face", "copy_face", "group_faces",
          "pattern_face", "mirror_face", "pull_face", "sheet_faces", "extract_edge"}
EDGE_OPERATIONS = {"fillet","chamfer"}
EXPANDED = set(FACE_EDGE_RULES) | {"Chain","Loop"}
PICK_ERRORS = (ValueError, TypeError, IndexError, KeyError, RuntimeError, Part.OCCError)


def _numbers(names):
    return tuple(int(item[4:]) for item in names)


def _subnames(shape, tokens):
    faces = shape.Faces
    result = []
    for token in tokens:
        selected = face_by_token(shape, token)
        hits = [i for i, face in enumerate(faces, 1) if face.isSame(selected)]
        if len(hits) != 1:
            raise ValueError("Reselect an unambiguous source face")
        result.append("Face" + str(hits[0]))
    return tuple(result)


def _unit(count, noun):
    return f"{count} {noun}" + ("" if count == 1 else "s")


def open_picker(panel, field=""):
    """Show the current collector's real rule menu from a command input."""
    target = getattr(panel, "collector", None)
    if target is None or panel.window.editor is not panel or panel.applied:
        return False
    if field and field != target.field:
        return False
    target.update()
    bar = panel.window.intent
    if bar.target is not target or bar.rule.count() < 2 or bar.isHidden():
        return False
    bar.place()
    bar.rule.showPopup()
    return True


def mount(p):
    if p.kind == "composite":
        from ui.commands.curves.composite_selection import CompositeCollector
        return CompositeCollector(p)
    if p.kind in ("bridge", "divide_curve", "swept", "through_curves", "curve_mesh"):
        from ui.commands.curves.source_rules import PathInputs
        return PathInputs(p)
    if p.kind in ("extrude", "revolve"):
        kind = "section"
    elif p.kind == "extract_geometry":
        kind = "extract"
    elif p.kind in EDGE_OPERATIONS:
        kind = "edge"
    elif p.kind in DIRECT and isinstance(p.fields.get("face"), ObjectList):
        kind = "direct"
    else:
        return None
    return Collector(p, kind)


class Collector:
    def __init__(self, panel, family):
        self.panel = p = panel
        self.w = p.window
        self.family = family
        self.supports_review = family in ("extract", "edge", "direct")
        self.show_result = family == "direct"
        self.direct_rule = "Faces"
        self.previous_target = None
        self.special = ""
        self.modifiers = {}
        self.marks = ()
        self.result = ()
        self.chosen = ()
        self.stops = ()
        self.reversed = False
        self.support = None
        self.first = None
        self.rim_faces = []
        self.last_segment = None
        self.rows = {}
        self.frozen = False
        self.initialized = False
        if family == "extract":
            self.rows.update(face=p.source_step, boundary_faces=p.boundary_step, edges=p.edge_step)
        if family == "edge":
            self.rows["edges"] = p.edge_step
            if p.edge_rule.findData("Body edges") < 0:
                p.edge_rule.addItem("Body Edges", "Body edges")
            if p.initial_rule == "Body edges":
                p.edge_rule.setCurrentIndex(p.edge_rule.findData("Body edges"))
        if family in ("extract","edge"):
            for i in range(p.edge_rule.count()):
                key = p.edge_rule.itemData(i)
                p.edge_rule.setItemText(i, dict(EDGES).get(key, key))
            p.edge_rule.activated.connect(self.panel_rule)
        if family == "direct":
            i = p.form.getWidgetPosition(p.fields["face"])[0]
            if i >= 0:
                step = SelectRow(p, "face", "Select Face", self.arm_direct)
                p.form.insertRow(i, step)
                self.rows["face"] = step

    @property
    def field(self):
        p = self.panel
        if self.family == "section":
            return "section"
        if self.family == "edge":
            return "edges"
        if self.family == "direct":
            return "face"
        method = p.value("extract")
        if method == "Edges":
            return "edges"
        if method == "Body":
            return "target"
        if p.active == "boundary_faces" and method in ("Region", "Tangent faces"):
            return "boundary_faces"
        return "face"

    @property
    def shape(self):
        return self.panel.d.active.shapes.get(self.panel.value("target"))

    def fresh(self):
        p = self.panel
        if self.w.editor is not p or (p.d.owner, p.d.revision, p.d.work) != p.epoch:
            raise ValueError("Selection source changed. Reopen the command.")

    def reset_chain(self):
        self.first = self.support = None
        self.rim_faces = []
        self.reversed = False
        self.last_segment = None

    def selection_options(self, rule=None):
        """Return supported controls for the live or proposed rule, without arming it."""
        if self.family == "composite":
            current = self.rule
        elif self.family in ("edge", "extract") and self.field == "edges":
            current = self.special or self.panel.edge_rule.currentData()
        else:
            return ()
        if rule is None:
            rule = current
        if rule not in ("Tangent", "Connected"):
            return ()
        fields = []
        if rule == "Tangent":
            fields.append(("tangent_angle", "Tangent Angle (Degrees)", DEFAULT_TANGENT_ANGLE))
        if self.family == "composite":
            fields.extend((("within_feature", "Chain within Feature", False),
                           ("follow_fillet", "Follow Fillet", False)))
        if self.family in ("composite", "extract"):
            fields.append(("boundary_only", "Boundary Edges Only", False))
        return tuple((key, label, self.modifiers.get(key, default))
                     for key, label, default in fields)

    def set_selection_options(self, values):
        """Validate the entire draft before changing either the rule settings or preview."""
        self.fresh()
        allowed = {key for key, _, _ in self.selection_options()}
        if not isinstance(values, dict) or not allowed.issuperset(values):
            raise ValueError("Choose options supported by the current curve rule")
        for key, value in values.items():
            if key == "tangent_angle":
                tangent_limit(value)
            elif type(value) is not bool:
                raise ValueError("Use true or false for curve selection options")
        proposed = self.modifiers | values
        if not values or proposed == self.modifiers:
            return
        p = self.panel
        if self.family == "edge" and p.value("edges"):
            # Live edge details keep their original seed rows until commit.
            self._expanded_rows(p.value("edges"), self._prior_edges(), proposed)
        self.modifiers = proposed
        if self.family == "edge":
            p.input_changed()
        self.update()

    def edge_expansion(self, rule, seed, modifiers=None):
        """Preview, input collection and commit use one resolution of a seed."""
        opts = self.modifiers if modifiers is None else modifiers
        shape = self.shape
        if shape is None:
            raise ValueError("Select a valid source before picking edges")
        angle = opts.get("tangent_angle", DEFAULT_TANGENT_ANGLE)
        if (self.family == "extract" and rule in ("Tangent", "Connected")
                and opts.get("boundary_only")):
            owner = self.panel.value("target")
            path = ordered_picks({owner: shape}, owner + ":" + seed, rule, boundary_only=True,
                                 tangent_angle=angle if rule == "Tangent" else DEFAULT_TANGENT_ANGLE)
            return SelectionResult(edges=tuple(uid.partition(":")[2] for uid, _ in path))
        return resolve(shape, rule, (seed,), face=self.support,
                       angle_rad=tangent_limit(angle) if rule == "Tangent" else None)

    def _prior_edges(self):
        p = self.panel
        if p.value("target") == p.original.get("args", {}).get("target"):
            return getattr(p, "edge_refs", [])
        return []

    def _expanded_rows(self, rows, prior, modifiers):
        if self.shape is None:
            raise ValueError("Select a valid source before picking edges")
        seeds = seed_names(self.shape, rows, prior, self.panel.d.result.quantities)
        extra = dict.fromkeys(name for seed in seeds
                              for name in self.edge_expansion("Tangent", seed, modifiers).edges
                              if name not in seeds)
        expanded = [*rows, *self.edge_rows(extra)] if extra else list(rows)
        # A generated midpoint must resolve back to exactly the source edge.
        if seed_names(self.shape, expanded, prior, self.panel.d.result.quantities) != (*seeds, *extra):
            raise ValueError("These expanded edges need unambiguous picks")
        return expanded

    def custom_edge_rows(self, args):
        """The native dynamic Tangent rule carries only its default tolerance."""
        if (self.family != "edge" or self.panel.edge_rule.currentData() != "Tangent"
                or self.modifiers.get("tangent_angle", DEFAULT_TANGENT_ANGLE) == DEFAULT_TANGENT_ANGLE):
            return None
        return self._expanded_rows(args["edges"], args.get("edge_refs", []), self.modifiers)

    def panel_rule(self):
        if not self.frozen:
            self.choose_rule(self.panel.edge_rule.currentData())

    def activate(self):
        p = self.panel
        if self.family == "edge":
            p.active = "edges"
            self.w.set_filter("edge")
        self.update()

    def preview(self, enabled):
        p = self.panel
        self.show_result = bool(enabled and p.change)
        if p.change:
            p.preview(p.change)
        else:
            self.w.display()
        self.update()

    def arm_direct(self):
        self.panel.arm_face()
        self.preview(False)

    def arm_edges(self):
        self.show_result = False
        self.panel.active = "edges"
        self.w.set_filter("face" if self.needs_face() else "edge")
        self.preview(False)

    def needs_face(self):
        if self.special in FACE_EDGE_RULES:
            return True
        if self.special in ("Loop", "Chain") and not self.support:
            return self.shape is not None and bool(self.shape.Faces)
        return False

    def choose_rule(self, rule):
        p = self.panel
        if self.frozen or self.w.editor is not p:
            return
        if self.family == "section":
            if p.active == "region_pick" and rule != "region_pick":
                extent_options.cancel_region(p)
            if rule in ("section", "section_face") and p.value("region") != "All":
                p.set_value("region","All")
            if rule == "section_face":
                extent_options.arm_boundary(p)
            elif rule == "region_toggle":
                extent_options.add_region(p)
            elif rule == "region_pick":
                if p.region_picker.running and p.region_picker.toggle:
                    extent_options.cancel_region(p)
                if p.active != "region_pick":
                    extent_options.arm_region(p)
            else:
                p.active = "section"
                p.window.set_filter(p.original_filter)
                p.window.display()
                p.window.prompt.setText("Select the sketch or curve feature to use as a section")
            self.update()
            return
        self.show_result = False
        if self.field == "edges":
            self.reset_chain()
            self.special = rule if rule in EXPANDED else ""
            p.active = "edges"
            with QSignalBlocker(p.edge_rule):
                key = "Single" if self.special else rule
                if p.edge_rule.findData(key)<0:
                    p.edge_rule.addItem(dict(EDGES)[key], key)
                p.edge_rule.setCurrentIndex(p.edge_rule.findData(key))
            self.w.set_filter("face" if self.needs_face() else "edge")
            # In extraction an explicit list is stored. Restart the selection
            # when changing from one expansion method to another.
            if self.family == "extract" and p.value("edges"):
                p.set_value("edges", [])
            p.input_changed()
        elif self.family == "extract":
            if self.field == "boundary_faces" and rule == "Faces":
                return
            if rule != p.value("extract"):
                p.set_value("extract", rule)
            if rule == "Region" and len(p.value("face")) == 1:
                p.active = "boundary_faces"
            if rule=="Region boundary faces" and len(p.value("face"))==1:
                from .face_region_pick import arm
                return arm(p,"tools")
            self.w.set_filter("face")
        elif self.family == "direct":
            self.direct_rule = rule
            p.active = "face"
            self.w.set_filter("face")
            # Expand existing picks atomically or reject the entire proposed set.
            if rule != "Faces" and p.value("face"):
                try:
                    self.expand_direct(_subnames(self.shape, p.value("face")))
                except PICK_ERRORS as exc:
                    self.w.prompt.setText(str(exc))
                    self.direct_rule = "Faces"
                    self.update()
                    return
        self.preview(False)

    def take(self, uid):
        """Handle only context-specific rules. Ordinary selections stay with the task."""
        p = self.panel
        owner, _, name = uid.partition(":")
        if self.family == "section":
            if p.active == "section" and owner and not name and p.fields["section"].findData(owner) >= 0:
                p.set_value("section", owner)
                return True
            return False
        if not name.startswith(("Face", "Edge")):
            return False
        if "@" in owner or owner not in p.d.active.shapes:
            self.w.prompt.setText("Select source geometry in the Work Part")
            return True
        try:
            self.fresh()
            target = p.value("target")
            if self.family == "direct" and self.direct_rule != "Faces" and name.startswith("Face"):
                if owner != target:
                    raise ValueError("Select the target body before growing a face set")
                self.expand_direct((name,))
                return True
            if self.field != "edges":
                return False
            if p.active == "edge_loop" and not self.special:
                return False
            if self.special or self.family == "extract":
                if target != owner and (self.support or self.first or self.rim_faces or p.value("edges")):
                    raise ValueError("Clear the current selection before changing its source")
                if target != owner and not p.set_value("target", owner):
                    raise ValueError("Choose an eligible source in the Work Part")
                self.take_edge(name)
                return True
            return False
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
            return True

    def pick_group(self, ids, *, append, remove):
        """Validate every subshape before mutating a single command field."""
        p = self.panel
        self.fresh()
        if self.family == "section" or self.field == "target" or self.show_result:
            raise ValueError("Activate a face or edge input before selecting a group")
        field, target = self.field, p.value("target")
        if any(uid.partition(":")[0] != target for uid in ids):
            raise ValueError("Limit this selection to one target in the Work Part")
        names = tuple(dict.fromkeys(uid.partition(":")[2] for uid in ids))
        if field == "edges" and self.special == "Face edges":
            names = tuple(dict.fromkeys(edge for face in names
                         for edge in resolve(self.shape, self.special, (face,)).edges))
        elif field == "edges" and (self.special or p.edge_rule.currentData() != "Single"):
            raise ValueError("Choose Single Curve or Face Edges to select an area")
        if self.family == "extract" and field == "face" and p.value("extract") != "Faces":
            raise ValueError("Pick a single seed for this rule or switch to Single Face")
        if self.family == "direct" and self.direct_rule != "Faces":
            raise ValueError("Choose Single Face before selecting an area")
        prefix = "Edge" if field == "edges" else "Face"
        if not all(name.startswith(prefix) and name[4:].isdigit() for name in names):
            raise ValueError(f"Limit this selection to {prefix.lower()}s on the target")
        current = self.stops if field == "boundary_faces" else self.chosen
        if field == "face" and getattr(p, "provisional_face", False):
            current = ()
        if remove:
            combined = tuple(k for k in current if k not in names)
        else:
            combined = tuple(dict.fromkeys((*current, *names))) if append else names
        if not combined:
            self.clear(field)
        elif field == "edges":
            self.write_edges(combined, replace=True)
        else:
            encode = face_token if self.family == "extract" else face_seed
            marks = [encode(self.shape, name) for name in combined]
            if len(set(marks)) != len(combined) or not p.set_value(field, marks):
                raise ValueError("This selection includes a face that cannot be identified uniquely")
            if hasattr(p, "provisional_face"):
                p.provisional_face = False
        self.update()

    def expand_direct(self, seeds):
        p = self.panel
        names = resolve(self.shape, self.direct_rule, seeds).faces
        chosen = [face_seed(self.shape, name) for name in names]
        previous = [] if getattr(p, "provisional_face", False) else p.value("face")
        values = list(dict.fromkeys([*previous, *chosen]))
        if len(set(chosen)) != len(names) or not p.set_value("face", values):
            raise ValueError("This rule includes a face which the operation cannot use")
        if hasattr(p, "provisional_face"):
            p.provisional_face = False

    def take_edge(self, name):
        p = self.panel
        rule = self.special or p.edge_rule.currentData()
        shape = self.shape
        if self.needs_face():
            if not name.startswith("Face"):
                raise ValueError("Select the face that supports the required edges")
            if rule in ("Chain","Loop"):
                # Validate the face against the current target before arming a second pick.
                resolve(shape, "Faces", (name,))
                self.support = name
                self.w.set_filter("edge")
                self.update()
                return
        elif not name.startswith("Edge"):
            raise ValueError("Select an edge")
        replace = False
        if rule in FACE_EDGE_RULES:
            faces = (name,)
            if rule == "Outer edges of faces":
                faces = tuple(dict.fromkeys([*self.rim_faces, name]))
                replace = True
            ids = resolve(shape, rule, faces).edges
            self.rim_faces = list(faces)
        elif rule == "Chain":
            if self.first is None:
                resolve(shape, "Single", (name,))
                if self.support and name not in resolve(shape,"Face edges",(self.support,)).edges:
                    raise ValueError("The start edge must be on the supporting face")
                self.first = name
                self.update()
                return
            ids = resolve(shape, rule, (self.first,), end=name, face=self.support,
                          reverse=self.reversed).edges
            self.last_segment = (self.first, name)
            self.first = None
            replace = True
        else:
            ids = self.edge_expansion(rule, name).edges
        self.write_edges(ids, replace)

    def edge_rows(self,names):
        p = self.panel
        if not names:
            raise ValueError("This selection has no usable edges")
        shape = self.shape
        rows = [[f"{v / UNITS[p.d.units][0]:.15g}" for v in midpoint(shape.getElement(sub))]
                for sub in names]
        if len({tuple(r) for r in rows}) != len(rows):
            raise ValueError("Coincident pick points. Select a smaller edge set.")
        return rows

    def write_edges(self, names, replace=False):
        p = self.panel
        rows = self.edge_rows(names)
        old = [] if replace else list(p.value("edges"))
        values = old + [row for row in rows if row not in old]
        if replace and hasattr(p, "edge_refs"):
            p.edge_refs = []
        p.active = "edges"
        p.set_value("edges", values)

    def flip(self):
        self.reversed = not self.reversed
        if self.last_segment and not self.first:
            start, end = self.last_segment
            try:
                names = resolve(self.shape, "Chain", (start,), end=end, face=self.support,
                                reverse=self.reversed).edges
                self.write_edges(names, replace=True)
            except PICK_ERRORS as exc:
                self.reversed = not self.reversed
                self.w.prompt.setText(str(exc))
                return
        self.update()

    def clear(self, key=None):
        p = self.panel
        key = key or self.field
        if key == "section":
            p.active = "section"
            if not p.set_value("section", ""):
                self.w.prompt.setText("Choose a new section or open Sketch Section")
            return
        if key == "target":
            if not p.set_value("target",""):
                self.w.prompt.setText("Choose a different source body")
            return
        if key not in p.fields:
            return
        self.show_result = False
        if key == "edges":
            self.reset_chain()
            if hasattr(p, "edge_refs"):
                p.edge_refs = []
        if key == "face" and self.family == "extract":
            with QSignalBlocker(p.fields["boundary_faces"]):
                p.set_value("boundary_faces", [])
        p.active = key
        p.set_value(key, [])
        self.w.view.selected = ""
        self.w.set_filter("face" if key != "edges" or self.needs_face() else "edge")
        self.update()

    def remove_last(self):
        if self.first:
            self.first = None
            self.update()
            return
        key = self.field
        if key in ("section", "target"):
            return
        values = list(self.panel.value(key))
        if values:
            if len(values)==1:
                return self.clear(key)
            self.panel.set_value(key,values[:-1])

    def remove(self, uid):
        """Shift-click removes a seed. A related element has no independent record."""
        owner, _, detail = uid.partition(":")
        p = self.panel
        if self.family == "section":
            if owner == p.value("section"):
                self.clear("section")
            return
        if owner != p.value("target"):
            return
        if detail in self.stops:
            key, names = "boundary_faces", self.stops
        elif detail in self.chosen:
            key, names = ("edges" if detail.startswith("Edge") else "face"), self.chosen
        else:
            self.w.prompt.setText("Remove the original pick or change its selection rule")
            return
        values = list(p.value(key))
        if len(values) == 1:
            self.clear(key)
        elif len(values) == len(names):
            values.pop(names.index(detail))
            p.set_value(key, values)

    def advance(self):
        p = self.panel
        if self.family == "extract" and p.value("extract") == "Region":
            if self.field == "face" and p.value("face"):
                extract_tasks.arm(p, "boundary_faces")
                self.update()
                return True
            if self.field == "boundary_faces" and p.change and not self.show_result:
                self.preview(True)
                return True
        if self.first or (self.special in {"Loop","Chain"} and self.support and not self.chosen):
            self.w.prompt.setText("Complete the edge selection before continuing")
            return True
        return False

    def _resolve_faces(self, method, shape):
        p = self.panel
        if method == "All faces":
            self.result = resolve(shape, method, ()).faces
            return
        self.chosen = _subnames(shape, p.value("face"))
        if method=="Region boundary faces":
            self.result = self.chosen
            return
        if method in ("Region","Tangent faces") and self.family=="extract":
            self.stops = _subnames(shape, p.value("boundary_faces"))
        if not self.chosen or (method == "Region" and not self.stops):
            return
        args = {}
        if self.family == "extract":
            args["cross_inner"] = p.value("cross_inner")
            if method == "Tangent faces":
                q = (p.change.result if p.change else p.d.result).quantities
                value = p.proposed.get("angle_tolerance") if p.change else p.value("angle_tolerance")
                args["angle_rad"] = q.read(value, "angle")
        self.result = resolve(shape, method, self.chosen, stops=self.stops, **args).faces

    def _resolve_edges(self, shape):
        p = self.panel
        self.chosen = seed_names(shape, p.value("edges"), self._prior_edges(), p.d.result.quantities)
        if not self.chosen:
            return
        if self.family == "extract" or self.special or p.edge_rule.currentData() == "Single":
            self.result = self.chosen
            return
        result = {}
        for seed in self.chosen:
            for name in self.edge_expansion(p.edge_rule.currentData(), seed).edges:
                result[name] = None
        self.result = tuple(result)

    def _mark(self, owner):
        related = [name for name in self.result if name not in self.chosen]
        extra = list(self.rim_faces)
        if self.support:
            extra.append(self.support)
        if self.first:
            extra.append(self.first)
        marks = []
        for role, names in (("related", related), ("seed", self.chosen), ("stop", self.stops),
                            ("candidate", extra)):
            if names:
                faces = _numbers(name for name in names if name.startswith("Face"))
                edges = _numbers(name for name in names if name.startswith("Edge"))
                marks.append((owner, role, faces, edges))
        self.marks = tuple(marks)

    def _steps(self, field, method):
        p = self.panel
        for key, step in self.rows.items():
            visible = (key == "face" and field in ("face","boundary_faces") and method != "All faces"
                       or key == "boundary_faces" and method in ("Region","Tangent faces")
                       or key == "edges" and field == "edges")
            if key == "face" and self.family == "extract":
                step.select.setText("Seed Face" if method == "Region" else "Select Face")
            step.setVisible(visible)
            p.show_field(key, visible and step.details.isChecked())
            if visible:
                value = p.value(key)
                count = len(value) if value else 0
                step.update_step(key == field and not self.show_result, count,
                                 key != "boundary_faces" or method == "Region")

    def _describe(self, field, method):
        p = self.panel
        if field == "edges":
            rule = self.special or p.edge_rule.currentData()
            hint = "Pick edges. Shift-click removes a pick."
            if self.needs_face():
                hint = ("Choose a face supporting the chain" if rule in {"Chain","Loop"}
                        else "Select a face to collect its edges")
            elif rule == "Chain":
                hint = ("Select the end edge. Reverse changes the path." if self.first
                        else "Select the start edge on the supporting face")
            elif rule == "Loop":
                hint = "Pick an edge on the required loop"
            elif rule in ("Connected", "Tangent"):
                if self.family == "extract" and self.modifiers.get("boundary_only"):
                    hint = "Pick a free boundary edge of a sheet. Existing picks stay selected."
                elif (rule == "Tangent" and
                      self.modifiers.get("tangent_angle", DEFAULT_TANGENT_ANGLE) != DEFAULT_TANGENT_ANGLE):
                    hint = "Custom tangent picks are stored as individual edges on commit."
            return "Curve Rule", EDGES, rule, _unit(len(self.result), "edge"), hint
        if field == "target":
            return "Body Rule", (("Body", "Single Body"),), "Body", "", "Select a body in the Work Part"
        if field == "boundary_faces":
            return "Face Rule", FACES[:1], "Faces", _unit(len(self.result), "face"), (
                "Pick boundary faces. Middle-click to review." if method == "Region"
                else "Pick boundary faces where tangency growth should stop.")
        if self.family == "direct":
            choices = tuple(pair for pair in FACES if pair[0] not in ("All faces", "Region", "Face chain","Region boundary faces"))
            return "Face Rule", choices, self.direct_rule, _unit(len(self.chosen),"face"), "Select faces on the target"
        if method=="Region boundary faces":
            return "Face Rule",FACES,method,_unit(len(p.value("tools")),"curve"),(
                "Select a supporting face, boundary curves and an inside point")
        return "Face Rule", FACES, method, _unit(len(self.result), "face"), (
            "Select one seed face, then select boundary faces." if method == "Region"
            else "Pick a starting face. Shift-click removes a pick.")

    def update(self):
        p = self.panel
        if self.w.editor is not p or self.frozen or p.building:
            return
        if p.applied:
            self.w.intent.detach(p)
            return
        self.frozen = True
        try:
            bar = self.w.intent
            if self.family == "section":
                rule = (p.active if p.active in ("section_face","region_pick")
                        else "region_pick" if p.value("region") in ("Inside point","Datum point") else "section")
                choices = SECTIONS
                message = "Select a section, use the edges of a planar face or pick inside a closed profile"
                if p.value("region") == "Inside point":
                    choices += (("region_toggle", "Add or Remove Region"),)
                    message = "Pick inside a cell to replace the active region, or choose Add or Remove Region"
                    if p.region_picker.running and p.region_picker.toggle:
                        rule = "region_toggle"
                bar.bind(self, "Curve Rule", choices, rule, "", False, message)
                return
            target = p.value("target")
            if self.previous_target is not None and self.previous_target != target:
                self.reset_chain()
            self.previous_target = target
            field = self.field
            method = p.value("extract") if self.family == "extract" else "Faces"
            if not p.change:
                self.show_result = False
            self._steps(field, method)
            self.chosen = self.stops = self.result = ()
            error = ""
            try:
                if self.shape is not None:
                    if field == "edges":
                        self._resolve_edges(self.shape)
                    elif field != "target":
                        self._resolve_faces(method, self.shape)
            except PICK_ERRORS as exc:
                error = str(exc)
            self._mark(target)
            self.w.view.selection_marks = () if self.show_result else self.marks
            self.w.view.update()
            title, choices, current, count, hint = self._describe(field, method)
            can_remove = bool(self.first or (self.stops if field == "boundary_faces" else self.chosen))
            bar.bind(self, title, choices, current, count, can_remove, error or hint)
            if self.show_result:
                self.w.prompt.setText("Review the proposed result. Choose Select Input to change the selection.")
            elif error:
                self.w.prompt.setText(error)
            else:
                self.w.prompt.setText(hint)
        finally:
            self.frozen = False
