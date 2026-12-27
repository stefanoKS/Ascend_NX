"""Live section intent for the Extrude and Revolve command windows."""
from types import SimpleNamespace

from PySide6.QtCore import QPointF

from ui.viewport.curve_grip import CurveGrip
from . import extent_options, extent_rows, extent_sections, section_edit


# Data keys are also used by the row's options dialog and keyboard actions.
# A complete section retains the support plane. Picking face edges instead
# creates an editable edge collection, which can be combined with other picks.
SECTIONS = (
    ("section", "Complete Section"),
    ("Infer", "Infer Curves"),
    ("Single", "Single Curve"),
    ("Connected", "Connected Curves"),
    ("Tangent", "Tangent Curves"),
    ("Feature", "Feature Curves"),
    ("Group", "Curves in Group"),
    ("Chain", "Chain Between"),
    ("Loop", "Edge Loop"),
    ("section_face", "Planar Face Boundary"),
    ("Face edges", "Face Edges"),
    ("Perimeter", "Outer Loop of Face"),
    ("Outer edges of faces", "Outer Edges of Faces"),
    ("Sheet edges", "Sheet Edges"),
    ("Body edges", "Body Edges"),
    ("region_pick", "Region Boundary Curves"),
)
WHOLE = ("section", "section_face", "region_pick", "region_toggle")
CHANNELS = ("section_keys", "extent_rule", "angle")


def edge_point(p, uid, pos):
    """Project a real pointer location onto the exact trimmed edge in its part."""
    owner, _, sub = uid.partition(":")
    if pos is None or not sub.startswith("Edge"):
        return None
    if owner not in p.eligible or owner not in p.d.active.shapes or "@" in owner:
        raise ValueError("Choose an earlier edge in the Work Part")
    edge = p.d.active.shapes[owner].getElement(sub)
    view = p.window.view
    frame = p.window.scene_ids.get(owner, {}).get("frame")
    projector = (SimpleNamespace(project=lambda xyz: view.project(frame.point(xyz)))
                 if frame is not None else view)
    parameter = CurveGrip.closest(edge, projector, QPointF(pos))
    return tuple(edge.valueAt(parameter))


def pick_edge(p, uid):
    point = None
    pos = getattr(p.window.selection, "active_point", None)
    if pos is not None and any(k == "stop_at_intersection" and v
                               for k, _, v in p.edge_hover.selection_options()):
        point = edge_point(p, uid, pos)
    return extent_sections.select(p, uid, pick=point)


