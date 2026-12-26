"""Framing, trimming and welding in the shared work-part task panel."""

import json
from math import cos, sin, tau
from PySide6.QtCore import QSignalBlocker
from PySide6.QtGui import QColor, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QAbstractItemView, QTableWidget, QTableWidgetItem

from core.design import index
from core.frames import add, dot, mul, sub
from core.geometry_datums import choices, edge_token, face_token
from core.units import UNITS
from structures.fields import CHOICES, DEFAULTS, SECTIONS, SIZES
from structures.commands import plan
from structures.schedule import cuts, totals
from ui.catalog import STRUCTURE_COMMANDS
from ui.editor import button, label, row
from ui.task import Task


_TEXT = {
    "section_type": "Section",
    "wall": "Wall or web",
    "flange": "Flange thickness",
    "diameter": "Diameter",
    "frame": "Reference CSYS",
    "points": "Path XYZ",
    "up": "Section up",
    "anchor": "Path at",
    "offset_x": "Width shift",
    "offset_y": "Height shift",
    "joint_gap": "Miter gap",
    "start_rotation": "Start azimuth",
    "end_rotation": "End azimuth",
    "start_angle": "Start bevel",
    "end_angle": "End bevel",
    "flip": "Keep opposite side",
    "end_plane": "Cut plane",
    "support": "Support face",
    "edge_seed": "Edge",
    "first_leg": "Wall leg",
    "second_leg": "Support leg",
    "depth_a": "First depth",
    "depth_b": "Second depth",
    "clearance": "Radial clearance",
    "face": "First face",
    "segment_length": "Bead length",
    "row_pitch": "Row pitch",
    "grade": "Grade / stock",
    "reverse": "Reverse path",
}


def _pick_buttons(panel, *items):
    return row(*(button(title, lambda key=key: panel.arm(key)) for key, title in items))


def _number(value):
    return f"{value:.7g}"


def _count(number, noun):
    return f"{number} {noun}" + ("" if number == 1 else "s")


class _SpotPreview:
    """Show buried spot footprints on top of the two opaque supports."""

    def __init__(self):
        self.rings = []

    def show(self, report):
        f = report["plane"]
        radius = report["radius"]
        offsets = [
            f.vector((radius * cos(i * tau / 40), radius * sin(i * tau / 40), 0)) for i in range(40)
        ]
        self.rings = [[add(c, d) for d in offsets] for c in report["centers"]]

    def move(self, view, pos):
        pass

    def paint(self, view):
        painter = view.p
        painter.save()
        try:
            painter.setPen(QPen(QColor("#76350d"), 1.8))
            painter.setBrush(QColor(247, 172, 57, 182))
            for ring in self.rings:
                painter.drawPolygon(QPolygonF([view.project(p) for p in ring]))
        finally:
            painter.restore()


