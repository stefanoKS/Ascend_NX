"""Display-only commands. Native metadata and temporary camera changes are separate."""

from PySide6.QtCore import QIODevice, QPointF, QRectF, QSaveFile, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter
from PySide6.QtWidgets import QColorDialog, QFileDialog, QListWidget, QListWidgetItem

from core import display as state
from ui.editor import button, label
from ui.task import Task
from ui.view import View


def snapshot(window):
    v = window.view
    return state.camera_state(
        window.doc,
        v.camera,
        v.focus,
        (v.pan.x(), v.pan.y()),
        v.scale,
        v.display_style,
        v.hidden,
        v.hidden_layers,
        v.flags,
        v.show_supports,
        perspective=v.perspective,
    )


def restore(window, view):
    v = window.view
    v.focus, v.camera = state.local_camera(window.doc, view)
    v.scale = view["scale"]
    v.pan = QPointF(*view["pan"])
    v.display_style = view["style"]
    v.hidden = set(view["hidden"])
    v.hidden_layers = set(view["hidden_layers"])
    v.flags.update(view["flags"])
    v.show_supports = view["supports"]
    v.isolation = None
    v.set_perspective(view["projection"] == "Perspective")
    window.refresh_scene()
    v.changed.emit()


def _resolution(width, height):
    if not all(str(n).isdecimal() and 64 <= int(n) <= 8192 for n in (width, height)):
        raise ValueError("Use whole pixel dimensions from 64 to 8192")
    w, h = int(width), int(height)
    if w * h > 24000000:
        raise ValueError("Choose up to 24 megapixels per capture")
    return w, h


def capture_scene(window, path, width, height, annotation="", *, viewport=None):
    """Render at requested pixel dimensions with a private scene, without resizing the live view."""
    width, height = _resolution(width, height)
    if not str(path).lower().endswith(".png"):
        raise ValueError("Choose a PNG filename")
    original = window.view
    size = viewport or original.size()
    scale = min(width / size.width(), height / size.height())
    image = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    if image.isNull():
        raise ValueError("Not enough memory for this capture")
    capture = View()
    capture.setMinimumSize(1, 1)
    capture.resize(width, height)
    for key in (
        "camera",
        "focus",
        "result",
        "wcs",
        "nodes",
        "display_style",
        "perspective",
        "clip",
        "show_supports",
        "shown_datums",
        "blocked_datums",
        "flags",
        "hidden",
        "isolation",
        "pick_filter",
    ):
        setattr(capture, key, getattr(original, key))
    capture.scale = original.scale * scale
    capture.pan = original.pan * scale
    capture.p = QPainter(image)
    try:
        capture.scene.set_items(list(window.scene_ids.values()))
        capture.draw()
        if annotation:
            p = capture.p
            font = QFont("Segoe UI")
            font.setPixelSize(max(10, round(min(width, height) / 35)))
            p.setFont(font)
            pad = font.pixelSize() * 0.6
            text_rect = QRectF(2 * pad, height - 4 * pad, width - 4 * pad, 3 * pad)
            if p.fontMetrics().horizontalAdvance(annotation) > text_rect.width():
                raise ValueError("Shorten the annotation to fit the selected image width")
            p.fillRect(text_rect.adjusted(-pad, 0, pad, 0), QColor("#19374b"))
            p.setPen(QColor("#ffffff"))
            p.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, annotation)
    finally:
        capture.p.end()
        capture.scene.close()
        capture.deleteLater()
    output = QSaveFile(str(path))
    if not output.open(QIODevice.WriteOnly):
        raise ValueError("Choose a writable PNG destination")
    if not image.save(output, "PNG") or not output.commit():
        output.cancelWriting()
        raise ValueError("Could not write the complete PNG")


class DisplayTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, apply=False)
        self.part = self.d.design[self.d.target]
        self.model = self.d.model
        self.original = snapshot(window)
        self.hidden = set(window.view.hidden)
        self.isolated = window.view.isolation
        self.viewport = window.view.size()
        self.transient = False
        self.loaded = None
        self.path_colors = {}
        self.results = None
        root = window.display_root
        self.paths = [
            (k, self.model.label(k))
            for k in self.model.occurrences
            if not root or k == root or k.startswith(root + "/")
        ]
        self.views = [v["name"] for v in self.model.display.get("views", [])]
        self.members = {**self.d.active.outputs, **{c["id"]: c for c in self.part["components"]}}
        self.targets = [(k, r["name"]) for k, r in self.members.items()]
        current = window.view.selected.partition(":")[0]
        path = current.partition("@")[0]
        if not path or path not in self.model.occurrences:
            path = "/".join(filter(None, (self.d.work, uid or "")))
        if kind == "named_views":
            self._named(self.views, "Restore")
            self.form.addRow(
                label(
                    "Store the camera, projection, zoom, supports and visibility. Update a view to replace its saved state."
                )
            )
        elif kind == "layers":
            number = state.work_layer(self.d.design)
            self.field(
                "action",
                "Assign",
                ["Assign", "Work", "Category", "Hide", "Show", "Hide category", "Show category"],
            )
            self.field("target", uid, self.targets or [("", "Select object")])
            self.field("layer", str(number))
            self.field("category", "")
            self.layer_note = label("")
            self.form.addRow(self.layer_note)
        elif kind == "reference_sets":
            self._named([r["name"] for r in self.part.get("reference_sets", [])], "Update")
            self.initial_ids = set(window.selected_ids())
            self._list()
            self.rows_by_id = {}
            groups = [(g["id"], "Group · " + g["name"]) for g in self.part["groups"]]
            groups.extend((f["id"],"Suppressed · "+f["name"]) for f in self.part["features"] if f.get("suppressed") and f["id"] not in self.members)
            for key, title in self.targets + groups:
                row = QListWidgetItem(title, self.results)
                self.rows_by_id[key] = row
            self.results.itemChanged.connect(self.input_changed)
        elif kind == "assign_reference_set":
            self.field("target", path, self.paths or [("", "Choose occurrence")])
            self.field("subset", "", [("", "Full model")], text="Reference set")
            self.form.addRow(
                label(
                    "Only the chosen occurrence changes. Mass and normal STEP export use the complete model."
                )
            )
        elif kind in ("appearance", "hide_in_view", "show_in_view"):
            choices = self.paths + [
                (self.d.work + "@" + k, "Feature · " + r["name"])
                for k, r in self.d.active.outputs.items()
            ]
            target = self.d.work + "@" + current if current in self.d.active.outputs else path
            self.field("target", target, choices or [("", "Select geometry")])
            if kind == "appearance":
                self.field("color", "#5A91BF")
                self.form.addRow(button("Choose color…", self._color))
                self.field("transparency", "0", text="Transparency %")
                self.field("reset", False, text="Clear override")
            else:
                self.field(
                    "view_name",
                    "",
                    [("", "Current view")] + [(n, n) for n in self.views],
                    text="View",
                )
        elif kind == "capture_scene":
            self.field("path", "", text="PNG file")
            self.form.addRow(button("Choose destination…", self._browse))
            self.field("width", "1920", text="Width px")
            self.field("height", "1080", text="Height px")
            self.field("annotation", "").setPlaceholderText("Optional image caption")
            self.ok.setText("Export PNG")
        elif kind == "find_component":
            self.field("query", "").setPlaceholderText("Name, path or attribute")
            self.field("field", "All", ["All", "Name", "Path", "Attribute"])
            self._list()
            self.ok.hide()
            self.cancel.setText("Close")
        elif kind == "compare_assemblies":
            design = self.d.design
            assemblies = [
                (k, n)
                for k, n in [("", "Root"), *self.paths]
                if design[self.model.owners[k]]["components"]
            ]
            self.field("first", path, assemblies or [("", "Root")])
            self.field("second", "", assemblies or [("", "Root")])
            self.form.addRow(
                label(
                    "Match unique sibling names. Added items are green, removed red and changed amber."
                )
            )
            self._list()
            self.ok.hide()
            self.cancel.setText("Close")
        issues = state.display_issues(self.d)
        if issues and kind in (
            "named_views",
            "reference_sets",
            "appearance",
            "assign_reference_set",
        ):
            self.form.addRow(label("\n".join(issues[:3])))
            self.field("cleanup", False, text="Clear unavailable view overrides only")

    def _named(self, names, default):
        actions = ["Save", "Update", "Delete"]
        if default == "Restore":
            actions.insert(0, "Restore")
        self.field("action", default if names else "Save", actions)
        self.field("entry", names[0] if names else "", names or [("", "None saved")])
        self.field("name", "")

    def _list(self):
        self.results = QListWidget()
        self.results.setMinimumHeight(170)
        self.results.setWordWrap(True)
        self.form.addRow(self.results)
        if self.kind != "reference_sets":
            self.results.itemClicked.connect(
                lambda item: self.window.select(item.data(Qt.UserRole))
            )

    def _color(self):
        color = QColorDialog.getColor(QColor(self.value("color")), self)
        if color.isValid():
            self.set_value("color", color.name())

    def _browse(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Capture Scene", "Scene.png", "PNG image (*.png)"
        )
        if path:
            self.set_value("path", path)

    def take(self, uid):
        key = uid.partition(":")[0]
        path = key.partition("@")[0]
        local = key
        if path in self.model.occurrences and path.rpartition("/")[0] == self.d.work:
            local = path.rpartition("/")[2]
        if self.kind == "reference_sets" and local in self.rows_by_id:
            self.rows_by_id[local].setCheckState(Qt.Checked)
        elif self.kind == "layers":
            self.set_value("target", local)
        elif self.kind == "compare_assemblies":
            self.set_value("first" if self.active == "first" else "second", path)
        elif "target" in self.fields:
            self.set_value(
                "target", self.d.work + "@" + key if key in self.d.active.outputs else path
            )

    def _sets(self):
        action = self.value("action")
        self.show_field("entry", action != "Save")
        self.show_field("name", action == "Save")
        name = self.value("name" if action == "Save" else "entry")
        if self.kind == "named_views":
            if action == "Restore":
                saved = state.saved_view(self.d, name)
                if not saved:
                    raise ValueError("Select a named view")
                self.transient = True
                restore(self.window, saved)
                return "Previewing " + name
            return state.named_view(self.d, name, snapshot(self.window), action=action)
        self.results.setEnabled(action != "Delete")
        key = action, self.value("entry")
        if self.loaded != key:
            selected = (
                self.initial_ids
                if action == "Save"
                else next((set(r["members"]) for r in self.part.get("reference_sets",[]) if r["name"]==name),set())
            )
            with QSignalBlocker(self.results):
                for uid, row in self.rows_by_id.items():
                    row.setCheckState(Qt.Checked if uid in selected else Qt.Unchecked)
            self.loaded = key
        selected = [uid for uid, row in self.rows_by_id.items() if row.checkState() == Qt.Checked]
        return state.reference_set(self.d, name, selected, action=action)

    def _assign(self):
        path = self.value("target")
        if not path:
            raise ValueError("Select an occurrence")
        if self.loaded != path:
            owner = self.model.owners[path]
            box = self.fields["subset"]
            with QSignalBlocker(box):
                box.clear()
                box.addItem("Full model", "")
                for pid, name in self.model.subsets:
                    if pid == owner:
                        box.addItem(name, name)
                current = self.model.display.get("assignments", {}).get(path, {})
                if current.get("owner") == owner:
                    self.set_value("subset", current["name"])
            self.loaded = path
        return state.assign_reference_set(self.d, path, self.value("subset"))

    def _layers(self):
        action = self.value("action")
        number = self.value("layer")
        self.show_field("target", action == "Assign")
        self.show_field("layer", not action.endswith(" category"))
        self.show_field("category", action == "Category" or action.endswith(" category"))
        categories = self.model.display.get("layers", {})
        notes = [f"Work layer {state.work_layer(self.d.design)}"]
        for layer in sorted(
            set(categories) | {str(r.get("layer", 1)) for r in self.members.values()}, key=int
        ):
            status = "Hidden" if int(layer) in self.window.view.hidden_layers else "Visible"
            notes.append(f"{layer}   {categories.get(layer, '')}   ·   {status}")
        self.layer_note.setText("\n".join(notes))
        if action in ("Assign", "Work", "Category"):
            return state.layer(
                self.d,
                number,
                action=action,
                target=self.value("target"),
                category=self.value("category"),
            )
        if action.endswith(" category"):
            category = self.value("category").casefold()
            chosen = {int(n) for n, title in categories.items() if title.casefold() == category}
            if not chosen:
                raise ValueError("Enter an existing layer category")
        else:
            chosen = {state._layer(number)}
        self.transient = True
        hidden = self.window.view.hidden_layers
        if action.startswith("Hide"):
            hidden.update(chosen)
        else:
            hidden.difference_update(chosen)
        self.window.refresh_scene()
        return "Layers in this view · " + ", ".join(map(str, sorted(chosen)))

    def _appearance(self):
        key = self.value("target")
        self.path_colors.clear()
        if self.loaded != key:
            current = self.model.display.get("appearance", {}).get(key, {})
            if not current:
                for item in self.model.scene(self.d.work):
                    path = item["path"]
                    if (
                        path + "@" + item["feature"] == key
                        or path == key
                        or path.startswith(key + "/")
                    ):
                        current = item
                        break
            with QSignalBlocker(self.fields["color"]), QSignalBlocker(self.fields["transparency"]):
                self.set_value(
                    "color", QColor.fromRgbF(*current.get("color", (0.35, 0.57, 0.75))).name()
                )
                self.set_value("transparency", f"{100 * (1 - current.get('opacity', 1)):.6g}")
            self.loaded = key
        if self.value("reset"):
            return state.appearance(self.d, key)
        color = QColor(self.value("color"))
        if not color.isValid():
            raise ValueError("Choose a color or enter a hexadecimal RGB value")
        transparency = self.d.result.quantities.read(self.value("transparency"), None)
        if key in self.model.occurrences:
            self.path_colors[key] = color.getRgbF()[:3]
        return state.appearance(self.d, key, color.getRgbF()[:3], transparency)

    def _visibility(self):
        target = self.value("target")
        if not target:
            raise ValueError("Choose an occurrence or feature")
        hide = self.kind == "hide_in_view"
        if self.value("view_name"):
            return state.set_hidden(self.d, self.value("view_name"), target, hide)
        self.transient = True
        hidden = self.window.view.hidden
        if hide:
            hidden.add(target)
        else:
            hidden.discard(target)
            if target.partition("@")[0] == self.d.work and "@" in target:
                hidden.discard(target.partition("@")[2])
        self.window.refresh_scene()
        return "Current view only. Update a named view to save this change."

    def _search(self):
        self.results.clear()
        self.path_colors.clear()
        if self.kind == "find_component":
            hits = state.find_components(self.d, self.value("query"), self.value("field"))
            for hit in hits:
                item = QListWidgetItem(hit["label"] + "\n" + hit["definition"], self.results)
                item.setData(Qt.UserRole, hit["path"])
                item.setToolTip("\n".join([hit["path"], *hit["attributes"]]))
            return f"{len(hits)} occurrences. Select a result to locate it."
        changes = state.compare_assemblies(self.d, self.value("first"), self.value("second"))
        for change, name, left, right in changes:
            item = QListWidgetItem(change + " · " + name, self.results)
            item.setData(Qt.UserRole, right or left)
            color = {"Added": (0.1, 0.8, 0.3), "Removed": (0.95, 0.16, 0.13)}.get(
                change, (0.98, 0.58, 0.08)
            )
            for path in (left, right):
                if path:
                    self.path_colors[path] = color
        self.window.refresh_scene()
        return f"{len(changes)} differences"

    def prepare(self):
        if "cleanup" in self.fields and self.value("cleanup"):
            return state.clear_unavailable(self.d)
        if self.kind in ("named_views", "reference_sets"):
            return self._sets()
        if self.kind == "assign_reference_set":
            return self._assign()
        if self.kind == "layers":
            return self._layers()
        if self.kind == "appearance":
            return self._appearance()
        if self.kind in ("hide_in_view", "show_in_view"):
            return self._visibility()
        if self.kind == "capture_scene":
            w, h = _resolution(self.value("width"), self.value("height"))
            if not self.value("path").lower().endswith(".png"):
                raise ValueError("Choose a PNG filename")
            projection = "perspective" if self.window.view.perspective else "orthographic"
            return f"{w} × {h} pixels · {projection}"
        return self._search()

    def _revert(self):
        if self.transient:
            self.transient = False
            v = self.window.view
            if self.kind == "named_views":
                restore(self.window, self.original)
            v.hidden = set(self.hidden)
            v.hidden_layers = set(self.original["hidden_layers"])
            v.isolation = self.isolated
            self.window.refresh_scene()

    def refresh(self):
        if self.building:
            return
        self._revert()
        try:
            if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
                raise ValueError("Stale command. Cancel and reopen it.")
            result = self.prepare()
            if isinstance(result, str):
                if self.change:
                    self.window.display()
                self.change = None
                text = result
            else:
                self.change = result
                self.preview(result)
                text = self.status(result)
            self.feedback.setText(text)
            self.feedback.setStyleSheet("")
            self.ok.setEnabled(True)
        except (ValueError, RuntimeError, ArithmeticError) as exc:
            self.invalid(exc)

    def apply_now(self, close=False):
        if self.change:
            if self.kind == "named_views" and self.value("action") in ("Save", "Update"):
                self.refresh()
            return super().apply_now(close)
        if self.kind == "capture_scene":
            try:
                capture_scene(self.window, **self.inputs(), viewport=self.viewport)
            except (RuntimeError, ValueError, OSError) as exc:
                self.invalid(exc)
                return
        self.transient = False
        self.window.cancel()
        self.window.view.changed.emit()

    def dispose(self):
        self._revert()
