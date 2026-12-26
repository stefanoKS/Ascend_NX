"""Review related assembly constraints and solve a batch of direct value edits."""

import json

from PySide6.QtCore import QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QBrush, QColor, QPen
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from assembly.constraints import constraint_review as review
from assembly.constraints.constraint_refs import resolve, edge_kind
from assembly.components.deform import component_state
from core.design import index
from core.rigid import compose
from core.topology import display_name
from core.units import value_text
from .constraint_glyphs import draw
from .constraint_values import ValueButton
from ui.editor import label, row, button
from ui.task import Task


def direct_member(doc, path):
    path = path.partition("@")[0]
    prefix = doc.work + "/" if doc.work else ""
    if path.startswith(prefix):
        return path[len(prefix) :].partition("/")[0]
    return ""


def vector(point):
    return "(" + ", ".join(f"{v:.4g}" if abs(v) > 1e-7 else "0" for v in point) + ")"


def install_review_action(window, dialog, status, table, buttons):
    """Navigate from the freedom report using occurrence paths, including repeated names."""
    paths = tuple(window.doc.model.occurrences)
    epoch = window.doc.owner, window.doc.revision
    review_button = buttons.addButton("Review constraints", buttons.ButtonRole.ActionRole)
    review_button.setObjectName("review_mates")
    table.setSelectionBehavior(table.SelectionBehavior.SelectRows)
    table.setSelectionMode(table.SelectionMode.SingleSelection)

    def select(i, *_):
        review_button.setEnabled(i >= 0)
        if i >= 0:
            parent = paths[i].rpartition("/")[0]
            review_button.setText(
                "Make parent Work Part and review"
                if parent != window.doc.work
                else "Review constraints"
            )

    def open_row(*_):
        if epoch != (window.doc.owner, window.doc.revision):
            status.setText("The assembly changed. Reopen Degrees of Freedom.")
            review_button.setEnabled(False)
            return
        if window.editor:
            status.setText("Finish the current task before reviewing constraints.")
            return
        i = table.currentRow()
        if i < 0:
            return
        path = paths[i]
        parent = path.rpartition("/")[0]
        if window.doc.work != parent:
            window.switch_work(parent)
            if window.doc.work != parent:
                status.setText(window.prompt.text())
                return
        dialog.close()
        window.select(path)
        window.command("related_constraints")

    table.currentCellChanged.connect(select)
    table.cellDoubleClicked.connect(open_row)
    review_button.clicked.connect(open_row)
    selected = window.view.selected.partition("@")[0]
    if paths:
        table.setCurrentCell(paths.index(selected) if selected in paths else 0, 0)
    select(table.currentRow())


