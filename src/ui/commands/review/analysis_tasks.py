"""One read-only inspection panel, with picks and overlays in the existing viewport."""

from PySide6.QtCore import QPointF, Qt, QSignalBlocker
from PySide6.QtGui import QColor, QImage, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QGridLayout, QWidget

from analysis_tools import evaluate, PAIRS, SAMPLED
import Part
from analysis_tools.selection import resolve
from ui.catalog import ANALYSIS_COMMANDS as COMMANDS
from ui.editor import button, combo, label, row
from ui.task import Task

FILTERS = [
    ("body", "Bodies"),
    ("face", "Faces"),
    ("edge", "Edges"),
    ("curve", "Curves"),
    ("component", "Components"),
    ("point", "Points"),
    ("all", "All objects"),
]


class AnalysisTask(Task):
    def __init__(self, window, kind="measure_geometry"):
        super().__init__(window, kind, title="Analysis", apply=False)
        self.target.setText("Displayed XYZ    ·    " + self.d.units + "    ·    Read-only")
        self.saved_filter = window.filter.currentData()
        self.saved_selection = window.view.selected
        self.original_overlay = window.view.overlay
        self.overlay = AnalysisOverlay(self)
        self.result = None
        self.selections = ["", ""]
        self.slot = 0
        self.report = ""
        self.ok.hide()
        self.cancel.setText("Close")
        self.mode = combo(COMMANDS.items(), kind)
        self.mode.currentIndexChanged.connect(self.switch)
        self.form.addRow(self.mode)
        self.pick_filter = combo(FILTERS)
        self.pick_filter.currentIndexChanged.connect(
            lambda *_: window.set_filter(self.pick_filter.currentData())
        )
        self.form.addRow("Filter", self.pick_filter)
        self.pick = []
        self.labels = []
        self.lines = []
        for i, key in enumerate("AB"):
            b = button("Pick " + key, lambda j=i: self.arm(j))
            b.setCheckable(True)
            text = label("Select geometry")
            self.pick.append(b)
            self.labels.append(text)
            self.lines.append(row(b, text))
            self.form.addRow(self.lines[-1])
        self.clear = button("Clear", self.reset)
        self.swap = button("Swap A / B", self.exchange)
        self.rollup = button("Whole assembly", self.reset)
        self.form.addRow(row(self.clear, self.swap, self.rollup))
        self.field("plane", "ABS.XY", window.frame_options("plane"), text="Cut plane")
        self.field("offset", "0", text="Offset")
        self.field("axis", "ABS.Z", window.frame_options("axis"), text="Pull axis")
        self.field("reverse", False, text="Reverse pull")
        self.field("samples", "15", text="Samples")
        self.field("threshold", "2 mm", text="Thin below")
        self.field("bands", "8", text="Bands")
        self.field("rotation", "20 deg", text="Stripe angle")
        self.field("override", False, text="Use a trial density")
        self.field("density", "7.85", text="g/cm³")
        self.hint = label("")
        self.form.addRow(self.hint)
        self.metrics = QWidget()
        self.grid = QGridLayout(self.metrics)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setColumnStretch(0, 2)
        self.grid.setColumnStretch(1, 3)
        self.grid.setVerticalSpacing(5)
        self.form.addRow(self.metrics)
        self.notes = label("")
        self.form.addRow(self.notes)
        self.copy = button("Copy results", self.copy_results)
        self.layout_main.insertWidget(self.layout_main.count() - 1, self.copy)

    def start(self):
        self.window.view.overlay = self.overlay
        self.window.filter.currentIndexChanged.connect(self.filter_changed)
        if self.saved_selection:
            try:
                resolve(self.d, self.saved_selection)
                self.selections[0] = self.saved_selection
            except (ValueError, RuntimeError, Part.OCCError):
                pass
        self.building = False
        self.switch()

    def dispose(self):
        self.window.filter.currentIndexChanged.disconnect(self.filter_changed)
        self.window.set_filter(self.saved_filter)
        self.window.select(self.saved_selection)
        if self.window.view.overlay is self.overlay:
            self.window.view.overlay = self.original_overlay
        self.window.view.update()

    def filter_changed(self, *_):
        with QSignalBlocker(self.pick_filter):
            self.pick_filter.setCurrentIndex(
                self.pick_filter.findData(self.window.filter.currentData())
            )

    def switch(self, *_):
        if self.building:
            return
        k = self.mode.currentData()
        self.kind = k
        selected = {
            "measure_geometry": "edge",
            "minimum_distance": "face",
            "curve_comb": "edge",
            "deviation_analysis": "edge",
            "face_continuity": "face",
            "surface_curvature": "face",
            "draft_analysis": "face",
        }.get(k, "body")
        self.window.set_filter(selected)
        self.filter_changed()
        pair = k in PAIRS
        self.form.setRowVisible(self.lines[1], pair)
        self.swap.setVisible(pair)
        self.rollup.setVisible(k == "mass_properties")
        self.clear.setVisible(k != "mass_properties")
        for field, show in (
            ("plane", k == "section_analysis"),
            ("offset", k == "section_analysis"),
            ("axis", k == "draft_analysis"),
            ("reverse", k == "draft_analysis"),
            ("samples", k in SAMPLED),
            ("threshold", k == "wall_thickness"),
            ("bands", k == "reflection_lines"),
            ("rotation", k == "reflection_lines"),
            ("override", k == "mass_properties"),
        ):
            self.show_field(field, show)
        tip = {
            "measure_geometry": "Pick a circular edge or cylindrical face for diameter. Pick a straight edge for length.",
            "minimum_distance": "Choose two bodies, faces or edges. Linear and planar references also give an angle.",
            "compare_bodies": "Pick the baseline as A and revision as B. Earlier features can be selected in Part Navigator.",
            "mass_properties": "Uses assigned densities or the default 7.85 g/cm³. Whole assembly includes hidden solids and excludes suppressed and construction items.",
            "section_analysis": "Select a body. Positive offset follows the work-part plane normal.",
            "curve_comb": "Select an edge to display the sampled curvature comb.",
            "face_continuity": "Choose adjacent faces with corresponding boundary edges.",
            "deviation_analysis": "Select two curve edges. Each sample projects onto the opposite edge.",
            "draft_analysis": "Pick a face and choose a pull direction in the work part.",
            "surface_curvature": "Choose a face. Samples per parameter direction are restricted to its trimmed area.",
            "examine_geometry": "Inspect exact geometry for open boundaries and orientation problems.",
            "reflection_lines": "Choose a sheet, face or body. Orbit the part and follow the reflected stripes across seams.",
            "wall_thickness": "Choose a closed solid or one of its faces. Use the threshold to highlight thin areas and inspect the shortest sampled ray.",
        }
        self.hint.setText(tip[k])
        self.arm(int(pair and bool(self.selections[0]) and not self.selections[1]))
        self.refresh()

    def arm(self, i):
        self.slot = i
        for j, b in enumerate(self.pick):
            b.setChecked(i == j)
        self.window.prompt.setText(COMMANDS[self.kind] + "   ·   Pick " + ("A" if i == 0 else "B"))

    def reset(self):
        self.selections = ["", ""]
        self.arm(0)
        self.refresh()

    def exchange(self):
        self.selections.reverse()
        self.arm(int(bool(self.selections[0])))
        self.refresh()

    def take(self, uid):
        if self.building:
            return
        if self.kind in ("section_analysis", "draft_analysis"):
            key = "plane" if self.kind == "section_analysis" else "axis"
            if self.fields[key].findData(uid) >= 0:
                self.set_value(key, uid)
                return
        self.selections[self.slot] = uid
        if self.kind in PAIRS and not self.slot:
            self.arm(1)
        self.refresh()

    def refresh(self):
        if self.building:
            return
        self.result = None
        self.report = ""
        self.copy.setEnabled(False)
        self.show_field("density", self.kind == "mass_properties" and self.value("override"))
        while self.grid.count():
            obj = self.grid.takeAt(0).widget()
            obj.hide()
            obj.deleteLater()
        self.notes.clear()
        self.window.view.update()
        for i, text in enumerate(self.labels):
            text.setText(
                "Whole assembly" if not i and self.kind == "mass_properties" else "Select geometry"
            )
        try:
            if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
                raise ValueError("The model changed. Close the analysis and reselect geometry.")
            for i, uid in enumerate(self.selections):
                if uid and (not i or self.kind in PAIRS):
                    self.labels[i].setText(resolve(self.d, uid).label)
            self.result = evaluate(
                self.d,
                self.kind,
                *self.selections,
                plane=self.value("plane"),
                axis=self.value("axis"),
                reverse=self.value("reverse"),
                offset=self.value("offset"),
                samples=self.value("samples"),
                threshold=self.value("threshold"),
                bands=self.value("bands"),
                rotation=self.value("rotation"),
                density=self.value("density") if self.value("override") else None,
            )
        except (ValueError, RuntimeError, ArithmeticError, Part.OCCError) as exc:
            self.feedback.setText(str(exc))
            self.feedback.setStyleSheet("background:#fff1de;color:#843e10;")
            return
        rows = list(self.result.rows(self.d.units))
        for i, (title, value) in enumerate(rows):
            left = label(title)
            right = label(value)
            right.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            right.setStyleSheet("color:#125d65;font-weight:600;padding:3px;")
            self.grid.addWidget(left, i, 0)
            self.grid.addWidget(right, i, 1)
        self.notes.setText("\n".join(self.result.notes))
        self.feedback.setStyleSheet("")
        self.feedback.setText("   ·   ".join(rows[1] if rows[0][0] == "Geometry" else rows[0]))
        self.copy.setEnabled(True)
        self.report = "\n".join(
            [
                COMMANDS[self.kind],
                "Displayed XYZ",
                self.labels[0].text(),
                *([self.labels[1].text()] if self.kind in PAIRS else []),
                *(k + "\t" + v for k, v in rows),
                *self.result.notes,
            ]
        )

    def copy_results(self):
        if self.report:
            QApplication.clipboard().setText(self.report)

    def apply_now(self, close=False):
        self.window.cancel()


