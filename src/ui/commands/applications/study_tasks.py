"""Clearance studies in the shared assembly viewport and transaction lifecycle."""

from itertools import combinations, islice
from math import comb

from PySide6.QtCore import QPointF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHeaderView,
    QListWidget,
    QListWidgetItem,
    QProgressDialog,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
)

from assembly.kinematics import studies
from core.frames import Frame, ZERO
from core.rigid import compose, pose, relative, unpack
from core.units import UNITS
from ui.editor import button, combo, label, row
from ui.commands.review.review_tasks import context_selector
from ui.task import Task


PAGE = 80
FILTERS = [
    "All pairs",
    "Penetration",
    "Contact",
    "Clearance",
    "Below tolerance",
    "Excluded",
    "Reviewed",
    "Unreviewed",
]
CHECKED = Qt.CheckState.Checked
UNCHECKED = Qt.CheckState.Unchecked


class _Connector:
    def __init__(self, doc):
        self.doc = doc
        self.points = []

    def move(self, view, pos):
        pass

    def paint(self, view):
        if not self.points:
            return
        frame = self.doc.model.world[self.doc.work]
        a, b = (view.project(frame.local_point(p)) for p in self.points)
        painter = view.p
        painter.save()
        try:
            for width, ink in ((5, "#ffffff"), (2, "#364457")):
                painter.setPen(QPen(QColor(ink), width))
                painter.drawLine(a, b)
            painter.setPen(QPen(QColor("#ffffff"), 1.5))
            for p, color, r in ((a, "#005d66", 6), (b, "#c55310", 4)):
                painter.setBrush(QColor(color))
                painter.drawEllipse(p, r, r)
        finally:
            painter.restore()


