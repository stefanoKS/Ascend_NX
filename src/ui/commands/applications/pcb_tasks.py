"""Board envelopes, holes and height restrictions in the common Work Part task."""

from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import QSignalBlocker, Signal, Qt, QPointF
from PySide6.QtGui import QPolygonF
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QLineEdit,
    QTabWidget,
    QWidget,
    QGridLayout,
    QTreeWidget,
    QTreeWidgetItem,
    QFileDialog,
    QMessageBox,
)

from core.design import index
from core.dimension_inputs import assign
from core.frames import add, dot, mul, sub
from core.units import UNITS
from pcb import idf, review
from pcb.fields import DEFAULTS, LENGTHS, LIMITS, OWNERS, ROWS

from ui.parameters.dimensions import Dimensions
from ui.parameters.dimension_inputs import attach, quantities
from ui.editor import button, label, row, combo
from ui.parameters.linked_values import LinkedValues
from ui.task import Task


def kind(key):
    if key in LENGTHS:
        return "length"
    if key == "angle":
        return "angle"


class BoardGuides:
    """Screen overlays for nonphysical limits and selectable designator markers."""

    def __init__(self, panel):
        self.panel = panel
        self.limits = []
        self.hits = []
        self.cursor = None

    def cache(self, lines):
        self.limits = []
        if lines:
            for w in lines.Wires:
                if len(w.Edges) <= 512:
                    self.limits.append([tuple(pt) for pt in w.discretize(Deflection=0.08)])

    def move(self, view, pos):
        if self.panel.picking in ROWS:
            self.cursor = pos
            view.update()

    def pick(self, pos):
        hits = [hit for hit in self.hits if hit[0].contains(pos)]
        if len(hits) != 1:
            return False
        _, role, i = hits[0]
        entries = self.panel.fields[role]
        self.panel.tabs.setCurrentWidget(entries)
        entries.menu.setCurrentIndex(i)
        self.panel.scroll.ensureWidgetVisible(entries.menu)
        return True

    def paint(self, view):
        self.hits = []
        panel = self.panel
        if not panel.report or panel.picking == "plane":
            return
        p = view.p
        p.save()
        try:
            if panel.show_guides.isChecked():
                self.paint_marks(view)
            if panel.picking in ROWS and self.cursor is not None:
                view.pen("#144865", 2)
                for delta in (QPointF(10, 0), QPointF(0, 10)):
                    p.drawLine(self.cursor - delta, self.cursor + delta)
        finally:
            p.restore()

    def paint_marks(self, view):
        panel = self.panel
        active = panel.tabs.currentWidget()
        top = dot(view.camera.z, panel.frame.z) >= 0
        data = panel.report["layout"]
        view.pen("#bc4c19", 2, True)
        for points in self.limits:
            view.p.drawPolyline(QPolygonF([view.project(pt) for pt in points]))
        for role in ("components", "holes"):
            for i, entry in enumerate(data[role]):
                current = active.role == role and active.menu.currentIndex() == i
                if role == "components":
                    sign = entry["side"] == "TOP"
                    if not current and (sign != top or len(data[role]) > 80):
                        continue
                    z = entry["height"] + entry["offset"]
                    z = panel.gauge + z if sign else -z
                    text = entry["ref"]
                else:
                    if not current:
                        continue
                    z = panel.gauge if top else 0
                    text = f"Hole {i + 1}"
                anchor = view.project(panel.frame.point((entry["x"], entry["y"], z)))
                color = "#944114" if current else "#144865"
                view.pen(color, 2)
                view.p.drawEllipse(anchor, 3.5, 3.5)
                n = len(view.tags)
                view.tag(anchor, text[:20], color)
                if len(view.tags) > n:
                    self.hits.append((view.tags[-1], role, i))


