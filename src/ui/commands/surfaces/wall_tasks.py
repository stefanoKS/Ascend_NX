"""Draft and Shell in the shared preview, selection and expression workflow."""

from math import degrees
from types import SimpleNamespace

from FreeCAD import Vector
from PySide6.QtCore import QEvent, QSignalBlocker, Qt
from PySide6.QtWidgets import QCheckBox, QPushButton

from core.design import index
from core.dimension_inputs import declare, reference
from core.frames import ABS, along
from core.history import referenced
from core.cad_values import point
from core.geometry_datums import edge_by_token, edge_token, face_by_token, face_token
from core.units import UNITS
from detailing.wall_fields import DEFAULTS
from detailing.wall_kernel import face_list
from detailing.wall_draft import reference as draft_reference, _eligible
from modeling.sections import Inputs

from ui.catalog import PART_COMMANDS
from ui.parameters.dimension_inputs import setup, quantities, set_number
from . import wall_options
from ui.viewport.manipulator import Handle
from ui.parameters.dimensions import Dimensions
from ui.editor import button, combo, label, row
from ui.selection.selections import ObjectList
from ui.task import Task
from .wall_widgets import Walls, EdgeList, supports


class WallTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, uid)
        self.setFixedWidth(405)
        self.draft = kind == "draft"
        self.original_filter = window.filter.currentData()
        self.picking = ""
        self.mode = "all_walls" if self.draft else "closed"
        records = index(self.d.design[self.d.target]["features"])
        current = records.get(uid, {})
        args = {**DEFAULTS[kind], **current.get("args", {})}
        history = list(records)
        if uid:
            history = history[: history.index(uid)]
        candidates = [
            fid
            for fid in reversed(history)
            if fid in self.d.active.shapes
            and len(self.d.active.shapes[fid].Solids) == 1
            and (fid in self.d.active.outputs or fid == args["target"])
        ]
        selected = window.selected_id()
        if not uid and candidates:
            args["target"] = selected if selected in candidates else candidates[0]
            if ":Face" in window.view.selected and selected == args["target"]:
                shape = self.d.active.shapes[selected]
                args["face"] = face_token(shape, window.view.selected.partition(":")[2])
            elif self.draft and ":Edge" in window.view.selected and selected == args["target"]:
                shape = self.d.active.shapes[selected]
                sub = window.view.selected.partition(":")[2]
                edge = shape.getElement(sub)
                candidates_on_edge = [i for i, f in enumerate(shape.Faces, 1)
                                      if _eligible(shape, f, Vector(0, 0, 1))
                                      and any(e.isSame(edge) for e in f.Edges)]
                if len(candidates_on_edge) == 1:
                    args.update(reference="Edge", direction="ABS.Z", edge_seed=edge_token(shape, sub),
                                face=face_token(shape, f"Face{candidates_on_edge[0]}"))
        names = {r["name"] for r in records.values()}
        name = next(
            f"{PART_COMMANDS[kind]} {i}"
            for i in range(1, len(names) + 2)
            if f"{PART_COMMANDS[kind]} {i}" not in names
        )
        self.name = self.field("name", current.get("name", name))
        self.field(
            "target",
            args["target"],
            [("", "Select solid")] + [(fid, records[fid]["name"]) for fid in candidates],
            text="Solid",
        )
        self.owner = args["target"]
        self.auto_target = not uid and ":Face" not in window.view.selected
        self.consumers = set()
        if uid:
            self.consumers.add(uid)
            for fid in list(records)[list(records).index(uid) + 1 :]:
                if self.consumers.intersection(referenced(records[fid]["args"])):
                    self.consumers.add(fid)
        shape = self.d.active.shapes.get(self.owner)
        faces, local = supports(shape, self.draft)
        selected_faces = face_list(args)
        if (self.draft and not uid and ":Face" not in window.view.selected
                and "Right" not in dict(faces) and "Unique Cylinder" in dict(faces)
                and len(shape.Faces) == 3):
            # A plain cylinder has one curved wall and no Right plane.
            selected_faces = ["Unique Cylinder"]
        if uid:
            for key in selected_faces:
                if key not in dict(faces):
                    faces.append((key, "Saved support"))
        self.field(
            self.mode,
            args[self.mode],
            None if self.draft else [(False, "Open"), (True, "Closed")],
            text="All qualifying walls" if self.draft else "Type",
        )
        self.faces = self.field(
            "face",
            selected_faces,
            text="Walls" if self.draft else "Openings",
            widget=ObjectList(faces, selected_faces),
        )
        self.faces.list.setFixedHeight(76)
        for control in self.faces.findChildren(QPushButton):
            if control.text() in ("+", "↑", "↓"):
                control.setFixedWidth(35)
        self.pick_faces = button(
            "Pick wall" if self.draft else "Pick opening", lambda: self.arm("face")
        )
        self.clear_faces = button("Clear", lambda: self.faces.set_value([]))
        self.pick_override = button("Pick local wall", lambda: self.arm("overrides"))
        self.form.addRow(row(self.pick_faces, self.clear_faces, self.pick_override))
        if self.draft:
            self.field("reference", args["reference"], wall_options.TYPES, text="Draft type")
            planes = window.frame_options("plane", uid)
            self.field("plane", args["plane"] or "ABS.XY", planes)
            self.field(
                "edge_seed",
                args["edge_seed"],
                widget=EdgeList(shape, args["edge_seed"]),
                text="Edge",
            )
            directions = [("", "Stationary plane normal")] + window.frame_options("axis", uid)
            directions.extend((key, "Normal · " + title) for key, title in planes)
            self.field("direction", args["direction"], directions, text="Pull direction")
            self.pick_station = button("Pick stationary face", lambda: self.arm("station"))
            self.pick_normal = button("Pick normal", lambda: self.arm("normal"))
            self.form.addRow(
                row(
                    self.pick_station,
                    button("Pick axis", lambda: self.arm("direction")),
                    self.pick_normal,
                )
            )
            self.pick_fixed = button("Pick fixed plane or face", lambda: self.arm("fixed"))
            self.form.addRow(self.pick_fixed)
            self.field("reverse", args["reverse"], text="Reverse pull")
            self.field("offset", args["offset"], text="Plane offset")
            wall_options.mount_placement(self, args, shape, planes)
            self.field("angle", args["angle"], text="Draft angle")
            self.field("parting", args["parting"], text="Draft both sides of the plane")
            self.field("symmetric", args["symmetric"], text="Equal angles")
            self.field("opposite_angle", args["opposite_angle"], text="Other side")
        else:
            self.pick_body = button("Pick body", lambda: self.arm("target"))
            self.form.addRow(self.pick_body)
            self.field("thickness", args["thickness"], text="Thickness")
            self.field("outward", args["outward"], text="Reverse direction · outward")
            self.field("centered", args["centered"], text="Center on original walls")
            self.field("join", args["join"], ["Intersection", "Round"], text="Corners")
        args["overrides"] = [dict(entry) for entry in args["overrides"]]
        for record in args["overrides"]:
            key = record["face"]
            if self.draft and "opposite_angle" not in record:
                record["opposite_angle"] = args["opposite_angle"]
            if key not in dict(local):
                local.append((key, "Saved support"))
        self.local = self.field(
            "overrides",
            args["overrides"],
            text="Local",
            widget=Walls(
                local, args["overrides"], self.draft, lambda: quantities(self), self.add_local,
                planes if self.draft else ()
            ),
        )
        self.handles = {}
        self.grip = combo([])
        self.grip.setAccessibleName("Wall to adjust in view")
        self.grip.currentIndexChanged.connect(self.show_grip)
        self.form.addRow("In-view grip", self.grip)
        self.note = label("")
        self.form.addRow(self.note)
        wall_options.settings(self, args)
        self.show_dims = QCheckBox("Edit dimensions in view")
        self.show_dims.setChecked(True)
        window.view.installEventFilter(self)
        self.show_dims.toggled.connect(self.relocate)
        self.form.addRow(self.show_dims)
        setup(self)
        self.dimensions = Dimensions(window.view, lambda: quantities(self), panel=self)
        self.attached = ()
        self.locations = {}

    def configure(self):
        if self.owner != self.value("target"):
            self.owner = self.value("target")
            shape = self.d.active.shapes.get(self.owner)
            faces, local = supports(shape, self.draft)
            self.faces.replace_options(faces)
            wall_options.reset_target(self)
            with QSignalBlocker(self.local):
                self.local.replace_options(local)
            if self.draft:
                box = self.fields["edge_seed"]
                with QSignalBlocker(box):
                    box.replace_body(shape)
        manual = not self.value(self.mode) or (self.draft and self.value("reference") == "Tangent to Face")
        self.show_field("face", manual)
        self.pick_faces.setEnabled(manual)
        self.clear_faces.setEnabled(manual)
        if self.draft:
            self.show_field("symmetric", self.value("parting") and self.value("reference") != "Tangent to Face")
            self.show_field("opposite_angle", self.both())
            self.local.show_both(self.both())
            self.note.setText(
                "Local angles run in pull order, then opposite."
                if self.both()
                else "Positive angles narrow an outside wall along the pull. Choose a plane through the walls."
            )
        else:
            self.note.setText(
                "Use Intersection corners for local thicknesses. Leave openings out of the local list."
            )
            for key, other in (("outward", "centered"), ("centered", "outward")):
                if self.sender() is self.fields[key] and self.value(key):
                    with QSignalBlocker(self.fields[other]):
                        self.set_value(other, False)

    def both(self):
        return (self.draft and self.value("reference") != "Tangent to Face"
                and self.value("parting") and not self.value("symmetric"))

    def add_local(self, key):
        try:
            if not self.draft and not self.value("closed") and key in self.value("face"):
                raise ValueError("Choose a retained wall. This face is an opening.")
            if self.draft and not self.value("all_walls"):
                with QSignalBlocker(self.faces):
                    self.faces.add(key)
            data = {k: reference(self.value(k)) for k in self.local.columns}
            self.local.add(dict(face=key, **data))
        except ValueError as exc:
            self.feedback.setText(str(exc))

    def arm(self, key):
        w = self.window
        if self.picking == key:
            self.refresh()
            return
        if not self.owner and key != "target":
            self.feedback.setText("Choose a solid in the Work Part first.")
            return
        self.picking = key
        self.ok.setEnabled(False)
        self.apply.setEnabled(False)
        w.display()
        # Editing a consuming feature must expose its *input* solid for picking.
        if self.owner and self.owner not in w.scene_ids:
            entries = {
                k: item
                for k, item in w.scene_ids.items()
                if item["path"] != self.d.work or item["feature"] not in self.consumers
            }
            entries[self.owner] = dict(
                id=self.owner,
                feature=self.owner,
                path=self.d.work,
                frame=ABS,
                shape=self.d.active.shapes[self.owner],
                preview=False,
                context=False,
                color=(0.71, 0.78, 0.83),
            )
            w.scene_ids = entries
            w.view.scene.set_items(list(entries.values()))
            w.view.update()
        mode = {"target": "body", "variable_point": "point", "direction": "axis", "origin": "point",
                "more_edges": "edge"}.get(key, "face")
        if key == "station" and self.value("reference") in ("Edge", "Parting Edge"):
            mode = "edge"
        w.set_filter(mode)
        # A floating task is a separate top-level window. Hand keyboard
        # focus back to the graphics view for picks and dimension edits.
        w.view.window().activateWindow()
        w.view.setFocus()
        self.relocate()
        self.feedback.setText(
            {
                "face": "Pick a face on the input solid",
                "target": "Pick a work-part solid",
                "fixed": "Pick a stationary plane or planar face",
                "end_plane": "Pick a parting plane or planar face",
                "more_edges": "Pick another stationary edge",
                "variable_point": "Pick a point on the stationary edge",
                "origin": "Pick a point to locate the stationary plane",
                "overrides": "Pick a wall for a local value",
                "station": f"Pick a stationary {mode}",
                "direction": "Pick the pull axis",
                "normal": "Pick a planar face to define the pull direction",
            }[key]
            + ". Press the pick button again to return."
        )

    def take(self, uid):
        if not self.picking:
            if self.active == "target":
                self.set_value("target", uid)
            return
        try:
            fid, _, sub = uid.partition(":")
            if self.picking == "target":
                if not self.set_value("target", fid):
                    raise ValueError("Choose an earlier solid in the work part")
            elif self.picking == "origin":
                if not self.set_value("origin", uid):
                    raise ValueError("Select a point to locate the stationary plane")
            elif self.picking == "variable_point":
                widget = self.fields["stations"]
                if uid not in dict(widget.points):
                    raise ValueError("Pick a datum point on the selected edge")
                widget.add("Point", uid, reference(self.value("angle")))
            elif self.picking == "direction":
                if not self.set_value("direction", uid):
                    raise ValueError("Pick a datum axis")
            elif self.picking in ("normal", "fixed", "end_plane") or (
                self.picking == "station" and self.value("reference") not in ("Edge", "Parting Edge")
            ):
                ref = self.window.face_support(uid) if sub else uid
                name = {"normal": "direction", "end_plane": "end_plane"}.get(self.picking, "plane")
                if not self.set_value(name, ref):
                    raise ValueError("Select a datum plane or earlier planar face")
            else:
                if (self.picking == "face" and not self.uid and not self.draft
                        and fid != self.owner and sub.startswith("Face")
                        and (self.auto_target or not self.value("face"))):
                    with QSignalBlocker(self.fields["target"]):
                        if not self.set_value("target", fid):
                            raise ValueError("Choose a work-part solid")
                    self.configure()
                if not self.owner or fid != self.owner:
                    raise ValueError("Pick on the selected solid in the Work Part")
                body = self.d.active.shapes[fid]
                if self.picking == "more_edges":
                    if not sub.startswith("Edge"):
                        raise ValueError("Choose another edge on the input solid")
                    token = edge_token(body, sub)
                    box = self.fields["more_edges"]
                    if token not in box.options:
                        box.options[token] = sub
                        box.menu.addItem(sub, token)
                    if token == self.value("edge_seed") or not box.add(token):
                        raise ValueError("Choose a different stationary edge")
                elif self.picking == "station":
                    if not sub.startswith("Edge") or not self.set_value(
                        "edge_seed", edge_token(body, sub)
                    ):
                        raise ValueError("Pick a unique straight or circular edge")
                else:
                    if not sub.startswith("Face"):
                        raise ValueError("Pick a face")
                    seed = face_token(body, sub)
                    if self.picking == "face":
                        self.auto_target = False
                        if not self.faces.add(seed):
                            raise ValueError("Pick a different eligible face")
                    else:
                        self.add_local(seed)
                        return
            if self.picking:
                self.refresh()
        except (RuntimeError, ValueError) as exc:
            self.feedback.setText(str(exc))

    def prepare(self):
        if self.picking:
            self.picking = ""
            self.window.set_filter(self.original_filter)
        self.configure()
        hidden = {"name"} | wall_options.visible(self)
        if not self.both():
            hidden.add("opposite_angle")
        args = {field: self.value(field) for field in self.fields if field not in hidden}
        if args.get(self.mode):
            args["face"] = []
        if self.draft:
            args.setdefault("plane", "")
            args.setdefault("edge_seed", "")
            args.setdefault("overrides", [])
        initial = self.d.meta["parameters"]
        args, params, _ = declare(initial, self.kind, args)
        if params is None:
            params = initial.copy()
        wall_options.normalize(self, args, params)
        self.proposed = args
        return self.d.plan_feature(
            self.kind,
            self.name.text().strip(),
            args,
            self.uid,
            parameters=params if params != initial else None,
        )

    def preview(self, c):
        super().preview(c)
        built = c.model.parts[self.d.target]
        self.bind_dimensions(built, c.result.quantities)

    def invalid(self, exc):
        self.handles.clear()
        super().invalid(exc)
        # A typed partial formula must keep keyboard focus. Hide old editors if
        # their owning row was just removed or a different target was chosen.
        from PySide6.QtWidgets import QApplication

        focused = QApplication.focusWidget()
        if not any(edit is focused for _, edit, _ in self.dimensions.boxes.values()):
            self.locations = {}
            self.relocate()

    def show_grip(self, *_):
        entry = self.handles.get(self.grip.currentData())
        self.window.view.handle = entry[0] if entry and self.show_dims.isChecked() and not self.picking else None
        self.window.view.update()

    def relocate(self, *_):
        self.show_grip()
        self.dimensions.locate(
            self.locations if self.show_dims.isChecked() and not self.picking else {}
        )

    def eventFilter(self, obj, event):
        if (event.type() == QEvent.Type.MouseButtonDblClick and obj is self.window.view
                and event.button() == Qt.LeftButton and not self.draft and obj.handle
                and obj.handle.hit(event.position())):
            obj.moving = None
            self.set_value("outward", not self.value("outward"))
            return True
        # An edit opened from history may still have the floating panel active.
        # Give the viewport keyboard focus when a callout starts receiving input.
        if (event.type() == QEvent.Type.KeyPress and hasattr(self, "dimensions")
                and any(obj is box for _, box, _ in self.dimensions.boxes.values())
                and not obj.window().isActiveWindow()):
            obj.window().activateWindow()
            obj.setFocus()
        return super().eventFilter(obj, event)

    def bind_dimensions(self, built, q):
        args = self.proposed
        body = built.shapes[args["target"]]
        selected = [face_by_token(body, key) for key in args["face"]]
        custom = [face_by_token(body, entry["face"]) for entry in args["overrides"]]
        if self.draft:
            origin, normal, pull = draft_reference(body, Inputs(args, q), built.frames)
            walls = (
                [f for f in body.Faces if _eligible(body, f, pull)]
                if args.get("all_walls")
                else selected
            )
        else:
            walls = [f for f in body.Faces if not any(f.isSame(g) for g in selected)]
        parent = next((f for f in walls if not any(f.isSame(g) for g in custom)), None)
        bindings = []
        locations = {}
        self.handles.clear()

        def link(key, title, field, a, b, dx, dy):
            bindings.append((key, title, field))
            locations[key] = (tuple(a), tuple(b), dx, dy)

        if self.draft:
            base = origin - pull * q.read(args["offset"], "length")
            link("offset", "Plane", self.fields["offset"], base, origin, -76, -45)
            if "parting_offset" in args:
                start = Vector(*built.frames[args["end_plane"]].o)
                end = start + pull * q.read(args["parting_offset"], "length")
                link("parting_offset", "Parting", self.fields["parting_offset"], start, end, -78, 44)
            if args.get("stations"):
                edge = edge_by_token(body, args["edge_seed"])
                start, end = sorted((point(v) for v in edge.Vertexes), key=tuple)
                for j, station in enumerate(args["stations"][:5]):
                    mode = station["mode"]
                    loc = station["location"]
                    if mode == "Point":
                        anchor = Vector(*built.frames[loc].o)
                    else:
                        ratio = (q.read(loc, None) / 100 if mode == "Percent"
                                 else q.read(loc, "length") / edge.Length)
                        anchor = start + (end - start) * ratio
                    field = self.fields["stations"].rows[j][-1]
                    link(f"station{j + 1}_angle", f"Angle {j + 1}", field,
                         anchor, anchor, 70, 42)
        for i, face in enumerate([parent, *custom]):
            if face is None:
                continue
            fields = self.fields if not i else self.local.rows[i - 1][1]
            record = args if not i else args["overrides"][i - 1]
            title = ""
            if i:
                key = record["face"]
                title = self.local.options.get(key, str(i)).split(" · ")[0] + " "
            prefix = "" if not i else f"wall{i}_"
            u, ue, v, ve = face.ParameterRange
            uv = (u + ue) / 2, (v + ve) / 2
            p = face.valueAt(*uv)
            handle_id = record["face"] if i else ""
            if self.draft:
                local_origin, local_normal = origin, normal
                if record.get("stationary_plane"):
                    ref = built.frames[record["stationary_plane"]]
                    local_origin, local_normal = Vector(*ref.o), Vector(*ref.z)
                elif args.get("more_edges"):
                    from detailing.wall_draft_edges import section_edge
                    local_origin, local_normal = section_edge(body, Inputs(args, q), pull, face)
                anchor = p + pull * (local_normal.dot(local_origin - p) / local_normal.dot(pull))
            if self.draft:
                hinge = face.normalAt(*uv).cross(local_normal)
                if hinge.Length > 1e-8:
                    handle = Handle("rotate", along(tuple(anchor), tuple(hinge)),
                                    q.read(record["angle"], "angle"))
                    self.handles[handle_id] = handle, fields["angle"]
            else:
                sign = 1 if args["outward"] else -1
                handle = Handle("translate", along(tuple(p), tuple(face.normalAt(*uv) * sign)),
                                q.read(record["thickness"], "length"))
                self.handles[handle_id] = handle, fields["thickness"]
            if i > 5:
                continue
            if self.draft:
                # Angle editors use point leaders so they cannot be read as linear measurements.
                link(prefix + "angle", title + "Draft", fields["angle"], anchor, anchor, 85, -35)
                if self.both():
                    link(
                        prefix + "opposite_angle",
                        title + "Other",
                        fields["opposite_angle"],
                        anchor,
                        anchor,
                        90,
                        40,
                    )
            else:
                amount = q.read(record["thickness"], "length")
                delta = face.normalAt(*uv) * amount
                start = p + delta * (0.5 if args["centered"] else 1 if args["outward"] else 0)
                link(
                    prefix + "thickness",
                    title + "Wall",
                    fields["thickness"],
                    start,
                    start - delta,
                    80,
                    -46,
                )
        selected_grip = self.grip.currentData()
        with QSignalBlocker(self.grip):
            self.grip.clear()
            for key in self.handles:
                self.grip.addItem(self.local.options.get(key, "Default"), key)
            self.grip.setCurrentIndex(max(self.grip.findData(selected_grip), 0))
        self.form.setRowVisible(self.grip, len(self.handles) > 1)
        if tuple(bindings) != self.attached:
            self.dimensions.clear()
            for key, title, field in bindings:
                self.dimensions.attach(key, title, field)
                self.dimensions.boxes[key][1].installEventFilter(self)
            self.attached = tuple(bindings)
        self.locations = locations
        self.relocate()

    def adjust(self, n):
        entry = self.handles.get(self.grip.currentData())
        if not entry:
            return
        field = entry[1]
        # Use the same literal, named-expression and units rules as the main dimension.
        editor = SimpleNamespace(fields={"wall": field}, d=self.d, window=self.window,
                                 set_value=lambda _, text: field.setText(text))
        set_number(editor, "wall", degrees(n) if self.draft else n / UNITS[self.d.units][0])

    def status(self, c):
        built = c.model.parts[self.d.target]
        volume = built.shapes[c.uid].Volume / UNITS[self.d.units][0] ** 3
        local = len(self.proposed["overrides"])
        count = len(self.proposed["face"])
        group = ("All walls" if self.draft else "Closed") if self.proposed.get(self.mode) else f"{count} selected"
        return f"{group}  ·  {local} local  ·  {volume:,.4f} {self.d.units}³"

    def after_commit(self, uid, close):
        if not close:
            self.uid = uid
            self.consumers.add(uid)
            self.building = True
            for key in ("angle", "offset", "opposite_angle") if self.draft else ("thickness",):
                if key in self.proposed:
                    self.set_value(key, self.proposed[key])
            if self.proposed.get("stations"):
                rows = self.fields["stations"].rows
                for row, data in zip(rows, self.proposed["stations"]):
                    row[-1].setText(str(data["angle"]))
                    if data["mode"] != "Point":
                        row[2].setText(str(data["location"]))
            for key in ("tolerance", "angle_tolerance", "parting_offset"):
                if key in self.proposed:
                    self.set_value(key, self.proposed[key])
            self.local.applied()
            self.building = False
        super().after_commit(uid, close)

    def dispose(self):
        self.window.view.removeEventFilter(self)
        self.window.view.handle = None
        self.dimensions.close()
        self.window.set_filter(self.original_filter)
