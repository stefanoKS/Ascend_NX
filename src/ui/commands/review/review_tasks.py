"""Move Component options and temporary labels for the shared assembly view."""

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from assembly import review
from core.units import UNITS
from ui.editor import button, combo, label, row
from ui.task import Task
from ui.commands.assembly.motion_path import PATH_RULES, Witness, inspect as inspect_path


class MotionChecks:
    """Opt-in controls within Move Component. Ordinary moves keep their strict goals."""

    def __init__(self, task):
        self.task = task
        self.note = ""
        self.witness = None
        self.path = None
        task.path_colors = {}
        task.field("follow_mates", False, text="Follow free directions").setToolTip(
            "Solve a drag or numeric move using the available motion of the selected group."
        )
        task.field("hold_others", False, text="Hold other components").setToolTip(
            "Reject a solved position that moves another component outside the selected group."
        )
        task.field(
            "contact_rule", "Off", ["Off", "Report", "Enforce", *PATH_RULES], text="Check motion"
        ).setToolTip(
            "Report and Enforce check the endpoint. Path options solve intermediate poses including hidden solids."
        )
        task.field("minimum", 0, text="Minimum gap")
        task.field("path_step", "4 mm", text="Path step").setToolTip(
            "Approximate maximum travel between solved samples. Use shorter steps for narrow details."
        )
        self.help = label(
            "Endpoint only. Zero gap allows touching. Enforce blocks overlap and smaller gaps."
        )
        task.form.addRow(self.help)
        self.visibility()
        task.fields["contact_rule"].currentIndexChanged.connect(self.visibility)
        task.fields["copy"].toggled.connect(self.visibility)

    def visibility(self, *_):
        task = self.task
        check = task.value("contact_rule") != "Off"
        task.show_field("follow_mates", not task.value("copy"))
        task.show_field("hold_others", not task.value("copy"))
        task.show_field("minimum", check)
        inspect = task.value("contact_rule") in PATH_RULES
        task.show_field("path_step", inspect)
        self.help.setText(
            "Sampled path. Small features can be missed. Stop before uses the last accepted pose. "
            "Report path keeps the requested endpoint."
            if inspect
            else "Endpoint only. Zero gap allows touching. Enforce blocks overlap and smaller gaps."
        )
        task.form.setRowVisible(self.help, check)

    def clear(self):
        task = self.task
        view = task.window.view
        if self.witness and view.overlay is self.witness:
            view.overlay = None
        self.witness = None
        self.path = None
        task.path_colors = {}
        task.ok.setText("OK")
        task.apply.setText("Apply")

    def highlight(self, model, row, caption):
        self.witness = Witness(self.task, model, row, caption)
        self.task.window.view.overlay = self.witness
        return self.witness

    def move(self, cid, goal, *, duplicate=False, more=()):
        task, doc = self.task, self.task.d
        self.note = ""
        from assembly.kinematics.group_motion import members

        chosen = members(doc, cid, more, task.value("rigid_partners"))
        options = dict(
            more=chosen[1:],
            duplicate=duplicate,
            follow=task.value("follow_mates"),
            copy_mode=task.value("copy_mode"),
            hold_others=task.value("hold_others"),
            copy_sets=task.value("copy_sets"),
        )
        rule = task.value("contact_rule")
        if duplicate and rule in PATH_RULES:
            raise ValueError(
                "Use Report or Enforce on a copy. A new occurrence has no earlier pose."
            )
        change, names = review.move(doc, cid, goal, **options)
        if rule in PATH_RULES:
            change = inspect_path(
                self, cid, goal, change, lambda f: review.move(doc, cid, f, **options)[0]
            )
        additional = set(chosen) - {cid, *more}
        if additional:
            self.note += "\nRigid partners · " + ", ".join(
                task.cs[k]["name"] for k in chosen if k in additional
            )
        if duplicate:
            added = len(change.model.parts[doc.target].poses) - len(doc.active.poses)
            self.note += f"\n{added} copies · " + task.value("copy_mode")
        else:
            followers = review.moved_others(doc, change, chosen)
            if followers:
                self.note += f"\nAlso moving ({len(followers)}) · " + review.follower_names(
                    doc, followers
                )
        scale = UNITS[doc.units][0]
        if names:
            xyz = change.model.parts[doc.target].poses[cid].o
            coords = ", ".join(f"{n / scale:.5g}" for n in xyz)
            self.note += "\nFollowing " + ", ".join(names) + f" · parent XYZ ({coords}) {doc.units}"
        if rule != "Off" and rule not in PATH_RULES:
            rows = review.check_position(doc, change, task.value("minimum"))
            if not rows:
                self.note += "\nNo solid pairs changed position."
                return change
            nearest = rows[0]
            volume = nearest["volume_mm3"] / scale**3
            gap = nearest["gap_mm"] / scale
            result = (
                f"{volume:.5g} {doc.units}³ overlap" if volume else f"{gap:.5g} {doc.units} gap"
            )
            issue = sum(r["blocked"] for r in rows)
            self.highlight(change.model, nearest, "Position violation" if issue else "Closest pair")
            names = " ↔ ".join(change.model.label(nearest[k]) for k in ("a", "b"))
            message = f"{names} · {result}\n{len(rows)} pairs checked · {issue} violations"
            if issue and rule == "Enforce":
                raise ValueError("Position blocked · " + message)
            self.note += "\n" + message
        return change


def context_selector(task, choose):
    """Reuse the Work Context membership without restoring its camera or visibility."""
    model = task.d.model
    entries = [(item["name"], item["name"]) for item in model.contexts.values()]
    if not entries:
        return
    box = combo(entries, model.display.get("active_context", ""))

    def use():
        try:
            choose(review.context_paths(model, box.currentData()))
        except ValueError as exc:
            task.feedback.setText(str(exc))

    task.context_box = box
    task.use_context = button("Select context", use)
    task.form.addRow(row(box, task.use_context))


