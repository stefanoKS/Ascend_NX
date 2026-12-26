"""Command-local intent, source review and ordered picks for Composite Curve."""

from core.geometry_datums import edge_by_token
from modeling.curve.path_selection import ordered_picks
from ui.selection.collectors import Collector, PICK_ERRORS
from .composite_path import _option
from .curve_context import composite
from .curve_inputs import _pick_key


RULES = (
    ("Single", "Single Curve"), ("Connected", "Connected Curves"),
    ("Tangent", "Tangent Curves"), ("Chain", "Chain Between"),
    ("Feature", "Feature Curves"), ("Group", "Curves in Group"),
    ("Face edges", "Face Edges"), ("Perimeter", "Outer Loop of Face"),
)


class CompositeCollector(Collector):
    field = "sections"

    @property
    def pending_chain(self):
        return bool(self.first)

    def __init__(self, panel):
        super().__init__(panel, "composite")
        self.rows[self.field] = panel.path_step
        self.supports_review = True
        self.rule = "Single"
        self.last_batch = None
        self.names = {}
        panel.curve_context = lambda menu, pos: composite(self, menu, pos)

    def edit_sources(self, entries):
        """Reveal consumed inputs in the editing occurrence only."""
        p = self.panel
        previous = self.w.scene_ids.get(p.uid)
        if previous is None:
            return entries
        entries = [item for item in entries if item["id"] != p.uid]
        for uid in dict.fromkeys(p.path_sources):
            if (uid not in self.w.scene_ids and uid not in p.d.active.outputs
                    and uid in p.d.active.shapes and uid not in self.w.view.hidden
                    and p.d.work + "@" + uid not in self.w.view.hidden):
                entries.append({**previous, "feature": uid, "id": uid,
                                "shape": p.d.active.shapes[uid], "preview": False,
                                "pickable": True})
        return entries

    def activate(self):
        self.panel.active = self.field
        face = self.rule in ("Face edges", "Perimeter")
        self.w.set_filter("face" if face else "all" if self.rule == "Feature" else "edge")
        self.preview(False)

    def choose_rule(self, rule):
        if rule not in dict(RULES) or self.frozen or self.w.editor is not self.panel:
            return
        self.rule = rule
        self.reset_chain()
        self.activate()

    @property
    def bounded(self):
        return self.rule == "Chain" or (self.rule in ("Tangent", "Connected")
                                        and self.modifiers.get("chain_between", False))

    def selection_options(self, rule=None):
        fields = super().selection_options(rule)
        if (rule or self.rule) in ("Tangent", "Connected"):
            fields += (("chain_between", "Chain Between", self.modifiers.get("chain_between", False)),)
        return fields

    def set_selection_options(self, values):
        super().set_selection_options(values)
        if self.first and not self.bounded:
            self.reset_chain()
            self.update()

    def _group(self, uid):
        groups = self.w.view.feature_groups
        if uid in groups:
            members = groups[uid]
        else:
            matches = [group for group in groups.values() if uid in group]
            if not matches:
                raise ValueError("Pick a member of a feature group")
            members = min(matches, key=len)
        p = self.panel
        curves = [key for key in p.eligible if key in members
                  and key in p.d.active.shapes and key in p.fields[self.field].options]
        if not curves:
            raise ValueError("Choose a group containing earlier curve features")
        return curves

    def _references(self, uid, end=""):
        p = self.panel
        owner = uid.partition(":")[0]
        group = ()
        if self.rule == "Group":
            group = self._group(owner)
            if owner in self.w.view.feature_groups:
                owner = uid = group[0]
        if owner not in p.eligible:
            raise ValueError("Choose an earlier curve or edge in the Work Part")
        visible = (key for key in p.eligible if key in self.w.scene_ids)
        ordered = ordered_picks(
            p.d.active.shapes, uid, self.rule, visible=visible, group=group,
            end=end, reverse=self.reversed,
            **{key: value for key, _, value in self.selection_options() if key != "chain_between"},
        )
        refs = []
        for item, reverse in ordered:
            if ":" in item:
                body, token = _pick_key(p, item)
            elif item in p.fields[self.field].options:
                body, token = item, ""
            else:
                raise ValueError("This feature has no usable curve")
            refs.append((body, token, reverse))
        return refs

    def _rows(self, ids):
        p = self.panel
        refs = []
        for uid in ids:
            if self.bounded:
                if not self.first or len(ids) != 1:
                    raise ValueError("Choose a start curve and an end curve")
                refs.extend(self._references(self.first, uid))
            else:
                refs.extend(self._references(uid))
        # Validate the whole batch before introducing any temporary row keys.
        return [(_option(p, owner, token), reverse) for owner, token, reverse in refs]

    def take(self, uid):
        if not uid:
            return True
        try:
            self.fresh()
            if self.show_result:
                raise ValueError("Choose Select Input before adding geometry")
            if self.bounded and not self.first:
                _pick_key(self.panel, uid)
                self.first = uid
                self.update()
                return True
            self.pick_group((uid,), append=True, remove=False)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
        return True

    def pick_group(self, ids, *, append, remove):
        self.fresh()
        p = self.panel
        old = tuple(p.value(self.field))
        pairs = self._rows(ids)
        incoming = dict(pairs)
        if remove:
            values = [key for key in old if key not in incoming]
        else:
            values = list(dict.fromkeys((*(old if append else ()), *incoming)))
        if tuple(values) == old:
            raise ValueError("The selection already matches this path")
        self.first = None
        self.last_batch = (old, set(p.reversed_keys), tuple(values))
        p.reversed_keys.intersection_update(values)
        if not remove:
            for row, flip in pairs:
                if row not in old or not append:
                    if flip:
                        p.reversed_keys.add(row)
                    else:
                        p.reversed_keys.discard(row)
        self.show_result = False
        p.set_value(self.field, values)

    def clear(self, key=None):
        self.first = self.last_batch = None
        self.show_result = False
        self.panel.reversed_keys.clear()
        self.panel.set_value(self.field, [])
        self.w.view.selected = ""
        self.activate()

    def remove_last(self):
        p = self.panel
        rows = p.value(self.field)
        self.show_result = False
        if self.first:
            self.first = None
            self.update()
            return
        if self.last_batch and tuple(rows) == self.last_batch[2]:
            rows, p.reversed_keys, _ = self.last_batch
        elif rows:
            p.reversed_keys.discard(rows.pop())
        self.last_batch = None
        p.set_value(self.field, list(rows))

    def remove(self, uid):
        p = self.panel
        try:
            self.fresh()
            body, _, sub = uid.partition(":")
            rows = p.value(self.field)
            matches = []
            for row in rows:
                owner, indices = self._edges(row)
                if owner == body and (not sub or any(sub == f"Edge{i}" for i in indices)):
                    matches.append(row)
            if len(matches) != 1:
                raise ValueError("Choose one selected segment or remove its row")
            rows.remove(matches[0])
            p.reversed_keys.discard(matches[0])
            self.first = self.last_batch = None
            self.show_result = False
            p.set_value(self.field, rows)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))

    def _edges(self, row):
        if row not in self.names:
            p = self.panel
            owner, key = p.edge_options.get(row, (row, ""))
            shape = p.d.active.shapes[owner]
            chosen = edge_by_token(shape, key) if key else None
            numbers = tuple(i for i, edge in enumerate(shape.Edges, 1)
                            if chosen is None or edge.isSame(chosen))
            self.names[row] = owner, numbers
        return self.names[row]

    def _mark_rows(self, rows):
        marks = {}
        self.member_ids = ()
        picked = []
        for row in rows:
            owner, indices = self._edges(row)
            marks.setdefault(owner, []).extend(indices)
            if owner == row and self.rule == "Feature":
                picked.append(owner)
            else:
                picked.extend(f"{owner}:Edge{i}" for i in indices)
        self.member_ids = tuple(dict.fromkeys(picked))
        result = [(uid, "seed", (), tuple(indices)) for uid, indices in marks.items()]
        if self.first:
            body, _, sub = self.first.partition(":")
            result.append((body, "candidate", (), (int(sub[4:]) if sub else 1,)))
        self.w.view.selection_marks = () if self.show_result else tuple(result)
        self.w.view.update()

    def update(self):
        p = self.panel
        if self.w.editor is not p or self.frozen or p.building:
            return
        if p.applied:
            self.w.intent.detach(p)
            return
        self.frozen = True
        try:
            rows = p.value(self.field)
            if not p.change:
                self.show_result = False
            self.chosen = tuple(rows)
            p.path_step.update_step(not self.show_result, len(rows))
            p.show_field(self.field, p.path_step.details.isChecked())
            hint = "Pick a curve or edge. Shift-click removes a selected segment."
            if self.rule in ("Face edges", "Perimeter"):
                hint = "Pick the supporting face in the graphics window."
            elif self.bounded:
                hint = ("Pick the end curve. Reverse changes the direction." if self.first
                        else "Pick the start curve or edge.")
            elif self.rule == "Group":
                hint = "Select a feature group or one of its curves."
            elif self.rule == "Feature":
                hint = "Pick a curve feature or a sketch with one connected path."
            elif self.rule in ("Tangent", "Connected") and self.modifiers:
                hint = ("Pick a free boundary edge of a sheet." if self.modifiers.get("boundary_only")
                        else "Current chaining options apply to the next pick. Shift-click removes one segment.")
            if self.show_result:
                hint = "Review the composite curve. Choose Select Input to change the path."
            try:
                self._mark_rows(rows)
            except PICK_ERRORS as exc:
                self.w.view.selection_marks = ()
                hint = str(exc)
            for button in (p.ok, p.apply):
                button.setEnabled(bool(p.change) and not self.first)
            self.w.intent.bind(self, "Curve Rule", RULES, self.rule,
                               f"{len(rows)} input" + ("" if len(rows) == 1 else "s"),
                               bool(self.first or rows), hint)
            self.w.prompt.setText(hint)
        finally:
            self.frozen = False
