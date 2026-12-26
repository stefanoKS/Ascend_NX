"""Transient boundary collector. Persistent references are encoded only on assignment."""

import Part
from PySide6.QtCore import QSignalBlocker

from core.geometry_datums import edge_by_token, edge_token
from core.selection_rules import resolve
from modeling.surface.thicken_selection import boundary_refs, encode_chains
from ui.editor import button, combo, label, row
from .surface_picks import pick_row


class Chains:
    def __init__(self, p, sets):
        self.p, self.sets = p, sets
        self.members = []
        self.pick_starts = []
        self.active = False
        self.editing = None
        self.method = combo([("edge", "Single Edge"), ("Loop", "Edge Loop"),
                             ("curve", "Curve Feature"),
                             ("Outer edges of faces", "Outer Face Loop"),
                             ("Face edges", "Face Edges")])
        self.method.setAccessibleName("Region chain selection rule")
        self.method.currentIndexChanged.connect(self.filter)
        self.add = button("Add chain", self.start)
        self.edit = button("Edit chain", self.edit_selected)
        self.edit.setToolTip("Change the selected boundary and keep its treatment and offsets.")
        self.picks = combo([])
        self.picks.setAccessibleName("Boundary picks")
        self.picks.setMinimumWidth(55)
        self.remove = button("Remove pick", self.remove_selected)
        self.selection = row(self.picks, self.remove)
        self.done = button("Finish chain", self.finish)
        self.back = button("Undo pick", self.undo)
        self.stop = button("Cancel chain", self.cancel)
        self.controls = row(self.done, self.back, self.stop)
        self.step = pick_row(p, "chain", "Select Boundary", button("Select Boundary", self.filter), self.filter)
        self.info = label("")
        p.form.addRow(self.method)
        p.form.addRow(row(self.add, self.edit))
        p.form.addRow(self.step)
        p.form.addRow(self.selection)
        p.form.addRow(self.controls)
        p.form.addRow(self.info)

    def filter(self):
        if self.active:
            kind = self.method.currentData()
            self.p.window.set_filter("edge" if kind in ("edge", "Loop")
                                     else "curve" if kind == "curve" else "face")

    def refresh(self):
        p = self.p
        for widget in (self.controls, self.info, self.step, self.selection):
            p.form.setRowVisible(widget, self.active)
        self.add.setEnabled(not self.active)
        self.edit.setEnabled(False)
        self.back.setEnabled(bool(self.members))
        self.done.setEnabled(bool(self.members))
        self.remove.setEnabled(bool(self.members))
        self.picks.clear()
        for i, start in enumerate(self.pick_starts):
            end = self.pick_starts[i+1] if i+1 < len(self.pick_starts) else len(self.members)
            owner, token = self.members[start]
            what = "curve"
            if token:
                if end - start > 1:
                    what = f"{end - start} edges"
                else:
                    shape = p.d.active.shapes[owner]
                    edge = edge_by_token(shape, token)
                    number = next(j for j, e in enumerate(shape.Edges, 1) if e.isSame(edge))
                    what = f"Edge {number}"
            self.picks.addItem(f"{i+1} · {p.entries[owner]['name']} / {what}", start)
        self.picks.setCurrentIndex(self.picks.count() - 1)
        hint = "Finish to update this region." if self.editing else "Finish to pierce or assign an offset set."
        self.info.setText(f"{len(self.members)} selected. {hint}")
        for widget in (self.sets.face, self.sets.pick, self.sets.pick_loop, self.sets.role,
                       self.sets.add, self.sets.remove, self.sets.clear, self.sets.reverse, self.sets.values,
                       p.pick_sheet, p.pick_face, p.wall_sources, p.pick_receiver, p.review_faces,
                       *p.fields.values()):
            widget.setEnabled(not self.active)
        if not self.active:
            self.sets.pick_loop.setEnabled(bool(self.sets.loops))
            self.sets.show()
        if getattr(p,"collector",None):
            p.collector.update()

    def edit_selected(self):
        key = self.sets.face.currentData()
        if key in self.sets.assigned and key[0] == "boundary":
            self.start(key)

    def start(self, editing=None):
        from .thicken_tasks import _arm

        p = self.p
        if self.active or not p.change:
            p.window.prompt.setText("Preview the source wall before collecting a region")
            return
        self.old_filter = p.window.filter.currentData()
        self.old_mode = p.wall_pick
        self.snapshot = dict(p.proposed), p.change.result.quantities
        self.active = True
        self.editing = editing
        self.members = []
        if editing:
            boundaries = [k for k in self.sets.assigned if k[0] == "boundary"]
            self.edit_index = boundaries.index(editing)
            self.members = list(boundary_refs(p.proposed)[self.edit_index])
        self.pick_starts = list(range(len(self.members)))
        p.input_changed()
        _arm(p, "chain")
        self.filter()
        self.refresh()
        if self.members:
            self.mark()

    def resolve_pick(self, uid):
        p = self.p
        owner, _, sub = uid.partition(":")
        if p.epoch != (p.d.owner, p.d.revision, p.d.work):
            raise ValueError("The model changed. Cancel the chain and reopen Thicken")
        shape = p.d.active.shapes.get(owner)
        if owner not in p.eligible or not shape or not shape.Edges:
            raise ValueError("Choose an earlier curve or edge in the Work Part")
        method = self.method.currentData()
        if method == "curve":
            if shape.Faces:
                raise ValueError("Choose a curve feature or change to Single Edge")
            return [(owner, "")]
        rule = "Single" if method == "edge" else method
        try:
            names = resolve(shape, rule, sub).edges
        except ValueError as exc:
            if rule == "Loop":
                raise ValueError("Pick an edge belonging to one loop, or use Outer Face Loop") from exc
            raise
        return [(owner, edge_token(shape, name, follow_rim=True)) for name in names]

    def take(self, uid):
        try:
            additions = self.resolve_pick(uid)
            if not additions:
                raise ValueError("Pick edges for the boundary")
            proposed = self.members + additions
            if len(set(proposed)) != len(proposed):
                raise ValueError("An edge or curve is already included in the chain")
            if len(proposed) > 256:
                raise ValueError("Collect up to 256 members for one boundary")
            self.pick_starts.append(len(self.members))
            self.members = proposed
            self.refresh()
            self.mark()
        except (ValueError, IndexError, RuntimeError, Part.OCCError) as exc:
            self.info.setText(str(exc))
        return True

    def mark(self):
        shapes = self.p.d.active.shapes
        edges = []
        for uid, key in self.members:
            edges.extend([edge_by_token(shapes[uid], key)] if key else shapes[uid].Edges)
        from .thicken_feedback import overlay

        overlay(self.p, "_thicken_chain", edges, (1, .45, .02))

    def undo(self):
        if self.pick_starts:
            self.remove_pick(len(self.pick_starts) - 1)

    def remove_selected(self):
        if self.picks.currentIndex() >= 0:
            self.remove_pick(self.picks.currentIndex())

    def remove_hit(self, uid):
        try:
            hit = set(self.resolve_pick(uid))
            stops = self.pick_starts[1:] + [len(self.members)]
            for i, (start, stop) in enumerate(zip(self.pick_starts, stops)):
                if hit and hit.issubset(self.members[start:stop]):
                    self.remove_pick(i)
                    return
            self.info.setText("Choose one existing boundary pick or use Remove pick.")
        except (ValueError, IndexError, RuntimeError, Part.OCCError) as exc:
            self.info.setText(str(exc))

    def remove_pick(self, index):
        start = self.pick_starts.pop(index)
        end = self.pick_starts[index] if index < len(self.pick_starts) else len(self.members)
        del self.members[start:end]
        for i in range(index, len(self.pick_starts)):
            self.pick_starts[i] -= end - start
        self.refresh()
        self.mark()

    def cancel(self):
        self.active = False
        self.editing = None
        self.members = []
        self.pick_starts = []
        self.p.wall_pick = self.old_mode
        self.p.window.set_filter(self.old_filter)
        self.refresh()
        self.p.input_changed()
        self.p.window.prompt.setText("Boundary collection cancelled")

    def finish(self):
        from .thicken_tasks import _index
        from modeling.surface.thicken import _regions

        p, s = self.p, self.sets
        if p.epoch != (p.d.owner, p.d.revision, p.d.work):
            self.info.setText("The model changed. Cancel and reopen Thicken")
            return
        if not self.members:
            self.info.setText("Close the region boundary or cancel its selection")
            return
        try:
            args, q = self.snapshot
            # Validate the entire proposed set, excluding the old boundary
            # when editing. A rejected loop must leave its offsets untouched.
            proposed = dict(args)
            strings = boundary_refs(args)
            if self.editing:
                strings[self.edit_index] = tuple(self.members)
            else:
                proposed["pierce"] = [*args.get("pierce", []), ["boundary", len(strings)]]
                strings.append(tuple(self.members))
            proposed["targets"], proposed["boundary_chains"] = encode_chains(strings)
            tol = q.read(args.get("tolerance", "0.000001 mm"), "length")
            _regions(proposed, q, p.d.active.shapes, tol)
        except (ValueError, IndexError, KeyError, RuntimeError, Part.OCCError) as exc:
            self.info.setText(str(exc))
            return
        if self.editing:
            group = self.editing[1]
            if group in s.strings:
                s.strings[group] = tuple(self.members)
            else:
                group = s.add_chain(tuple(self.members))
                s.assigned = {("boundary", group) if key == self.editing else key: value
                              for key, value in s.assigned.items()}
            message = "Boundary updated. The region keeps its previous treatment."
        else:
            group = s.add_chain(tuple(self.members))
            s.assigned["boundary", group] = 0
            message = "Pierced the boundary. Choose New set to assign different offsets."
        self.active = False
        self.editing = None
        self.members = []
        self.pick_starts = []
        p.wall_pick = self.old_mode
        p.window.set_filter(self.old_filter)
        s.update()
        with QSignalBlocker(s.face):
            s.face.setCurrentIndex(_index(s.face, ("boundary", group)))
        self.refresh()
        p.input_changed()
        p.window.prompt.setText(message if p.change else p.feedback.text())
