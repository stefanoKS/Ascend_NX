"""Review per-constraint arrangement settings and compare recorded and solved poses."""

from PySide6.QtCore import QSignalBlocker
from assembly import arrangement_values as values
from core.design import index
from ui.editor import label, row, button


NAMES = {
    values.SUPPRESSION: "Suppression only",
    values.VALUES: "Values and suppression",
    values.SHARED: "Use current state",
}


def description(data, units):
    items = []
    for key in ("driver", "distance", "angle"):
        if key not in data:
            continue
        value = data[key]
        unit = "deg" if key == "angle" or (key == "driver" and data["kind"] == "Hinge") else units
        items.append(f"{key} {value}" + (f" {unit}" if isinstance(value, (int, float)) else ""))
    items.extend(k for k in ("reverse", "lock") if data.get(k))
    return ", ".join(items) or "standard alignment"


class Controls:
    def __init__(self, p):
        self.p = p
        self.loaded = None
        self.mates = index(p.part["mates"])
        self.details = label("")
        p.path_colors = {}
        p.field("restore_values", True, text="Restore saved mate values")
        p.field("strict", False, text="Require recorded positions").setToolTip(
            "Check each active component against its saved position and orientation in this parent."
        )
        self.info = label(
            "Save positions, fixed states and suppression for this assembly. Expressions, pattern spacing and joint couplings stay live."
        )
        p.form.addRow(self.info)
        self.all_values = button("Capture all values", lambda: self.all(values.VALUES))
        self.all_suppression = button("Suppression only", lambda: self.all(values.SUPPRESSION))
        self.tools = row(self.all_values, self.all_suppression)
        p.form.addRow(self.tools)
        self.titles = {}
        for i, (mid, m) in enumerate(self.mates.items(), 1):
            name = m["name"]
            self.titles[mid] = f"{i} · " + name
            box = p.field(
                "scope_" + mid,
                values.SUPPRESSION,
                [(k, NAMES[k]) for k in values.modes(m)],
                text=self.titles[mid][:15],
            )
            source = p.components[m["moving"]]["name"]
            target = p.components[m["reference"]]["name"] if m["reference"] else "Parent"
            full = f"{name} · {m['kind']}\n{source} ↔ {target}"
            if m["kind"] in values.TYPES:
                full += "\n" + description(values.settings(m), p.d.units)
            box.setToolTip(full)
        p.form.addRow(self.details)
        self.drift = []
        self.scope = {}

    def all(self, choice):
        for mid, m in self.mates.items():
            self.select(mid, choice if choice in values.modes(m) else values.SUPPRESSION)
        self.p.input_changed()

    def select(self, mid, choice):
        key = "scope_" + mid
        with QSignalBlocker(self.p.fields[key]):
            if not self.p.set_value(key, choice):
                self.p.set_value(key, values.SUPPRESSION)

    def controls(self, action, name):
        p = self.p
        p.path_colors = {}
        self.drift = []
        capture = action in ("Save", "Update")
        record = (
            None
            if action == "Save"
            else next((a for a in p.part.get("arrangements", ()) if a["name"] == name), None)
        )
        rows = index(record["mates"]) if record else {}
        key = (action, record["name"] if record else None)
        if self.loaded != key:
            self.loaded = key
            for mid, choice in values.policies(p.part, record).items():
                self.select(mid, choice)
            for control, value in (("strict", False), ("restore_values", True)):
                with QSignalBlocker(p.fields[control]):
                    p.set_value(control, value)
        self.restore = action == "Restore" and any("settings" in item for item in rows.values())
        p.show_field("restore_values", self.restore)
        p.show_field("strict", action == "Restore")
        for mid in self.mates:
            p.show_field("scope_" + mid, capture)
        p.form.setRowVisible(self.tools, capture and bool(self.mates))
        choices = {mid: p.value("scope_" + mid) for mid in self.mates}
        self.scope = choices if capture else None
        self.record = record
        lines = []
        if capture and self.mates:
            lines.append("Choose Use current state to leave a constraint unchanged on restore.")
            if any(m["kind"] not in values.TYPES for m in self.mates.values()):
                lines.append("Bond and Fit support suppression only.")
        for mid, m in self.mates.items():
            if choices[mid] != values.VALUES or action == "Delete":
                continue
            data = values.settings(m) if capture else rows[mid]["settings"]
            lines.append(self.titles[mid] + " · " + description(data, p.d.units))
        if record and action == "Restore" and self.restore and not p.value("restore_values"):
            lines.insert(0, "Using current values in place of these saved settings")
        self.lines = lines
        self.show(lines)

    def show(self, lines):
        self.details.setText("\n".join(lines))
        self.p.form.setRowVisible(self.details, bool(lines))

    def review(self, change):
        p = self.p
        if p.value("action") != "Restore":
            return
        solved = change.model.parts[p.d.target].poses
        self.drift = values.differences(self.record, solved)
        if self.drift:
            labels = [
                f"{p.components[c]['name']} · {shift:.6g} mm, {turn:.6g}°"
                for c, (shift, turn) in self.drift.items()
            ]
            self.show([*self.lines, "Orange · change from recorded position", *labels])
            for path in p.d.model.uses(p.d.target):
                for cid in self.drift:
                    p.path_colors["/".join(filter(None, (path, cid)))] = (0.97, 0.53, 0.17)
        elif any(c["id"] in solved for c in self.record["components"]):
            self.show([*self.lines, "Recorded active positions matched."])
        else:
            self.show([*self.lines, "No recorded components are active."])

    def summary(self):
        if self.drift:
            return "\nPositions different from recording · " + str(len(self.drift))
        return ""
