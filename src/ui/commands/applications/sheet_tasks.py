"""Sheet metal tasks on the current part, with one disposable body and section preview."""

from PySide6.QtCore import Signal, QSignalBlocker
from PySide6.QtWidgets import QWidget, QGridLayout, QCheckBox
from core.design import index
from sheetmetal.fields import (
    DEFAULTS,
    EDGES,
    ENDS,
    SETTINGS,
    CORNERS,
    LENGTHS,
    NOTCHES,
    TREATMENTS,
    PERIMETER,
)
from sheetmetal.kernel import preferences
from ui.catalog import SHEET_COMMANDS
from ui.editor import button, label
from ui.task import Task


_HINT = {
    "sheet_preferences": "The neutral factor locates the neutral axis through the thickness, from 0 at the inside to 1 at the outside.",
    "bend_table": "One row per measured bend. Enter thickness, inside radius, angle and developed arc length. Other bends use the neutral factor.",
    "sheet_tab": "Start with a rectangle or choose a closed section. Inner loops make through openings.",
    "contour_flange": "Trace an open mid-thickness profile with straight segments. Each corner is rounded tangent to both segments.",
    "sheet_convert": "Select a uniform plate and a parallel plane. Thickness is measured from the solid. Closed sections must be opened first.",
    "sheet_bend": "Measure the fixed web from the opposite edge to the start tangent. The remaining stock forms the bend and free leg.",
    "sheet_flange": "Straight length starts at tangency. Other lengths start at a virtual sharp corner. Positive miters trim inward at the free edge.",
    "sheet_multi_flange": "Pick or check two to four unused tab sides. Adjacent walls share the corner treatment. At 90°, overlap order follows Right, Back, Left, Front, Right.",
    "sheet_corner": "Select a corner or pick two adjacent straight walls with matching bends. Gap is measured between the straight faces. Positive clearance keeps the bend region open.",
    "variable_flange": "Set the straight lengths at the two ends of the bend. Both start at the bend tangent.",
    "sheet_rip": "Set back a bend end or adjust an existing closed-corner seam. Start and finish follow the tab counterclockwise.",
    "sheet_relief": "Trim one or both ends of the bend and notch the web to the selected depth.",
    "sheet_jog": "Set the normal offset between parallel panels. Length starts after the second bend.",
    "sheet_hem": "Leave an inside gap between parallel faces. The return radius is half the gap.",
    "sheet_cutout": "On a leg, X starts at tangency and Y runs along the bend. Copies follow the panel axes. Rotation applies at each centre.",
    "sheet_form": "Set the centre on a straight panel. Leave one thickness around the die. Form profiles are idealized. Flat stock is shown before forming.",
    "flat_pattern": "Preview the developed solid beside its source. Bend lines mark the centres of the allowances. Construction bodies are omitted from normal STEP export.",
    "sheet_unbend": "Develop all bends. Add normal cutouts on straight panels, then rebend.",
    "sheet_rebend": "Restore the bends and formed details, including cutouts made in the flat state.",
}