class StructureTask(Task):
    def __init__(self, window, kind, uid=None):
        d = window.doc
        self.records = index(d.design[d.target]["features"])
        rec = self.records.get(uid)
        if not rec or rec["op"] != kind:
            uid = None
        super().__init__(window, kind, uid, apply=False)
        self.setFixedWidth(400 if kind != "cut_list" else 480)
        self.old_filter = window.filter.currentData()
        self.old_overlay = window.view.overlay
        self.spots = _SpotPreview() if kind == "spot_weld" else None
        self.armed = ""
        self.scale = UNITS[d.units][0]
        self.units = d.units
        self.staged = {}
        self.choices_cache = {}
        self.owners = {}
        self.shapes = {}
        self.selection = window.view.selected
        if kind == "cut_list":
            self._schedule()
            return
        a = {**DEFAULTS[kind], **(rec["args"] if uid else {})}
        self.initial_args = a
        self.field("name", rec["name"] if uid else STRUCTURE_COMMANDS[kind])
        solids = [("", "Select a body")]
        paths = [("", "Enter XYZ points")]
        earlier = [("", "Select a support")]
        for fid, item in self.records.items():
            if fid == uid:
                break
            if fid not in d.active.shapes or fid in d.active.facets:
                continue
            shape = d.active.shapes[fid]
            if not shape.Edges:
                continue
            self.shapes[fid] = shape
            pair = fid, item["name"]
            paths.append(pair)
            if not shape.Solids and not (kind == "frame_trim" and shape.Faces):
                continue
            if kind == "spot_weld" and (item.get("construction") or item["op"] == "linked"):
                continue
            if fid not in d.active.outputs and fid not in (
                a.get("target"),
                a.get("source"),
                a.get("other"),
            ):
                continue
            earlier.append(pair)
            if shape.Solids and (not item.get("construction") or kind == "fillet_weld"):
                solids.append(pair)
        options = {
            "source": paths if kind == "frame_member" else solids,
            "target": solids,
            "other": earlier,
            "frame": list(
                {"ABS": "Work Part origin", **dict(window.frame_options("csys", uid))}.items()
            ),
            "end_plane": window.frame_options("plane", uid),
        }
        if kind == "frame_member":
            self.form.addRow(
                label(
                    "Use a straight edge, a connected path or XYZ coordinates. Each turn cuts a pair of matching miters."
                )
            )
            fields = [
                "source",
                "edge_seed",
                "frame",
                "points",
                "closed",
                "reverse",
                "Stock",
                "section_type",
                *SIZES,
                "mark",
                "grade",
                "Placement",
                "up",
                "roll",
                "anchor",
                "offset_x",
                "offset_y",
                "End treatments",
                "joint_gap",
                "start_trim",
                "start_angle",
                "start_rotation",
                "end_trim",
                "end_angle",
                "end_rotation",
            ]
            labels = {"source": "Path source"}
            self.form.addRow(
                _pick_buttons(self, ("edge_seed", "Pick edge"), ("points", "Append XY point"))
            )
        elif kind == "frame_trim":
            self.form.addRow(
                label(
                    "Keep the side along the plane normal. Cope subtracts the actual support and optional clearance."
                )
            )
            fields = ["target", "treatment", "end_plane", "other", "support", "offset", "flip"]
            labels = {"target": "Member", "other": "Support body", "offset": "Offset / clearance"}
            self.form.addRow(
                _pick_buttons(self, ("target", "Pick member"), ("support", "Pick support"))
            )
        elif kind == "fillet_weld":
            self.form.addRow(
                label(
                    "Pick the wall edge at the joint, then the contacting support face. Complete outside circles are supported."
                )
            )
            fields = [
                "source",
                "edge_seed",
                "other",
                "support",
                "Legs and limits",
                "first_leg",
                "second_leg",
                "reverse",
                "start_gap",
                "end_gap",
                "intermittent",
                "segment_length",
                "pitch",
                "count",
            ]
            labels = {
                "source": "Wall body",
                "other": "Support body",
                "reverse": "Reverse seam",
                "count": "Beads (0 fills)",
            }
            self.form.addRow(
                _pick_buttons(self, ("edge_seed", "Pick seam"), ("support", "Pick support"))
            )
        else:
            self.form.addRow(
                label(
                    "Select opposing lap faces in the Work Part. Spots replace material in both solids. X and Y start at the projected CSYS origin."
                )
            )
            fields = [
                "target",
                "face",
                "other",
                "support",
                "Location",
                "frame",
                "angle",
                "x",
                "y",
                "Nugget",
                "diameter",
                "depth_a",
                "depth_b",
                "clearance",
                "Array",
                "count",
                "pitch",
                "rows",
                "row_pitch",
            ]
            labels = {
                "target": "First body",
                "other": "Second body",
                "support": "Second face",
                "count": "Columns",
                "angle": "Pattern rotation",
            }
            self.form.addRow(
                _pick_buttons(self, ("face", "Pick first face"), ("support", "Pick second face"))
            )
        for key in fields:
            if key not in a:
                self.form.addRow(label(key, "heading"))
                continue
            if key in ("edge_seed", "support", "face"):
                src = {"edge_seed": "source", "support": "other", "face": "target"}[key]
                options[key] = self._options(key, a[src], a[key])
                self.owners[key] = a[src]
            widget = self.field(
                key,
                a[key],
                options.get(key, CHOICES.get(key)),
                text=labels.get(key, _TEXT.get(key)),
            )
            if key == "y" and self.spots:
                self.form.addRow(_pick_buttons(self, ("spot", "Place first spot")))
            if key in ("grade", "mark"):
                widget.setToolTip("User-defined label for the cut list")
            if key.endswith("_trim"):
                widget.setToolTip("Positive shortens the member. Negative extends it.")
            if key.endswith("_angle"):
                widget.setToolTip("Signed tilt from square, less than 85 degrees")
            if key.endswith("_rotation"):
                widget.setToolTip("Direction of tilt around the member, measured from section X")
        if kind == "frame_member":
            self.form.addRow(
                label(
                    "Positive trims shorten the member. End angles are measured from square, with azimuth from the width axis."
                )
            )

    def _options(self, key, src, selected=""):
        first = (
            "Whole path"
            if key == "edge_seed" and self.kind == "frame_member"
            else "Select a face"
            if key != "edge_seed"
            else "Select a seam edge"
        )
        opts = [("", first)]
        if src in self.shapes:
            shape = self.shapes[src]
            face = key != "edge_seed"
            cache = (src, face)
            if cache not in self.choices_cache:
                # Resolving every candidate on a large imported body is expensive.
                self.choices_cache[cache] = (
                    choices(shape, face) if len(shape.Faces if face else shape.Edges) <= 80 else []
                )
            opts.extend(self.choices_cache[cache])
        if selected and not any(k == selected for k, _ in opts):
            opts.append((selected, "Picked face" if key != "edge_seed" else "Picked edge"))
        return opts

    def _sync_support(self, key, src):
        if key not in self.fields:
            return
        value = self.value(src)
        if self.owners[key] == value:
            return
        self.owners[key] = value
        box = self.fields[key]
        with QSignalBlocker(box):
            box.clear()
            for k, caption in self._options(key, value):
                box.addItem(caption, k)

    def start(self):
        if self.spots:
            self.window.view.overlay = self.spots
        if (
            self.kind != "cut_list"
            and not self.uid
            and self.selection
            and (self.selection.partition(":")[0] in self.shapes or "@" in self.selection)
        ):
            self.building = False
            self.take(self.selection)
            return
        super().start()

    def _visibility(self):
        for key, src in (("edge_seed", "source"), ("support", "other"), ("face", "target")):
            self._sync_support(key, src)
        if self.kind == "frame_member":
            manual = not self.value("source")
            self.show_field("edge_seed", not manual)
            self.show_field("points", manual)
            self.show_field("closed", manual)
            closed = manual and self.value("closed")
            for side in ("start", "end"):
                for mode in ("angle", "rotation", "trim"):
                    self.show_field(side + "_" + mode, not closed)
            self._dimensions()
        elif self.kind == "frame_trim":
            mode = self.value("treatment")
            self.show_field("end_plane", mode == "Plane")
            self.show_field("other", mode != "Plane")
            self.show_field("support", mode == "Face")
            self.show_field("flip", mode != "Cope")
        elif self.kind == "fillet_weld":
            for k in ("pitch", "count", "segment_length"):
                self.show_field(k, self.value("intermittent"))

    def _dimensions(self):
        for k in SIZES:
            self.show_field(k, k in SECTIONS[self.value("section_type")])

    def arm(self, key):
        if key == "support" and self.kind == "frame_trim" and self.value("treatment") == "Plane":
            self.set_value("treatment", "Face")
        self.armed = key
        if key == "spot":
            self.feedback.setText("Click a spot center on the projected lap plane.")
            return
        if key == "points":
            self.feedback.setText("Click in the view to add a point on the reference XY plane.")
            return
        mode = (
            "edge"
            if key == "edge_seed"
            else "body"
            if key == "target" or (self.kind == "frame_trim" and self.value("treatment") == "Cope")
            else "face"
        )
        self.window.set_filter(mode)
        self.feedback.setText(
            "Pick " + ("an " if mode == "edge" else "a ") + mode + " in the view."
        )

    def _external(self, path, fid, which, detail):
        if self.kind == "spot_weld" or which == "target":
            raise ValueError("Select a solid in the current Work Part for this operation")
        from assembly.links import link

        d = self.d
        state = d.model.parts[d.model.owners[path]]
        if state is not d.model.at(path):
            raise ValueError("Select nominal geometry for an associative support")
        if fid not in state.outputs or fid in state.facets:
            raise ValueError("Select an exact visible support")
        subname = detail if self.kind == "frame_member" and detail.startswith("Edge") else ""
        label = (d.model.label(path) + " / " + state.outputs[fid]["name"])[:76]
        c = link(d, "Frame reference · " + label, path, fid, subname=subname, construction=True)
        rec = index(json.loads(c.design)[d.target]["features"])[c.uid]
        rec["hidden"] = True
        self.staged[c.uid] = rec
        self.shapes[c.uid] = c.model.parts[d.target].shapes[c.uid]
        self.fields[which].addItem(label, c.uid)
        return c.uid, "" if subname else detail

    def accepts_pick(self, uid):
        # During an edit the result can cover its own support, particularly
        # the opposite side of an assembly weld. It can never parent itself.
        owner = uid.partition(":")[0]
        return not self.uid or owner.rsplit("@", 1)[-1] != self.uid

    def take(self, uid):
        if self.kind == "cut_list":
            return
        ref, _, detail = uid.partition(":")
        which = self.armed or self.active
        is_face = detail.startswith("Face")
        if self.kind == "frame_member":
            key = "source"
        elif self.kind == "fillet_weld":
            key = "other" if is_face or (not detail and which in ("other", "support")) else "source"
        elif self.kind == "frame_trim":
            key = "other" if is_face or which in ("other", "support") else "target"
        else:
            key = (
                "other"
                if which in ("support", "other")
                or (which not in ("face", "target") and self.value("target"))
                else "target"
            )
        self.building = True
        try:
            if "@" in ref:
                path, _, fid = ref.partition("@")
                ref, detail = self._external(path, fid, key, detail)
            if ref not in self.shapes:
                if "end_plane" in self.fields and self.set_value("end_plane", ref):
                    self.set_value("treatment", "Plane")
                else:
                    raise ValueError("Pick an earlier feature in the view")
            else:
                if not self.set_value(key, ref):
                    raise ValueError("Choose an eligible solid for this support")
                if (
                    key == "other"
                    and self.kind == "frame_trim"
                    and self.value("treatment") == "Plane"
                ):
                    self.set_value("treatment", "Face" if is_face else "Cope")
                field = {"source": "edge_seed", "target": "face", "other": "support"}[key]
                if field in self.fields:
                    self._sync_support(field, key)
                    shape = self.shapes[ref]
                    if detail.startswith("Edge") and field == "edge_seed":
                        token = edge_token(shape, detail)
                    elif is_face and field != "edge_seed":
                        token = face_token(shape, detail)
                    else:
                        token = ""
                    if not self.set_value(field, token):
                        self.fields[field].addItem(detail, token)
                        self.set_value(field, token)
            self.window.set_filter(self.old_filter)
            self.armed = ""
        except (KeyError, RuntimeError, ValueError, IndexError) as exc:
            self.invalid(exc)
            return
        finally:
            self.building = False
        self.refresh()

    def place_from_view(self, pos):
        if self.armed not in ("points", "spot"):
            return False
        v = self.window.view
        f = self.d.active.frames[self.value("frame")]
        if self.armed == "spot":
            from structures.geometry import support_plane
            from structures.welds import spot_frame

            try:
                face = support_plane(self.shapes[self.value("other")], self.value("support"))
                f = spot_frame(f, face)
            except (KeyError, ValueError, RuntimeError):
                self.armed = ""
                self.feedback.setText(
                    "Choose the second planar support face before placing a spot."
                )
                return True
        u = (pos.x() - v.width() / 2 - v.pan.x()) / v.scale
        w = (v.height() / 2 + v.pan.y() - pos.y()) / v.scale
        p = add(v.focus, v.camera.vector((u, w, 0)))
        ray = sub(p, add(v.focus, mul(v.camera.z, v.eye_distance))) if v.perspective else v.camera.z
        den = dot(f.z, ray)
        if abs(den) < 1e-8:
            self.feedback.setText("Rotate the view to see the placement plane.")
            return True
        xy = f.local_point(add(p, mul(ray, dot(f.z, sub(f.o, p)) / den)))
        self.armed = ""
        if self.spots:
            with QSignalBlocker(self.fields["x"]), QSignalBlocker(self.fields["y"]):
                self.set_value("x", f"{xy[0]:.10g} mm")
                self.set_value("y", f"{xy[1]:.10g} mm")
            self.refresh()
            return True
        self.set_value("source", "")
        self.set_value(
            "points", self.value("points") + [[f"{xy[0]:.10g} mm", f"{xy[1]:.10g} mm", 0]]
        )
        return True

    def dispose(self):
        if self.spots and self.window.view.overlay is self.spots:
            self.window.view.overlay = self.old_overlay
        self.window.set_filter(self.old_filter)

    def prepare(self):
        if self.kind == "cut_list":
            return self._edit_cuts()
        self._visibility()
        a = self.inputs()
        name = a.pop("name")
        if self.kind == "frame_trim":
            if a["treatment"] == "Plane":
                a["other"] = ""
            else:
                a["end_plane"] = ""
            if a["treatment"] != "Face":
                a["support"] = ""
        if self.kind == "frame_member" and not a["source"] and a["closed"]:
            for side in ("start", "end"):
                a[side + "_trim"] = a[side + "_angle"] = 0
        return plan(self.d, self.kind, name, a, self.uid, self.staged)

    def status(self, c):
        if self.kind == "cut_list":
            return self._list_summary()
        report = c.model.parts[self.d.target].structures[c.uid]

        def length(number):
            return _number(number / self.scale) + " " + self.units

        if report["kind"] == "member":
            rows = report["rows"]
            return f"{_count(len(rows), 'cut')}  ·  {length(sum(r['length'] for r in rows))} total stock"
        if report["kind"] == "trim":
            return f"{report['treatment']}  ·  {_number(report['removed'] / self.scale**3)} {self.units}³ removed"
        if report["kind"] == "fillet":
            return f"{_count(report['count'], 'bead')}  ·  {length(report['length'])} of {length(report['seam'])}"
        return f"{_count(report['count'], 'spot')}  ·  {_number(report['volume'] / self.scale**3)} {self.units}³ replaced"

    def preview(self, c):
        if self.kind == "cut_list":
            self._show_cuts(c.model)
        if self.spots:
            self.spots.show(c.model.parts[self.d.target].structures[c.uid])
        super().preview(c)

    def invalid(self, exc):
        if self.spots:
            self.spots.rings.clear()
        if self.kind == "cut_list":
            self.copy_button.setEnabled(False)
        super().invalid(exc)

    def _schedule(self):
        self.root = self.window.display_root
        self.selected_stock = None
        self.edits = {}
        self.names = {r["id"]: r["name"] for p in self.d.design.values() for r in p["features"]}
        self.form.addRow(
            label(
                "Select a Work Part row to edit the entire stock feature. Length is the finished axial span. Quantities include repeated occurrences."
            )
        )
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["Member", "Cut", "Qty", "Span", "Section", "Grade"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        self.table.setMinimumWidth(150)
        self.table.setFixedHeight(200)
        self.form.addRow(self.table)
        self.copy_button = button("Copy cut list", self.copy_cuts)
        self.form.addRow(self.copy_button)
        self.details = label("")
        self.form.addRow(self.details)
        a = DEFAULTS["frame_member"]
        self.open_fields = ("start_trim", "end_trim", "start_angle", "end_angle")
        self.stock_fields = ("mark", "grade", "section_type", *SIZES, "roll", *self.open_fields)
        for key in self.stock_fields:
            self.field(key, a[key], CHOICES.get(key), text=_TEXT.get(key))
        self.ok.setText("Save edits")
        self.cancel.setText("Close")
        self._show_cuts(self.d.model)
        self.table.currentCellChanged.connect(self._choose_stock)
        self._choose_stock(0 if self.cuts else -1)

    def _show_cuts(self, model):
        self.cuts = cuts(model, self.root)
        self.copy_button.setEnabled(bool(self.cuts))
        table = self.table
        with QSignalBlocker(table):
            table.setRowCount(len(self.cuts))
            for i, r in enumerate(self.cuts):
                values = self._cut_text(r)
                for j, value in enumerate(values):
                    cell = QTableWidgetItem(value)
                    cell.setToolTip(
                        self.names[r["uid"]]
                        + "  ·  "
                        + self._ends(r)
                        + "\n"
                        + "\n".join(model.label(p) for p in r["paths"][:8])
                    )
                    table.setItem(i, j, cell)
            table.resizeColumnsToContents()
            if table.currentRow() < 0 and self.cuts:
                table.selectRow(0)
        if self.cuts:
            self._stock_details(self.cuts[max(table.currentRow(), 0)])

    def _ends(self, r):
        ends = f"{_number(r['start'])}° / {_number(r['end'])}°"
        return "Stock ends " + ends + "   " + ", ".join(r["treatments"])

    def _cut_text(self, r):
        size = " × ".join(_number(v / self.scale) for v in r["sizes"].values())
        return [
            r["mark"] or self.names[r["uid"]],
            str(r["segment"]),
            str(r["quantity"]),
            _number(r["length"] / self.scale),
            r["section"] + " " + size,
            r["grade"],
        ]

    def _stock_details(self, r):
        text = self.names[r["uid"]] + "  ·  " + self._ends(r)
        if r["owner"] != self.d.target:
            text += "\nMake this component the Work Part to edit its stock."
        self.details.setText(text)

    def _choose_stock(self, i, *_):
        was_building = self.building
        self.building = True
        try:
            self.selected_stock = None
            if 0 <= i < len(self.cuts):
                r = self.cuts[i]
                self._stock_details(r)
                if r["owner"] == self.d.target:
                    fid = self.selected_stock = r["uid"]
                    a = {
                        **DEFAULTS["frame_member"],
                        **self.records[fid]["args"],
                        **self.edits.get(fid, {}),
                    }
                    for key in self.stock_fields:
                        self.initial[key] = a[key]
                        self.set_value(key, a[key])
            for key in self.stock_fields:
                self.show_field(key, self.selected_stock is not None)
            if self.selected_stock:
                self._dimensions()
                for key in self.open_fields:
                    self.show_field(
                        key, not self.d.active.structures[self.selected_stock]["closed"]
                    )
        finally:
            self.building = was_building

    def input_changed(self, *args):
        if not self.building and self.kind == "cut_list" and self.selected_stock:
            self._dimensions()
            fid = self.selected_stock
            original = {**DEFAULTS["frame_member"], **self.records[fid]["args"]}
            diff = {
                k: self.value(k)
                for k in self.stock_fields
                if str(self.value(k)) != str(original[k])
            }
            if diff:
                self.edits[fid] = diff
            else:
                self.edits.pop(fid, None)
        super().input_changed(*args)

    def _list_summary(self):
        if not self.cuts:
            return "No active frame stock under the displayed part."
        groups = totals(self.cuts)
        qty = sum(r["quantity"] for r in self.cuts)
        return f"{_count(qty, 'piece')}  ·  {_count(len(groups), 'stock size')}  ·  {_number(sum(groups.values()) / self.scale)} {self.units} total"

    def refresh(self):
        if self.kind == "cut_list" and not self.edits and not self.building:
            self.change = None
            self.ok.setEnabled(False)
            self.apply.setEnabled(False)
            self._show_cuts(self.d.model)
            self.feedback.setText(self._list_summary())
            self.feedback.setStyleSheet("")
            self.window.display()
            return
        super().refresh()

    def _edit_cuts(self):
        design = self.d.design
        records = index(design[self.d.target]["features"])
        for key, edits in self.edits.items():
            records[key]["args"].update(edits)
        return self.d.plan_design(design, next(iter(self.edits)))

    def copy_cuts(self):
        def clean(value):
            text = value.replace("\t", " ").replace("\n", " ")
            return "'" + text if text.lstrip().startswith(("=", "@", "+", "-")) else text

        text = [
            f"Member\tCut\tQuantity\tSpan ({self.units})\tSection ({self.units})\tGrade\tEnds\tFeature\tOccurrences"
        ]
        for r in self.cuts:
            cells = self._cut_text(r) + [
                self._ends(r),
                self.names[r["uid"]],
                " | ".join(self.d.model.label(p) for p in r["paths"]),
            ]
            text.append("\t".join(map(clean, cells)))
        QApplication.clipboard().setText("\n".join(text))
