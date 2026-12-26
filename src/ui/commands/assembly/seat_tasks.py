"""Review shaft placement proposals without changing the displayed assembly."""

from collections import Counter
from math import degrees
from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtWidgets import QListWidget, QListWidgetItem
from assembly.constraints import seating
from core.units import UNITS
from ui.editor import button, label, row
from ui.task import Task


class SeatTask(Task):
    def __init__(self, window):
        super().__init__(window, "seat_components", apply=False)
        self.setFixedWidth(423)
        self.form.setVerticalSpacing(5)
        self.review = None
        self.signature = None
        self.path_colors = {}
        self.stats = {}
        self.names = {}
        self.scale = UNITS[self.d.units][0]
        graph = self.d.design
        for c in graph[self.d.target]["components"]:
            display = c["name"]
            definition = graph[c["definition"]]["name"]
            self.names[c["id"]] = (
                display if definition == display else display + "  ·  " + definition
            )
        selected = window.selected_id()
        candidates = [(i, self.names[i]) for i in self.names if i in self.d.active.poses]
        self.field(
            "reference",
            selected if selected in self.d.active.poses else "",
            [("", "Work Part"), *candidates],
            text="Part with bores",
        )
        self.form.addRow(
            label(
                "Select a plate or housing. Each match creates a new coaxial constraint. A seated shaft also gets shoulder contact."
            )
        )
        self.field("linear", "0.1 mm", text="Position tolerance")
        self.field("angular", "1 deg", text="Angular tolerance")
        self.field("clearance", "0.2 mm", text="Max diameter gap")
        self.field("seats", True, text="Find shoulder contacts")
        self.field("fix_reference", False, text="Fix the reference at its current position")
        self.field("lock", False, text="Lock rotation")
        self.field("follow", True, text="Follow direct edits to the faces")
        self.headline = label("")
        self.form.addRow(self.headline)
        self.hits = QListWidget()
        self.hits.setAccessibleName("Shaft and bore candidates")
        self.hits.setFixedHeight(112)
        self.hits.setAlternatingRowColors(True)
        self.hits.itemChanged.connect(self.input_changed)
        self.hits.currentRowChanged.connect(self.inspect)
        self.form.addRow(self.hits)
        self.all = button("Select unique matches", lambda: self.mark(True))
        self.clear = button("Clear", lambda: self.mark(False))
        self.form.addRow(row(self.all, self.clear))
        self.details = label("")
        self.notes = label("")
        self.form.addRow(self.details)
        self.form.addRow(self.notes)
        self.active = "reference"
        self.ok.setText("Add constraints")

    def path(self, cid):
        return "/".join(i for i in (self.d.work, cid) if i)

    def length(self, n):
        return f"{n / self.scale:.5g}"

    def take(self, uid):
        path = uid.partition("@")[0]
        if path == self.d.work or path in self.d.active.shapes:
            self.set_value("reference", "")
        elif path.rpartition("/")[0] == self.d.work:
            cid = path.rpartition("/")[2]
            if cid in self.names:
                self.set_value("reference", cid)

    def choices(self):
        return (
            [
                r
                for i, r in enumerate(self.review.rows)
                if self.hits.item(i).checkState() == Qt.Checked
            ]
            if self.review
            else []
        )

    def mark(self, on):
        if self.review is None:
            return
        counts = Counter(s.moving for s in self.review.rows)
        with QSignalBlocker(self.hits):
            for i, s in enumerate(self.review.rows):
                self.hits.item(i).setCheckState(
                    Qt.Checked if on and counts[s.moving] == 1 else Qt.Unchecked
                )
        self.input_changed()

    def inspect(self, *_):
        self.describe()
        self.window.display(self.change)

    def describe(self):
        self.path_colors = {}
        self.details.clear()
        if not self.review:
            return
        self.path_colors[self.path(self.review.reference)] = (0.48, 0.69, 0.84)
        for s in self.choices():
            self.path_colors[self.path(s.moving)] = (0.06, 0.79, 0.67)
        row_id = self.hits.currentRow()
        if row_id < 0 or row_id >= len(self.review.rows):
            return
        s = self.review.rows[row_id]
        self.path_colors[self.path(s.moving)] = (0.98, 0.57, 0.10)
        text = (
            f"Offset {self.length(s.offset_mm)} {self.d.units}   ·   "
            f"Angle {degrees(s.slope_rad):.5g}°   ·   "
            f"Engagement {self.length(s.engagement_mm)} {self.d.units}"
        )
        if s in self.stats:
            area, dof = self.stats[s]
            if s.seated:
                text += f"\nContact {area / self.scale**2:.6g} {self.d.units}²   ·   "
            else:
                text += "\n"
            text += f"{dof} free motion" + ("s" if dof != 1 else "")
        self.details.setText(text)

    def reload(self, signature):
        self.signature = None
        self.review = None
        self.headline.clear()
        self.notes.clear()
        self.details.clear()
        self.path_colors.clear()
        self.all.setEnabled(False)
        self.clear.setEnabled(False)
        with QSignalBlocker(self.hits):
            self.hits.clear()
            ref, linear, angle, gap, seats = signature
            self.review = seating.scan(
                self.d, ref, linear=linear, angular=angle, clearance=gap, seats=seats
            )
            for s in self.review.rows:
                text = (
                    self.names[s.moving] + "\n"
                    f"Ø{self.length(s.shaft_mm)} → Ø{self.length(s.bore_mm)} {self.d.units}   ·   "
                    + ("Axis and shoulder" if s.seated else "Axis only")
                )
                item = QListWidgetItem(text)
                item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked)
                item.setToolTip(
                    text + "\n" + s.local.partition(".")[2] + " → " + s.remote.partition(".")[2]
                )
                self.hits.addItem(item)
            if self.review.rows:
                self.hits.setCurrentRow(0)
                self.all.setEnabled(True)
                self.clear.setEnabled(True)
        self.signature = signature
        notes = [self.names[cid] + " · " + why for cid, why in self.review.notes]
        self.notes.setText(
            "\n".join(notes[:3] + ([f"and {len(notes) - 3} more"] if len(notes) > 3 else []))
        )
        self.notes.setToolTip("\n".join(notes))

    def prepare(self):
        self.stats = {}
        self.summary = ""
        s = tuple(self.value(k) for k in ("reference", "linear", "angular", "clearance", "seats"))
        self.show_field("fix_reference", bool(s[0]))
        if self.signature != s:
            self.reload(s)
        selected = self.choices()
        self.headline.setText(f"{len(selected)} selected   ·   {len(self.review.rows)} matches")
        self.describe()
        if not selected:
            raise ValueError(
                "Review the matches and check the components to constrain."
                if self.review.rows
                else "No free shaft within the specified limits."
            )
        change, values = seating.plan(
            self.d,
            self.review,
            selected,
            fix_reference=bool(s[0]) and self.value("fix_reference"),
            lock=self.value("lock"),
            follow=self.value("follow"),
        )
        self.stats = dict(zip(selected, values, strict=True))
        self.describe()
        n = len(selected) + sum(r.seated for r in selected)
        self.summary = (
            f"{n} new constraint"
            + ("s" if n != 1 else "")
            + f"   ·   {len(selected)} component"
            + ("s" if len(selected) != 1 else "")
        )
        return change

    def status(self, change):
        return self.summary