class AnalysisOverlay:
    def __init__(self, task):
        self.task = task
        self.reflection_cache = None

    def move(self, view, pos):
        pass

    def reflections(self, view, settings):
        import numpy as np
        from analysis_tools.reflection import stripes

        # The scene has just drawn. Read its projected, section-clipped cells,
        # retaining hidden layer filtering and original face IDs.
        scene = view.scene
        key = settings, scene.revision, scene._projection, scene._clip, view.width(), view.height()
        if self.reflection_cache and self.reflection_cache[0] == key:
            return self.reflection_cache[1]
        uid, bands, angle = settings
        owner, _, sub = uid.partition(":")
        layers = []
        bounds = []
        for item, pixels in zip(scene._display, scene._pixels):
            mesh = item.mesh
            if not len(mesh.triangles) or not item.opacity:
                continue
            selected = None
            if item.uid == owner or item.uid.startswith((owner + "@", owner + "/")):
                selected = (
                    (mesh.faces == int(sub[4:])) if sub.startswith("Face") else mesh.faces > 0
                )
                bounds.extend(mesh.bounds)
            layers.append((pixels, mesh.triangles, mesh.normals, selected))
        if not bounds:
            return None
        bounds = np.asarray(bounds)
        middle = (bounds.min(axis=0) + bounds.max(axis=0)) / 2
        point = view.project(tuple(map(float, middle)))
        z = float((middle - view.focus) @ np.asarray(view.camera.z))
        radius = max(1e-6, np.linalg.norm(np.ptp(bounds, axis=0)))
        w, h = view.width(), view.height()
        basis = (view.camera.x, view.camera.y, view.camera.z)
        rgba = stripes(
            layers, w, h, basis, view.scale, (point.x(), point.y(), z), radius, bands, angle
        )
        image = QImage(rgba.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
        self.reflection_cache = key, image
        return image

    def paint(self, view):
        result = self.task.result
        if not result:
            return
        frame = self.task.d.model.world[self.task.d.work]

        def project(p):
            return view.project(frame.local_point(p))

        painter = view.p
        painter.save()
        try:
            if result.reflection:
                image = self.reflections(view, result.reflection)
                if image is not None:
                    painter.drawImage(QPointF(), image)
            for points, color in result.paths:
                painter.setPen(QPen(QColor(color), 2))
                painter.drawPolyline(QPolygonF([project(p) for p in points]))
            for p, text, color in result.markers:
                pos = project(p)
                size = 5 if text else 3
                painter.setPen(QPen(QColor("#ffffff"), 1))
                painter.setBrush(QColor(color))
                painter.drawEllipse(pos, size, size)
                if text:
                    box = painter.fontMetrics().boundingRect(text).adjusted(-5, -3, 5, 3)
                    box.moveTo((pos + QPointF(6, 6)).toPoint())
                    painter.fillRect(box, QColor(color))
                    painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
        finally:
            painter.restore()
