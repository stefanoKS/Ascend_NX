"""Editable seed collections for Edge Blend and Chamfer."""

from PySide6.QtCore import QSignalBlocker

from core.history import consumed
from core.selection_rules import FACE_EDGE_RULES, resolve
from modeling.curve.path_selection import DEFAULT_TANGENT_ANGLE, tangent_limit
from modeling.detail.edge_selections import RULES, check_excluded, seed_names
from ui.selection.collectors import Collector, EDGES, EXPANDED, PICK_ERRORS
from ui.selection.input_geometry import restore_inputs
from ui.selection.selection_art import decorate_rules
from . import edge_edit


def _key(row):
    return tuple(map(str, row))


def _rows(groups):
    return [row for _, rows in groups for row in rows]


class EdgeCollector(Collector):
    """One dynamic rule per seed. Face, loop and bounded picks store explicit edges."""

    def __init__(self, p):
        super().__init__(p, "edge")
        self.owner = p.value("target")
        rows = p.value("edges")
        self.requested = bool(rows)
        rules = p.edge_intents or [p.initial_rule] * len(rows)
        self.groups = [(rule, [row]) for rule, row in zip(rules, rows, strict=True)]
        self.memberships = ()
        self.excluded = set()
        self.slot = None
        self.rule = p.initial_rule
        self.generation = 0
        self.review_requested = False
        self.outputs = set()
        if p.uid:
            self.outputs.add(p.uid)
            for uid, record in p.entries.items():
                if (self.outputs.intersection(p.d.active.parents.get(uid, ()))
                        and self.outputs.intersection(consumed(record["op"], record["args"]))):
                    self.outputs.add(uid)
        p.curve_context = lambda menu, pos: edge_edit.context(self, menu, pos)
        # The command row and graphics bar must display the same rule, including
        # the multi-pick rules that do not appear as dynamic rules in history.
        p.edge_rule.activated.disconnect(self.panel_rule)
        with QSignalBlocker(p.edge_rule):
            p.edge_rule.clear()
            for key, label in EDGES:
                p.edge_rule.addItem(label, key)
            p.edge_rule.setCurrentIndex(p.edge_rule.findData(self.rule))
            decorate_rules(p.edge_rule, self.w.tabs.dark, family="edge")
        p.edge_rule.currentIndexChanged.connect(self.panel_rule)

    def restore_edit_inputs(self, sources):
        """Replace only this Work Part's consuming results while picking."""
        p = self.panel
        target = p.value("target")
        restore_inputs(p, sources, {target})
        if target in sources:
            for uid in self.outputs:
                sources.pop(uid, None)

    def reset_chain(self):
        super().reset_chain()
        self.slot = None

    @property
    def pending_chain(self):
        # The target field can also change through the navigator or a typed
        # choice. Invalidate its old picks before planning a new preview.
        p = self.panel
        target = p.value("target")
        if target != self.owner:
            self.owner = target
            self.groups = []
            self.excluded.clear()
            self.memberships = ()
            self.reset_chain()
            self.requested = True
            self.review_requested = self.show_result = False
            p.edge_refs = []
            with QSignalBlocker(p.fields["edges"]):
                p.set_value("edges", [])
        return bool(self.first or (self.support and self.slot is None))

    @property
    def quick_delay(self):
        return self.panel.active == "edges" and not self.show_result and not self.panel.applied

    @property
    def pick_generation(self):
        return (self.owner, self.generation, self.rule, self.first, self.support,
                self.reversed, self.show_result, tuple(sorted(self.modifiers.items())),
                tuple(map(_key, self.panel.value("edges"))))

    def quick_remove(self, choices):
        edge_edit.quick_remove(self, choices)

    def arm_edges(self):
        self.requested = True
        super().arm_edges()
        if not self.panel.value("edges"):
            self.panel.refresh()

    def preview(self, enabled):
        self.review_requested = bool(enabled)
        super().preview(enabled)
        if not enabled and not self.panel.change and self.panel.dimensions:
            self.panel.dimensions.locate({})

    def _sync_rows(self, rows):
        """Manual coordinate edits keep unchanged seeds and their individual rules."""
        if list(map(_key, _rows(self.groups))) == list(map(_key, rows)):
            return
        prior = {_key(row): rule for rule, group in self.groups if rule in RULES for row in group}
        default = self.rule if self.rule in RULES else "Single"
        self.groups = [(prior.get(_key(row), default), [row]) for row in rows]
        self.requested = True
        self.reset_chain()

    def _names(self, rows):
        return seed_names(self.shape, rows, self._prior_edges(), self.panel.d.result.quantities)

    def expand(self, rule, seed, modifiers=None):
        if rule == "Single":
            return (seed,)
        options = self.modifiers if modifiers is None else modifiers
        angle = (tangent_limit(options.get("tangent_angle", DEFAULT_TANGENT_ANGLE))
                 if rule == "Tangent" else None)
        return resolve(self.shape, rule, (seed,), angle_rad=angle).edges

    def _resolve_edges(self, shape):
        rows = self.panel.value("edges")
        self._sync_rows(rows)
        self.memberships = ()
        self.chosen = self._names(rows)
        members = []
        start = 0
        for rule, group in self.groups:
            names = self.chosen[start:start+len(group)]
            members.append(names if rule in EXPANDED else self.expand(rule, names[0]))
            start += len(group)
        self.memberships = tuple(members)
        self.result = tuple(dict.fromkeys(name for group in members for name in group))
        self.excluded.difference_update(self.result)
        p = self.panel
        if p.change and self.excluded:
            try:
                check_excluded(shape, p.change.model.parts[p.d.target].shapes[p.change.uid],
                               self.excluded)
            except PICK_ERRORS as exc:
                self.show_result = False
                p.invalid(exc)
                raise

    def _expanded_rows(self, rows, prior, modifiers):
        """Only custom-tolerance Tangent seeds become individual saved edges."""
        seeds = self._names(rows)
        extra = dict.fromkeys(name for (rule, _), seed in zip(self._individual(), seeds, strict=True)
                              if rule == "Tangent"
                              for name in self.expand(rule, seed, modifiers) if name not in seeds)
        expanded = [*rows, *self.edge_rows(extra)] if extra else list(rows)
        if self._names(expanded) != (*seeds, *extra):
            raise ValueError("These expanded edges need unambiguous picks")
        return expanded

    def _individual(self):
        return [(rule if rule in RULES else "Single", row)
                for rule, group in self.groups for row in group]

    def write_arguments(self, args):
        self._sync_rows(args["edges"])
        # Typing "0.75" briefly gives an invalid zero. Restore the requested
        # result and its live editor as soon as the number is valid again.
        self.show_result = self.review_requested
        rules = [rule for rule, _ in self._individual()]
        if ("Tangent" in rules and
                self.modifiers.get("tangent_angle", DEFAULT_TANGENT_ANGLE) != DEFAULT_TANGENT_ANGLE):
            args["edges"] = self._expanded_rows(args["edges"], self._prior_edges(), self.modifiers)
            rules = ["Single" if rule == "Tangent" else rule for rule in rules]
            rules.extend(["Single"] * (len(args["edges"]) - len(rules)))
        if len(set(rules)) > 1:
            args["edge_intents"] = rules
        elif rules and rules[0] != "Single":
            args["edge_rule"] = rules[0]

    def _set_rule(self, rule):
        self.rule = rule
        self.special = rule if rule in EXPANDED else ""
        self.review_requested = self.show_result = False
        self.panel.active = "edges"
        with QSignalBlocker(self.panel.edge_rule):
            self.panel.edge_rule.setCurrentIndex(self.panel.edge_rule.findData(rule))
        self.w.set_filter("face" if self.needs_face() else "edge")

    def choose_rule(self, rule):
        if self.frozen or self.w.editor is not self.panel or rule not in dict(EDGES):
            return
        try:
            self.fresh()
            if rule in RULES:
                # Global rule change. A pointed edit instead replaces only
                # the chosen collection, even when two share a member.
                for name in self.chosen:
                    self.expand(rule, name)
                self.excluded.update(self.result)
                self.groups = [(rule, [row]) for row in self.panel.value("edges")]
            self.reset_chain()
            self._set_rule(rule)
            self.generation += 1
            self.panel.input_changed()
        except PICK_ERRORS as exc:
            self._set_rule(self.rule)
            self.update()
            self.w.prompt.setText(str(exc))

    def _assign(self, groups, *, rule=None):
        """Validate the complete replacement against this source before publishing it."""
        p = self.panel
        self.fresh()
        rows = _rows(groups)
        self._names(rows)
        if rule is not None:
            self.reset_chain()
            self._set_rule(rule)
        self.groups = groups
        if rows:
            self.excluded.update(self.result)
        else:
            self.excluded.clear()
        self.generation += 1
        self.requested = True
        self.review_requested = self.show_result = False
        p.active = "edges"
        if not rows:
            self.w.view.selected = ""
            p.edge_refs = []
        with QSignalBlocker(p.fields["edges"]):
            p.set_value("edges", rows)
        p.input_changed()

    def _points(self, names):
        old = dict(zip(self.chosen, self.panel.value("edges")))
        rows = [old[name] if name in old else row
                for name, row in zip(names, self.edge_rows(names))]
        if self._names(rows) != tuple(names):
            raise ValueError("Choose unambiguous edges on the original body")
        return rows

    def edit_group(self, index, name, rule):
        """Replace the picked group without affecting other seed rules."""
        groups = list(self.groups)
        if rule == "remove_intent":
            groups.pop(index)
            self._assign(groups, rule=self.rule)
            return
        if rule == "remove_member":
            # Editing a related edge makes the rest of this group explicit.
            # Never duplicate a seed that already belongs to another pick.
            keep = [edge for edge in self.memberships[index] if edge != name]
            others = {edge for i, members in enumerate(self.memberships)
                      if i != index for edge in members}
            keep = [edge for edge in keep if edge not in others]
            rows = self._points(keep) if keep else []
            groups[index:index+1] = [("Single", [row]) for row in rows]
            self._assign(groups, rule="Single")
            return
        self.expand(rule, name)
        groups[index] = (rule, self._points((name,)))
        self._assign(groups, rule=rule)

    def take(self, uid):
        p = self.panel
        owner, _, name = uid.partition(":")
        if not name.startswith(("Edge", "Face")):
            return False
        try:
            self.fresh()
            if self.show_result or p.active != "edges" or p.applied:
                raise ValueError("Choose Pick edges to select on the original body")
            if ("@" in owner or owner not in p.eligible or p.fields["target"].findData(owner) < 0
                    or owner not in p.d.active.shapes or not p.d.active.shapes[owner].Solids):
                raise ValueError("Select a solid in the Work Part")
            if owner != self.owner and (self.groups or self.first or self.support):
                raise ValueError("Clear the current edges before changing the target")
            if not name.startswith("Face" if self.needs_face() else "Edge"):
                raise ValueError("Choose a supporting face" if self.needs_face() else "Select an edge")
            resolve(p.d.active.shapes[owner], "Faces" if self.needs_face() else "Single", (name,))
            if owner != self.owner:
                p.set_value("target", owner)
            self.take_edge(name)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
        return True

    def take_edge(self, name):
        rule = self.rule
        if rule in RULES:
            if name in self.chosen:
                return
            self.expand(rule, name)
            self._assign([*self.groups, (rule, self._points((name,)))])
        elif rule in FACE_EDGE_RULES:
            faces = tuple(dict.fromkeys([*self.rim_faces, name])) if rule == "Outer edges of faces" else (name,)
            names = resolve(self.shape, rule, faces).edges
            self._add_group(names, self.slot if rule == "Outer edges of faces" else None)
            self.rim_faces = list(faces)
            self.update()
        elif not self.support:
            self.support = name
            self.w.set_filter("edge")
            self.panel.refresh()
        elif rule == "Loop":
            self._add_group(resolve(self.shape, rule, (name,), face=self.support).edges)
        elif not self.first:
            if name not in resolve(self.shape, "Face edges", (self.support,)).edges:
                raise ValueError("The start edge must be on the supporting face")
            self.first = name
            self.panel.refresh()
        else:
            names = resolve(self.shape, rule, (self.first,), end=name, face=self.support,
                            reverse=self.reversed).edges
            self._add_group(names, segment=(self.first, name))

    def _add_group(self, names, slot=None, *, segment=None):
        groups = list(self.groups)
        at = len(groups) if slot is None else slot
        groups[at:at+1] = [(self.rule, self._points(names))]
        self._names(_rows(groups))
        self.slot = at
        self.first = None
        self.last_segment = segment
        self._assign(groups)

    def flip(self):
        self.reversed = not self.reversed
        if self.last_segment and not self.first:
            start, end = self.last_segment
            try:
                names = resolve(self.shape, "Chain", (start,), end=end, face=self.support,
                                reverse=self.reversed).edges
                self._add_group(names, self.slot, segment=self.last_segment)
            except PICK_ERRORS as exc:
                self.reversed = not self.reversed
                self.update()
                self.w.prompt.setText(str(exc))
                return
        self.update()

    def remove(self, uid):
        if not self.quick_delay or self.pending_chain:
            return
        try:
            matches = list(edge_edit.matches(self, (uid,)))
            if len(matches) != 1:
                raise ValueError("Right-click a selected edge and choose its collection")
            self.edit_group(*matches[0], "remove_member")
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))

    def remove_last(self):
        if self.pending_chain:
            if self.first:
                self.first = None
            else:
                self.reset_chain()
                self.w.set_filter("face" if self.needs_face() else "edge")
            self.panel.refresh()
        elif self.groups:
            self._assign(self.groups[:-1], rule=self.rule)

    def clear(self, key=None):
        if key == "target":
            return super().clear(key)
        self._assign([], rule=self.rule)

    def pick_group(self, ids, *, append, remove):
        if not (append or remove) and tuple(ids) == self.panel.starting_picks:
            # A selection-first blend still uses its real Tangent rule. An
            # edit owns its saved picks regardless of any incoming selection.
            if self.panel.uid:
                return
            if any(uid.partition(":")[0] != self.owner for uid in ids):
                raise ValueError("Select edges on one solid in the Work Part")
            names = tuple(uid.partition(":")[2] for uid in ids)
            resolve(self.shape, "Single", names)
            for name in names:
                self.expand(self.rule, name)
            self._assign([(self.rule, [row]) for row in self._points(names)])
            return
        return super().pick_group(ids, append=append, remove=remove)

    def write_edges(self, names, replace=False):
        rows = self._points(names)
        self._assign([("Single", [row]) for row in rows], rule="Single")

    def _steps(self, field, method):
        self.panel.show_field("edges", self.panel.edge_step.details.isChecked())

    def _describe(self, field, method):
        # The row and the scene count the same highlighted topology, not just
        # seed coordinates. Keep malformed manual rows removable too.
        n = len(self.result) or len(self.panel.value("edges"))
        self.panel.edge_step.update_step(not self.show_result, n)
        if self.pending_chain:
            self.panel.edge_step.clear.setEnabled(True)
        return super()._describe(field, method)
