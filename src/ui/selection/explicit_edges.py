"""Edge inputs for tools that retain explicit points or named sheet sides.

Only multi-edge tools expose growth rules. A two-sheet operation consumes one
edge on each support, in order. A new pick cannot silently replace that pair.
"""
from PySide6.QtCore import QSignalBlocker
from core.units import UNITS
from modeling.picks import boundaries, side_token
from modeling.detail.edge_selections import midpoint
from .collectors import Collector, EDGES, PICK_ERRORS
from .selection_art import decorate_rules


NAMED = {"edit_boundary", "change_edge", "extend_surface", "surface_flange",
         "extend_sheet", "styled_sweep"}
GROW = {"extend_sheet", "extract_edge"}
MANY = GROW | {"blend_corner", "patch_openings"}


class ExplicitEdges(Collector):
    def __init__(self, p, paired):
        super().__init__(p, "explicit")
        self.rows["edges"] = p.edge_step
        self.paired = paired
        self.choices = EDGES if p.kind in GROW else EDGES[:1]
        self.supports_review = True
        self.show_result = bool(p.value("edges"))
        self.requested = self.show_result
        self.support_ids = self._owners()
        self.batches = []
        self.members = ()
        with QSignalBlocker(p.edge_rule):
            p.edge_rule.clear()
            for key, label in self.choices:
                p.edge_rule.addItem(label, key)
        decorate_rules(p.edge_rule, p.window.tabs.dark, family="edge")
        p.form.setRowVisible(p.edge_rule, len(self.choices) > 1)
        p.edge_rule.activated.connect(self.panel_rule)
        p.edge_step.clear.clicked.disconnect()
        p.edge_step.clear.clicked.connect(self.clear)
        p.edge_step.details.setChecked(bool(p.value("edges")))
        p.show_field("edges", p.edge_step.details.isChecked())
        p.edge_step.update_step(False, len(p.value("edges")), False)

    @property
    def field(self):
        return "edges"

    @property
    def pair(self):
        p = self.panel
        return self.paired and not (p.kind == "trim_extend" and p.value("mode") == "By distance")

    def activate(self):
        self.update()

    def arm_edges(self):
        self.panel.collector = self
        self.requested = True
        super().arm_edges()
        if self.pending_chain:
            self.panel.refresh()

    @property
    def pending_chain(self):
        # Empty legacy lists mean every edge. Never allow that implicit
        # default while the user is picking a specific edge or chain.
        p = self.panel
        rows = p.value("edges")
        return (super().pending_chain or (self.requested and not rows)
                or (self.pair and len(rows) == 1))

    def _owners(self):
        p = self.panel
        return p.value("target"), p.value("tool") if self.paired and "tool" in p.fields else None

    def sync_owners(self):
        """Invalidate dependent input before planning, even for identical shapes."""
        p = self.panel
        target, tool = self._owners()
        previous, other = self.support_ids
        self.support_ids = target, tool
        rows = p.value("edges")
        if previous != target:
            self.reset_chain()
            keep = []
        elif self.pair and other != tool:
            keep = rows[:1]
        else:
            return
        self.members = self.chosen = ()
        self.batches.clear()
        self.show_result = False
        if keep != rows:
            self.requested = True
            with QSignalBlocker(p.fields["edges"]):
                p.set_value("edges", keep)

    def selection_types(self, key):
        if key == "edges":
            return ("face",) if self.needs_face() else ("edge",)
        return None

    def selection_options(self, rule=None):
        if (rule or self.panel.edge_rule.currentData()) != "Tangent":
            return ()
        return (("tangent_angle", "Tangent Angle (Degrees)", self.modifiers.get("tangent_angle", .5)),)

    def set_selection_options(self, values):
        super().set_selection_options(values)
        self.arm_edges()

    def choose_rule(self, rule):
        if rule not in dict(self.choices):
            return
        self.panel.collector = self
        super().choose_rule(rule)
        with QSignalBlocker(self.panel.edge_rule):
            self.panel.edge_rule.setCurrentIndex(self.panel.edge_rule.findData(rule))

    def _row(self, shape, name):
        p = self.panel
        if self.paired or p.kind in NAMED:
            side = side_token(shape, name)
            if side:
                return [side]
        point = midpoint(shape.getElement(name))
        return [f"{n / UNITS[p.d.units][0]:.15g}" for n in point]

    def _names(self, owner, values):
        p = self.panel
        if not owner or not values:
            return ()
        shape = p.d.active.shapes[owner]
        edges = shape.Edges
        selected = boundaries(shape, values, p.d.result.quantities)
        return tuple("Edge" + str(next(i for i, edge in enumerate(edges, 1) if pick.isSame(edge)))
                     for pick in selected)

    def write_edges(self, names, replace=False):
        p = self.panel
        if not names:
            raise ValueError("Choose an edge on the target")
        old = p.value("edges")
        current = [] if replace or p.kind not in MANY else list(old)
        existing = set(self._names(p.value("target"), current))
        current.extend(self._row(self.shape, name) for name in names if name not in existing)
        if p.kind == "blend_corner" and len(current) > 3:
            raise ValueError("Choose only the three straight edges meeting at the corner")
        if p.kind not in MANY and len(current) > 1:
            raise ValueError("Choose one edge on this support")
        self._names(p.value("target"), current)
        self._write(old, current)

    def _write(self, old, current):
        self.requested = True
        if old == current:
            self.panel.refresh()
            return
        self.batches.append((old, current))
        self.panel.active = "edges"
        self.panel.set_value("edges", current)
        self.update()

    def take(self, uid):
        p = self.panel
        if p.active != "edges":
            return False
        owner, _, name = uid.partition(":")
        try:
            self.fresh()
            if not name.startswith("Face" if self.needs_face() else "Edge"):
                raise ValueError("Select a supporting face" if self.needs_face() else "Select an edge")
            if "@" in owner or owner not in p.eligible or owner not in p.d.active.shapes:
                raise ValueError("Choose an earlier object in the Work Part")
            old = p.value("edges")
            if self.pair and len(old) >= 2:
                raise ValueError("Remove an edge before changing the pair")
            target = "tool" if self.pair and old else "target"
            if p.fields[target].findData(owner) < 0:
                raise ValueError("Choose a compatible support")
            if self.pair and old and p.kind in ("match_edge", "trim_extend") and owner == p.value("target"):
                raise ValueError("Choose two distinct sheets")
            if not self.pair and (old or self.support or self.first or self.rim_faces) and owner != p.value("target"):
                raise ValueError("Clear the current edges before changing the target")
            shape = p.d.active.shapes[owner]
            if name.startswith("Edge"):
                item = self._row(shape, name)
                if self._names(owner, [item]) != (name,):
                    raise ValueError("Choose an unambiguous edge on this support")
            if owner != p.value(target):
                p.set_value(target, owner)
            if self.pair:
                self._write(old, old + [item])
            else:
                self.take_edge(name)
        except PICK_ERRORS as exc:
            self.w.prompt.setText(str(exc))
        return True

    def pick_group(self, ids, *, append, remove):
        if self.pair:
            raise ValueError("Choose one edge on each support in order")
        return super().pick_group(ids, append=append, remove=remove)

    def remove(self, uid):
        p = self.panel
        values = p.value("edges")
        if self.pair:
            if self.members and uid == self.members[-1]:
                self.remove_last()
            else:
                self.w.prompt.setText("Remove the second support before changing the first")
            return
        if uid in self.members and len(values) == len(self.members):
            i = self.members.index(uid)
            p.set_value("edges", values[:i] + values[i + 1:])
            self.update()

    def remove_last(self):
        p = self.panel
        old = p.value("edges")
        if self.first:
            self.first = None
            p.refresh()
        elif self.batches and self.batches[-1][1] == old:
            p.set_value("edges", self.batches.pop()[0])
        elif old:
            p.set_value("edges", old[:-1])
        elif self.support or self.rim_faces:
            self.reset_chain()
            self.w.set_filter("face" if self.needs_face() else "edge")
        self.update()

    def advance(self):
        if self.pending_chain:
            self.w.prompt.setText("Complete the edge selection before continuing")
            return True
        return False

    def clear(self, key=None):
        self.batches.clear()
        self.panel.collector = self
        super().clear("edges")

    def update(self):
        p = self.panel
        if p.building or self.w.editor is not p or self.frozen:
            return
        if p.applied:
            return self.w.intent.detach(p)
        self.frozen = True
        try:
            values = p.value("edges")
            active = p.active == "edges"
            p.edge_step.update_step(active and not self.show_result, len(values),
                                    p.kind not in GROW | {"patch_openings"})
            if not active:
                if self.w.intent.target is self:
                    self.w.intent.detach(p)
                return
            self.members = ()
            marks = []
            try:
                owners = [p.value("target")]
                if self.pair and len(values) > 1:
                    owners.append(p.value("tool"))
                for i, owner in enumerate(owners):
                    names = self._names(owner, values[i:i+1] if self.pair else values)
                    self.members += tuple(owner + ":" + name for name in names)
                    if names:
                        marks.append((owner, "seed", (), tuple(int(n[4:]) for n in names)))
                if self.first:
                    marks.append((owners[0], "candidate", (), (int(self.first[4:]),)))
                if self.support and not values:
                    marks.append((owners[0], "candidate", (int(self.support[4:]),), ()))
            except PICK_ERRORS:
                self.members = ()
                marks = []
            # Paired supports have separate owners. Only a single support
            # can supply the active selection menu with a replayable seed.
            self.chosen = (() if self.pair else
                           tuple(uid.partition(":")[2] for uid in self.members))
            self.w.view.selection_marks = () if self.show_result else tuple(marks)
            self.w.view.update()
            if self.pair:
                hint = ("Pick one edge on each support, in order." if not values
                        else "Select an edge on the second support." if len(values) == 1
                        else "Review both supports. Remove Last Pick to replace the second edge.")
            elif self.needs_face():
                hint = "Select a face supporting the requested boundary."
            elif self.first:
                hint = "Pick the last edge of the chain."
            elif p.kind in GROW:
                hint = "Pick edges. Expanded chains are saved as explicit edge selections."
            else:
                hint = "Pick an edge away from its endpoints."
            n = len(values)
            rule = self.special or p.edge_rule.currentData()
            self.w.intent.bind(self, "Curve Rule", self.choices, rule,
                               f"{n} edge" + ("" if n == 1 else "s"),
                               bool(values or self.first or self.support), hint)
            self.w.prompt.setText(hint)
        finally:
            self.frozen = False