class _Labels:
    """Display-only leaders. Scene frames already account for Work Part and explosions."""

    def __init__(self, task):
        self.task = task
        self.scene = None
        self.centers = {}
        self.drawn = {}

    def move(self, view, pos):
        pass

    def update_centers(self):
        scene = self.task.window.scene_ids
        if scene is self.scene:
            return
        self.scene = scene
        boxes = {}
        for item in scene.values():
            path = item["path"]
            if path and path in self.task.items and not item["shape"].isNull():
                center = item["shape"].BoundBox.Center
                boxes.setdefault(path, []).append(item["frame"].point(tuple(center)))
        self.centers = {
            path: tuple(sum(axis) / len(points) for axis in zip(*points))
            for path, points in boxes.items()
        }

    def paint(self, view):
        self.update_centers()
        self.drawn = {}
        p = view.p
        p.save()
        try:
            metrics = p.fontMetrics()
            bounds = QRectF(view.rect()).adjusted(6, 32, -6, -8)
            focus = self.task.focus_path()
            for path in sorted(self.task.texts, key=lambda k: k != focus):
                if path not in self.centers:
                    continue
                pt = view.project(self.centers[path])
                if not bounds.contains(pt):
                    continue
                text = metrics.elidedText(
                    self.task.texts[path], Qt.ElideMiddle, max(48, view.width() // 3)
                )
                width = metrics.horizontalAdvance(text) + 16
                height = metrics.height() + 6
                for j in range(18):
                    y = pt.y() + (-1 if j % 2 == 0 else 1) * (18 + j // 2 * (height + 1))
                    x = pt.x() + 17 if pt.x() + 17 + width < bounds.right() else pt.x() - 17 - width
                    box = QRectF(x, y - height / 2, width, height)
                    if bounds.contains(box) and not any(box.intersects(b) for b in view.tags):
                        break
                else:
                    continue
                view.tags.append(box)
                self.drawn[path] = box
                color = QColor("#ae490e" if focus == path else "#005e68")
                p.setPen(QPen(color, 1.4))
                p.drawLine(pt, QPointF(box.center().x(), y))
                p.setBrush(color)
                p.drawEllipse(pt, 3, 3)
                p.setBrush(QColor(255, 255, 255, 240))
                p.drawRoundedRect(box, 4, 4)
                p.drawText(box, Qt.AlignCenter, text)
        finally:
            p.restore()


class ReviewTask(Task):
    """Transient label selection. Nothing is written to the model or the undo stack."""

    def __init__(self, window, kind="component_labels"):
        super().__init__(window, kind, title="Component Labels", apply=False)
        self.ok.hide()
        self.cancel.setText("Close")
        self.target.setText("Labels follow visible bodies until this panel closes.")
        self.original_overlay = window.view.overlay
        self.original_selection = window.view.selected
        self.labels = _Labels(self)
        self.texts = {}
        self.parts = {key: rec["name"] for key, rec in self.d.design.items()}
        self.field("display", "Occurrence", ["Occurrence", "Part", "Path", "Number"], text="Show")
        context_selector(self, self.select)
        self.members = QListWidget()
        self.members.setMinimumHeight(190)
        self.items = {}
        for i, path in enumerate(self.d.model.occurrences, 1):
            name = self.d.model.label(path)
            item = QListWidgetItem(f"{i}   {name}", self.members)
            item.setData(Qt.UserRole, path)
            item.setToolTip(name + "\n" + path)
            item.setCheckState(Qt.Checked)
            self.items[path] = item
        self.form.addRow(
            row(
                button("All", lambda: self.select(self.items)),
                button("None", lambda: self.select(())),
            )
        )
        self.form.addRow(self.members)
        self.note = label("")
        self.form.addRow(self.note)
        self.members.itemChanged.connect(self.input_changed)
        self.members.currentRowChanged.connect(self.input_changed)

    def start(self):
        self.window.view.overlay = self.labels
        super().start()

    def select(self, paths):
        with QSignalBlocker(self.members):
            for path, item in self.items.items():
                item.setCheckState(Qt.Checked if path in paths else Qt.Unchecked)
        self.input_changed()

    def take(self, uid):
        path = uid.partition(":")[0].partition("@")[0]
        if path not in self.items and path.startswith("F"):
            path = self.d.work
        if path in self.items:
            self.members.setCurrentItem(self.items[path])
            self.select(self.texts.keys() | set(self.d.model.paths(path)))

    def focus_path(self):
        item = self.members.currentItem()
        return item.data(Qt.UserRole) if item else ""

    def refresh(self):
        model = self.d.model
        mode = self.value("display")
        self.texts = {}
        for index, (path, item) in enumerate(self.items.items(), 1):
            if item.checkState() == Qt.Checked:
                self.texts[path] = {
                    "Occurrence": model.occurrences[path]["name"],
                    "Part": self.parts[model.owners[path]],
                    "Number": str(index),
                    "Path": model.label(path),
                }[mode]
        focus = self.focus_path()
        if focus:
            self.note.setText(model.label(focus) + "\nPart · " + self.parts[model.owners[focus]])
        self.labels.update_centers()
        number = len(self.texts.keys() & self.labels.centers.keys())
        self.feedback.setText(f"{number} visible components selected. Pick a body to identify it.")
        self.window.view.update()

    def dispose(self):
        view = self.window.view
        if view.overlay is self.labels:
            view.overlay = self.original_overlay
        view.selected = self.original_selection
