"""Route creation, editing and reporting in the shared modeling session."""

from dataclasses import replace

from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import (
    QFileDialog,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QAbstractItemView,
)

from core.design import index
from core.features import reference_type
from core.frames import ABS, add, dot, mul, sub
from core.topology import axis_reference, kind_of
from core.units import UNITS
from routing import commands, report
from routing.geometry import example, STOCK, solve
from routing.kernel import cut_layout
from ui.editor import button, label, row, combo
from ui.task import Task
from ui.view import View


class _Markers:
    def __init__(self):
        self.points = []

    def move(self, view, pos):
        pass

    def paint(self, view):
        p = view.p
        p.save()
        try:
            for name, point in self.points:
                pos = view.project(point)
                color = "#006961" if name == "Start" else "#a44308" if name == "End" else "#33597d"
                p.setPen(QPen(QColor("white"), 1.5))
                p.setBrush(QColor(color))
                p.drawEllipse(pos, 4, 4)
                view.tag(pos, name, color)
        finally:
            p.restore()


def _table(columns, editable=False):
    table = QTableWidget(0, len(columns))
    table.setHorizontalHeaderLabels(columns)
    table.setAlternatingRowColors(True)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(QAbstractItemView.SingleSelection)
    table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
    table.setMinimumHeight(132 if editable else 220)
    if not editable:
        table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    return table


def _ports(doc, edit):
    graph = doc.design
    names = {key: rec["name"] for key, rec in doc.nodes.items()}
    names.update({r["id"]: r["name"] for p in graph.values() for r in p["features"]})
    allowed = set(names)
    if edit:
        items = graph[doc.target]["features"]
        allowed.difference_update(r["id"] for r in items[items.index(index(items)[edit]) :])
    out = {}
    for path, owner in doc.model.owners.items():
        if owner == doc.target and path != doc.work:
            continue
        part = doc.model.parts[owner]
        nodes = {**doc.nodes, **part.geometry_datums}
        for key in part.frames:
            parent, _, suffix = key.partition(".")
            if parent != "ABS" and parent not in allowed:
                continue
            if key.startswith("ABS.") or suffix.startswith(("Axis ", "Plane ")):
                continue
            kind = reference_type(nodes, key) or kind_of(key)
            if kind not in ("csys", "axis", "point"):
                continue
            name = (
                "Origin"
                if key == "ABS"
                else names.get(parent, key) + (" · " + suffix if suffix else "")
            )
            if path != doc.work:
                name = doc.model.label(path) + " / " + name
            out[commands.external(doc, path, key)] = name
    return out