class SectionCollector:
    """Keep section rules off unrelated rows, including direction and Boolean."""
    family = "section"
    show_result = supports_review = False
    chosen = stops = ()

    def __init__(self, p):
        self.panel = p
        self.w = p.window
        self.rows = p.extent_rows
        self.infer = p.kind == "extrude" and not p.uid and not p.extent_owner
        self.frozen = False
        p.curve_context = lambda menu, pos: section_edit.context(p, menu, pos)

    def input_scene(self, sources, preview):
        return section_edit.input_scene(self.panel, sources, preview)

    @property
    def quick_delay(self):
        return self.panel.active == "section_keys" and not self.panel.applied

    @property
    def pick_generation(self):
        p = self.panel
        if not self.quick_delay:
            return None
        h = p.edge_hover
        return (p.extent_owner, tuple(p.value("section_keys")), p.value("angle"), h.pending,
                tuple(sorted(h.settings.items())), h.generation)

    def quick_remove(self, choices):
        section_edit.quick_remove(self.panel, choices)

    @property
    def field(self):
        return "section_keys" if not self.inferring and self.rule not in WHOLE else "section"

    @property
    def pending_chain(self):
        h = self.panel.edge_hover
        return bool(h.pending or h.awaiting)

    @property
    def inferring(self):
        p = self.panel
        return (self.infer and not p.extent_owner and p.active not in (*CHANNELS, "section_face")
                and not p.edge_hover.awaiting and not p.region_picker.running and p.value("region") == "All")

    @property
    def rule(self):
        p = self.panel
        if p.active == "section_face":
            return "section_face"
        if p.region_picker.running:
            return "region_toggle" if p.region_picker.toggle else "region_pick"
        if p.active in CHANNELS or p.edge_hover.awaiting == "section_keys":
            return p.value("extent_rule")
        if p.edge_hover.awaiting == "section_face":
            return "section_face"
        if p.value("region") in ("Inside point", "Datum point"):
            return "region_pick"
        if p.extent_owner and p.active != "section":
            return p.value("extent_rule")
        return "Infer" if self.inferring else "section"

    def fresh(self):
        p = self.panel
        if self.w.editor is not p or p.applied or p.epoch != (p.d.owner, p.d.revision, p.d.work):
            raise ValueError("Selection source changed. Reopen the command.")

    def another_input(self):
        active = self.panel.active
        return (active in self.rows and active not in ("section", "section_keys")
                or active in ("snap_start", "snap_end"))

    def activate(self):
        p = self.panel
        if not p.active and (self.inferring or not p.value("section")):
            p.active = "section"
            extent_rows.update_steps(p)
        self.update()

    def selection_options(self, rule=None):
        rule = rule or self.rule
        return () if rule in WHOLE else self.panel.edge_hover.selection_options(rule)

    def set_selection_options(self, values):
        self.fresh()
        if self.another_input() or self.w.intent.target is not self or self.rule in WHOLE:
            return
        p = self.panel
        p.edge_hover.set_selection_options(values)
        if not p.value("section_keys") or p.edge_hover.pending:
            # Keep the original geometry available for the next seed.
            extent_sections.begin(p)
        self.update()

    def choose_rule(self, rule):
        p = self.panel
        if self.frozen or self.w.editor is not p or self.another_input():
            return
        try:
            self.fresh()
            if rule == "region_toggle":
                extent_options.add_region(p)
            elif rule == "region_pick":
                if p.region_picker.running and p.region_picker.toggle:
                    extent_options.cancel_region(p)
                if not p.region_picker.running:
                    extent_options.arm_region(p)
                    if p.value("section_keys"):
                        extra = "For the whole profile, choose Complete Section, then Region Boundary Curves."
                        p.region_picker.message(f"{p.feedback.text()} {extra}")
            else:
                extent_options.cancel_region(p)
                if p.value("region") != "All":
                    p.set_value("region", "All")
                if rule == "section_face":
                    extent_options.arm_boundary(p)
                elif rule == "section":
                    self.infer = False
                    extent_sections.choose_section(p)
                    self.w.prompt.setText("Select a complete sketch, curve feature or planar face")
                else:
                    extent_sections.set_rule(p, rule)
            extent_rows.update_steps(p)
        except (ValueError, KeyError, IndexError, RuntimeError) as exc:
            self.w.prompt.setText(str(exc))
        self.update()

    def take(self, uid):
        # Rows route ordinary whole-object and face references through the same
        # checks as other inputs, including ownership and document revision.
        p = self.panel
        if not p.region_picker.running and not self.another_input() and p.active != "section":
            if p.edge_hover.awaiting:
                # Editing a number changes keyboard focus, not the pick request.
                p.active = p.edge_hover.awaiting
            elif p.active in ("extent_rule", "angle"):
                p.active = "section_keys"
        return False

    def flip(self):
        settings = {k: v for k, _, v in self.selection_options()}
        if "reverse" in settings:
            try:
                self.set_selection_options({"reverse": not settings["reverse"]})
            except ValueError as exc:
                self.w.prompt.setText(str(exc))

    def clear(self, key=None):
        p = self.panel
        if self.w.editor is not p or p.applied:
            return
        extent_options.cancel_region(p)
        key = key or (p.active if p.active in self.rows else self.field)
        if key == "section_keys":
            extent_sections.clear(p)
        elif key in self.rows:
            extent_rows.clear_input(p, key)
        self.update()

    def remove_last(self):
        p = self.panel
        if self.another_input() or self.w.intent.target is not self:
            return
        try:
            self.fresh()
            if p.edge_hover.pending or p.extent_owner:
                extent_sections.remove_last(p)
            elif p.value("section"):
                self.clear("section")
        except ValueError as exc:
            self.w.prompt.setText(str(exc))
        self.update()

    def remove(self, uid):
        p = self.panel
        try:
            self.fresh()
            if p.active in self.rows and p.active not in ("section", "section_keys"):
                extent_rows.remove(p, uid)
            elif p.edge_hover.pending or p.extent_owner:
                section_edit.remove_member(p, uid)
            elif uid.partition(":")[0] == p.value("section").partition(".")[0]:
                self.clear("section")
        except ValueError as exc:
            self.w.prompt.setText(str(exc))
        self.update()

    def pick_group(self, ids, *, append, remove):
        self.fresh()
        if self.field != "section_keys" or self.rule != "Single":
            raise ValueError("Choose Single Curve to select section edges by area")
        extent_sections.batch(self.panel, ids, append=append, remove=remove)
        self.update()

    def advance(self):
        if self.panel.edge_hover.pending:
            self.w.prompt.setText("Pick the other end of the chain or remove the start pick")
            return True
        return False

    def update(self):
        p = self.panel
        if self.w.editor is not p or self.frozen or p.building:
            return
        bar = self.w.intent
        if p.applied:
            bar.detach(p)
            return
        if p.active == "section_face":
            p.edge_hover.pending = ""
            p.edge_hover.awaiting = "section_face"
            if p.change:
                p.invalid(ValueError("Choose a planar face to sweep its boundary loops"))
            extent_rows.update_steps(p)
        elif p.region_picker.running:
            p.edge_hover.pending = ""
            extent_rows.update_steps(p)
        if self.pending_chain:
            # The previous preview is gone. Its editable callouts would still
            # intercept hover and clicks over short edges, especially at high DPI.
            # Keep the checkbox and values so the next preview restores them.
            p.toggle_dimensions(False)
            self.w.view.handle = None
        if self.another_input():
            if bar.target is self:
                bar.detach(p)
            if p.active in self.rows:
                bar.pointer.bind(self.rows[p.active])
            return
        self.frozen = True
        try:
            choices = SECTIONS
            rule = self.rule
            if p.value("region") == "Inside point":
                choices += (("region_toggle", "Add or Remove Region"),)
            count = ""
            last = bool(p.value("section"))
            hint = "Pick an entire sketch or curve feature, or choose a curve selection rule."
            if rule in ("region_pick", "region_toggle"):
                hint = "Pick inside a closed profile. Add or Remove Region changes one cell at a time."
                if p.value("section_keys"):
                    hint += " Choose Complete Section first to use the whole profile."
                last = False
            elif rule == "section_face":
                hint = "Pick a planar face to use its complete boundary and normal."
            elif self.inferring:
                hint = "Select a curve feature, an edge or a planar face to sketch on."
            elif rule not in WHOLE:
                n = p.edge_hover.count
                count = str(n) + (" edge" if n == 1 else " edges")
                last = bool(p.edge_hover.pending or p.value("section_keys"))
                hint = ("Pick the end of the chain. Remove Last cancels the start."
                        if p.edge_hover.pending else
                        "Right-click a member to edit its rule. Shift-click to remove one curve.")
            bar.bind(self, "Curve Rule", choices, rule, count, last, hint)
        finally:
            self.frozen = False
