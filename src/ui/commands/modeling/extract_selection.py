"""Keep Extract Geometry input picks separate from its proposed result."""

from PySide6.QtCore import QSignalBlocker

from core.geometry_datums import face_token
from core.selection_rules import resolve
from modeling.detail.edge_selections import RULES, seed_names
from ui.selection.collectors import Collector, EDGES, EXPANDED, PICK_ERRORS, _subnames
from ui.selection.input_geometry import restore_inputs
from . import edge_edit, extract_edit


class ExtractCollector(Collector):
    def __init__(self, p):
        super().__init__(p, "extract")
        self.groups = ()
        self.slot = self.edge_seed = None
        self.rule = "Single"
        p.edge_rule.activated.disconnect(self.panel_rule)
        p.edge_rule.currentIndexChanged.connect(self.panel_rule)
        p.accepts_pick = lambda uid: not self.show_result and not p.applied
        p.curve_context = self.context

    def context(self, menu, pos):
        before = len(menu.actions())
        self.edit.context(self, menu, pos)
        if len(menu.actions()) > before:
            menu.setProperty("memberRules", True)

    @property
    def owner(self):
        return self.panel.value("target")

    @property
    def edit(self):
        return edge_edit if self.field == "edges" else extract_edit

    @property
    def quick_delay(self):
        p = self.panel
        return (not self.show_result and not p.applied and self.field != "target"
                and p.value("extract") != "Region boundary faces")

    def quick_remove(self, choices):
        self.edit.quick_remove(self, choices)

    def restore_edit_inputs(self, sources):
        p = self.panel
        restore_inputs(p, sources, {p.value("target")})
        sources.pop(p.uid, None)

    def _describe(self, field, method):
        title, choices, current, count, hint = super()._describe(field, method)
        if self.result and field == "face" and method not in ("Region", "Region boundary faces"):
            hint = "Right-click a highlighted face to edit its rule. Shift-click removes one face."
        elif self.result and field == "edges" and current in RULES and not self.modifiers:
            hint = "Right-click a highlighted edge to edit its rule. Shift-click removes one edge."
        return title, choices, current, count, hint

    @property
    def pick_generation(self):
        p = self.panel
        return (p.value("target"), p.value("extract"), self.show_result, self.chosen,
                self.stops, self.result, self.first, self.support, self.reversed,
                self.groups, tuple(sorted(self.modifiers.items())), p.value("cross_inner"),
                p.value("angle_tolerance"))

    def require_input(self):
        self.fresh()
        if self.show_result or self.panel.applied:
            raise ValueError("Choose Select Input to change the selection.")

    def faces(self, method, seeds, stops=()):
        p = self.panel
        angle = None
        if method == "Tangent faces":
            q = (p.change.result if p.change else p.d.result).quantities
            value = p.value("angle_tolerance")
            if p.change:
                value = p.proposed.get("angle_tolerance", value)
            angle = q.read(value, "angle")
        return resolve(self.shape, method, seeds, stops=stops,
                       cross_inner=p.value("cross_inner"), angle_rad=angle).faces

    def take(self, uid):
        p = self.panel
        owner, _, name = uid.partition(":")
        try:
            self.require_input()
            method = p.value("extract")
            if method == "Region boundary faces" and p.active == "tools":
                return False
            if name.startswith(("Face", "Edge")) and (
                    owner not in p.d.active.shapes or p.fields["target"].findData(owner) < 0):
                raise ValueError("Choose source geometry in the Work Part")
            if (owner != self.owner and self.field != "target"
                    and (p.value(self.field) or self.chosen or self.stops
                         or self.support or self.first or self.rim_faces)):
                raise ValueError("Clear the current selection before changing its source")
            if name.startswith("Face") and self.field in ("face", "boundary_faces"):
                if method == "All faces":
                    return False
                mark = face_token(p.d.active.shapes[owner], name)
                if self.field == "boundary_faces":
                    if not self.chosen:
                        raise ValueError("Select a seed face before picking boundary faces")
                    if name in self.chosen:
                        raise ValueError("A boundary face must be separate from the seed")
                    if name in self.stops:
                        raise ValueError("That boundary face is already selected")
                    self.faces(method, self.chosen, (*self.stops, name))
                    p.set_value("boundary_faces", [*p.value("boundary_faces"), mark])
                    return True
                elif name in self.stops:
                    raise ValueError("A seed must be separate from the boundary faces")
                elif owner == self.owner and method == "Region" and self.stops:
                    self.faces(method, (name,), self.stops)
                elif (owner == self.owner and method == "Tangent faces"
                      and self.stops and self.chosen and name not in self.chosen):
                    raise ValueError("Use one seed when boundary faces are selected")
                elif method == "Connected faces" and name in self.result:
                    raise ValueError("That face is already in the connected selection")
                elif self.chosen and method not in (
                        "Region", "Region boundary faces", "Face chain", "Faces"):
                    self.faces(method, (*self.chosen, name), self.stops)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
            return True
        return super().take(uid)

    def validate_order(self, field, order, rule):
        """Check the staged face list on the actual source before accepting it."""
        p = self.panel
        method = p.value("extract")
        if field == "face" and rule:
            method = rule
        if not order or method == "All faces":
            return
        names = _subnames(self.shape, order)
        if field == "boundary_faces":
            if not self.chosen:
                raise ValueError("Select a seed face before picking boundary faces")
            self.faces(method, self.chosen, names)
        elif method == "Region boundary faces":
            if len(names) != 1:
                raise ValueError("Select a single supporting face")
        elif method == "Region" and not self.stops:
            if len(names) != 1:
                raise ValueError("Select one region seed")
        elif method != "Face chain" or len(names) > 1:
            stops = self.stops if method in ("Region", "Tangent faces") else ()
            self.faces(method, names, stops)

    def pick_group(self, ids, *, append, remove):
        if self.field == "boundary_faces" and not remove:
            if any(uid.partition(":")[0] != self.owner for uid in ids):
                raise ValueError("Limit this selection to one target in the Work Part")
            stops = dict.fromkeys(self.stops if append else ())
            stops.update(dict.fromkeys(uid.partition(":")[2] for uid in ids))
            self.faces(self.panel.value("extract"), self.chosen, tuple(stops))
        super().pick_group(ids, append=append, remove=remove)

    def assign_faces(self, method, names, stops=()):
        """An edited set is either one supported rule or exact individual faces."""
        self.require_input()
        p = self.panel
        if names or method == "All faces":
            self.faces(method, names, stops)
        else:
            self.w.view.selected = ""
        values = {}
        for key, picks in (("face", names), ("boundary_faces", stops)):
            tokens = [face_token(self.shape, name) for name in picks]
            if (not set(tokens).issubset(p.fields[key].options)
                    or _subnames(self.shape, tokens) != tuple(picks)):
                raise ValueError("Reselect an unambiguous face on this source")
            values[key] = tokens
        p.building = True
        try:
            p.set_value("extract", method)
            for key, tokens in values.items():
                p.set_value(key, tokens)
            p.active = "face"
        finally:
            p.building = False
        p.input_changed()

    def remove(self, uid):
        try:
            self.require_input()
            owner, _, name = uid.partition(":")
            if owner != self.owner or self.pending_chain:
                raise ValueError("Choose a selected member on the original source")
            if self.field == "edges":
                matches = list(edge_edit.matches(self, (uid,)))
                if len(matches) != 1:
                    raise ValueError("Choose a selected edge to remove")
                self.edit_group(*matches[0], "remove_member")
            elif name in self.result and self.panel.value("extract") not in (
                    "Faces", "Region boundary faces"):
                self.assign_faces("Faces", tuple(n for n in self.result if n != name))
            else:
                super().remove(uid)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))

    def reset_chain(self):
        super().reset_chain()
        self.slot = None

    @property
    def pending_chain(self):
        return (self.field == "edges" and self.owner == self.previous_target
                and bool(self.first or (self.support and self.slot is None)))

    @property
    def memberships(self):
        return tuple(names for _, _, names in self.groups)

    def _resolve_edges(self, shape):
        super()._resolve_edges(shape)
        # Native extraction stores individual edges. Reopened and manually
        # edited coordinates must never inherit an unrelated live collection.
        if tuple(n for group in self.memberships for n in group) != self.result:
            self.groups = tuple(("Single", n, (n,)) for n in self.result)
            self.slot = None

    def _mark(self, owner):
        if self.field != "edges":
            return super()._mark(owner)
        if not self.result:
            self.groups = ()
        names = self.chosen
        self.chosen = tuple(seed for _, seed, _ in self.groups if seed in self.result)
        try:
            super()._mark(owner)
        finally:
            self.chosen = names

    def expand(self, rule, seed):
        if rule in ("Single", "Feature", "Body edges"):
            return resolve(self.shape, rule, (seed,)).edges
        return self.edge_expansion(rule, seed).edges

    def _edge_rule(self, rule):
        self.reset_chain()
        self.show_result = False
        self.rule = rule
        self.special = rule if rule in EXPANDED else ""
        p = self.panel
        p.active = "edges"
        with QSignalBlocker(p.edge_rule):
            p.edge_rule.setCurrentIndex(p.edge_rule.findData(rule))
        self.w.set_filter("face" if self.needs_face() else "edge")

    def choose_rule(self, rule):
        if self.frozen or self.w.editor is not self.panel:
            return
        if self.field != "edges":
            p = self.panel
            picks = p.fields["face"]
            staged, picks.staged = picks.staged, None
            if staged and staged[0] == rule:
                p.building = True
                try:
                    p.set_value("face", staged[1])
                finally:
                    p.building = False
            elif self.field == "face" and self.chosen:
                try:
                    self.validate_order("face", p.value("face"), rule)
                except PICK_ERRORS as exc:
                    self.update()
                    self.w.prompt.setText(str(exc))
                    return
            return super().choose_rule(rule)
        try:
            self.fresh()
            if rule not in dict(EDGES):
                raise ValueError("Choose a supported curve rule")
            if rule in RULES and len(self.result) == 1 and rule != self.rule:
                self.edit_group(0, self.result[0], rule)
            else:
                self._edge_rule(rule)
                self.panel.input_changed()
        except PICK_ERRORS as exc:
            with QSignalBlocker(self.panel.edge_rule):
                self.panel.edge_rule.setCurrentIndex(self.panel.edge_rule.findData(self.rule))
            self.update()
            self.w.prompt.setText(str(exc))

    def _assign(self, groups, rule=None):
        """Resolve all rows first. Retain expressions on unchanged picks."""
        self.fresh()
        p = self.panel
        names = tuple(name for _, _, members in groups for name in members)
        old = dict(zip(self.result, p.value("edges")))
        if len(set(names)) != len(names):
            raise ValueError("An edge is already in another selection")
        rows = []
        if names:
            rows = [old.get(n, row) for n, row in zip(names, self.edge_rows(names))]
            if seed_names(self.shape, rows, [], p.d.result.quantities) != names:
                raise ValueError("Choose edges with unambiguous pick points")
        if rule is not None:
            self._edge_rule(rule)
        self.groups = tuple(groups)
        p.active = "edges"
        if not names:
            self.w.view.selected = ""
        p.set_value("edges", rows)

    def edit_group(self, index, name, rule):
        groups = list(self.groups)
        if rule == "remove_intent":
            del groups[index]
            rule = self.rule
        elif rule == "remove_member":
            groups[index:index+1] = [("Single", n, (n,)) for n in self.memberships[index] if n != name]
            rule = "Single"
        else:
            groups[index] = (rule, name, self.expand(rule, name))
        self._assign(groups, rule)

    def take_edge(self, name):
        prior = self.first, self.last_segment, self.rim_faces, self.slot
        self.edge_seed = name
        try:
            super().take_edge(name)
        except PICK_ERRORS:
            self.first, self.last_segment, self.rim_faces, self.slot = prior
            raise
        finally:
            self.edge_seed = None

    def write_edges(self, names, replace=False):
        if not self.edge_seed:
            # Area selections are already an exact ordered set.
            return self._assign([("Single", n, (n,)) for n in names])
        seed = self.last_segment[0] if self.rule == "Chain" else self.edge_seed
        group = (self.rule, seed, tuple(names))
        if self.groups == (group,):
            return
        groups = list(self.groups)
        at = self.slot if replace and self.slot is not None else len(groups)
        groups[at:at+1] = [group]
        self.slot = at
        self._assign(groups)

    def flip(self):
        self.edge_seed = self.last_segment[0] if self.last_segment else None
        try:
            super().flip()
        finally:
            self.edge_seed = None

    def remove_last(self):
        if self.show_result:
            self.preview(False)
        if self.field == "edges" and self.groups and not self.pending_chain:
            self._assign(self.groups[:-1], self.rule)
        elif self.field == "edges" and self.support and not self.first:
            self._edge_rule(self.rule)
            self.panel.input_changed()
        else:
            super().remove_last()