class StudyTask(Task):
    def __init__(self, window, kind="clearance_studies"):
        super().__init__(window, kind)
        self.setFixedWidth(418)
        self.original_selection = window.view.selected
        self.original_overlay = window.view.overlay
        self.connector = _Connector(self.d)
        self.target.setText(f"Displayed assembly   ·   {self.d.units}   ·   Includes hidden solids")
        self.scale = UNITS[self.d.units][0]
        self.available = studies.options(self.d)
        self.loaded = None
        self.record = None
        self.current = False
        self.visible_rows = []
        self.selected_pair = None
        self.field("study", "", [], text="Study")
        self.field("name", "", text="Name")
        self.field("tolerance", "0.1 mm", text="Minimum gap")
        self.field("delete", False, text="Delete this study and its results")
        self.components = QListWidget()
        self.components.setFixedHeight(104)
        self.components.itemChanged.connect(self.input_changed)
        self.selection_count = label("")
        self.form.addRow(
            row(
                self.selection_count,
                button("All", lambda: self.choose(True)),
                button("None", lambda: self.choose(False)),
            )
        )
        self.form.addRow(self.components)
        context_selector(self, self.select_context)
        self.run = button("Run study", self.run_study, True)
        self.export = button("Export CSV", self.export_report)
        self.form.addRow(row(self.run, self.export))
        self.summary = label("")
        self.form.addRow(self.summary)
        self.filter = combo([(s, s) for s in FILTERS])
        self.filter.currentIndexChanged.connect(self.filter_changed)
        self.page = QSpinBox()
        self.page.setMinimum(1)
        self.page.setPrefix("Page ")
        self.page.valueChanged.connect(self.show_pairs)
        self.form.addRow(row(self.filter, self.page))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Skip", "Component pair", "Status", "Measure"])
        self.table.horizontalHeaderItem(3).setToolTip(
            f"Minimum distance in {self.d.units} or penetrating volume in {self.d.units}³"
        )
        self.table.verticalHeader().hide()
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for col, width in ((0, 43), (2, 84), (3, 97)):
            self.table.setColumnWidth(col, width)
        self.table.setFixedHeight(202)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.currentCellChanged.connect(self.review_pair)
        self.table.itemChanged.connect(self.exclude_pair)
        self.form.addRow(self.table)
        self.detail = label("")
        self.form.addRow(self.detail)
        self.bookmark = button("Bookmark pair", self.remember)
        self.restore = button("Recall view", self.recall)
        self.form.addRow(row(self.bookmark, self.restore))
        self.flag = button("Mark reviewed", self.mark)
        self.reset = button("Reset flags", self.reset_flags)
        self.reset.setToolTip(
            "Clear all reviewed marks for this study. Keep results, exclusions and bookmark."
        )
        self.redraw = button("Refresh graphics", self.refresh_graphics)
        self.redraw.setToolTip(
            "Redraw the selected pair at the current camera without a new measurement."
        )
        self.form.addRow(row(self.flag, self.reset))
        self.form.addRow(self.redraw)

    def start(self):
        self.window.view.overlay = self.connector
        saved = studies.records(self.d)
        self.populate(saved[0]["id"] if saved else "")
        self.building = False
        self.refresh()

    def dispose(self):
        view = self.window.view
        if view.overlay is self.connector:
            view.overlay = self.original_overlay
        view.selected = self.original_selection

    def populate(self, uid):
        box = self.fields["study"]
        with QSignalBlocker(box):
            box.clear()
            box.addItem("+ New study", "")
            for rec in studies.records(self.d):
                box.addItem(rec["name"], rec["id"])
            self.set_value("study", uid)
        self.loaded = None

    def load(self, uid):
        self.building = True
        try:
            rec = studies.find(self.d, uid) if uid else {}
            self.loaded = uid
            self.selected_pair = None
            self.pending = rec.get("result")
            self.review = rec.get("review")
            self.reviewed = rec.get("reviewed", [])
            self.excluded = set(map(tuple, rec.get("excluded", [])))
            self.set_value("delete", False)
            self.show_field("delete", bool(uid))
            names = {r["name"].casefold() for r in studies.records(self.d)}
            number = 1
            while f"study {number}" in names:
                number += 1
            self.set_value("name", rec.get("name", f"Study {number}"))
            self.initial["tolerance"] = rec.get("tolerance", "0.1 mm")
            self.set_value("tolerance", self.initial["tolerance"])
            selected = set(rec.get("paths", self.available))
            self.components.clear()
            self.items = {}
            labels = (self.pending or {}).get("labels", {})
            for p in [*self.available, *sorted(selected - self.available.keys())]:
                text = self.available.get(p, "Missing · " + labels.get(p, p))
                item = QListWidgetItem(text, self.components)
                item.setToolTip(text + "\n" + (p or "Root"))
                item.setCheckState(CHECKED if p in selected else UNCHECKED)
                if p not in self.available:
                    item.setForeground(QColor("#a3410c"))
                self.items[p] = item
            self.filter.setCurrentIndex(0)
            self.page.setValue(1)
        finally:
            self.building = False

    def choose(self, enabled):
        with QSignalBlocker(self.components):
            for path, item in self.items.items():
                item.setCheckState(CHECKED if enabled and path in self.available else UNCHECKED)
        self.input_changed()

    def select_context(self, paths):
        if self.value("delete"):
            return
        with QSignalBlocker(self.components):
            for path, item in self.items.items():
                item.setCheckState(
                    CHECKED if path in self.available and path in paths else UNCHECKED
                )
        self.input_changed()

    def take(self, uid):
        if self.building or self.value("delete"):
            return
        ref = uid.partition(":")[0]
        path = (
            ref.partition("@")[0]
            if "@" in ref
            else ref
            if ref in self.d.model.world
            else self.d.work
        )
        with QSignalBlocker(self.components):
            for p, item in self.items.items():
                if p in self.available and (p == path or path and p.startswith(path + "/")):
                    item.setCheckState(CHECKED)
                    self.components.setCurrentItem(item)
        self.input_changed()

    def prepare(self):
        uid = self.value("study")
        if uid != self.loaded:
            self.load(uid)
        remove = self.value("delete")
        for widget in (self.fields["name"], self.fields["tolerance"], self.components, self.table):
            widget.setEnabled(not remove)
        self.run.setEnabled(False)
        self.export.setEnabled(False)
        self.restore.setEnabled(False)
        self.bookmark.setEnabled(False)
        self.current = False
        self.record = None
        paths = [p for p, item in self.items.items() if item.checkState() == CHECKED]
        self.selection_count.setText(f"{len(paths)} components")
        if remove:
            return studies.delete(self.d, uid)
        selected = set(paths)
        excluded = [(a, b) for a, b in self.excluded if a in selected and b in selected]
        record = studies.draft(
            self.d,
            self.value("name"),
            paths,
            uid=uid or None,
            tolerance=self.value("tolerance"),
            excluded=excluded,
        )
        if self.pending:
            record["result"] = self.pending
        if self.review:
            record["review"] = self.review
        record = studies.reset_flags(record)
        if self.reviewed:
            record["reviewed"] = self.reviewed
        change = studies.plan(self.d, record)
        self.record = record
        return change

    def preview(self, change):
        if self.record is None:
            self.summary.setText(
                "Apply or OK removes this study. All component geometry is retained."
            )
        else:
            state = studies.status(self.d, self.record)
            self.current = state == "Current"
            self.run.setEnabled(True)
            self.export.setEnabled(self.current)
            self.restore.setEnabled(self.current and bool(self.review))
            total = comb(len(self.record["paths"]), 2)
            skipped = len(self.record["excluded"])
            if self.current:
                c = self.pending["counts"]
                self.summary.setText(
                    f"{total} pairs   ·   {skipped} excluded   ·   {c['tested']} tested\n"
                    f"Penetrations {c['penetration']}   ·   Contacts {c['contact']}   ·   "
                    f"Gaps {c['clearance']}\nPositive gaps below the minimum   {c['below']}"
                    f"   ·   Reviewed {len(self.reviewed)}/{c['tested']}"
                )
            else:
                self.summary.setText(
                    f"{state}   ·   {total} pairs   ·   {skipped} excluded   ·   {total - skipped} to test"
                )
        if not self.current and self.filter.currentData() not in ("All pairs", "Excluded"):
            with QSignalBlocker(self.filter):
                self.filter.setCurrentIndex(0)
        self.show_pairs()

    def status(self, change):
        if self.record is None:
            return "Deletion pending. Cancel to keep this study."
        if self.current:
            return "Current results. Select a pair to review it. Apply saves the study."
        if self.pending:
            return "Stale results. Run again to update measurements before export."
        return "Check Skip to exclude a pair. Run calculates measurements. Apply saves the study."

    def invalid(self, exc):
        self.record = None
        self.current = False
        self.export.setEnabled(False)
        self.run.setEnabled(False)
        self.summary.setText("Stale results" if getattr(self, "pending", None) else "")
        self.show_pairs()
        super().invalid(exc)

    def run_study(self):
        if not self.record:
            return
        dialog = QProgressDialog("Measuring component pairs…", "Cancel", 0, 1000, self)
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.setMinimumDuration(500)

        def progress(i, n):
            dialog.setValue(i * 1000 // n)
            return not dialog.wasCanceled()

        try:
            measured = studies.measure(self.d, self.record, progress)
            self.pending = measured["result"]
            self.reviewed = measured.get("reviewed", [])
            self.input_changed()
        except (ValueError, RuntimeError) as exc:
            self.feedback.setText(str(exc))
        finally:
            dialog.close()
            dialog.deleteLater()

    def export_report(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Export clearance study", "Clearance.csv", "CSV (*.csv)"
        )
        if path:
            try:
                dest = studies.export_csv(self.d, self.record, path)
                self.feedback.setText(f"Saved {len(self.pending['rows'])} pairs to {dest.name}")
            except (ValueError, OSError) as exc:
                self.feedback.setText(str(exc))

    def after_commit(self, uid, close):
        if close:
            self.window.cancel()
        self.window.sync()
        if not close:
            self.populate(uid)
            self.refresh()
            self.apply.setEnabled(False)
            self.feedback.setText("Study saved." if uid else "Study deleted.")

    def filter_changed(self, *_):
        if self.building:
            return
        with QSignalBlocker(self.page):
            self.page.setValue(1)
        self.show_pairs()

    def pair_rows(self):
        if not self.record:
            return 0, ()
        mode = self.filter.currentData()
        if self.current:
            result = self.pending
            if mode == "All pairs":
                return len(result["rows"]), result["rows"]
            if mode in ("Reviewed", "Unreviewed"):
                flags = set(map(tuple, self.reviewed))
                marked = mode == "Reviewed"
                count = len(flags) if marked else result["counts"]["tested"] - len(flags)
                return count, (
                    r
                    for r in result["rows"]
                    if r["kind"] != "Excluded" and ((r["a"], r["b"]) in flags) == marked
                )
            below = mode == "Below tolerance"
            count = result["counts"]["below" if below else mode.lower()]
            return count, (
                r for r in result["rows"] if (r.get("below") if below else r["kind"] == mode)
            )
        skip = set(map(tuple, self.record["excluded"]))
        paths = self.record["paths"]
        if mode == "Excluded":
            return len(skip), (dict(a=a, b=b, kind="Excluded") for a, b in sorted(skip))
        if mode != "All pairs":
            return 0, ()
        return comb(len(paths), 2), (
            dict(a=a, b=b, kind="Excluded" if (a, b) in skip else "Pending")
            for a, b in combinations(paths, 2)
        )

    def show_pairs(self, *_):
        if self.building:
            return
        count, rows = self.pair_rows()
        with QSignalBlocker(self.page):
            self.page.setMaximum(max(1, (count + PAGE - 1) // PAGE))
            self.page.setVisible(count > PAGE)
        offset = (self.page.value() - 1) * PAGE
        self.visible_rows = list(islice(rows, offset, offset + PAGE))
        selected = -1
        flags = set(map(tuple, self.reviewed)) if self.current else set()
        with QSignalBlocker(self.table):
            self.table.setRowCount(0)
            self.table.setRowCount(len(self.visible_rows))
            for i, r in enumerate(self.visible_rows):
                a, b = r["a"], r["b"]
                skip = QTableWidgetItem()
                skip.setCheckState(CHECKED if r["kind"] == "Excluded" else UNCHECKED)
                self.table.setItem(i, 0, skip)
                names = self.available[a] + "\n" + self.available[b]
                status = r["kind"]
                if r.get("below"):
                    status = "Below min."
                if (a, b) in flags:
                    names = "✓ " + names
                if status == "Penetration":
                    measure = f"{r['volume_mm3'] / self.scale**3:.6g} {self.d.units}³"
                elif "gap_mm" in r:
                    measure = f"{r['gap_mm'] / self.scale:.6g} {self.d.units}"
                else:
                    measure = "—"
                for j, value in enumerate((names, status, measure), 1):
                    item = QTableWidgetItem(value)
                    item.setToolTip(names + "\n" + a + "\n" + b)
                    if status in ("Penetration", "Below min."):
                        item.setForeground(QColor("#a33c12"))
                    self.table.setItem(i, j, item)
                self.table.setRowHeight(i, 42)
                if (a, b) == self.selected_pair:
                    selected = i
            self.table.setCurrentCell(selected, 1)
        self.review_pair(selected)

    def exclude_pair(self, item):
        if item.column() != 0:
            return
        r = self.visible_rows[item.row()]
        pair = r["a"], r["b"]
        if item.checkState() == CHECKED:
            self.excluded.add(pair)
        else:
            self.excluded.discard(pair)
            self.excluded.discard(pair[::-1])
        self.input_changed()

    def review_pair(self, i, *_):
        pair = None
        self.connector.points = []
        self.detail.setText("")
        if 0 <= i < len(self.visible_rows):
            r = self.visible_rows[i]
            a, b = pair = r["a"], r["b"]
            text = self.available[a] + "   /   " + self.available[b]
            if self.current and r["kind"] != "Excluded":
                self.connector.points = r["points_mm"]
                text += (
                    f"\n{r['kind']}   ·   {r['gap_mm'] / self.scale:.7g} {self.d.units} gap"
                    f"   ·   {r['volume_mm3'] / self.scale**3:.7g} {self.d.units}³ overlap"
                )
            self.detail.setText(text)
        self.selected_pair = pair
        self.bookmark.setEnabled(self.current and pair is not None)
        tested = self.current and pair is not None and pair not in self.excluded
        self.flag.setEnabled(tested)
        self.flag.setText("Unmark" if tested and list(pair) in self.reviewed else "Mark reviewed")
        self.reset.setEnabled(self.current and bool(self.reviewed))
        self.redraw.setEnabled(tested)
        entries = []
        for original in self.window.scene_ids.values():
            item = dict(original)
            if pair and item["path"] in pair and item["shape"].Solids:
                color = (0.05, 0.62, 0.64) if item["path"] == pair[0] else (0.97, 0.51, 0.17)
                item.update(color=color, context=False)
            entries.append(item)
        self.window.view.scene.set_items(entries)
        self.window.view.update()

    def mark(self):
        if not self.current or not self.selected_pair:
            return
        try:
            study = studies.mark(
                self.d,
                self.record,
                self.selected_pair,
                list(self.selected_pair) not in self.reviewed,
            )
        except ValueError as exc:
            self.invalid(exc)
            return
        self.reviewed = study.get("reviewed", [])
        self.input_changed()

    def reset_flags(self):
        self.reviewed = []
        self.input_changed()
        self.feedback.setText(
            "Review flags cleared. Apply saves the reset. Measurements are retained."
        )

    def refresh_graphics(self):
        if not self.current or studies.status(self.d, self.record) != "Current":
            self.refresh()
            return
        self.window.refresh_scene()
        self.review_pair(self.table.currentRow())
        self.feedback.setText("Pair graphics refreshed. Measurements are unchanged.")

    def remember(self):
        view = self.window.view
        camera = Frame(view.focus, view.camera.x, view.camera.y, view.camera.z)
        world = compose(self.d.model.world[self.d.work], camera)
        self.review = dict(
            pair=list(self.selected_pair),
            mode=self.filter.currentData(),
            camera=pose(world),
            pan=[view.pan.x(), view.pan.y()],
            scale=view.scale,
        )
        self.input_changed()
        self.feedback.setText("Pair and view bookmarked. Apply saves this review.")

    def recall(self):
        r = self.review
        pair = tuple(r["pair"])
        self.filter.setCurrentIndex(self.filter.findData(r["mode"]))
        _, rows = self.pair_rows()
        index = next((i for i, item in enumerate(rows) if (item["a"], item["b"]) == pair), None)
        if index is None and r["mode"] in ("Reviewed", "Unreviewed"):
            # A change to manual review marks does not invalidate the saved camera or pair.
            self.filter.setCurrentIndex(0)
            _, rows = self.pair_rows()
            index = next((i for i, item in enumerate(rows) if (item["a"], item["b"]) == pair), None)
        if index is None:
            self.feedback.setText("The saved pair is no longer in this filter.")
            return
        self.page.setValue(index // PAGE + 1)
        self.table.setCurrentCell(index % PAGE, 1)
        camera = relative(self.d.model.world[self.d.work], unpack(r["camera"]))
        view = self.window.view
        view.camera = Frame(ZERO, camera.x, camera.y, camera.z)
        view.focus = camera.o
        view.pan = QPointF(*r["pan"])
        view.scale = r["scale"]
        view.update()
