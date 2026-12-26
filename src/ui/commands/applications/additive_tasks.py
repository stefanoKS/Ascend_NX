"""Print datums, build checks and selectable supports in the shared modeling view."""

from FreeCAD import Vector
import Part
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from additive import frames, tray
from core.design import index
from core.dimension_inputs import declare
from core.units import UNITS
from direct.seeds import face_seed
from ui.parameters import dimension_inputs
from ui.parameters.dimensions import Dimensions
from ui.editor import button, row, label
from ui.task import Task


def _sid(path, fid):
    return path + "@" + fid if path else fid


def _split(value):
    path, _, fid = value.rpartition("@")
    return path, fid


def _missing(value, options):
    if value not in dict(options):
        return [(value, "Missing · reselect")] + options
    return options


def _box(size):
    x, y, z = size
    base = [Vector(a * x / 2, b * y / 2, 0) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    top = [p + Vector(0, 0, z) for p in base]
    return Part.makeCompound(
        [Part.makePolygon(base + [base[0]]), Part.makePolygon(top + [top[0]])]
        + [Part.makeLine(a, b) for a, b in zip(base, top)]
    )


class AdditiveTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, uid)
        self.previous_filter = window.filter.currentData()
        self.dims = None
        self.assigned = {}
        self.field_map = {}
        self.printing = kind == "print_csys"
        if self.printing:
            self.print_options()
        else:
            self.tray_options()
        dimension_inputs.setup(self)

    def print_options(self):
        records = index(self.d.design[self.d.target]["features"])
        record = records.get(self.uid, {})
        old = {**frames.DEFAULTS, **record.get("args", {})}
        self.field(
            "name",
            record.get(
                "name",
                "Print CSYS " + str(1 + sum(r["op"] == "print_csys" for r in records.values())),
            ),
        )
        bodies = []
        for key, r in records.items():
            if key == self.uid:
                break
            if key in self.d.active.shapes and self.d.active.shapes[key].Solids:
                bodies.append((key, r["name"]))
        bodies.reverse()
        selected = "" if self.uid else self.window.view.selected
        body, _, sub = selected.partition(":")
        if body in dict(bodies) and sub.startswith("Face"):
            old["method"] = "Bed face"
        self.field("method", old["method"], frames.METHODS)
        self.field(
            "frame",
            old["frame"],
            self.window.frame_options("csys", self.uid),
            text="Reference CSYS",
        )
        available = bodies or [("", "Select solid")]
        self.field(
            "source",
            old.get("source", body if body in dict(bodies) else available[0][0]),
            available,
        )
        self.field("face", "", [], text="Bed contact")
        self.last_source = None
        self.update_faces(old.get("face"))
        self.field("angle", old["angle"], text="Limit from down")
        self.field("rotation", old["rotation"], text="Spin about Z")
        self.field("reverse", old["reverse"], text="Reverse build direction")
        self.form.addRow(
            label(
                "Z points away from the bed. Automatic choices compare six principal directions and planar contacts. Overhang ranks projected planar area, excluding bed contacts."
            )
        )
        if sub.startswith("Face") and old["method"] == "Bed face":
            self.take(selected)

    def update_faces(self, previous=None):
        body = self.value("source")
        if body == self.last_source:
            return
        self.last_source = body
        box = self.fields["face"]
        box.blockSignals(True)
        box.clear()
        box.addItem("Pick flat face", "")
        shape = self.d.active.shapes.get(body)
        if shape is not None:
            for i, face in enumerate(shape.Faces, 1):
                if isinstance(face.Surface, Part.Plane):
                    try:
                        key = face_seed(shape, "Face" + str(i))
                    except ValueError:
                        continue
                    box.addItem(key if " " not in key else "Plane · Face " + str(i), key)
        if previous:
            box.setCurrentIndex(max(0, box.findData(previous)))
        box.blockSignals(False)

    def tray_options(self):
        d = self.d
        part = d.design[d.target]
        raw = part.get("build_tray", {})
        old = {**tray.DEFAULTS, **raw}
        if self.kind == "build_support" and not raw:
            old["z"] = "4 mm"
        orientation = self.window.frame_options("csys")
        preferred = None
        for path, built, _, text in tray.members(d.design, d.model, d.target):
            if not path:
                continue
            for fid, r in built.geometry_datums.items():
                if r["kind"] == "csys":
                    orientation.append((_sid(path, fid), text + r["name"]))
        for rec in reversed(part["features"]):
            if rec["op"] == "print_csys" and rec["id"] in d.active.frames:
                preferred = rec["id"]
                break
        target = _sid(old["frame_path"], old["frame"]) if raw else (preferred or "ABS")
        self.field("frame", target, _missing(target, orientation), text="Build CSYS")
        choices = [(_sid(*k), name) for k, _, _, name in tray.sources(d.design, d.model, d.target)]
        source = _sid(old["path"], old["source"]) or (choices[0][0] if choices else "")
        self.field(
            "scope",
            old["scope"],
            [("Group", "Work part and children"), ("Body", "One solid output")],
            text="Build",
        )
        self.field("source", source, _missing(source, choices), text="Solid")
        self.selected = [tuple(v) for v in raw.get("faces", [])]
        self.available = {}
        self.form.addRow(
            label(
                "Positions are relative to the tray center. Group includes hidden solids in solved poses. The frame follows the part in this view."
            )
        )

        def field(key, caption):
            self.field(key, old[key], text=caption)

        field("z", "Lift")
        field("angle", "Limit from down")

        def placement():
            for k, caption in (
                ("width", "Tray X"),
                ("length", "Tray Y"),
                ("height", "Tray Z"),
                ("offset", "Edge margin"),
                ("x", "Center X"),
                ("y", "Center Y"),
                ("rotation", "Turn about Z"),
                ("thickness", "Layer height"),
            ):
                field(k, caption)

        if self.kind == "build_setup":
            placement()
        self.form.addRow(
            label(
                "Check planar faces to support, or pick them in the view. Lift bed contacts above the gap first."
            )
        )
        self.regions = QListWidget()
        self.regions.setObjectName("support_regions")
        self.regions.setFixedHeight(105)
        self.regions.itemChanged.connect(self.changed_region)
        self.form.addRow(self.regions)
        self.all_faces = button("Select candidates", lambda: self.choose(list(self.available)))
        self.clear_faces = button("Clear supports", lambda: self.choose([]))
        self.form.addRow(row(self.all_faces, self.clear_faces))
        self.field("style", old["style"], tray.STYLES, text="Supports")
        field("clearance", "Contact gap")
        field("diameter", "Diameter / width")
        field("pitch", "Grid pitch")
        if self.kind == "build_support":
            placement()
        self.field("remove", False, text="Remove saved tray and all its supports")
        self.fields["remove"].setEnabled("build_tray" in part)
        self.window.set_filter("face")

    def changed_region(self, item):
        key = tuple(item.data(Qt.UserRole))
        if item.checkState() == Qt.Checked:
            if key not in self.selected:
                self.selected.append(key)
        elif key in self.selected:
            self.selected.remove(key)
        self.input_changed()

    def prepare(self):
        self.assigned = {}
        if self.printing:
            method = self.value("method")
            self.update_faces()
            self.window.set_filter("face" if method == "Bed face" else "all")
            for key, shown in (
                ("frame", method == "User defined"),
                ("source", method != "User defined"),
                ("face", method == "Bed face"),
                ("angle", method.startswith("Minimum")),
            ):
                self.show_field(key, shown)
            args = {
                k: self.value(k)
                for k, w in self.fields.items()
                if k != "name" and self.form.isRowVisible(w)
            }
            args, params, self.assigned = declare(self.d.meta["parameters"], self.kind, args)
            return self.d.plan_feature(
                self.kind, self.value("name"), args, self.uid, parameters=params
            )
        if self.value("remove"):
            return tray.plan(self.d, None)
        body = self.value("scope") == "Body"
        self.show_field("source", body)
        posts = self.value("style") != "Block"
        for key in ("diameter", "pitch"):
            self.show_field(key, posts)
        args = {
            k: self.value(k)
            for k in tray.DEFAULTS
            if k in self.fields and (k not in ("diameter", "pitch") or posts)
        }
        args["frame_path"], args["frame"] = _split(args["frame"])
        args["path"], args["source"] = _split(args["source"]) if body else ("", "")
        args, params, self.assigned = declare(self.d.meta["parameters"], self.kind, args)
        args["faces"] = [list(k) for k in self.selected]
        try:
            c = tray.plan(self.d, args, parameters=params)
        except ValueError:
            # Keep the list usable while repairing a stale support selection.
            try:
                repair = tray.plan(self.d, {**args, "faces": []}, parameters=params)
                self.sync_regions(repair.model.trays[self.d.target])
            except ValueError:
                self.sync_regions(tray.Build())
            raise
        self.sync_regions(c.model.trays[self.d.target])
        return c

    def preview(self, c):
        super().preview(c)
        if self.printing:
            return
        self.show_build(c.model, c.result.quantities)

    def show_build(self, model, q):
        self.field_map.clear()
        result = model.trays.get(self.d.target)
        if not result:
            if self.dims:
                self.dims.locate({})
            return
        scene = self.window.scene_ids
        frame = result.frame
        # For build members display the exact installed geometry in its solved
        # pose even if an exploded preview, proxy or hidden layer was active.
        for (path, fid), body in result.bodies.items():
            absolute = "/".join(p for p in (self.d.work, path) if p)
            uid = _sid(absolute, fid) if path else fid
            ink = scene.get(uid, {}).get("color", (0.61, 0.73, 0.81))
            scene[uid] = dict(
                id=uid, shape=body, frame=frame, color=ink, path=absolute, feature=fid
            )
        entries = list(scene.values())
        entries.append(
            dict(
                id="BuildVolume",
                shape=_box(result.size),
                frame=frame,
                color=(0.14, 0.48, 0.72),
                pickable=False,
            )
        )
        for i, (key, solid) in enumerate(result.supports.items()):
            uid = "BuildSupport" + str(i)
            self.field_map[uid] = key
            item = dict(
                id=uid,
                shape=solid,
                frame=frame,
                path=self.d.work,
                feature="",
                color=(0.94, 0.5, 0.16),
            )
            entries.append(item)
            scene[uid] = item
        self.window.view.scene.set_items(entries)
        if not self.dims:
            self.dims = Dimensions(
                self.window.view, lambda: dimension_inputs.quantities(self), panel=self
            )
            for k, t in (("width", "Tray X"), ("length", "Y"), ("height", "Z"), ("z", "Lift")):
                self.dims.attach(k, t, self.fields[k])
        x, y, z = result.size
        a = frame.point((-x / 2, -y / 2, 0))
        self.dims.locate(
            {
                "width": (a, frame.point((x / 2, -y / 2, 0)), 0, 24),
                "length": (a, frame.point((-x / 2, y / 2, 0)), -20, 12),
                "height": (a, frame.point((-x / 2, -y / 2, z)), -20, -12),
                "z": (
                    frame.point((*result.center, 0)),
                    frame.point((*result.center, result.lift)),
                    28,
                    24,
                ),
            },
            quantities=q,
        )
        self.window.view.update()

    def status(self, c):
        if self.printing:
            f = c.model.parts[self.d.target].frames[c.uid]
            return "Build Z  " + ", ".join(f"{v:.4g}" for v in f.z)
        result = c.model.trays.get(self.d.target)
        if not result:
            return "Remove tray and supports. Design poses stay unchanged."
        factor = UNITS[self.d.units][0]
        count = sum(len(s.Solids) for s in result.supports.values())
        extra = f"\n{result.curved} curved faces not assessed." if result.curved else ""
        if result.unavailable:
            extra += f"\n{result.unavailable} ambiguous faces omitted from picks."
        return (
            f"{len(result.bodies)} outputs · {result.height / factor:.5g} {self.d.units} · {result.layers} layers\n"
            f"Down-facing projection {result.area / factor**2:.5g} {self.d.units}²\n"
            f"{count} supports · {result.volume / factor**3:.5g} {self.d.units}³" + extra
        )

    def invalid(self, exc):
        self.field_map.clear()
        if self.dims:
            self.dims.locate({})
        super().invalid(exc)

    def after_commit(self, uid, close):
        if not close:
            self.building = True
            for key, value in self.assigned.items():
                self.set_value(key, value)
            if not self.printing:
                if self.value("remove"):
                    self.selected.clear()
                    self.sync_regions(tray.Build())
                self.set_value("remove", False)
                self.fields["remove"].setEnabled("build_tray" in self.d.design[self.d.target])
            self.building = False
        super().after_commit(uid, close)
        if not close and not self.printing and self.d.target in self.d.model.trays:
            self.show_build(self.d.model, self.d.result.quantities)

    def dispose(self):
        if self.dims:
            self.dims.close()
        self.window.set_filter(self.previous_filter)

    def choose(self, keys):
        self.selected = list(keys)
        self.input_changed()

    def sync_regions(self, result):
        self.available = result.candidates
        box = self.regions
        box.blockSignals(True)
        box.clear()
        for key in dict.fromkeys([*self.available, *self.selected]):
            item = QListWidgetItem(self.available.get(key, "Missing · uncheck to remove"), box)
            item.setData(Qt.UserRole, list(key))
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if key in self.selected else Qt.Unchecked)
        box.blockSignals(False)
        self.all_faces.setEnabled(bool(self.available))

    def take(self, uid):
        root, _, sub = uid.partition(":")
        if self.printing:
            if self.value("method") == "User defined":
                self.set_value("frame", uid)
            elif self.set_value("source", root) and sub.startswith("Face"):
                self.update_faces()
                try:
                    self.set_value("face", face_seed(self.d.active.shapes[root], sub))
                except ValueError as exc:
                    self.window.prompt.setText(str(exc))
            return
        if root in self.field_map:
            key = self.field_map[root]
        else:
            path, fid = _split(root)
            if path:
                prefix = self.d.work + "/" if self.d.work else ""
                if not path.startswith(prefix):
                    return
                path = path[len(prefix) :]
            if "@" in root and not path:
                return
            if self.value("scope") == "Body" and self.value("source") != _sid(path, fid):
                self.set_value("source", _sid(path, fid))
                return
            if not sub.startswith("Face"):
                return
            try:
                shape = next(
                    s
                    for k, s, _, _ in tray.sources(self.d.design, self.d.model, self.d.target)
                    if k == (path, fid)
                )
                key = path, fid, face_seed(shape, sub)
            except (StopIteration, ValueError):
                return
            if key not in self.available:
                self.window.prompt.setText("Pick an elevated planar face facing the bed")
                return
        if key in self.selected:
            self.selected.remove(key)
        else:
            self.selected.append(key)
        self.input_changed()