class RouteTask(Task):
    def __init__(self, w, kind, uid=None):
        d = w.doc
        self.reporting = kind == "route_report"
        selected = index(d.design[d.target]["features"]).get(uid)
        if not selected or selected["op"] != kind:
            uid = None
        super().__init__(w, kind, uid, apply=False)
        self.setFixedWidth(410)
        self.scale = UNITS[d.units][0]
        self.markers = _Markers()
        self.original_overlay = w.view.overlay
        self.old_filter = w.filter.currentData()
        self.armed = ""
        if self.reporting:
            self._report()
            return
        a = commands.edit_args(d, selected) if uid else example(kind)
        self.field(
            "name", selected["name"] if uid else "Tube run" if kind == "tube_route" else "Harness"
        )
        self.field("stock", a["stock"], ["Custom", *STOCK[kind]], text="Stock size")
        self.form.addRow(
            label("Example sizes. Bend limits and fitting dimensions are user inputs.")
        )
        tube = kind == "tube_route"
        self.sizes = {"diameter": "Outside Ø" if tube else "Wire Ø"}
        self.sizes.update(
            {"wall": "Wall"}
            if tube
            else {"conductors": "Wires", "spacing": "Wire gap", "jacket": "Jacket wall"}
        )
        for k, text in self.sizes.items():
            self.field(k, a[k], text=text)
        if not tube:
            self.field("clocking", a["clocking"], text="Bundle angle").setToolTip(
                "Rotate the first wire around the run tangent at the start port."
            )
            self.field("reserve", a["reserve"], text="Extra per cut").setToolTip(
                "Length added to each wire cut, in addition to the installed path"
            )
        self.field("radius", a["radius"], text="Bend radius")
        self.field("minimum", a["minimum"], text="Minimum radius").setToolTip(
            "Checked at each tube or conductor centerline"
        )
        self.form.addRow(label("Ports and path", "heading"))
        frames = {"ABS": "Work Part origin"}
        frames.update(w.frame_options("csys", uid))
        self.field("frame", a["frame"], list(frames.items()), text="XYZ frame")
        self.ports = _ports(d, uid)
        choices = [("", "XYZ coordinates"), *self.ports.items()]
        for key in ("start", "end"):
            field = key + "_ref"
            ref = a[field]
            if ref and ref not in self.ports:
                choices.append((ref, ref))
            self.field(field, ref, choices, text=key.title() + " port")
            self.field(key, a[key], text=key.title() + " XYZ")
        self.form.addRow(
            row(
                button("Pick start", lambda: self.arm("start_ref")),
                button("Pick end", lambda: self.arm("end_ref")),
                button("Face axis", lambda: w.set_filter("face")),
            )
        )
        self.form.addRow(
            label(
                "Pick a datum, component origin or cylindrical axis. Leads locate corners along port Z. Bends trim both adjacent straights."
            )
        )
        for side, key in (("start", "lead_in"), ("end", "lead_out")):
            self.field(key, a[key], text=side.title() + " lead")
            self.field("flip_" + side, a["flip_" + side], text="Reverse " + side + " lead")
        self.form.addRow(label("Intermediate corners", "heading"))
        self.form.addRow(
            label("Leave R empty for the run radius. XY pick uses the selected frame at Z = 0.")
        )
        self.table = _table(["Point", "X", "Y", "Z", "R"], True)
        self.form.addRow(self.table)
        self.table.itemChanged.connect(self.input_changed)
        self._rows(list(zip(a["via"], a["radii"] or [""] * len(a["via"]))))
        self.form.addRow(
            row(
                button("Add XYZ", lambda: self.add_point([0, 0, 0])),
                button("XY pick", lambda: self.arm("plane")),
                button("Pick point", lambda: self.arm("via")),
            )
        )
        self.form.addRow(
            row(
                button("Up", lambda: self.shift(-1)),
                button("Down", lambda: self.shift(1)),
                button("Remove", self.remove_point),
                button("Clear", lambda: self._rows([])),
            )
        )
        fittings = ["None", "Sleeve", "Flange" if tube else "Boot"]
        self.field("start_fitting", a["start_fitting"], fittings, text="Start fitting")
        self.field("end_fitting", a["end_fitting"], fittings, text="End fitting")
        self.field("fitting_length", a["fitting_length"], text="Fitting length")
        self.field("fitting_diameter", a["fitting_diameter"], text="Fitting Ø").setToolTip(
            "Zero uses 1.7 times the stock diameter. A flange has four equally spaced holes."
        )

    def start(self):
        if not self.reporting:
            self.window.view.overlay = self.markers
        super().start()

    def arm(self, key):
        self.armed = key
        if key == "plane":
            self.feedback.setText("Click in the view to add a corner in local XY.")
        else:
            self.feedback.setText("Pick a datum, a component or a cylindrical face.")

    def place_from_view(self, pos):
        if self.armed != "plane":
            return False
        v = self.window.view
        frame = self.d.active.frames[self.value("frame")]
        x = (pos.x() - v.width() / 2 - v.pan.x()) / v.scale
        y = (v.height() / 2 + v.pan.y() - pos.y()) / v.scale
        p = add(v.focus, v.camera.vector((x, y, 0)))
        ray = sub(p, add(v.focus, mul(v.camera.z, v.eye_distance))) if v.perspective else v.camera.z
        den = dot(frame.z, ray)
        if abs(den) < 1e-8:
            self.feedback.setText("Rotate the view to see the route XY plane.")
            return True
        point = frame.local_point(add(p, mul(ray, dot(frame.z, sub(frame.o, p)) / den)))
        self.armed = ""
        self.add_point([f"{point[0]:.10g} mm", f"{point[1]:.10g} mm", 0])
        return True

    def take(self, uid):
        if self.reporting:
            return
        ref, _, detail = uid.partition(":")
        path, sep, key = ref.partition("@")
        if not sep and ref in self.d.model.owners:
            path, key = ref, "ABS"
        elif not sep:
            path, key = self.d.work, ref
        if path not in self.d.model.owners:
            return
        try:
            state = self.d.model.parts[self.d.model.owners[path]]
            if detail.startswith("Face") and key in state.shapes:
                key = axis_reference(state, key, state.shapes[key].getElement(detail))
            if key not in state.frames:
                if path == self.d.work:
                    return
                key = "ABS"
            key = commands.external(self.d, path, key)
            which = self.armed or self.active
            if which == "via":
                self.armed = ""
                self.add_point(key)
            elif which in ("start_ref", "end_ref"):
                self.armed = ""
                box = self.fields[which]
                if box.findData(key) < 0:
                    box.addItem(self.d.model.label(path) + " · Picked axis", key)
                self.set_value(which, key)
        except (ValueError, RuntimeError) as exc:
            self.feedback.setText(str(exc))

    def rows_data(self):
        rows = []
        for i in range(self.table.rowCount()):
            key = self.table.item(i, 0).data(Qt.UserRole)
            xyz = [self.table.item(i, col).text().strip() for col in (1, 2, 3)]
            rows.append((key or xyz, self.table.item(i, 4).text().strip()))
        return rows

    def _rows(self, rows, select=None):
        with QSignalBlocker(self.table):
            self.table.setRowCount(0)
            self.table.setRowCount(len(rows))
            for i, (point, radius) in enumerate(rows):
                ref = point if isinstance(point, str) else ""
                xyz = ["—"] * 3 if ref else point
                for col, value in enumerate([self.ports.get(ref, ref or "XYZ"), *xyz, radius]):
                    item = QTableWidgetItem(str(value))
                    if col == 0:
                        item.setData(Qt.UserRole, ref)
                        item.setToolTip(str(value))
                    if col == 0 or ref and col < 4:
                        item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                    self.table.setItem(i, col, item)
            if select is not None and rows:
                self.table.setCurrentCell(min(select, len(rows) - 1), 1)
        self.input_changed()

    def add_point(self, point):
        rows = self.rows_data()
        i = self.table.currentRow() + 1 or len(rows)
        rows.insert(i, (point, ""))
        self._rows(rows, i)

    def shift(self, delta):
        rows = self.rows_data()
        i = self.table.currentRow()
        j = i + delta
        if i >= 0 and 0 <= j < len(rows):
            rows[i], rows[j] = rows[j], rows[i]
            self._rows(rows, j)

    def remove_point(self):
        i = self.table.currentRow()
        if i >= 0:
            rows = self.rows_data()
            rows.pop(i)
            self._rows(rows, i)

    def prepare(self):
        stock = self.value("stock")
        for key in self.sizes:
            field = self.fields[key]
            if stock != "Custom":
                with QSignalBlocker(field):
                    self.set_value(key, STOCK[self.kind][stock][key])
            field.setEnabled(stock == "Custom")
        for key in ("start", "end"):
            self.show_field(key, not self.value(key + "_ref"))
        for key in ("fitting_length", "fitting_diameter"):
            self.show_field(
                key, any(self.value(k + "_fitting") != "None" for k in ("start", "end"))
            )
        args = self.inputs()
        name = args.pop("name")
        rows = self.rows_data()
        args["via"] = [p for p, _ in rows]
        args["radii"] = [r for _, r in rows]
        return commands.plan(self.d, self.kind, name, args, self.uid)

    def preview(self, c):
        import json

        args = index(json.loads(c.design)[self.d.target]["features"])[c.uid]["args"]
        frames = c.model.parts[self.d.target].frames
        self.run = r = solve(self.kind, args, c.result.quantities, frames)
        points = [("Start", r.path[0].start), ("End", r.path[-1].end)]
        for i, point in enumerate(args["via"], 1):
            p = (
                frames[point].o
                if isinstance(point, str)
                else r.frame.point(tuple(c.result.quantities.read(n, "length") for n in point))
            )
            points.append((str(i), p))
        self.markers.points = points
        super().preview(c)

    def status(self, c):
        r = self.run
        text = f"{r.length / self.scale:.6g} {self.d.units} centerline · {len(r.bends)} bends"
        if r.tightest is not None:
            text += f" · tightest R {r.tightest / self.scale:.5g}"
        if self.kind == "harness_route":
            text += (
                f"\n{len(r.lanes)} wires · total cut {sum(r.cuts) / self.scale:.6g} {self.d.units}"
            )
        return text

    def invalid(self, exc):
        self.markers.points = []
        super().invalid(exc)

    def _report(self):
        self.ok.hide()
        self.cancel.setText("Close")
        self.target.setText("Displayed assembly · active route features · mm")
        self.runs = list(report.collect(self.d))
        self.choice = combo([(i, r.label + " · " + r.name) for i, r in enumerate(self.runs)])
        self.form.addRow("Run", self.choice)
        self.ports_note = label("")
        self.form.addRow(self.ports_note)
        self.table = _table(["Item", "Length", "OD or R", "Bore or turn"])
        self.form.addRow(self.table)
        self.field("layout", False, text="Show straight cut stock")
        self.cut_view = View()
        self.cut_view.flags.update({k: False for k in self.cut_view.flags})
        self.cut_view.result = replace(self.d.result, frames={})
        self.cut_view.setMinimumHeight(180)
        self.form.addRow(self.cut_view)
        self.export = button("Export all runs to CSV…", self.export_report)
        self.form.addRow(self.export)
        self.form.addRow(
            label(
                "Wire cuts include reserve. Straight layouts exclude end fittings. CSV includes bend stations and signed roll angles."
            )
        )
        self.choice.currentIndexChanged.connect(self.input_changed)

    def refresh(self):
        if self.building:
            return
        if not self.reporting:
            return super().refresh()
        self.export.setEnabled(bool(self.runs))
        show = bool(self.runs and self.value("layout"))
        self.form.setRowVisible(self.cut_view, show)
        self.cut_view.scene.set_items([])
        if not self.runs:
            self.feedback.setText("The displayed assembly has no active tube or harness routes.")
            return
        entry = self.runs[self.choice.currentIndex()]
        r = entry.route
        self.ports_note.setText(
            entry.start + " → " + entry.end + f"\n{r.stock} · overall Ø {r.outside:.5g} mm"
        )
        rows = [(name, length, od, bore) for name, od, bore, length in report.parts(r)]
        rows.extend(
            (name, length, radius, f"{angle:.4g}°" if angle else "")
            for name, start, length, radius, angle, roll in report.bends(r)
        )
        self.table.setRowCount(len(rows))
        for i, values in enumerate(rows):
            for col, value in enumerate(values):
                text = "" if value is None else value if isinstance(value, str) else f"{value:.6g}"
                self.table.setItem(i, col, QTableWidgetItem(text))
        if show:
            entries = [
                dict(
                    id=f"Cut{i}",
                    shape=s,
                    frame=ABS,
                    color=(0.15, 0.56, 0.65),
                    preview=False,
                    context=False,
                )
                for i, s in enumerate(cut_layout(r))
            ]
            self.cut_view.scene.set_items(entries)
            self.cut_view.orient(r.frame)
        self.feedback.setText(
            f"{len(self.runs)} runs · selected path {r.length:.6g} mm · {len(r.bends)} bends"
        )

    def export_report(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export route schedule", "Routes.csv", "CSV (*.csv)"
        )
        if path:
            try:
                target = report.export_csv(self.runs, path)
                self.feedback.setText(f"Exported {len(self.runs)} routes to {target.name}")
            except (ValueError, OSError) as exc:
                self.feedback.setText(str(exc))

    def dispose(self):
        if self.reporting:
            self.cut_view.scene.close()
        elif self.window.view.overlay is self.markers:
            self.window.view.overlay = self.original_overlay
        if self.window.filter.currentData() != self.old_filter:
            self.window.set_filter(self.old_filter)
