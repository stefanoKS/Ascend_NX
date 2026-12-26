"""Transient boundary collector. Persistent references are encoded only on assignment."""

import Part
from PySide6.QtCore import QSignalBlocker

from core.geometry_datums import edge_token
from core.selection_rules import resolve
from modeling.surface.thicken_selection import chain_shape
from ui.editor import button, combo, label, row
from .surface_picks import pick_row


class Chains:
    def __init__(self, p, sets):
        self.p, self.sets = p, sets
        self.members = []
        self.pick_starts = []
        self.active = False
        self.method = combo([("edge", "Single Edge"), ("Loop", "Edge Loop"),
                             ("curve", "Curve Feature"),
                             ("Outer edges of faces", "Outer Face Loop"),
                             ("Face edges", "Face Edges")])
        self.method.setAccessibleName("Region chain selection rule")
        self.method.currentIndexChanged.connect(self.filter)
        self.add = button("Add chain", self.start)
        self.done = button("Finish chain", self.finish)
        self.back = button("Undo pick", self.undo)
        self.stop = button("Cancel chain", self.cancel)
        self.controls = row(self.done, self.back, self.stop)
        self.step = pick_row(p, "chain", "Select Boundary", button("Select Boundary", self.filter), self.filter)
        self.info = label("")
        p.form.addRow(row(self.method, self.add))
        p.form.addRow(self.step)
        p.form.addRow(self.controls)
        p.form.addRow(self.info)

    def filter(self):
        if self.active:
            kind = self.method.currentData()
            self.p.window.set_filter("edge" if kind in ("edge", "Loop")
                                     else "curve" if kind == "curve" else "face")

    def refresh(self):
        p = self.p
        for widget in (self.controls, self.info, self.step):
            p.form.setRowVisible(widget, self.active)
        self.add.setEnabled(not self.active)
        self.back.setEnabled(bool(self.members))
        self.done.setEnabled(bool(self.members))
        self.info.setText(f"{len(self.members)} selected. Finish to pierce or assign a different set.")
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

    def start(self):
        from .thicken_tasks import _arm

        p = self.p
        if not p.change:
            p.window.prompt.setText("Preview the source wall before collecting a region")
            return
        self.old_filter = p.window.filter.currentData()
        self.old_mode = p.wall_pick
        self.snapshot = dict(p.proposed), p.change.result.quantities
        self.active = True
        self.members = []
        self.pick_starts = []
        p.input_changed()
        _arm(p, "chain")
        self.filter()
        self.refresh()

    def take(self, uid):
        p = self.p
        owner, _, sub = uid.partition(":")
        try:
            if p.epoch != (p.d.owner, p.d.revision, p.d.work):
                raise ValueError("The model changed. Cancel the chain and reopen Thicken")
            shape = p.d.active.shapes.get(owner)
            if owner not in p.eligible or not shape or not shape.Edges:
                raise ValueError("Choose an earlier curve or edge in the Work Part")
            method = self.method.currentData()
            if method == "curve":
                if shape.Faces:
                    raise ValueError("Choose a curve feature or change to Single Edge")
                additions = [(owner, "")]
            else:
                rule = "Single" if method == "edge" else method
                try:
                    names = resolve(shape, rule, sub).edges
                except ValueError as exc:
                    if rule == "Loop":
                        raise ValueError("Pick an edge belonging to one loop, or use Outer Face Loop") from exc
                    raise
                additions = [(owner, edge_token(shape, name, follow_rim=True)) for name in names]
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
        from core.geometry_datums import edge_by_token

        shapes = self.p.d.active.shapes
        edges = []
        for uid, key in self.members:
            edges.extend([edge_by_token(shapes[uid], key)] if key else shapes[uid].Edges)
        from .thicken_feedback import overlay

        overlay(self.p, "_thicken_chain", edges, (1, .45, .02))

    def undo(self):
        if self.pick_starts:
            del self.members[self.pick_starts.pop():]
            self.refresh()
            self.mark()

    def cancel(self):
        self.active = False
        self.members = []
        self.pick_starts = []
        self.p.wall_pick = self.old_mode
        self.p.window.set_filter(self.old_filter)
        self.refresh()
        self.p.input_changed()
        self.p.window.prompt.setText("Boundary collection cancelled")

    def finish(self):
        from .thicken_tasks import _index
        from modeling.surface.thicken import _regions, _split_loop

        p, s = self.p, self.sets
        if p.epoch != (p.d.owner, p.d.revision, p.d.work):
            self.info.setText("The model changed. Cancel and reopen Thicken")
            return
        try:
            loop = chain_shape(self.members, p.d.active.shapes)
            args, q = self.snapshot
            tol = q.read(args.get("tolerance", "0.000001 mm"), "length")
            faces = [face for face, _ in _regions(args, q, p.d.active.shapes, tol)]
            _split_loop(faces, loop, tol)
        except (ValueError, IndexError, KeyError, RuntimeError, Part.OCCError) as exc:
            self.info.setText(str(exc))
            return
        group = s.add_chain(tuple(self.members))
        s.assigned["boundary", group] = 0
        self.active = False
        self.members = []
        self.pick_starts = []
        p.wall_pick = self.old_mode
        p.window.set_filter(self.old_filter)
        s.update()
        with QSignalBlocker(s.face):
            s.face.setCurrentIndex(_index(s.face, ("boundary", group)))
        self.refresh()
        p.input_changed()
        p.window.prompt.setText("Pierced the boundary. Choose New set to assign different offsets."
                                if p.change else p.feedback.text())