class SideSelection(QWidget):
    changed = Signal()

    def __init__(self, initial):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        self.controls = {}
        for i, name in enumerate(PERIMETER):
            box = QCheckBox(name)
            box.setChecked(name in initial)
            box.toggled.connect(lambda _: self.changed.emit())
            grid.addWidget(box, i // 2, i % 2)
            self.controls[name] = box

    def value(self):
        return [name for name, box in self.controls.items() if box.isChecked()]

    def set_value(self, value):
        if any(k not in self.controls for k in value):
            return False
        with QSignalBlocker(self):
            for name, box in self.controls.items():
                box.setChecked(name in value)
        self.changed.emit()
        return True


def _side(sheet, element):
    if not element or len(element.Vertexes) < 2:
        return None
    points = [sheet.frame.local_point(tuple(v.Point)) for v in element.Vertexes]
    b = sheet.base.optimalBoundingBox(False)
    for key, i, n in (
        ("Right", 0, b.XMax),
        ("Left", 0, b.XMin),
        ("Back", 1, b.YMax),
        ("Front", 1, b.YMin),
    ):
        if all(abs(p[i] - n) < 1e-6 for p in points):
            along = [p[1 - i] for p in points]
            if max(along) - min(along) > 1e-6:
                return key
    if sheet.flat:
        return None
    candidates = []
    for edge in sheet.branches:
        f = sheet.panels[edge + " 1"]
        xyz = [f.local_point(p) for p in points]
        if min(p[0] for p in xyz) >= -1e-6 and all(
            abs(abs(p[2]) - sheet.rules.thickness / 2) < 1e-6 for p in xyz
        ):
            candidates.append(edge)
    return candidates[0] if len(candidates) == 1 else None


class SheetTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, uid, apply=kind in ("sheet_preferences", "bend_table"))
        self.nested = None
        self.first_wall = None
        self.form.addRow(label(_HINT[kind]))
        part = self.d.design[self.d.target]
        if kind not in DEFAULTS:
            raw = {**SETTINGS, **part.get("sheet_settings", {})}
            if kind == "bend_table":
                table = self.field("table", raw["table"], text="T, R, °, arc")
                table.setPlaceholderText("2 mm, 3 mm, 90, 6.3 mm")
                table.setToolTip(_HINT[kind])
                table.setMinimumHeight(160)
            else:
                self.field("thickness", raw["thickness"])
                self.field("radius", raw["radius"], text="Inside radius")
                self.field("factor", raw["factor"], text="Neutral factor")
            return

        entries = index(part["features"])
        eligible = list(entries)
        if uid:
            eligible = eligible[: eligible.index(uid)]
        prior = entries.get(uid, {})
        args = {**DEFAULTS[kind], **prior.get("args", {})}
        used = {rec["name"] for rec in entries.values()}
        i = 1
        while f"{SHEET_COMMANDS[kind]} {i}" in used:
            i += 1
        self.name = self.field("name", prior.get("name", f"{SHEET_COMMANDS[kind]} {i}"))
        selected = window.selected_id()
        built = self.d.active
        options = dict(
            edge=EDGES,
            end=ENDS,
            kind=("Circle", "Rectangle", "Slot"),
            style=("Dimple", "Bead", "Louver"),
            length_basis=LENGTHS,
            corner=tuple(CORNERS),
            treatment=TREATMENTS,
            notch=NOTCHES,
            rip_mode=("Setback", "Seam"),
            profile_shape=("Square", "Round", "V"),
        )
        if "target" in args:
            sheets = getattr(built, "sheets", {})
            if kind == "sheet_convert":
                ids = [f for f in eligible if f in built.shapes and built.shapes[f].Solids]
                options["plane"] = window.frame_options("plane", uid)
                if not uid:
                    args["plane"] = window.preselected_plane() or args["plane"]
            else:
                ids = [f for f in eligible if f in sheets and not sheets[f].blank]
            if not uid:
                visible = [f for f in ids if f in built.outputs]
                args["target"] = selected if selected in ids else (visible or ids or [""])[-1]
            options["target"] = [(f, entries[f]["name"]) for f in reversed(ids)] or [
                ("", "Choose a body")
            ]
            if not uid and args["target"] in sheets:
                used_sides = sheets[args["target"]].branches
                if "corner" in args:
                    args["corner"] = next(
                        (k for k, pair in CORNERS.items() if all(s in used_sides for s in pair)),
                        args["corner"],
                    )
                    prior_joint = sheets[args["target"]].joints.get(args["corner"])
                    if prior_joint:
                        args.update(treatment=prior_joint.treatment, notch=prior_joint.notch)
                        if prior_joint.size:
                            args["size"] = f"{prior_joint.size:.12g} mm"
                        if prior_joint.seam:
                            args["seam"] = f"{prior_joint.seam:.12g} mm"
                if "sides" in args:
                    args["sides"] = [s for s in PERIMETER if s not in used_sides][:2]
            if "panel" in args:
                options["panel"] = self.panels(args["target"])
        if "section" in args:
            ids = [
                f
                for f in eligible
                if f in built.shapes and not built.shapes[f].Faces and built.shapes[f].Edges
            ]
            options["section"] = [("", "Rectangle" if kind == "sheet_tab" else "Enter points")] + [
                (f, entries[f]["name"]) for f in ids
            ]
            options["plane"] = window.frame_options("plane", uid)
            if not uid:
                if selected in ids:
                    args["section"] = selected
                    args["plane"] = entries[selected]["args"].get("plane", args["plane"])
                else:
                    args["plane"] = window.preselected_plane() or args["plane"]

        names = {
            "edge": "Tab side",
            "length2": "End length",
            "station": "Fixed web",
            "gap": {"sheet_hem": "Inside gap", "sheet_rip": "Seam gap"}.get(kind, "End clearance"),
            "reverse": "Reverse direction",
            "offset": "Offset height",
            "points": "X, Y",
            "sides": "Tab sides",
            "length_basis": "Measure from",
            "bend_radius": "Radius override",
            "seam": "Wall gap",
            "notch": "Web notch",
            "size": "Notch size",
            "start_angle": "Start miter °",
            "finish_angle": "Finish miter °",
            "profile_shape": "Profile",
            "rip_mode": "Method",
            "rotation": "Rotation °",
            "clearance": "Edge margin",
            "pitch_x": "X pitch",
            "pitch_y": "Y pitch",
        }
        for key in DEFAULTS[kind]:
            if key == "keep_original":
                continue
            value = args[key]
            widget = SideSelection(value) if key == "sides" else None
            self.field(key, value, options.get(key), text=names.get(key), widget=widget)
            if key == "bend_radius":
                self.form.addRow(label("Use zero to follow the sheet radius."))
            if key == "sides":
                self.form.addRow(button("Select all unused sides", self.all_sides))
            if key == "section":
                self.begin_section = button("Sketch Section…", self.start_section)
                self.form.addRow(self.begin_section)
        self.summary = label("")
        self.form.addRow(self.summary)
        if (
            not uid
            and any(k in args for k in ("edge", "sides", "corner"))
            and ":" in window.view.selected
        ):
            self.take(window.view.selected)

    def all_sides(self):
        target = self.d.active.sheets.get(self.value("target"))
        if target:
            self.set_value("sides", [s for s in PERIMETER if s not in target.branches])

    def panels(self, target):
        sheet = getattr(self.d.active, "sheets", {}).get(target)
        return list(sheet.panels) if sheet else ["Base"]

    def take(self, uid):
        ref, _, sub = uid.partition(":")
        if self.kind == "sheet_convert":
            if sub.startswith("Face") and ref in self.d.active.shapes:
                try:
                    plane = self.window.face_support(uid)
                except ValueError as exc:
                    self.window.prompt.setText(str(exc))
                    return
                if self.set_value("target", ref):
                    self.set_value("plane", plane)
            elif not self.set_value("target", ref):
                self.set_value("plane", ref)
            return
        if "section" in self.fields:
            if not self.set_value("section", ref):
                self.set_value("plane", ref)
            elif ref in self.d.active.sketches:
                self.set_value(
                    "plane", index(self.d.design[self.d.target]["features"])[ref]["args"]["plane"]
                )
            return
        if "target" not in self.fields:
            return
        if ref != self.value("target"):
            self.first_wall = None
        if not self.set_value("target", ref):
            return
        if any(k in self.fields for k in ("edge", "sides", "corner")) and sub.startswith(
            ("Edge", "Face")
        ):
            shape = self.d.active.shapes[ref]
            elements = shape.Edges if sub.startswith("Edge") else shape.Faces
            n = sub[4:]
            if n.isdecimal() and 1 <= int(n) <= len(elements):
                side = _side(self.d.active.sheets[ref], elements[int(n) - 1])
                if side and "sides" in self.fields:
                    self.fields["sides"].controls[side].setChecked(True)
                elif side and "corner" in self.fields:
                    if self.first_wall is None:
                        self.first_wall = side
                        self.window.prompt.setText(side + " selected. Pick the adjacent flange.")
                    else:
                        key = next(
                            (
                                k
                                for k, pair in CORNERS.items()
                                if set(pair) == {side, self.first_wall}
                            ),
                            None,
                        )
                        if key:
                            self.set_value("corner", key)
                            self.window.prompt.setText(key + " corner selected")
                        else:
                            self.window.prompt.setText("Pick two adjacent straight walls.")
                        self.first_wall = None
                elif side:
                    self.set_value("edge", side)
                else:
                    self.window.prompt.setText("Pick a straight tab side or choose its name.")

    def start_section(self):
        self.window.begin_sketch(self, self.value("plane"))

    def accept_section(self, rec):
        if rec:
            self.building = True
            self.nested = rec
            self.begin_section.setText("Edit Sketch Section…")
            box = self.fields["section"]
            if box.findData(rec["id"]) < 0:
                box.addItem(rec["name"] + "  ·  internal", rec["id"])
            self.set_value("section", rec["id"])
            self.set_value("plane", rec["args"]["plane"])
            self.building = False
        self.input_changed()

    def prepare(self):
        if self.kind not in DEFAULTS:
            return preferences(self.d, **self.inputs())
        self.summary.clear()
        if "panel" in self.fields:
            opts = self.panels(self.value("target"))
            box = self.fields["panel"]
            if opts != [box.itemData(i) for i in range(box.count())]:
                current = self.value("panel")
                box.blockSignals(True)
                box.clear()
                for p in opts:
                    box.addItem(p, p)
                self.set_value("panel", current)
                box.blockSignals(False)
        args = self.inputs()
        name = args.pop("name").strip()
        if "kind" in args:
            for key in ("width", "height", "diameter"):
                self.show_field(key, (key == "diameter") == (args["kind"] == "Circle"))
            self.form.labelForField(self.fields["height"]).setText(
                "Overall length" if args["kind"] == "Slot" else "Height"
            )
            self.show_field("rotation", args["kind"] != "Circle")
        if "notch" in args:
            corner = "sides" not in args or any(
                set(pair) <= set(args["sides"]) for pair in CORNERS.values()
            )
            self.show_field("treatment", corner)
            self.show_field("notch", corner)
            self.show_field("seam", corner and args["treatment"] != "Open")
            self.show_field("size", corner and args["notch"] != "None")
        if "rip_mode" in args:
            self.form.labelForField(self.fields["gap"]).setText(
                "Wall gap" if args["rip_mode"] == "Seam" else "End setback"
            )
        if "rows" in args:
            for key, axis in (("rows", "y"), ("columns", "x")):
                self.show_field("pitch_" + axis, self.d.result.quantities.read(args[key], None) > 1)
        if "section" in args:
            for key in ("length", "width") if self.kind == "sheet_tab" else ("points",):
                self.show_field(key, not args["section"])
        if "style" in args:
            self.show_field("length", args["style"] != "Dimple")
        nested = self.nested if self.nested and self.nested["id"] == args.get("section") else None
        return self.d.plan_feature(self.kind, name, args, self.uid, nested=nested)

    def status(self, c):
        result = c.model.parts[self.d.target]
        if self.kind not in DEFAULTS:
            r = result.sheet_rules
            return f"Thickness {r.thickness:g} mm  ·  R {r.radius:g} mm\n{len(r.table)} measured bends  ·  K {r.factor:g}"
        sheet = result.sheets[c.uid]
        length, width = sheet.flat_size
        lines = [
            f"{b['panel']}   {b['angle']:.4g}°   R {b['radius']:.5g}   arc {b['allowance']:.6g} mm  ·  {b['basis']}"
            for b in sheet.bends
        ]
        for detail in sheet.corner_stats:
            state = "Flat separation" if sheet.flat else "Wall gap"
            lines.append(
                f"{detail['corner']}  ·  {detail['treatment']}\n{state} {detail['measured']:.6g} mm"
            )
        if sheet.flat and any(d["form"] for d in sheet.details):
            lines.append("Blank stock before forming. Pressed details return on rebend.")
        self.summary.setText("\n".join(lines))
        return f"Thickness {sheet.rules.thickness:g} mm  ·  {len(sheet.bends)} bends\nFlat size {length:.6g} × {width:.6g} mm"
