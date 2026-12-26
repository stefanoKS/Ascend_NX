"""Pointer-selected edits inside the current sketch transaction."""

import Part
from PySide6.QtCore import QPointF
from PySide6.QtWidgets import QCheckBox

from sketching.quick import boundaries, edit
from ui.editor import button, row
from .geometry import intersect


class Quick:
    def __init__(self, task):
        self.task = task
        self.mode = None
        self.reset()
        self.stack = []
        self.selected = set()
        self.choose = button("Boundaries (0)", self.toggle)
        self.choose.setCheckable(True)
        self.clear = button("Clear", self.clear_limits)
        self.extend_bound = QCheckBox("Extend boundaries")
        self.extend_bound.setToolTip("Intersect the underlying lines and circles beyond their visible ends.")
        self.extend_bound.toggled.connect(self.reset)
        self.limits = row(self.choose, self.clear)
        self.undo = button("Undo trim", self.back)
        self.done = button("Done", self.end)
        self.controls = row(self.undo, self.done)
        for widget in (self.limits, self.extend_bound, self.controls):
            task.form.addRow(widget)
            task.form.setRowVisible(widget, False)

    def toggle(self):
        self.highlight = []
        self.task.prompt()
        self.task.focus_canvas()

    def clear_limits(self):
        self.selected.clear()
        self.choose.setText("Boundaries (0)")
        self.choose.setChecked(False)
        self.highlight = []
        self.task.prompt()

    def begin(self, mode):
        t = self.task
        if t.clicks or t.live.locked():
            t.feedback.setText("Complete the current element or use Back before editing.")
            return
        if not t.elements or not t.change:
            t.feedback.setText("Create or select valid sketch geometry first.")
            return
        if t.rapid.active:
            t.rapid.end()
        t.rules.arm(None)
        t._load(t.current if t.current is not None else len(t.elements)-1)
        self.mode = mode
        t.dims.position()
        self.stack.clear()
        self.undo.setEnabled(False)
        self.undo.setText("Undo trim" if mode == "quick_trim" else "Undo extend")
        for widget in (self.limits,self.extend_bound,self.controls):
            t.form.setRowVisible(widget, True)
        t.prompt()
        t.scroll.ensureWidgetVisible(self.controls)
        t.focus_canvas()

    def end(self):
        self.mode = None
        self.task.dims.position()
        self.highlight = []
        self.stack.clear()
        for widget in (self.limits,self.extend_bound,self.controls):
            self.task.form.setRowVisible(widget, False)
        self.clear_limits()

    def advance(self):
        if self.choose.isChecked():
            self.choose.setChecked(False)
            self.toggle()
        else:
            self.end()

    def hint(self):
        if self.choose.isChecked():
            return "Pick boundaries to include or remove. Middle click returns to curve editing."
        if self.mode == "quick_trim":
            return "Quick Trim · Pick the portion to remove between intersections. Esc ends trimming."
        return "Quick Extend · Pick near the end to extend to the next boundary. Esc ends extending."

    def reset(self, *_):
        self.cutters = None
        self.intersections = {}
        self.highlight = []

    def at(self, pos):
        t = self.task
        if not t.change:
            raise ValueError("Resolve the current sketch error first.")
        index = t.hit_element(pos)
        if index is None:
            raise ValueError("Pick a visible curve near the portion to edit.")
        pick = intersect(t.window.view, t.frame(), QPointF(pos))
        if self.cutters is None:
            self.cutters = boundaries(t.solved, t.preview_q)
        return index, edit(t.inputs(), t.solved, t.preview_q, index, pick,
                           self.mode == "quick_extend", self.cutters, self.selected,
                           self.extend_bound.isChecked(), self.intersections)

    def hover(self, pos):
        if self.choose.isChecked():
            return
        try:
            _, change = self.at(pos)
            self.highlight = change.highlight
        except (ValueError, RuntimeError, ArithmeticError, Part.OCCError):
            self.highlight = []

    def pick(self, pos):
        t = self.task
        try:
            if self.choose.isChecked():
                index = t.hit_element(pos)
                if index is None:
                    raise ValueError("Pick a sketch curve or point as the boundary.")
                self.selected.symmetric_difference_update({index})
                self.choose.setText(f"Boundaries ({len(self.selected)})")
                t.window.view.update()
                return
            index, change = self.at(pos)
            before = t.inputs()
            candidate = t.inputs()
            candidate["elements"][index] = change.pieces[0]
            candidate["elements"].extend(change.pieces[1:])
            t.plan_sketch(candidate)
            self.stack.append((before, candidate, index))
            self.undo.setEnabled(True)
            t.elements = candidate["elements"]
            t.applied = False
            t._load(index)
        except (ValueError, RuntimeError, ArithmeticError, Part.OCCError) as exc:
            t.feedback.setText(str(exc))

    def back(self):
        t = self.task
        if not self.stack:
            return
        before, after, index = self.stack[-1]
        if t.inputs() != after:
            t.feedback.setText("Other inputs changed since this edit. Undo would overwrite them.")
            return
        self.stack.pop()
        self.undo.setEnabled(bool(self.stack))
        t.elements = before["elements"]
        self.selected.intersection_update(range(len(t.elements)))
        self.choose.setText(f"Boundaries ({len(self.selected)})")
        t.applied = False
        t._load(index)
        t.focus_canvas()
