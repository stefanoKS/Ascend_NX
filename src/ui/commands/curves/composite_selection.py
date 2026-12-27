"""Command-local intent, source review and ordered picks for Composite Curve."""

from typing import NamedTuple

from PySide6.QtCore import Qt

from core.geometry_datums import edge_by_token, edge_token
from modeling.curve.composite_path import build
from modeling.curve.path_selection import ordered_picks
from modeling.curve.path_token import indices
from modeling.curves import wire
from modeling.sections import Inputs
from ui.selection.collectors import Collector, PICK_ERRORS
from ui.selection.curve_filters import active_rule, candidates
from . import composite_edit
from .composite_path import _option
from .curve_context import composite
from .curve_inputs import _pick_key


RULES = (
    ("Single", "Single Curve"), ("Connected", "Connected Curves"),
    ("Tangent", "Tangent Curves"), ("Chain", "Chain Between"),
    ("Feature", "Feature Curves"), ("Group", "Curves in Group"),
    ("Face edges", "Face Edges"), ("Perimeter", "Outer Loop of Face"),
)


class Pick(NamedTuple):
    """Keep each gesture together in the dialog. Only its ordered references are saved."""
    rule: str
    refs: tuple
    support: str = ""


def _flatten(groups):
    return tuple(ref for group in groups for ref in group.refs)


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
        self.groups = self.memberships = ()
        self.shift_hit = None
        self.names = {}
        panel.curve_context = lambda menu, pos: composite(self, menu, pos)
        panel.accepts_pick = lambda uid: not self.show_result and not panel.applied
        panel.graphics_candidates = self.graphics_candidates

    @property
    def quick_delay(self):
        return self.panel.active == self.field and not self.show_result and not self.panel.applied

    @property
    def pick_generation(self):
        return (self.groups, self.rule, self.first, self.reversed, self.show_result,
                tuple(sorted(self.modifiers.items())), id(self.panel.change))

    def quick_remove(self, choices):
        hit, self.shift_hit = self.shift_hit, None
        if hit and hit[0] in choices:
            composite_edit.quick_remove(self, (hit[1],), support=hit[0])
        else:
            composite_edit.quick_remove(self, choices)

    def graphics_candidates(self, ids, pos):
        # A Feature pick normally collapses a sketch to its owner. For Shift
        # keep the actual hit, even while the rule still reads Feature Curves.
        w = self.w
        v = w.view
        if self.quick_delay and v.pick_modifiers & Qt.ShiftModifier:
            self.shift_hit = None
            hits = [uid for uid in v.scene.hits(v, pos, "edge")
                    if any(uid in members for members in self.memberships)]
            if v.pick_filter == "face":
                # The projected face can end a fraction of a pixel before its
                # edge. Pass the original support back through the face and
                # scope filters only for one exact selected edge at this hit.
                pairs = [(group.support, uid) for group, members in zip(self.groups, self.memberships)
                         for uid in hits if uid in members and group.support]
                if len(pairs) != 1:
                    w.prompt.setText("Point to one selected edge of the face")
                    return []
                self.shift_hit = pairs[0]
                return [self.shift_hit[0]]
            return hits
        ranked = candidates(w, ids, pos, v.pick_filter, active_rule(w))
        # The shared picker delegates priority hits to custom candidate lists.
        preferred = w.selection.priority.currentData()
        if preferred in ("edge", "face") and v.pick_filter == "all":
            return list(dict.fromkeys(v.scene.hits(v, pos, preferred) + ranked))
        return ranked

    def _input(self):
        self.fresh()
        if self.show_result or self.panel.applied:
            raise ValueError("Choose Select Input before changing the path")

    def preview(self, enabled):
        super().preview(enabled and not self.pending_chain)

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

    def collect(self, uid, rule, end=""):
        p = self.panel
        owner = uid.partition(":")[0]
        group = ()
        if rule == "Group":
            group = self._group(owner)
            if owner in self.w.view.feature_groups:
                owner = uid = group[0]
        if owner not in p.eligible:
            raise ValueError("Choose an earlier curve or edge in the Work Part")
        visible = (key for key in p.eligible if key in self.w.scene_ids)
        ordered = ordered_picks(
            p.d.active.shapes, uid, rule, visible=visible, group=group,
            end=end, reverse=bool(end and self.reversed),
            **{key: value for key, _, value in self.selection_options(rule) if key != "chain_between"},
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
        return Pick(rule, tuple(refs), uid if rule in ("Face edges", "Perimeter") else "")

    def _sync_rows(self, rows):
        """Retain intact picks through row edits. Reopened rows are explicit."""
        p = self.panel
        refs = tuple((*p.edge_options.get(row, (row, "")), row in p.reversed_keys)
                     for row in rows)
        if refs == _flatten(self.groups):
            return
        prior = {group.refs[0][:2]: group for group in self.groups}
        groups = []
        i = 0
        while i < len(refs):
            ref = refs[i]
            group = prior.get(ref[:2])
            if group:
                chunk = refs[i:i + len(group.refs)]
                if tuple(r[:2] for r in chunk) == tuple(r[:2] for r in group.refs):
                    groups.append(group._replace(refs=chunk))
                    i += len(chunk)
                    continue
            rule = "Feature" if len(self._edges(ref)) > 1 else "Single"
            groups.append(Pick(rule, (ref,)))
            i += 1
        self.groups = tuple(groups)
        self.last_batch = None

    def _edges(self, ref):
        owner, key, _ = ref
        if (owner, key) not in self.names:
            shape = self.panel.d.active.shapes[owner]
            self.names[owner, key] = tuple(f"{owner}:Edge{i}" for i in indices(shape, key))
        return self.names[owner, key]

    def members(self, group):
        return tuple(uid for ref in group.refs for uid in self._edges(ref))

    def _assign(self, groups, *, rule=None, remember=False, validate=False):
        p = self.panel
        refs = _flatten(groups)
        members = [uid for group in groups for uid in self.members(group)]
        if len(members) != len(set(members)):
            raise ValueError("A curve is already selected in this path")
        if validate and p.change:
            # Test replacements against the current join, gap and direction
            # choices before introducing any temporary menu or selection keys.
            args = dict(p.proposed, sections=[r[0] for r in refs], section_keys=[r[1] for r in refs])
            args["reversed_rows"] = ([] if p.value("auto_orient") else
                                     [i for i, r in enumerate(refs, 1) if r[2]])
            build(Inputs(args, p.d.result.quantities), p.d.active.shapes)
        rows = [_option(p, owner, key) for owner, key, _ in refs]
        self.last_batch = self.groups if remember else None
        self.groups = groups
        self.first = None
        p.reversed_keys = {row for row, ref in zip(rows, refs, strict=True) if ref[2]}
        p.set_value(self.field, rows)
        if rule and rule != self.rule:
            self.choose_rule(rule)

    def _split(self, ref):
        """Expand a whole feature in the same wire order and direction as the builder."""
        if len(self._edges(ref)) == 1:
            yield ref
            return
        owner, _, flip = ref
        source = self.panel.d.active.shapes[owner]
        path = wire(source)
        if flip:
            path.reverse()
        # wire() copies the source. Resolve each exact reference back on the
        # original shape and reject any ambiguous witness before editing.
        edges = path.Edges
        for edge in path.OrderedEdges:
            index = next((i for i, item in enumerate(edges, 1) if edge.isSame(item)), None)
            if not index:
                raise ValueError("Choose an unambiguous segment of the curve")
            token = edge_token(path, f"Edge{index}")
            original = edge_by_token(source, token)
            # Bind the unmodified source. The row's flip is applied exactly once,
            # even when the temporary traversal above has already been reversed.
            name = next(f"Edge{i}" for i, e in enumerate(source.Edges, 1) if e.isSame(original))
            yield owner, edge_token(source, name), original.Orientation != edge.Orientation

    def _subtract(self, removed):
        groups = []
        split = 0
        for group, members in zip(self.groups, self.memberships):
            if removed.isdisjoint(members):
                groups.append(group)
            elif not removed.issuperset(members):
                for ref in group.refs:
                    for item in self._split(ref):
                        if removed.isdisjoint(self._edges(item)):
                            groups.append(Pick("Single", (item,)))
                        else:
                            split = len(groups)
        # On a closed contour the old row boundary is merely a seam. Continue
        # from the cut in the original direction to keep the rest connected.
        p = self.panel
        if split and len(self.groups) == 1 and len(removed) == 1 and p.change:
            path = p.change.model.parts[p.d.target].shapes[p.change.uid]
            if path.isClosed():
                groups = groups[split:] + groups[:split]
        return tuple(groups)

    def edit_group(self, index, uid, action):
        self._input()
        if self.first or uid not in self.memberships[index]:
            raise ValueError("Choose a selected segment in the active path")
        if action == "remove_member":
            if sum(uid in members for members in self.memberships) != 1:
                raise ValueError("Choose one selected segment or remove its row")
            self._assign(self._subtract({uid}), rule="Single")
        else:
            discard = action == "remove_intent"
            replacement = () if discard else (self.collect(uid, action),)
            groups = self.groups[:index] + replacement + self.groups[index + 1:]
            self._assign(groups, rule=None if discard else action, validate=not discard)

    def take(self, uid):
        if not uid:
            return True
        try:
            self._input()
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
        self._input()
        if remove:
            if self.first:
                raise ValueError("Finish or remove the start curve first")
            removed = {uid for members in self.memberships for uid in members
                       if uid in ids or uid.partition(":")[0] in ids}
            groups = self._subtract(removed)
        elif self.bounded:
            if not self.first or len(ids) != 1:
                raise ValueError("Choose a start curve and an end curve")
            groups = (*(self.groups if append else ()), self.collect(self.first, self.rule, ids[0]))
        else:
            incoming = dict.fromkeys(self.collect(uid, self.rule) for uid in ids)
            groups = (*(self.groups if append else ()), *incoming)
        if groups == self.groups:
            raise ValueError("The selection already matches this path")
        self._assign(groups, remember=True)

    def clear(self, key=None):
        self.first = self.last_batch = None
        self.show_result = False
        self.panel.reversed_keys.clear()
        self.panel.set_value(self.field, [])
        self.w.view.selected = ""
        self.activate()

    def remove_last(self):
        self.show_result = False
        if self.first:
            self.first = None
            self.update()
            return
        self._assign(self.last_batch if self.last_batch is not None else self.groups[:-1])

    def remove(self, uid):
        try:
            self._input()
            hit, self.shift_hit = self.shift_hit, None
            if hit and uid == hit[0] and self.w.view.pick_modifiers & Qt.ShiftModifier:
                uid = hit[1]
            matches = [(i, hit) for i, members in enumerate(self.memberships)
                       for hit in members if uid in (hit, hit.partition(":")[0])]
            if len(matches) != 1:
                raise ValueError("Choose one selected segment or remove its row")
            self.edit_group(*matches[0], "remove_member")
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))

    def _mark_rows(self, rows):
        marks = {}
        self.member_ids = ()
        self.memberships = ()
        self._sync_rows(rows)
        self.memberships = tuple(self.members(group) for group in self.groups)
        picked = []
        for ref in _flatten(self.groups):
            owner, key, _ = ref
            edges = self._edges(ref)
            marks.setdefault(owner, []).extend(int(uid.partition(":Edge")[2]) for uid in edges)
            if not key and self.rule == "Feature":
                picked.append(owner)
            else:
                picked.extend(edges)
        self.member_ids = () if self.show_result else tuple(dict.fromkeys(picked))
        result = [(uid, "seed", (), tuple(indices)) for uid, indices in marks.items()]
        if self.first:
            body, _, sub = self.first.partition(":")
            result.append((body, "candidate", (), (int(sub[4:]) if sub else 1,)))
        self.marks = () if self.show_result else tuple(result)
        self.w.view.selection_marks = self.marks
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
                self.marks = self.w.view.selection_marks = ()
                hint = str(exc)
            for button in (p.ok, p.apply):
                button.setEnabled(bool(p.change) and not self.first)
            self.w.intent.bind(self, "Curve Rule", RULES, self.rule,
                               f"{len(rows)} input" + ("" if len(rows) == 1 else "s"),
                               bool(self.first or rows), hint)
            self.w.intent.result.setEnabled(bool(p.change) and not self.first)
            self.w.prompt.setText(hint)
        finally:
            self.frozen = False
