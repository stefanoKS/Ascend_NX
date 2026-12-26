"""Select a single edge or an entire curve feature for each native path input."""

from core.geometry_datums import edge_by_token
from ui.selection.collectors import Collector, PICK_ERRORS
from .curve_context import path_input
from .curve_inputs import _pick_key


class PathInputs(Collector):
    """One sweep or loft station is one edge or one feature, never a guessed chain."""
    choices = (("Single", "Single Curve"), ("Feature", "Feature Curves"))

    def __init__(self, panel):
        super().__init__(panel, "path_input")
        p = panel
        self.ordered = p.kind in ("swept", "through_curves", "curve_mesh")
        if self.ordered:
            self.fields = ("sections", "guides") if "guides" in p.fields else ("sections",)
        else:
            self.fields = ("source", "second") if p.kind == "bridge" else ("source",)
        self.supports_review = self.ordered
        self.show_result = self.ordered
        self.rules = {}
        self.manual = set()
        self.previous = ""
        self.names = {}
        for key in self.fields:
            value = p.value(key)
            if self.ordered:
                edge = any(row in p.network_edges for row in value)
            else:
                edge = bool(p.curve_supports.get(key, ("", ""))[1])
            self.rules[key] = "Single" if edge else "Feature"
        if p.kind == "bridge":
            for key, button in p.curve_buttons.items():
                button.clicked.connect(lambda _, k=key: self.arm_edge(k))
        if p.kind == "through_curves":
            p.pick_sections.clicked.connect(lambda: self.arm_edge("sections"))
        if p.kind == "curve_mesh":
            for family, button in p.edge_collectors.items():
                button.clicked.connect(lambda _, key=family+"s": self.arm_edge(key))
        if p.kind == "divide_curve":
            self.rows["source"] = p.source_step
        p.curve_context = lambda menu, pos: path_input(self, menu, pos)

    @property
    def field(self):
        p = self.panel
        if self.ordered:
            return p.active if p.active in self.fields else ""
        if p.kind == "bridge":
            choices = [key for key, mode in (("source", "start_type"), ("second", "end_type"))
                       if p.value(mode) == "Curve"]
            if p.active in ("start_ref", "end_ref", "axis", "axis2", "origin", "direction"):
                return ""
            if p.active in choices:
                return p.active
            return next((key for key in choices if not p.value(key)), choices[0] if choices else "")
        if p.active != "source" and p.value("method") in ("Object", "Plane", "Points"):
            return ""
        return "source"

    @property
    def rule(self):
        return self.rules.get(self.field, "Feature")

    def activate(self):
        if self.ordered and not self.panel.active:
            self.panel.active = "sections"
        self.update()

    def arm_list(self, key):
        if key in self.fields:
            self.panel.active = key
            self.choose_rule(self.rules[key], explicit=False)
        else:
            self.update()

    def arm_edge(self, key):
        self.panel.active = key
        self.choose_rule("Single")

    def choose_rule(self, rule, *, explicit=True):
        if not self.field or self.frozen or self.w.editor is not self.panel:
            return
        if rule not in dict(self.choices):
            return
        self.rules[self.field] = rule
        if explicit:
            self.manual.add(self.field)
        self.w.set_filter("edge" if rule == "Single" else "all")
        self.show_result = False
        self.w.display()
        self.update()
        self.w.prompt.setText(self.w.intent.rule.toolTip())

    def _reference(self, uid):
        p = self.panel
        owner, _, detail = uid.partition(":")
        shape = p.d.active.shapes.get(owner)
        if owner not in p.eligible or shape is None or not shape.Edges:
            raise ValueError("Select an earlier curve or edge in the Work Part")
        if detail and not detail.startswith("Edge"):
            raise ValueError("Pick a curve or switch to an edge")
        # Whole curve features remain whole even when the viewport's general
        # filter supplied a sub-edge. Explicit solid edge picks have no curve
        # feature equivalent and may arrive as preselection or via QuickPick.
        if detail and (self.rule == "Single" or shape.Faces and self.field not in self.manual):
            if shape.Faces or len(shape.Edges) > 1:
                return _pick_key(p, uid)
        if shape.Faces:
            raise ValueError("Choose Single Curve and pick an edge on the body")
        if self.rule == "Single" and len(shape.Edges) > 1:
            raise ValueError("Pick one edge or choose Feature Curves for the whole path")
        return owner, ""

    def take(self, uid):
        p = self.panel
        key = self.field
        if not key or not uid or uid.partition(":")[0] not in p.d.active.shapes:
            return False
        try:
            self.fresh()
            if self.ordered:
                self.pick_group((uid,), append=True, remove=False)
            else:
                owner, token = self._reference(uid)
                if token:
                    self.rules[key] = "Single"
                ref = uid if token else owner
                if p.kind == "bridge":
                    from ui.commands.surfaces.bridge_tasks import take
                else:
                    from .curve_division import take
                take(p, ref)
                self.update()
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
        return True

    def pick_group(self, ids, *, append, remove):
        from ui.commands.surfaces.sweep_tasks import _network_key

        self.fresh()
        p = self.panel
        key = self.field
        if not self.ordered or not key:
            raise ValueError("Choose a single path for this input")
        pairs = [self._reference(uid) for uid in ids]
        old = p.value(key)
        original = [p.network_edges.get(row, (row, "")) for row in old]
        if remove:
            wanted = [pair for pair in original if pair not in pairs]
        else:
            wanted = list(dict.fromkeys((*(original if append else ()), *pairs)))
            if p.kind == "swept" and key == "guides" and len(wanted) > 3:
                raise ValueError("Swept accepts up to three guides")
            if p.kind == "curve_mesh":
                other = "guides" if key == "sections" else "sections"
                used = {p.network_edges.get(row, (row, "")) for row in p.value(other)}
                if used.intersection(wanted):
                    raise ValueError("This curve is already in the other network input")
        if original == wanted:
            raise ValueError("This selection already matches the current input")
        values = [_network_key(p, key[:-1], owner, token) for owner, token in wanted]
        if any(token for _owner, token in pairs):
            self.rules[key] = "Single"
        self.show_result = True
        p.set_value(key, values)

    def clear(self, key=None):
        key = key or self.field
        if key not in self.fields:
            return
        self.panel.active = key
        self.show_result = False
        self.panel.set_value(key, [] if self.ordered else "")
        self.w.view.selected = ""
        self.update()

    def remove_last(self):
        key = self.field
        if not key:
            return
        if not self.ordered:
            self.clear(key)
        else:
            self.panel.set_value(key, self.panel.value(key)[:-1])

    def _indices(self, owner, token):
        if (owner, token) not in self.names:
            shape = self.panel.d.active.shapes[owner]
            selected = edge_by_token(shape, token) if token else None
            self.names[owner, token] = tuple(i for i, edge in enumerate(shape.Edges, 1)
                                             if selected is None or edge.isSame(selected))
        return self.names[owner, token]

    def _items(self):
        p = self.panel
        field = self.field
        if not field:
            return
        value = p.value(field)
        for row in value if self.ordered else ([value] if value else []):
            if self.ordered:
                owner, token = p.network_edges.get(row, (row, ""))
            else:
                owner, token = p.curve_supports.get(field, (row, ""))
                if owner != row:
                    owner, token = row, ""
            yield row, owner, self._indices(owner, token)

    def remove(self, uid):
        try:
            owner, _, detail = uid.partition(":")
            matches = [row for row, body, indices in self._items()
                       if owner == body and (not detail or any(detail == f"Edge{i}" for i in indices))]
            if len(matches) != 1:
                raise ValueError("Choose one selected curve or remove its row")
            if self.ordered:
                self.panel.set_value(self.field, [r for r in self.panel.value(self.field)
                                                  if r != matches[0]])
            else:
                self.clear()
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))

    def update(self):
        p = self.panel
        if self.w.editor is not p or self.frozen or p.building:
            return
        field = self.field
        if p.kind == "divide_curve":
            step = p.source_step
            step.update_step(bool(field), int(bool(p.value("source"))))
            p.show_field("source", step.details.isChecked())
        if p.applied or not field:
            self.w.intent.detach(p)
            if self.previous and self.w.filter.currentData() == "edge":
                self.w.set_filter(p.original_filter)
            self.previous = ""
            return
        self.frozen = True
        try:
            if self.previous != field and (self.previous or field in self.manual):
                self.w.set_filter("edge" if self.rule == "Single" else "all")
            self.previous = field
            if not p.change:
                self.show_result = False
            hint = ("Pick an individual curve or edge." if self.rule == "Single"
                    else "Pick a complete curve feature or sketch.")
            if self.ordered:
                hint += " Use Composite Curve to combine connected curves into one station."
            try:
                items = list(self._items())
            except PICK_ERRORS as exc:
                items = []
                hint = str(exc)
            self.chosen = tuple(row for row, _owner, _indices in items)
            self.w.view.selection_marks = () if self.show_result else tuple(
                (owner, "seed", (), indices) for _row, owner, indices in items
            )
            self.w.view.update()
            count = len(items)
            self.w.intent.bind(self, "Curve Rule", self.choices, self.rule,
                               f"{count} input" + ("" if count == 1 else "s"), bool(count), hint)
        finally:
            self.frozen = False