class Entries(QWidget):
    changed = Signal()

    def __init__(self, panel, role, records):
        super().__init__()
        self.panel = panel
        self.role = role
        self.items = []
        self.fields = {}
        self.titles = {}
        grid = QGridLayout(self)
        grid.setContentsMargins(5, 5, 5, 6)
        grid.setSpacing(5)
        self.menu = combo([])
        self.menu.currentIndexChanged.connect(self.select)
        self.plus = button("Add", self.create)
        self.remove = button("Remove", self.delete)
        self.move = button("Place in view", lambda: panel.arm(role))
        grid.addWidget(row(self.menu, self.plus, self.remove), 0, 0, 1, 4)
        choices = {
            "plating": ["NPTH", "PTH"],
            "owner": OWNERS,
            "side": ["TOP", "BOTTOM"] + (["BOTH"] if role == "keepouts" else []),
            "status": ["PLACED", "MCAD", "ECAD"],
        }
        for i, key in enumerate(ROWS[role]):
            box = combo([(s, s) for s in choices[key]]) if key in choices else QLineEdit()
            if key in ("owner", "status"):
                box.model().item(box.findData("ECAD")).setEnabled(False)
            box.setMinimumWidth(40)
            box.setObjectName("pcb_" + role + "_" + key)
            self.fields[key] = box
            self.titles[key] = label(
                {
                    "ref": "Ref",
                    "part": "Part no.",
                    "length": "Size X",
                    "width": "Size Y",
                    "angle": "Turn °",
                    "offset": "Stand-off",
                    "height": "Limit" if role == "keepouts" else "Height",
                }.get(key, key.capitalize())
            )
            grid.addWidget(self.titles[key], 1 + i // 2, 2 * (i % 2))
            grid.addWidget(box, 1 + i // 2, 2 * (i % 2) + 1)
            if isinstance(box, QComboBox):
                box.currentIndexChanged.connect(self.record)
            else:
                attach(box, kind(key), lambda: quantities(panel), panel.linked_values)
                box.textChanged.connect(self.record)
                box.returnPressed.connect(panel.window.confirm)
        grid.addWidget(self.move, 2 + len(self.fields) // 2, 0, 1, 4)
        self.set_value(records)

    def value(self):
        return deepcopy(self.items)

    def set_value(self, items, at=0):
        if (
            not isinstance(items, list)
            or len(items) > LIMITS[self.role]
            or not all(isinstance(e, dict) for e in items)
        ):
            return False
        self.items = []
        for entry in items:
            values = {**ROWS[self.role], **deepcopy(entry)}
            if values.get("outline"):
                values.pop("length", None)
                values.pop("width", None)
            self.items.append(values)
        with QSignalBlocker(self.menu):
            self.menu.clear()
            for i in range(len(items)):
                self.menu.addItem(self.title(i))
            self.menu.setCurrentIndex(min(len(items) - 1, at))
        self.select()
        self.changed.emit()
        return True

    def title(self, i):
        data = self.items[i]
        text = (
            data.get("ref")
            if self.role == "components"
            else data.get("side")
            if self.role == "keepouts"
            else data.get("plating")
        )
        return f"{i + 1} · {text or 'New'}"

    def current(self):
        i = self.menu.currentIndex()
        return self.items[i] if i >= 0 else None

    def select(self, *_):
        data = self.current()
        locked = bool(data and data.get("owner", data.get("status")) == "ECAD")
        self.remove.setEnabled(data is not None and not locked)
        self.move.setEnabled(data is not None and not locked)
        self.plus.setEnabled(len(self.items) < LIMITS[self.role])
        self.menu.setEnabled(data is not None)
        for key, box in self.fields.items():
            visible = data is not None and not (data.get("outline") and key in ("length", "width"))
            box.setVisible(visible)
            box.setEnabled(not locked)
            self.titles[key].setVisible(visible)
            if data is None:
                continue
            val = data.get(key, ROWS[self.role][key])
            with QSignalBlocker(box):
                if isinstance(box, QComboBox):
                    box.setCurrentIndex(box.findData(val))
                else:
                    box.setText(str(val))
            if key in ("x", "y") and hasattr(self.panel, "dimensions"):
                edit = self.panel.dimensions.boxes[self.role + "_" + key][1]
                with QSignalBlocker(edit):
                    edit.setText(str(val))
        if not self.panel.building:
            self.panel.size_tab()
            self.panel.locate()
            self.panel.window.view.update()

    def record(self, *_):
        data = self.current()
        if data is None:
            return
        for key, box in self.fields.items():
            if key in ("length", "width") and data.get("outline"):
                continue
            data[key] = box.currentData() if isinstance(box, QComboBox) else box.text().strip()
        i = self.menu.currentIndex()
        self.menu.setItemText(i, self.title(i))
        self.changed.emit()

    def create(self):
        data = ROWS[self.role].copy()
        n = len(self.items)
        if self.role == "components":
            names = {row.get("ref", "").upper() for row in self.items}
            data["ref"] = next(f"U{i}" for i in range(1, n + 2) if f"U{i}" not in names)
            data["x"] = f"{12 + 16 * (n % 4)} mm"
            data["y"] = f"{12 + 12 * (n // 4)} mm"
        elif self.role == "holes":
            data["x"] = f"{5 + 10 * n} mm"
        else:
            data["x"] = f"{40 + 14 * n} mm"
        self.set_value([*self.items, data], n)

    def delete(self):
        i = self.menu.currentIndex()
        if i >= 0 and self.remove.isEnabled():
            self.set_value(self.items[:i] + self.items[i + 1 :], max(0, i - 1))


class PCBTask(Task):
    def __init__(self, window, uid=None):
        super().__init__(window, "pcb_layout", uid)
        self.setFixedWidth(450)
        self.linked_values = LinkedValues(self)
        self.picking = ""
        self.filter = window.filter.currentData()
        self.report = None
        self.frame = None
        self.cached_q = None
        self.skip = set()
        records = index(self.d.design[self.d.target]["features"])
        original = records.get(uid, {})
        source = deepcopy({**DEFAULTS, **original.get("args", {})})
        sections = [("", "Select sketch")]
        for k, data in records.items():
            if k == uid:
                break
            shape = self.d.active.shapes.get(k)
            if shape is not None and shape.Edges and not shape.Faces:
                sections.append((k, data["name"]))
        if not uid:
            selected = window.selected_id()
            if selected and selected in dict(sections):
                source.update(
                    mode="Sketch",
                    section=selected,
                    plane=records[selected]["args"].get("plane", "ABS.XY"),
                )
            elif ":Face" in window.view.selected:
                try:
                    source["plane"] = window.face_support(window.view.selected)
                except ValueError:
                    pass
        names = {rec["name"] for rec in records.values()}
        name = next(f"PCB {i}" for i in range(1, len(names) + 2) if f"PCB {i}" not in names)
        self.name = self.field("name", original.get("name", name))
        self.outline = source["outline"]
        self.owner = source["owner"]
        self.incoming = None
        self.units = combo([("MM", "mm"), ("THOU", "thou")])
        self.units.setMinimumWidth(69)
        self.load = button("Import IDF", lambda: self.dialog("load"))
        self.compare = button("Compare", lambda: self.dialog("compare"))
        self.export = button("Export IDF", lambda: self.dialog("export"))
        self.form.addRow(row(self.load, self.compare, self.export, self.units))
        self.load.setVisible(uid is None)
        self.compare.setToolTip("Review an IDF 3.0 board against this preview")
        self.export.setToolTip("Export this preview to an .emn and .emp pair")
        self.units.setToolTip("Export units")
        self.review = QTreeWidget()
        self.review.setRootIsDecorated(False)
        self.review.setHeaderLabels(["Incoming", "Board coordinates · mm"])
        self.review.setColumnWidth(0, 136)
        self.review.setFixedHeight(148)
        self.form.addRow(self.review)
        self.accept_changes = button("Preview checked changes", lambda: self.dialog("merge"))
        self.form.addRow(self.accept_changes)
        self.clear_review()
        self.field("plane", source["plane"], window.frame_options("plane", uid), text="Board plane")
        self.pick_plane = button("Pick support face", lambda: self.arm("plane"))
        self.form.addRow(row(self.pick_plane, button("Fit preview", window.view.fit)))
        self.field(
            "mode",
            source["mode"],
            ["Rectangle", "Sketch"] + (["Outline"] if self.outline else []),
            text="Boundary",
        )
        self.board_owner = self.field("owner", source["owner"], OWNERS, text="Boundary owner")
        self.board_owner.model().item(self.board_owner.findData("ECAD")).setEnabled(False)
        self.field("section", source["section"], sections, text="Sketch")
        for key, title in (
            ("length", "Board X"),
            ("width", "Board Y"),
            ("thickness", "Thickness"),
            ("x", "Origin X"),
            ("y", "Origin Y"),
            ("offset", "Plane offset"),
            ("angle", "Rotation"),
            ("clearance", "Part clearance"),
        ):
            box = self.field(key, source[key], text=title)
            attach(box, kind(key), lambda: quantities(self), self.linked_values)
            box.returnPressed.connect(window.confirm)
        self.field("strict", source["strict"], text="Block placement violations")
        self.tabs = QTabWidget()
        for role, title in (
            ("components", "Components"),
            ("holes", "Holes"),
            ("keepouts", "Keep-outs"),
        ):
            section = Entries(self, role, source[role])
            section.changed.connect(self.input_changed)
            self.fields[role] = section
            self.tabs.addTab(section, title)
        self.form.addRow(self.tabs)
        self.form.addRow(
            label(
                "Positions use board coordinates. A keep-out limit of zero excludes all component heights."
            )
        )
        self.show_dims = QCheckBox("Edit dimensions in view")
        self.show_dims.setChecked(True)
        self.show_guides = QCheckBox("Ref tags and limits")
        self.show_guides.setChecked(True)
        self.show_guides.toggled.connect(window.view.update)
        self.form.addRow(row(self.show_dims, self.show_guides))
        self.previous_overlay = window.view.overlay
        self.guides = BoardGuides(self)
        self.dimensions = Dimensions(window.view, lambda: quantities(self), panel=self)
        for key, title in (("length", "Board X"), ("width", "Board Y"), ("thickness", "Gauge")):
            self.dimensions.attach(key, title, self.fields[key])
        for role in ROWS:
            for key in ("x", "y"):
                self.dimensions.attach(role + "_" + key, key.upper(), self.fields[role].fields[key])
        self.show_dims.toggled.connect(self.locate)
        self.tabs.currentChanged.connect(self.locate)
        self.tabs.currentChanged.connect(self.size_tab)
        self.size_tab()
        self.ownership()

    def start(self):
        self.window.view.overlay = self.guides
        super().start()

    def ownership(self):
        locked = self.owner == "ECAD"
        for key in ("mode", "thickness", "owner"):
            self.fields[key].setEnabled(not locked)
        self.dimensions.boxes["thickness"][1].setReadOnly(locked)

    def clear_review(self):
        self.incoming = None
        self.review.clear()
        self.review.hide()
        self.accept_changes.hide()

    def input_changed(self, *args):
        if not self.building and self.incoming is not None:
            self.clear_review()
        super().input_changed(*args)

    def dialog(self, action):
        try:
            if action == "merge":
                self.apply_changes()
                return
            if action == "export":
                path, _ = QFileDialog.getSaveFileName(
                    self,
                    "Export current PCB preview",
                    "",
                    "IDF 3.0 board (*.emn)",
                    options=QFileDialog.Option.DontConfirmOverwrite,
                )
                if not path:
                    return
                path = Path(path)
                if not path.suffix:
                    path = path.with_suffix(".emn")
                replace = path.exists() or path.with_suffix(".emp").exists()
                if replace:
                    answer = QMessageBox.question(
                        self,
                        "Replace IDF pair?",
                        f"Replace {path.name} and {path.with_suffix('.emp').name}?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No,
                    )
                    if answer != QMessageBox.StandardButton.Yes:
                        return
                self.export_idf(path, self.units.currentData(), replace)
                return
            path, _ = QFileDialog.getOpenFileName(
                self, "Choose IDF 3.0 board", "", "IDF 3.0 board (*.emn)"
            )
            if path:
                if action == "load":
                    self.load_idf(path)
                else:
                    self.compare_idf(path)
        except (ValueError, RuntimeError, OSError) as exc:
            self.feedback.setText(str(exc))

    def stage(self, args):
        self.building = True
        try:
            self.owner = args["owner"]
            self.outline = deepcopy(args.get("outline", []))
            mode = self.fields["mode"]
            if self.outline and mode.findData("Outline") < 0:
                mode.addItem("Outline", "Outline")
            for key, value in args.items():
                if key in self.fields:
                    self.set_value(key, value)
            self.ownership()
            self.size_tab()
        finally:
            self.building = False
        self.input_changed()

    def load_idf(self, path):
        if self.uid:
            raise ValueError("Compare against the current board to review edits")
        name, data = idf.read(path)
        self.stage(dict(idf.native(data), name=name))
        self.window.view.fit()

    def layout_snapshot(self):
        if self.picking:
            raise ValueError("Finish the active pick before exchange")
        if not self.report:
            raise ValueError("Correct the board or allow placement violations before exchange")
        return self.report["layout"]

    def export_idf(self, path, units="MM", replace=False):
        files = idf.write(
            path, self.name.text().strip(), self.layout_snapshot(), units, replace=replace
        )
        self.feedback.setText("Exported " + files[0].name + " and " + files[1].name)
        return files

    def compare_idf(self, path):
        current = self.layout_snapshot()
        self.clear_review()
        name, data = idf.read(path)
        changes = review.changes(current, data)
        if not changes:
            self.feedback.setText(f"{name} · No changes to board geometry or placement")
            return []
        self.incoming = data
        for change in changes:
            text = change["summary"]
            item = QTreeWidgetItem(self.review, [change["title"], text])
            item.setData(0, Qt.ItemDataRole.UserRole, change["scope"])
            if change["protected"]:
                item.setDisabled(True)
                item.setText(1, "MCAD protected · " + text)
            else:
                item.setCheckState(0, Qt.CheckState.Unchecked)
            item.setToolTip(1, item.text(1))
        self.accept_changes.setEnabled(any(not r["protected"] for r in changes))
        self.review.show()
        self.accept_changes.show()
        self.feedback.setText(f"{name} · {len(changes)} changes · Select the changes to preview")
        return changes

    def apply_changes(self):
        if self.incoming is None:
            raise ValueError("Compare with a board first")
        entries = [self.review.topLevelItem(i) for i in range(self.review.topLevelItemCount())]
        selected = [
            i.data(0, Qt.ItemDataRole.UserRole)
            for i in entries
            if i.checkState(0) == Qt.CheckState.Checked
        ]
        args = dict(self.inputs(), outline=self.outline)
        self.stage(review.merge(args, self.layout_snapshot(), self.incoming, selected))

    def size_tab(self, *_):
        entries = self.tabs.currentWidget()
        if (
            not self.building
            and self.picking in ROWS
            and (entries.role != self.picking or not entries.move.isEnabled())
        ):
            self.refresh()
        rows = (len(entries.fields) + 1) // 2 if entries.current() is not None else 0
        self.tabs.setMinimumHeight(122 + rows * 37)

    def arm(self, key):
        if key in ROWS and not self.fields[key].move.isEnabled():
            return
        if self.picking == key:
            self.refresh()
            return
        self.picking = key
        self.guides.cursor = None
        self.ok.setEnabled(False)
        self.apply.setEnabled(False)
        self.dimensions.locate({})
        self.window.view.update()
        if key == "plane":
            self.window.display()
            self.window.set_filter("face")
            self.feedback.setText("Choose a planar support on an earlier body.")
        else:
            self.feedback.setText("Click the new board position in the view.")

    def take(self, uid):
        if self.picking == "plane":
            try:
                key = self.window.face_support(uid) if ":Face" in uid else uid
                if not self.set_value("plane", key):
                    raise ValueError("Choose an earlier planar face or datum.")
                if self.picking:
                    self.refresh()
            except (ValueError, RuntimeError) as exc:
                self.feedback.setText(str(exc))
        elif not self.picking:
            super().take(uid)

    def place_from_view(self, pos):
        if self.picking not in ROWS:
            return not self.picking and bool(self.report) and self.guides.pick(pos)
        v = self.window.view
        f = self.frame
        rows = self.fields[self.picking]
        data = rows.current()
        if f is None or data is None or not rows.move.isEnabled():
            self.feedback.setText("Choose a valid board and an entry to move.")
            return True
        side = data.get("side", "TOP")
        if side != "BOTTOM":
            f = f.offset((0, 0, self.gauge), (0, 0, 0))
        x = (pos.x() - v.width() / 2 - v.pan.x()) / v.scale
        y = (v.height() / 2 + v.pan.y() - pos.y()) / v.scale
        p = add(v.focus, v.camera.vector((x, y, 0)))
        ray = sub(p, add(v.focus, mul(v.camera.z, v.eye_distance))) if v.perspective else v.camera.z
        den = dot(ray, f.z)
        if abs(den) < 1e-8:
            self.feedback.setText("Rotate the view to see the board.")
            return True
        xy = f.local_point(add(p, mul(ray, dot(f.z, sub(f.o, p)) / den)))
        data.update(x=f"{xy[0]:.10g} mm", y=f"{xy[1]:.10g} mm")
        rows.select()
        self.input_changed()
        return True

    def prepare(self):
        if self.picking:
            self.picking = ""
            self.window.set_filter(self.filter)
        mode = self.value("mode")
        skip = set() if mode == "Rectangle" else {"length", "width"}
        if mode != "Sketch":
            skip.add("section")
        for key in self.skip | skip:
            self.show_field(key, key not in skip)
        self.skip = skip
        args = {key: self.value(key) for key in self.fields if key not in skip and key != "name"}
        if mode == "Outline":
            args["outline"] = self.outline
        params = self.linked_values.parameters()

        def declare(record):
            for key in record:
                if kind(key):
                    record[key] = assign(params, record[key], kind(key))

        declare(args)
        for role in ROWS:
            for record in args[role]:
                declare(record)
        self.proposed = args
        return self.d.plan_feature(
            self.kind,
            self.name.text().strip(),
            args,
            self.uid,
            parameters=params if params != self.d.meta["parameters"] else None,
        )

    def invalid(self, exc):
        super().invalid(exc)
        self.report = None
        if not any(edit.hasFocus() for _, edit, _ in self.dimensions.boxes.values()):
            self.dimensions.locate({})

    def preview(self, c):
        super().preview(c)
        state = c.model.parts[self.d.target]
        self.report = state.boards[c.uid]
        self.guides.cache(state.decorations.get(c.uid))
        self.frame = self.report["frame"]
        self.gauge = self.report["size"][2]
        self.cached_q = c.result.quantities
        self.locate()

    def locate(self, *_):
        self.window.view.update()
        if self.building or not self.report or self.picking or not self.show_dims.isChecked():
            self.dimensions.locate({})
            return
        offsets = {"length": (20, 70), "width": (-65, -15), "thickness": (-60, 36)}
        dims = {k: (*pair, *offsets[k]) for k, pair in self.report["dimensions"].items()}
        entries = self.tabs.currentWidget()
        role = entries.role
        data = entries.current()
        index = entries.menu.currentIndex()
        if (
            data is not None
            and entries.move.isEnabled()
            and index < len(self.report["layout"][role])
        ):
            current = (
                self.report["keepout_positions"]
                if role == "keepouts"
                else self.report["layout"][role]
            )[index]
            if "x" in current:
                x, y = current["x"], current["y"]
                z = 0 if current.get("side") == "BOTTOM" else self.gauge
                a = self.frame.point((x, y, z))
                dims[role + "_x"] = (self.frame.point((0, y, z)), a, 0, -48)
                dims[role + "_y"] = (self.frame.point((x, 0, z)), a, 82, 0)
        self.dimensions.locate(dims, quantities=self.cached_q)

    def status(self, c):
        data = self.report
        layout = data["layout"]
        if data["issues"]:
            return f"{len(data['issues'])} placement issues · " + " · ".join(data["issues"][:3])
        scale = UNITS[self.d.units][0]
        extent = " × ".join(f"{v / scale:.6g}" for v in data["size"])
        return f"{extent} {self.d.units} · {len(layout['components'])} parts · {len(layout['holes'])} holes"

    def after_commit(self, uid, close):
        self.linked_values.committed()
        if not close:
            self.load.hide()
            self.clear_review()
            self.uid = uid
            self.building = True
            for key, value in self.proposed.items():
                if kind(key):
                    self.set_value(key, value)
                if key in ROWS:
                    entries = self.fields[key]
                    entries.set_value(value, entries.menu.currentIndex())
            self.building = False
            self.locate()
        super().after_commit(uid, close)

    def dispose(self):
        if self.window.view.overlay is self.guides:
            self.window.view.overlay = self.previous_overlay
        self.linked_values.close()
        self.dimensions.close()
        self.window.set_filter(self.filter)
