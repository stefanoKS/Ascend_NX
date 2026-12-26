"""Create, inspect, place and repair 3D product annotations on displayed occurrences."""

from PySide6.QtCore import QPointF, QSignalBlocker
from core.design import ROOT, index
from core import display
from annotations3d import records as rec
from annotations3d.anchors import MEASURES, PLANES, PAIRS, supports, pick
from annotations3d.labels import _frame
from ui.catalog import ANNOTATION_COMMANDS
from ui.commands.review.display_tasks import snapshot, restore
from ui.editor import label, button
from ui.task import Task


def choices(opts, current):
    if current and all(k != current for k, _ in opts):
        return [(current, "Unavailable · select again"), *opts]
    return opts or [("", "None available")]


class AnnotationTask(Task):
    def __init__(self, window, kind, uid=None):
        rows = window.doc.model.annotations
        edit = kind == "edit"
        if edit:
            kind = rows[uid]["kind"]
        super().__init__(window, kind, uid if edit else None, apply=False)
        self.target.setText(
            "3D model   ·   " + self.d.design[ROOT]["name"] + "   /   " + self.d.units
        )
        self.transient = False
        self.armed = False
        self.rows_model = rows
        self.views = [v["name"] for v in self.d.model.display.get("views", [])]
        items = [
            (k, row["name"] + ("  ·  detached" if row["errors"] else "")) for k, row in rows.items()
        ]
        selected = uid if uid in rows else next(iter(rows), "")
        if kind == "annotation_views":
            self.original = snapshot(window)
            self.form.addRow(
                label(
                    "Store an orientation and visibility in Named Views. Annotations assigned to it appear when that orientation is restored."
                )
            )
            self.field(
                "action",
                "Restore" if self.views else "Save",
                ["Save", "Restore", "Update", "Delete"],
            )
            self.field(
                "entry", self.views[0] if self.views else "", self.views or [("", "None saved")]
            )
            self.field("name", "")
        elif kind == "annotation_rules":
            rules = {**rec.RULES, **self.d.model.annotation_rules}
            self.field("style", rules["style"], rec.STYLES)
            self.field("precision", rules["precision"], text="Decimals")
            self.field("units", rules["units"], ("mm", "in"))
            self.field(
                "require_tolerance",
                rules["require_tolerance"],
                text="Flag dimensions without deviations",
            )
            self.field("clear_overrides", False, text="Replace all local styles")
        elif kind in ("manage_annotations", "check_annotations"):
            if kind == "manage_annotations":
                self.field("action", "Edit", ("Edit", "Hide", "Show", "Delete"))
            else:
                self.ok.setText("Edit selected")
                self.cancel.setText("Close")
            self.field("entry", selected, choices(items, selected), text="Annotation")
        else:
            self._annotation(items, uid)
        self.summary = label("")
        self.form.addRow(self.summary)

    def _faces(self, target):
        if target:
            try:
                return [(k, n) for k, n, _ in supports(self.d.model, target)]
            except ValueError:
                pass
        return [("Body", "Whole body")]

    def _annotation(self, items, uid):
        kind = self.kind
        model = self.d.model
        data = self.d.design[ROOT].get("annotations", {})
        raw = index(data.get("items", [])).get(self.uid, {})
        args = {**rec.COMMON, **rec.FIELDS[kind], **raw}
        bodies = []
        for path in model.world:
            for fid, r in model.at(path).outputs.items():
                if model.at(path).shapes[fid].Faces:
                    bodies.append((path + "@" + fid, model.label(path) + " / " + r["name"]))
        visible = {
            i["path"] + "@" + i["feature"]
            for i in self.window.scene_ids.values()
            if i.get("pickable", True)
        }
        bodies.sort(key=lambda pair: pair[0] not in visible)
        if not raw:
            selected = self.window.view.selected
            key = display.canonical(self.d.work, selected)
            keys = [k for k, _ in bodies]
            if key not in keys:
                key = next((k for k in keys if k.partition("@")[0] == key), keys[0] if keys else "")
            args["target"] = key
            if key and ":" in selected:
                args["face"] = pick(model, key, selected.partition(":")[2])
            if kind == "annotation_dimension" and ":" in args["face"]:
                args["measure"] = "Diameter"
            if kind == "inspection_datum":
                used = {r.get("label") for r in self.rows_model.values()}
                args["label"] = next(
                    (k for k in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if k not in used), "A1"
                )
            if kind == "linked_annotation" and uid in self.rows_model:
                args["source"] = uid
            if (
                kind in ("inspection_datum", "feature_control", "surface_finish")
                and args["face"] == "Body"
            ):
                args["face"] = next((k for k, _ in self._faces(key) if k == "Top"), "Body")
        number = 1
        existing = {r["name"] for r in self.rows_model.values()}
        base = ANNOTATION_COMMANDS[kind]
        while f"{base} {number}" in existing:
            number += 1
        self.field("name", raw.get("name", f"{base} {number}"))
        self.form.addRow(label("Pick a body or a face. Targets use the complete occurrence path."))
        self.bound = {}
        self.field("target", args["target"], choices(bodies, args["target"]))
        self._face_field("target", "face", args)
        if kind == "annotation_dimension":
            self.field("measure", args["measure"], MEASURES, text="Readout")
            self.field(
                "other",
                args["other"],
                choices([("", "Choose second body"), *bodies], args["other"]),
                text="Second",
            )
            self._face_field("other", "face2", args)
            self.field("upper", args["upper"], text="Upper dev.")
            self.field("lower", args["lower"], text="Lower dev.")
            self.field("fit", args["fit"], text="Fit label")
            self.form.addRow(
                label(
                    "Lengths use the local extents. Distance uses the closest points. Angle uses the two outward normals. Fit labels are entered manually."
                )
            )
        elif kind == "inspection_datum":
            self.field("label", args["label"], text="Datum label")
        elif kind == "feature_control":
            self.field("control", args["control"], rec.CONTROLS)
            self.field("tolerance", args["tolerance"])
            refs = [("", "None")] + [
                (k, r["label"] + "  ·  " + r["name"])
                for k, r in self.rows_model.items()
                if r["kind"] == "inspection_datum"
            ]
            for name in ("primary", "secondary", "tertiary"):
                self.field(name, args[name], choices(refs, args[name]))
        else:
            if "source" in args:
                sources = [("", "Choose an annotation")] + [
                    (k, n) for k, n in items if k != self.uid
                ]
                self.field("source", args["source"], choices(sources, args["source"]))
                self.form.addRow(label("Use {source} in the text for the current linked value."))
            self.field("text", args["text"])
            self.form.addRow(label("Use {name} for the feature and {path} for the occurrence."))
        self.field(
            "view",
            args["view"],
            choices([("", "All orientations"), *((v, v) for v in self.views)], args["view"]),
            text="Model view",
        )
        self.field("plane", args["plane"], PLANES)
        self.field("flip", args["flip"], text="Flip plane directions")
        self.field("dx", args["dx"], text="Across (px)")
        self.field("dy", args["dy"], text="Up (px)")
        self.place_button = button("Place Label in View", self.place)
        self.form.addRow(self.place_button)
        self.field("style", args["style"], ("Inherit", *rec.STYLES))
        self.field("hidden", args["hidden"], text="Hide annotation")

    def _face_field(self, body, face, args):
        self.field(
            face,
            args[face],
            choices(self._faces(args[body]), args[face]),
            text="Face" if face == "face" else "Second face",
        )
        self.bound[body] = args[body]

    def _update_faces(self):
        for key, face in (("target", "face"), ("other", "face2")):
            if key not in self.fields or self.bound[key] == self.value(key):
                continue
            self.bound[key] = self.value(key)
            box = self.fields[face]
            with QSignalBlocker(box):
                box.clear()
                for k, n in self._faces(self.bound[key]):
                    box.addItem(n, k)

    def take(self, uid):
        if uid in self.rows_model:
            if "entry" in self.fields and self.kind != "annotation_views":
                self.set_value("entry", uid)
            elif "source" in self.fields:
                self.set_value("source", uid)
            elif self.active in ("primary", "secondary", "tertiary"):
                self.set_value(self.active, uid)
            return
        if "target" not in self.fields:
            return
        key = display.canonical(self.d.work, uid)
        pair = (
            self.kind == "annotation_dimension"
            and self.value("measure") in PAIRS
            and self.active in ("other", "face2")
        )
        body, face = ("other", "face2") if pair else ("target", "face")
        try:
            support = pick(self.d.model, key, uid.partition(":")[2])
        except ValueError as exc:
            self.window.prompt.setText(str(exc))
            return
        if self.set_value(body, key):
            self.set_value(face, support)

    def place(self):
        self.armed = not self.armed
        self.place_button.setText(
            "Click a Label Position…" if self.armed else "Place Label in View"
        )

    def place_from_view(self, pos):
        if not self.armed:
            return False
        self.place()
        view = self.window.view
        item = next((i for i in view.annotation_items if i["preview"]), None)
        if not item:
            self.window.prompt.setText("Preview a visible annotation before placing it")
            return True
        x, y = _frame(view, item)
        pts = [view.project(p) for p in item["points"]]
        delta = QPointF(pos) - sum(pts, QPointF()) / len(pts)
        det = x.x() * y.y() - x.y() * y.x()
        self.building = True
        self.set_value("dx", round((delta.x() * y.y() - delta.y() * y.x()) / det))
        self.set_value("dy", round((x.x() * delta.y() - x.y() * delta.x()) / det))
        self.building = False
        self.input_changed()
        return True

    def prepare(self):
        self.summary.clear()
        if self.kind == "annotation_views":
            self.dispose()
            action = self.value("action")
            self.show_field("name", action == "Save")
            self.show_field("entry", action != "Save")
            name = self.value("name" if action == "Save" else "entry")
            if action == "Restore":
                view = display.saved_view(self.d, name)
                if not view:
                    raise ValueError("Select a saved view")
                self.transient = True
                restore(self.window, view)
                return "Previewing " + name
            return display.named_view(self.d, name, snapshot(self.window), action=action)
        if self.kind == "annotation_rules":
            args = self.inputs()
            if not str(args["precision"]).isdecimal():
                raise ValueError("Enter whole decimal places")
            args["precision"] = int(args["precision"])
            return rec.rules(self.d, **args)
        if self.kind in ("check_annotations", "manage_annotations"):
            uid = self.value("entry")
            row = self.rows_model.get(uid)
            if not row:
                raise ValueError("No annotations to inspect")
            if self.kind == "check_annotations" or self.value("action") == "Edit":
                issues = rec.issues(self.d.model)
                self.summary.setText("\n".join([row["text"], *issues]))
                return f"{len(self.rows_model)} annotations  ·  {len(issues)} issues"
            return rec.manage(self.d, uid, self.value("action"))
        self._update_faces()
        args = self.inputs()
        if "measure" in args:
            pair = args["measure"] in PAIRS
            self.show_field("face2", pair)
            self.show_field("other", pair)
        for k in ("dx", "dy"):
            args[k] = float(args[k])
        return rec.plan(self.d, self.kind, args.pop("name"), self.uid, **args)

    def preview(self, c):
        if not isinstance(c, str):
            self.window.display(c)
        elif self.kind == "manage_annotations":
            self.window.display()

    def status(self, c):
        if isinstance(c, str):
            return c
        issues = rec.issues(c.model)
        if self.kind in rec.FIELDS:
            row = c.model.annotations[c.uid]
            self.summary.setText("\n".join(row["issues"]))
            return row["text"][:160]
        self.summary.setText("\n".join(issues))
        return f"{len(c.model.annotations)} annotations  ·  {len(issues)} issues"

    def apply_now(self, close=False):
        if isinstance(self.change, str):
            if self.kind == "annotation_views":
                self.transient = False
                self.window.cancel()
            else:
                uid = self.value("entry")
                self.window.cancel()
                self.window.select(uid)
                self.window.command("edit")
            return
        if self.kind == "annotation_views":
            self.refresh()
        return super().apply_now(True)

    def dispose(self):
        if self.transient:
            self.transient = False
            restore(self.window, self.original)