class RelatedTask(Task):
    def __init__(self, window, uid):
        super().__init__(window, "related_constraints")
        self.snapshot()
        self.selected = uid if uid in self.network.by_id else ""
        self.loaded = ""
        self.refs = []
        self.markers = []
        self.axes = []
        self.path_colors = {}
        # A Work Part reference marks its own bodies. Its unrelated children
        # must keep their normal colors, even when the Work Part is nested.
        self.exact_color_paths = {self.d.work}
        self.edits = {}
        self.approved = {}
        self.value_button = ValueButton(self)
        member = (
            self.network.by_id[uid]["moving"] if self.selected else uid if uid in self.cs else ""
        )
        from ui.commands.applications.structure_tasks import _distinct

        self.field(
            "member",
            member,
            [("", "All components"), *_distinct([(k, r["name"]) for k, r in self.cs.items()])],
            text="For",
        )
        self.field("scope", "Direct", review.SCOPES, text="Relations")
        self.field("which", "All", review.FILTERS, text="Status")
        self.where = QListWidget()
        self.where.setAccessibleName("Related constraints")
        self.where.setMinimumHeight(84)
        self.where.setMaximumHeight(146)
        self.where.currentRowChanged.connect(self.update_pair)
        self.where.itemDoubleClicked.connect(lambda *_: self.open_action("edit"))
        self.form.addRow(self.where)
        self.field("state", "Active", ["Active", "Suppressed", "Delete"], text="State")
        self.field("distance", "", text="Offset")
        self.field("angle", "", text="Angle")
        self.field("driver", "", text="Drive input")
        self.edit_button = button("Edit", lambda: self.open_action("edit"))
        self.reuse_button = button("Reuse", lambda: self.open_action("reuse_constraints"))
        self.revert = button("Revert row", lambda: self.discard(False))
        self.form.addRow(row(self.edit_button, self.reuse_button, self.revert))
        self.discard_all = button("Revert all changes", lambda: self.discard(True))
        self.form.addRow(self.discard_all)
        self.effects = label("")
        self.form.addRow(self.effects)
        self.field("update_arrangements", False, text="Update affected arrangements")
        self.field("disconnect", False, text="Disconnect dependent drives")
        self.detail = label("")
        self.form.addRow(self.detail)
        self.drive_button = button("Show drive input", self.show_driver)
        self.form.addRow(self.drive_button)
        self.field("directions", True, text="Show motion directions")
        self.directions = label("")
        self.form.addRow(self.directions)
        self.ok.hide()
        self.apply.hide()
        self.cancel.setText("Close")
        window.view.overlay = self

    def snapshot(self):
        self.graph = self.d.design
        self.part = self.graph[self.d.target]
        self.cs = index(self.part["components"])
        self.mates = self.part["mates"]
        self.network = review.Network(self.part, self.d.active)
        self.nodes = self.d.nodes

    def take(self, path):
        key = direct_member(self.d, path)
        if key in self.cs:
            self.set_value("member", key)
        elif path in self.network.by_id:
            self.selected = path
            if path not in index(self.refs):
                for key, value in (("member", ""), ("which", "All"), ("scope", "Direct")):
                    self.silent(key, value)
            self.refresh()

    def silent(self, key, value):
        with QSignalBlocker(self.fields[key]):
            self.set_value(key, value)

    def show_driver(self):
        target = self.network.drive_input(self.selected)
        if not target:
            return
        self.selected = target
        self.silent("which", "All")
        member = self.value("member")
        if member:
            for scope in ("Drivers", "Connected"):
                if target in index(self.network.related(member, scope)):
                    self.silent("scope", scope)
                    break
            else:
                self.silent("member", "")
        self.refresh()
        if self.where.currentItem():
            self.where.scrollToItem(self.where.currentItem())
        if not self.fields["driver"].isHidden():
            self.fields["driver"].setFocus()
            self.fields["driver"].selectAll()

    def update_pair(self, i):
        if not self.building and 0 <= i < len(self.refs):
            self.selected = self.refs[i]["id"]
            self.refresh()

    def discard(self, all_rows):
        if all_rows:
            self.edits.clear()
        else:
            self.edits.pop(self.loaded, None)
        self.loaded = ""
        self.input_changed()

    def collect(self):
        if self.loaded:
            m = self.network.by_id[self.loaded]
            patch = {}
            for key in ("state", *review.editable(m)):
                value = self.value(key)
                if str(value) != str(review.current(m, key)):
                    patch[key] = value
            if patch:
                self.edits[self.loaded] = patch
            else:
                self.edits.pop(self.loaded, None)
        dirty = bool(self.edits)
        self.apply.setVisible(dirty)
        self.ok.setVisible(dirty)
        self.cancel.setText("Cancel" if dirty else "Close")
        self.form.setRowVisible(self.discard_all, dirty)

    def load(self, m):
        mid = m["id"] if m else ""
        keys = ["state", *review.editable(m)] if m else []
        if self.loaded != mid:
            for key in keys:
                self.silent(key, self.edits.get(mid, {}).get(key, review.current(m, key)))
            self.loaded = mid
        for key in ("state", "distance", "angle", "driver"):
            self.show_field(
                key, key in keys and (key == "state" or self.value("state") != "Delete")
            )
        self.edit_button.setEnabled(bool(m) and not self.edits)
        self.reuse_button.setEnabled(bool(m) and not self.edits)
        self.revert.setEnabled(mid in self.edits)

    def authorizations(self):
        arranged, drives = review.impact(self.part, self.edits)
        lines = []
        pending = tuple((k, v["state"]) for k, v in self.edits.items() if "state" in v)
        for key, rows, prefix in (
            ("update_arrangements", arranged, "Remove deleted constraints from"),
            ("disconnect", drives, "Disconnect drives on"),
        ):
            signature = (pending, tuple(r.get("id", r["name"]) for r in rows))
            if self.approved.get(key) != signature:
                self.silent(key, False)
                self.approved[key] = signature
            self.show_field(key, bool(rows))
            if rows:
                lines.append(prefix + " · " + ", ".join(r["name"] for r in rows))
        self.form.setRowVisible(self.effects, bool(lines))
        self.effects.setText("\n".join(lines))

    def refresh_rows(self, solved, conflicts):
        member = self.value("member")
        self.show_field("scope", bool(member))
        self.refs = list(
            self.network.rows(member, self.value("scope"), self.value("which"), self.edits)
        )
        keys = [m["id"] for m in self.refs]
        if self.selected not in keys:
            self.selected = keys[0] if keys else ""
        with QSignalBlocker(self.where):
            scroll = self.where.verticalScrollBar().value()
            rebuilt = keys != [
                self.where.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.where.count())
            ]
            if rebuilt:
                self.where.clear()
            for i, m in enumerate(self.refs):
                mid = m["id"]
                if mid in conflicts:
                    status = "Conflict"
                elif mid not in solved.by_id:
                    status = "Delete"
                else:
                    status = solved.status(solved.by_id[mid])
                title = m["name"] + " · " + status
                item = QListWidgetItem(self.where) if rebuilt else self.where.item(i)
                item.setText(("• " if mid in self.edits else "") + title)
                item.setData(Qt.ItemDataRole.UserRole, mid)
                item.setToolTip(
                    m["kind"] + " · " + self.name(m["moving"]) + " ↔ " + self.name(m["reference"])
                )
                if mid in conflicts:
                    item.setForeground(QColor("#a4322a"))
                elif mid in self.edits:
                    item.setForeground(QColor("#04716c"))
                else:
                    item.setForeground(QBrush())
            if self.selected:
                self.where.setCurrentRow(keys.index(self.selected))
                if rebuilt:
                    self.where.scrollToItem(self.where.currentItem())
                else:
                    self.where.verticalScrollBar().setValue(scroll)
        self.load(self.network.by_id.get(self.selected))

    def name(self, cid):
        return self.cs[cid]["name"] if cid else "Work Part"

    def describe_pair(self, m, model, part, network):
        self.markers = []
        self.path_colors = {}
        self.detail.clear()
        self.form.setRowVisible(self.drive_button, False)
        if not m:
            return
        built = model.parts[self.d.target]
        table = network.cs
        desc = [m["kind"] + " · " + (network.status(m) if m["id"] in network.by_id else "Delete")]
        for field, key, rgb in (("moving", "local", "#087d75"), ("reference", "remote", "#c95715")):
            cid = m[field]
            path = "/".join(filter(None, (self.d.work, cid)))
            self.path_colors[path] = QColor(rgb).getRgbF()[:3]
            name = self.name(cid)
            prefix = table[cid]["definition"] if cid else self.d.target
            target = component_state(built, model.parts, table[cid]) if cid else built
            names = {r["id"]: r["name"] for r in self.graph[prefix]["features"]}
            names.update({k: r["name"] for k, r in self.nodes.items()})
            ids = [key] + ([key + "2"] if m.get(key + "2") else [])
            if key == "remote" and m.get("about"):
                ids.append("about")
            for tag in ids:
                ref = m[tag]
                root, _, suffix = ref.partition(".")
                title = names.get(root, root)
                if suffix:
                    title += " · " + (edge_kind(ref) or display_name(suffix))
                if tag == "about":
                    title = "Angle axis · " + title
                desc.append(name + " / " + title)
                try:
                    frame = resolve(target, ref)
                    if cid:
                        frame = compose(built.poses[cid], frame)
                    self.markers.append((frame, rgb, name))
                except (KeyError, ValueError):
                    desc[-1] += " · unavailable"
        drive = m.get("motion", {})
        if drive:
            source = drive.get("source")
            if source in network.by_id:
                desc.append(drive["kind"] + " driven by " + network.by_id[source]["name"])
                mid = network.drive_input(m["id"])
                if mid:
                    self.drive_button.setText("Show drive input · " + network.by_id[mid]["name"])
                    self.form.setRowVisible(self.drive_button, True)
            if m["id"] in built.motion_values:
                unit = "angle" if m["kind"] == "Hinge" else "length"
                measured = value_text((built.motion_values[m["id"]], unit), self.d.units)
                desc.append("Joint value · " + measured)
                for key in ("minimum", "maximum"):
                    if key in drive:
                        desc.append(key.capitalize() + " · " + str(drive[key]))
            followers = [
                r["name"] for r in part["mates"] if r.get("motion", {}).get("source") == m["id"]
            ]
            if followers:
                desc.append("Drives · " + ", ".join(followers))
        saved = [a["name"] for a in part.get("arrangements", ()) if m["id"] in index(a["mates"])]
        if saved:
            desc.append("Saved in · " + ", ".join(saved))
        self.detail.setText("\n".join(desc))

    def mobility(self, cid, model, part, network):
        self.axes = []
        self.directions.clear()
        if not cid:
            return
        built = model.parts[self.d.target]
        lines = [self.name(cid)]
        if cid not in built.poses:
            self.directions.setText(self.name(cid) + " · Suppressed")
            return
        total = built.freedom[cid]
        lines.append(f"{total} remaining degree" + ("" if total == 1 else "s") + " of freedom")
        record = network.cs[cid]
        if record.get("fixed"):
            lines.append("Fixed in parent")
        elif cid in network.sources:
            parents = network.sources[cid] or ("",)
            rule = "Mirrored" if record.get("mirror_rule") else "Pattern"
            lines.append(rule + " placement from " + ", ".join(self.name(k) for k in parents))
        elif record.get("placement_rule"):
            lines.append("Driven placement")
        path = network.path(cid)
        if len(path) > 1:
            lines.append("Support path · " + " → ".join(self.name(k) for k in path))
        elif not path and not record.get("hand_driver"):
            lines.append("No path of active mates or placements to fixed geometry")
        if self.value("directions") and total:
            try:
                q = self.change.result.quantities if self.change else self.d.result.quantities
                self.axes = review.axes(part, built, model.parts, q, cid)
                lines.append("Instantaneous directions in the Work Part")
                for a in self.axes:
                    if a.kind == "Slide":
                        lines.append("Slide · " + vector(a.direction))
                    else:
                        extra = f" · {a.advance:.5g} mm/rad" if abs(a.advance) > 1e-6 else ""
                        lines.append(
                            "Turn · "
                            + vector(a.direction)
                            + " at "
                            + vector(a.origin)
                            + " mm"
                            + extra
                        )
            except (KeyError, ValueError, ArithmeticError) as exc:
                lines.append("Directions unavailable · " + str(exc))
        self.directions.setText("\n".join(lines))

    def refresh(self):
        if self.building:
            return
        if self.epoch != (self.d.owner, self.d.revision, self.d.work):
            self.value_button.hide()
            self.markers = []
            self.axes = []
            self.path_colors = {}
            self.invalid("Stale command. Cancel and reopen it.")
            return
        self.collect()
        self.authorizations()
        self.change = None
        error = None
        if self.edits:
            try:
                self.change = review.plan(
                    self.d,
                    self.edits,
                    update_arrangements=self.value("update_arrangements"),
                    disconnect=self.value("disconnect"),
                )
            except (ValueError, RuntimeError, ArithmeticError) as exc:
                error = exc
        model = self.change.model if self.change else self.d.model
        part = json.loads(self.change.design)[self.d.target] if self.change else self.part
        net = review.Network(part, model.parts[self.d.target]) if self.change else self.network
        self.refresh_rows(net, getattr(error, "relations", ()))
        m = net.by_id.get(self.selected, self.network.by_id.get(self.selected))
        self.describe_pair(m, model, part, net)
        cid = self.value("member") or (m["moving"] if m else "")
        self.mobility(cid, model, part, net)
        self.value_button.show_record(m if not self.edits else None)
        if error:
            self.invalid(error)
            return
        self.feedback.setStyleSheet("")
        self.ok.setEnabled(self.change is not None)
        self.apply.setEnabled(self.change is not None)
        note = f"{len(self.refs)} related constraints"
        if self.edits:
            note += f" · {len(self.edits)} edited"
        self.feedback.setText(note)
        self.window.display(self.change)

    def after_commit(self, uid, close):
        self.edits.clear()
        self.loaded = ""
        self.approved.clear()
        self.snapshot()
        self.building = True
        try:
            if close:
                self.window.cancel()
            self.window.sync()
        finally:
            if not close:
                self.building = False
        if not close:
            self.refresh()
            self.feedback.setText(
                "Changes applied together. Select another constraint to continue."
            )

    def move(self, view, pos):
        pass

    def paint(self, view):
        p = view.p
        p.save()
        try:
            if len(self.markers) > 1:
                p.setPen(QPen(QColor("#798ba4"), 1.5))
                p.drawLine(view.project(self.markers[0][0].o), view.project(self.markers[-1][0].o))
            for n, (frame, rgb, title) in enumerate(self.markers):
                point = view.project(frame.o)
                p.setPen(QPen(QColor(rgb), 2.6))
                p.drawEllipse(point, 6 + n * 2, 6 + n * 2)
                p.drawLine(point, view.project(frame.point((0, 0, 42 / view.scale))))
                p.drawText(point + QPointF(10, -12 + n * 18), title)
            draw(view, self.axes)
        finally:
            p.restore()

    def open_action(self, kind):
        if self.epoch != (self.d.owner, self.d.revision, self.d.work):
            self.refresh()
            return
        if not self.selected or self.edits:
            return
        m = self.network.by_id[self.selected]
        w = self.window
        w.cancel()
        if kind == "reuse_constraints":
            w.select("/".join(filter(None, (w.doc.work, m["moving"]))))
        else:
            w.select(m["id"])
        w.command(kind)

    def dispose(self):
        self.value_button.dispose()
        self.path_colors = {}
        self.window.view.overlay = None
