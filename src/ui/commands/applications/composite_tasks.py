"""Laminate and expanded ply schedule in the active modeling session."""

from copy import deepcopy
import Part
from PySide6.QtWidgets import QApplication, QListWidget

from composites.guides import traces
from composites.layup import DEFAULTS, PLY, starter
from core.design import index
from core.dimension_inputs import declare
from core.geometry_datums import face_token, face_by_token
from core.units import UNITS
from ui.parameters import dimension_inputs
from ui.parameters.dimensions import Dimensions
from ui.editor import button, row, label
from ui.task import Task


def _faces(shape):
    for i, f in enumerate(shape.Faces, 1):
        if not isinstance(f.Surface, (Part.Plane, Part.Cylinder)):
            continue
        try:
            token = face_token(shape, "Face" + str(i))
        except ValueError:
            continue
        name = token if " " not in token else type(f.Surface).__name__ + " · Face " + str(i)
        yield token, name


def _checked(value):
    return "yes" if value else "no"


def _cell(s):
    s = str(s).replace("\t", " ").replace("\n", " ")
    return "'" + s if s.lstrip().startswith(("=", "+", "-", "@")) else s


class CompositeTask(Task):
    def __init__(self, window, kind, uid=None):
        self.schedule = kind == "ply_schedule"
        super().__init__(window, kind, uid, apply=not self.schedule)
        self.original_filter = window.filter.currentData()
        self.dims = None
        self.factor = UNITS[self.d.units][0]
        self.records = index(self.d.design[self.d.target]["features"])
        self.report = None
        self.assigned = {}
        self.ply_list = QListWidget()
        self.ply_list.setMinimumWidth(100)
        self.ply_list.setFixedHeight(146)
        self.ply_list.setAlternatingRowColors(True)
        self.ply_list.setObjectName("plies")
        if self.schedule:
            self.schedule_controls()
        else:
            self.edit_controls()
            dimension_inputs.setup(self)
        self.ply_list.currentRowChanged.connect(self.change_row)

    def schedule_controls(self):
        chosen = self.uid or self.window.selected_id()
        items = [(uid, self.records[uid]["name"]) for uid in self.d.active.laminates]
        self.field("layup", chosen, items or [("", "No laminate")], text="Laminate")
        self.form.addRow(
            label(
                "Select a row to reveal its fiber direction and the plies beneath it. Angles are relative to the rosette."
            )
        )
        self.form.addRow(self.ply_list)
        self.details = label("")
        self.form.addRow(self.details)
        self.copy_button = button("Copy schedule", self.copy_schedule)
        self.edit_button = button("Edit layup", self.edit_layup)
        self.form.addRow(row(self.copy_button, self.edit_button))
        self.field("reveal", True, text="Reveal selected ply")
        self.field("guides", True, text="Show fiber guides")
        self.ok.hide()
        self.cancel.setText("Close")

    def edit_controls(self):
        current = self.records.get(self.uid, {})
        old = {**DEFAULTS, **current.get("args", {})}
        selected = "" if self.uid else self.window.view.selected
        body, _, sub = selected.partition(":")
        bodies = []
        curves = []
        for uid, rec in self.records.items():
            if uid == self.uid:
                break
            shape = self.d.active.shapes.get(uid)
            if shape is None or uid in self.d.active.facets:
                continue
            if shape.Faces:
                bodies.append((uid, rec["name"]))
            elif shape.Edges:
                curves.append((uid, rec["name"]))
        bodies.reverse()
        body = body if body in dict(bodies) else bodies[0][0] if bodies else ""
        self.field("name", current.get("name", "Laminate " + str(1 + len(self.d.active.laminates))))
        self.field(
            "target", old["target"] or body, bodies or [("", "Choose a tool")], text="Layup tool"
        )
        self.field("face", "", [], text="Tool face")
        self.last_tool = None
        self.update_faces(old["face"] or "Top")
        self.form.addRow(button("Pick tool face", self.arm))
        self.field("profile", old["profile"], [("", "Entire face")] + curves, text="Clip to sketch")
        self.field("sector", old["sector"], text="Limit circumferential coverage")
        self.field("start_angle", old["start_angle"], text="From seam")
        self.field("sweep_angle", old["sweep_angle"], text="Coverage")
        self.field(
            "axis",
            old["axis"],
            [("", "Automatic")] + self.window.frame_options("axis", self.uid),
            text="Rosette axis",
        )
        self.field("rotation", old["rotation"], text="Rosette spin")
        self.field("reverse", old["reverse"], text="Reverse layup side")
        self.field("keep_original", old["keep_original"], text="Keep tool as output")
        self.form.addRow(
            label(
                "From tool to free side. Select a ply to edit it. End trims shorten both ends along the reference axis."
            )
        )
        self.plies = deepcopy(old.get("plies", starter()))
        self.focus = 0
        self.form.addRow(self.ply_list)
        self.add_button = button("Duplicate", self.duplicate)
        self.up = button("Up", lambda: self.shift(-1))
        self.down = button("Down", lambda: self.shift(1))
        self.delete_button = button("Remove", self.remove)
        self.form.addRow(row(self.add_button, self.up, self.down, self.delete_button))
        for key, title in (
            ("material", "Material"),
            ("thickness", "Ply gauge"),
            ("angle", "Fiber angle"),
            ("offset", "End trim"),
        ):
            self.field(key, self.plies[0].get(key, PLY[key]), text=title)
        self.field("reveal", False, text="Reveal selected ply")
        self.field("guides", True, text="Show fiber guides")
        self.field("count", old["count"], text="Repeat stack")
        self.field("mirror", old["mirror"], text="Append reversed stack")
        self.field("height", old["height"], text="Max gauge · 0 off")
        self.field("check_balance", old["check_balance"], text="Require balanced angles")
        self.field("check_symmetry", old["check_symmetry"], text="Require symmetric sequence")
        self.populate()
        self.window.set_filter("face")
        if body and selected.partition(":")[0] == body and sub.startswith("Face"):
            self.take(selected)

    def update_faces(self, default=""):
        uid = self.value("target")
        if uid == self.last_tool:
            return
        self.last_tool = uid
        shape = self.d.active.shapes.get(uid)
        box = self.fields["face"]
        box.blockSignals(True)
        box.clear()
        if shape is not None:
            for key, name in _faces(shape):
                box.addItem(name, key)
        if box.count() == 0:
            box.addItem("No suitable face", "")
        i = box.findData(default)
        if i < 0 and default == "Top":
            i = box.findData("Unique Cylinder")
        box.setCurrentIndex(max(i, 0))
        box.blockSignals(False)

    def arm(self):
        self.active = "target"
        self.window.display()
        self.window.prompt.setText("Pick a plane or cylinder on the layup tool")

    def take(self, uid):
        fid, _, sub = uid.partition(":")
        if self.schedule:
            self.set_value("layup", fid)
            return
        if self.active == "axis" and self.set_value("axis", uid):
            return
        if not sub.startswith("Face") or self.fields["target"].findData(fid) < 0:
            return
        try:
            key = face_token(self.d.active.shapes[fid], sub)
            self.set_value("target", fid)
            self.update_faces()
            if not self.set_value("face", key):
                raise ValueError("Choose a plane or cylinder")
        except ValueError as exc:
            self.invalid(exc)

    def row_text(self, i):
        p = self.plies[i]
        return f"{i + 1}   {p['material']}    {p['thickness']}    {p['angle']}°"

    def populate(self):
        box = self.ply_list
        box.blockSignals(True)
        box.clear()
        box.addItems([self.row_text(i) for i in range(len(self.plies))])
        box.setCurrentRow(self.focus)
        box.blockSignals(False)
        self.up.setEnabled(self.focus > 0)
        self.down.setEnabled(self.focus < len(self.plies) - 1)
        self.add_button.setEnabled(len(self.plies) < 64)
        self.delete_button.setEnabled(len(self.plies) > 1)

    def change_row(self, i):
        if i < 0 or self.building:
            return
        if self.schedule:
            self.show_ply()
            return
        self.building = True
        self.focus = i
        self.set_value("reveal", True)
        self.populate()
        for k in PLY:
            self.set_value(k, self.plies[i].get(k, PLY[k]))
        self.building = False
        self.input_changed()

    def input_changed(self, *_):
        if not self.building and not self.schedule:
            self.plies[self.focus] = {k: self.value(k) for k in PLY}
            self.ply_list.item(self.focus).setText(self.row_text(self.focus))
        super().input_changed()

    def remove(self):
        self.plies.pop(self.focus)
        self.change_row(min(len(self.plies) - 1, self.focus))

    def shift(self, step):
        j = self.focus + step
        self.plies[j], self.plies[self.focus] = self.plies[self.focus], self.plies[j]
        self.change_row(j)

    def duplicate(self):
        self.plies.insert(self.focus + 1, self.plies[self.focus].copy())
        self.change_row(self.focus + 1)

    def prepare(self):
        self.update_faces()
        uid = self.value("target")
        if not uid:
            raise ValueError("Select a solid or sheet for the layup")
        face = face_by_token(self.d.active.shapes[uid], self.value("face"))
        curved = isinstance(face.Surface, Part.Cylinder)
        self.show_field("profile", not curved)
        self.show_field("sector", curved)
        for key in ("start_angle", "sweep_angle"):
            self.show_field(key, curved and self.value("sector"))
        params = self.d.meta["parameters"]
        args = {k: self.value(k) for k in DEFAULTS if self.form.isRowVisible(self.fields[k])}
        args, updated, self.assigned = declare(params, self.kind, args)
        params = updated or params
        args["plies"] = []
        for ply in self.plies:
            values, updated, _ = declare(params, self.kind, ply)
            args["plies"].append(values)
            params = updated or params
        self.proposed = args
        return self.d.plan_feature(
            "laminate", self.value("name"), args, self.uid, parameters=params
        )

    def after_commit(self, uid, close):
        if not close:
            self.building = True
            self.plies = deepcopy(self.proposed["plies"])
            for k, v in self.assigned.items():
                self.set_value(k, v)
            for k, v in self.plies[self.focus].items():
                self.set_value(k, v)
            self.populate()
            self.building = False
            if self.dims:
                self.dims.locate({})
        super().after_commit(uid, close)

    def preview(self, c):
        super().preview(c)
        self.report = c.model.parts[self.d.target].laminates[c.uid]
        self.render(c.uid, self.focus)
        if not self.dims:
            self.dims = Dimensions(
                self.window.view, lambda: dimension_inputs.quantities(self), panel=self
            )
            self.dims.attach("thickness", "Ply", self.fields["thickness"])
        row = self.report["plies"][self.focus]
        self.dims.locate(
            {"thickness": (row["start"], row["end"], 32, -24)}, quantities=c.result.quantities
        )

    def invalid(self, exc):
        if self.dims:
            self.dims.locate({})
        super().invalid(exc)

    def render(self, uid, i):
        view = self.window.view
        report = self.report
        plies = report["plies"]
        reveal = self.value("reveal")
        end = i if reveal else len(plies) - 1
        entries = [item for item in self.window.scene_ids.values() if item["id"] != uid]
        for j, p in enumerate(plies[: end + 1]):
            color = (
                (0.25, 0.66, 0.68)
                if j == i
                else ((0.48, 0.57, 0.72) if j % 2 else (0.59, 0.73, 0.84))
            )
            entries.append(dict(id=f"{uid}:P{j}", shape=p["shape"], color=color, pickable=False))
        if self.value("guides"):
            guides = traces(plies[end])
            if guides is not None:
                entries.append(
                    dict(id=uid + ":Fibers", shape=guides, color=(0.95, 0.5, 0.11), pickable=False)
                )
        view.scene.set_items(entries)
        view.update()

    def status(self, c):
        r = self.report
        return (
            f"{len(r['plies'])} plies · {r['thickness'] / self.factor:.6g} {self.d.units}\n"
            f"Balanced {_checked(r['balanced'])} · Symmetric {_checked(r['symmetric'])}\n"
            f"{r['volume'] / self.factor**3:.7g} {self.d.units}³"
        )

    def refresh(self):
        if not self.schedule or self.building:
            return super().refresh()
        uid = self.value("layup")
        self.report = self.d.active.laminates.get(uid)
        self.edit_button.setEnabled(bool(self.report))
        self.copy_button.setEnabled(bool(self.report))
        if not self.report:
            self.feedback.setText("Create a laminate first")
            return
        current = self.ply_list.currentRow()
        self.ply_list.blockSignals(True)
        self.ply_list.clear()
        for p in self.report["plies"]:
            self.ply_list.addItem(
                f"{p['number']}    {p['material']}   {p['thickness'] / self.factor:.5g} {self.d.units}   {p['angle']:.5g}°"
            )
        self.ply_list.setCurrentRow(max(0, min(current, self.ply_list.count() - 1)))
        self.ply_list.blockSignals(False)
        self.show_ply()

    def show_ply(self):
        i = self.ply_list.currentRow()
        if i < 0 or not self.report:
            return
        p = self.report["plies"][i]
        f = self.factor
        units = self.d.units
        tangent = ", ".join(f"{n:.4g}" for n in p["direction"])
        self.details.setText(
            f"{self.report['kind']} · ply {i + 1} · mid-surface\n"
            f"Extent {p['length'] / f:.6g} × {p['width'] / f:.6g} {units}\n"
            f"Area {p['area'] / f**2:.6g} {units}² · stack {p['level'] / f:.6g} {units}\n"
            f"Center direction ({tangent}) · rosette {self.report['rotation']:.4g}°"
        )
        self.window.display()
        try:
            self.render(self.value("layup"), i)
            self.feedback.setText(self.status(None))
        except (RuntimeError, Part.OCCError, ValueError) as exc:
            self.invalid(exc)

    def copy_schedule(self):
        u = self.d.units
        f = self.factor
        rows = [
            f"Ply\tMaterial\tAngle (deg)\tGauge ({u})\tStack ({u})\tEnd trim ({u})\tArea ({u}²)\tLength ({u})\tWidth ({u})\tVolume ({u}³)"
        ]
        for p in self.report["plies"]:
            nums = [
                p["angle"],
                p["thickness"] / f,
                p["level"] / f,
                p["trim"] / f,
                p["area"] / f**2,
                p["length"] / f,
                p["width"] / f,
                p["shape"].Volume / f**3,
            ]
            rows.append(
                "\t".join([str(p["number"]), _cell(p["material"])] + [f"{v:.9g}" for v in nums])
            )
        QApplication.clipboard().setText("\n".join(rows))

    def edit_layup(self):
        w = self.window
        uid = self.value("layup")
        w.cancel()
        w.select(uid)
        w.command("edit")

    def dispose(self):
        if self.dims:
            self.dims.close()
        self.window.set_filter(self.original_filter)
