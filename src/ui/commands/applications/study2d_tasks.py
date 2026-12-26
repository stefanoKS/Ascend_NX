"""Study editor and a disposable 2D field overlay in the shared viewport."""

from math import hypot
import numpy as np
import Part
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF

from core.frames import add, dot, mul, sub
from core.geometry_datums import face_token
from studies2d import native
from studies2d.mechanics import Mesh, FIXTURES, SIDES
from studies2d.layout import DEFAULTS as OPT, optimize
from studies2d.snapshot import snapshot
from ui.editor import row, button, label, combo
from ui.task import Task


def _ink(value, density):
    v = max(0.0, min(1.0, float(value)))
    if density:
        return QColor(round(241 - 210 * v), round(247 - 154 * v), round(250 - 134 * v), 226)
    colors = ((23, 65, 139), (19, 162, 184), (244, 211, 78), (209, 57, 46))
    i = min(int(v * 3), 2)
    s = v * 3 - i
    return QColor(*(round(x * (1 - s) + y * s) for x, y in zip(colors[i], colors[i + 1])), 225)


def _at(view, frame, pos):
    # Intersect the camera ray with the original study plane in either projection.
    delta = QPointF(pos) - QPointF(view.width() / 2, view.height() / 2) - view.pan
    local = (delta.x() / view.scale, -delta.y() / view.scale, 0.0)
    origin = add(view.focus, view.camera.vector(local))
    ray = view.camera.z
    if view.perspective:
        ray = sub(ray, mul(sub(origin, view.focus), 1 / view.eye_distance))
    den = dot(ray, frame.z)
    if abs(den) < 1e-6:
        return None
    hit = add(origin, mul(ray, dot(sub(frame.o, origin), frame.z) / den))
    return frame.local_point(hit)[:2]


def _arrow(p, a, b, ink):
    delta = b - a
    n = hypot(delta.x(), delta.y())
    if n < 0.01:
        return
    direction = delta / n
    side = QPointF(direction.y(), -direction.x()) * 4
    p.setPen(QPen(ink, 2))
    p.setBrush(ink)
    p.drawLine(a, b)
    p.drawPolygon(QPolygonF([b, b - direction * 8 + side, b - direction * 8 - side]))


def _ends(c, side):
    if side in ("Left", "Right"):
        x = 0 if side == "Left" else c.w
        return (x, 0), (x, c.h)
    y = 0 if side == "Bottom" else c.h
    return (0, y), (c.w, y)


class Field:
    def __init__(self, panel):
        self.panel = panel
        self.probe = None

    def move(self, view, pos):
        p = self.panel
        if p.mesh is None:
            return
        previous = self.probe
        self.probe = None
        if not p.deformed.isChecked():
            cell = p.cell_at(pos)
            if cell is not None:
                x, y = cell
                self.probe = x + y * p.mesh.case.nx
        if previous != self.probe:
            view.update()

    def paint(self, view):
        task = self.panel
        m = task.mesh
        if m is None:
            return
        result = task.result
        first = task.prepared
        c = m.case
        p = view.p

        def project(x, y):
            return view.project(first.position(x, y))

        points = m.points
        scale = 0.0
        if result and task.deformed.isChecked() and result.maximum > 0:
            scale = 0.08 * min(c.w, c.h) / result.maximum
            points = points + result.u * scale
        screen = [project(x, y) for x, y in points]
        data, unit = task.field_data()
        density = unit == "density"
        protected = first.layout.protected if first.layout else None
        lo, hi = (
            (0.0, 1.0)
            if density or data is None
            else (min(0.0, float(data.min())), float(data.max()))
        )
        values = np.zeros(len(m.cells)) if data is None else (data - lo) / max(1e-24, hi - lo)
        grid = QPen(QColor(32, 54, 72, 128), 0.7) if task.grid.isChecked() else Qt.NoPen
        p.save()
        try:
            for i, indices in enumerate(m.cells):
                p.setPen(grid)
                if protected is not None and protected[i]:
                    p.setPen(QPen(QColor("#ffb844"), 1.8))
                color = _ink(values[i], density) if data is not None else QColor(191, 220, 233, 210)
                if data is None and protected is not None and protected[i]:
                    color = QColor(252, 224, 164, 225)
                p.setBrush(color)
                p.drawPolygon(QPolygonF([screen[j] for j in indices]))
            a, b = map(lambda v: project(*v), _ends(c, c.fixed))
            p.setPen(QPen(QColor("#15764c"), 4))
            if c.fixture != "Pin and roller":
                p.drawLine(a, b)
            for pt in [a, b]:
                p.setBrush(QColor("#e4f7ed"))
                p.drawEllipse(pt, 4, 4)
            a, b = _ends(c, c.loaded)

            def at(t):
                return project(a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))

            red = QColor("#b52825")
            p.setPen(QPen(red, 3))
            p.drawLine(at(c.start), at(c.end))
            factor = min(c.w, c.h) / hypot(c.fx, c.fy)
            direction = project(c.fx * factor, c.fy * factor) - project(0, 0)
            direction *= 28 / max(1e-9, hypot(direction.x(), direction.y()))
            for t in np.linspace(c.start, c.end, 5):
                pt = at(t)
                _arrow(p, pt - direction, pt, red)
            pt = project(0, 0)
            for tip, name in [(project(c.w * 0.2, 0), "X"), (project(0, c.h * 0.25), "Y")]:
                _arrow(p, pt, tip, QColor("#1d324e"))
                p.drawText(tip + QPointF(4, -4), name)
            if data is not None:
                p.fillRect(QRectF(12, 12, 274, 72), QColor(252, 253, 255, 234))
                p.setPen(QColor("#183751"))
                suffix = f" · shape ×{scale:.3g}" if scale else ""
                p.drawText(QPointF(20, 31), f"{task.field_choice.currentText()}  {unit}" + suffix)
                for i in range(100):
                    p.fillRect(QRectF(20 + i * 2.55, 39, 3, 9), _ink(i / 99, density))
                p.drawText(QPointF(20, 69), f"{lo:.4g}")
                p.drawText(QPointF(208, 69), f"{hi:.4g}")
                if not scale and self.probe is not None and self.probe < len(data):
                    p.drawText(QPointF(87, 69), f"#{self.probe + 1}   {data[self.probe]:.5g}")
        finally:
            p.restore()


class StudyTask(Task):
    def __init__(self, window, kind):
        super().__init__(window, kind)
        self.optimizing = kind == "material_layout"
        self.original_filter = window.filter.currentData()
        self.previous = window.view.overlay
        self.overlay = Field(self)
        self.mesh = self.result = self.layout_result = self.prepared = None
        self.solved = None
        self.refinement = None
        self.preview_key = None
        self.reference_result = None
        self.pins = set()
        self.last_source = None
        self.default = {**native.DEFAULTS, **(OPT if self.optimizing else {})}
        records = self.d.design[self.d.target]["features"]
        self.sources = [
            (r["id"], r["name"])
            for r in reversed(records)
            if r["id"] in self.d.active.shapes
            and self.d.active.shapes[r["id"]].Faces
            and r["id"] not in self.d.active.facets
        ]
        selected, _, subname = window.view.selected.partition(":")
        self.default["source"] = (
            selected
            if selected in dict(self.sources)
            else self.sources[0][0]
            if self.sources
            else ""
        )
        if subname.startswith("Face") and selected == self.default["source"] and selected:
            try:
                self.default["face"] = face_token(self.d.active.shapes[selected], subname)
            except ValueError:
                pass
        self.saved = combo([], "")
        self.form.addRow("Saved study", self.saved)
        self.field("name", "")
        self.field("remove", False, text="Remove this saved study")
        self.field(
            "source",
            self.default["source"],
            self.sources or [("", "Select rectangle")],
            text="Body",
        )
        self.field("face", "", [], text="Study face")
        self.field("axis", "", [("", "Automatic")] + window.frame_options("axis"), text="Local X")
        self.field("thickness", self.default["thickness"], text="Sheet thickness")
        self.form.addRow(
            label(
                "Rectangle only · linear, isotropic plane stress. The solid depth sets thickness. No out-of-plane loads, contact or safety assessment."
            )
        )
        for key, title, options in (
            ("young", "Young E · MPa", None),
            ("poisson", "Poisson ratio", None),
            ("fixed", "Support side", SIDES),
            ("fixture", "Fixture", FIXTURES),
            ("loaded", "Load side", SIDES),
            ("fx", "Total Fx · N", None),
            ("fy", "Total Fy · N", None),
            ("load_start", "Edge start · 0–1", None),
            ("load_end", "Edge end · 0–1", None),
            ("columns", "Columns", None),
            ("rows", "Rows", None),
        ):
            self.field(key, self.default[key], options, text=title)
        self.form.addRow(
            label(
                "Green marks supports. Red arrows show the load on the edge interval, measured from the lower or left end."
            )
        )
        if self.optimizing:
            for key, title in (
                ("fraction", "Material fraction"),
                ("filter_radius", "Filter · cells"),
                ("iterations", "Iteration limit"),
                ("threshold", "Solid cutoff"),
            ):
                self.field(key, self.default[key], text=title)
            self.protect = button("Protect cells", lambda: None)
            self.protect.setCheckable(True)
            self.clear_pins = button("Clear added", self.clear_protected)
            self.form.addRow(row(self.protect, self.clear_pins))
            self.form.addRow(
                label(
                    "Amber cells are preserved. Enable Protect cells and click the original grid to toggle additional cells."
                )
            )
            self.field("snapshot", False, text="Add a separate solid reference beside the study")
        metrics = ["Displacement", "X displacement", "Y displacement"]
        metrics = (
            (["Material"] + metrics)
            if self.optimizing
            else metrics + ["von Mises", "Stress X", "Stress Y", "Shear XY"]
        )
        self.field_choice = combo([(m, m) for m in metrics], metrics[0])
        self.field_choice.currentIndexChanged.connect(lambda *_: window.view.update())
        self.form.addRow("Cell field", self.field_choice)
        from PySide6.QtWidgets import QCheckBox

        self.deformed = QCheckBox("Magnified shape")
        self.grid = QCheckBox("Grid")
        self.grid.setChecked(True)
        for box in (self.deformed, self.grid):
            box.toggled.connect(lambda *_: window.view.update())
        self.form.addRow(row(self.deformed, self.grid))
        self.notes = label("")
        self.form.addRow(self.notes)
        self.solve_button = button("Run layout" if self.optimizing else "Solve", self.run, True)
        self.refine_button = button("Compare ×2", self.refine)
        self.refine_button.setVisible(not self.optimizing)
        self.layout_main.insertWidget(
            self.layout_main.count() - 2, row(self.solve_button, self.refine_button)
        )
        self.rebuild_saved()
        self.saved.currentIndexChanged.connect(self.load)
        self.load()
        window.set_filter("face")
        window.view.overlay = self.overlay

    def rebuild_saved(self, preferred=None):
        self.records = {r["name"]: r for r in self.d.design[self.d.target].get("studies2d", [])}
        self.saved.blockSignals(True)
        self.saved.clear()
        self.saved.addItem("New study", "")
        for name, r in self.records.items():
            if r["mode"] == self.kind:
                self.saved.addItem(name, name)
        if self.optimizing:
            for name, r in self.records.items():
                if r["mode"] != self.kind:
                    self.saved.addItem("From static · " + name, name)
        if preferred is None and self.saved.count() > 1:
            self.saved.setCurrentIndex(1)
        else:
            self.saved.setCurrentIndex(max(0, self.saved.findData(preferred)))
        self.saved.blockSignals(False)

    def load(self, *_):
        before = self.building
        self.building = True
        entry = self.records.get(self.saved.currentData(), {})
        self.original = entry.get("name") if entry.get("mode") == self.kind else None
        prefix = "Layout " if self.optimizing else "Static "
        existing = {n.casefold() for n in self.records}
        name = next(
            prefix + str(i)
            for i in range(1, len(existing) + 2)
            if (prefix + str(i)).casefold() not in existing
        )
        self.set_value("name", self.original or name)
        self.set_value("remove", False)
        self.fields["remove"].setEnabled(bool(self.original))
        args = {**self.default, **entry.get("args", {})}
        for k, value in args.items():
            if k in ("face", "protected"):
                continue
            if k in self.fields and not self.set_value(k, value):
                self.fields[k].addItem("Missing · reselect", value)
                self.set_value(k, value)
        self.last_source = None
        self.update_faces(args["face"])
        self.pins = {tuple(x) for x in args.get("protected", [])}
        self.pin_grid = args.get("protected_grid", "")
        if self.optimizing:
            self.set_value("snapshot", False)
            self.protect.setChecked(False)
        self.solved = None
        self.building = before
        if not before:
            self.input_changed()

    def update_faces(self, desired=None):
        key = self.value("source")
        if self.last_source == key:
            return
        self.last_source = key
        shape = self.d.active.shapes.get(key)
        box = self.fields["face"]
        box.blockSignals(True)
        box.clear()
        if shape is not None:
            for i, f in enumerate(shape.Faces, 1):
                if isinstance(f.Surface, Part.Plane):
                    try:
                        token = face_token(shape, f"Face{i}")
                    except ValueError:
                        continue
                    box.addItem(token if " " not in token else f"Plane · Face {i}", token)
        if desired and self.original and box.findData(desired) < 0:
            box.addItem("Missing · reselect", desired)
        if not box.count():
            box.addItem("Choose planar face", "")
        box.setCurrentIndex(max(0, box.findData(desired or "Top")))
        box.blockSignals(False)
        self.show_field("thickness", shape is None or not shape.Solids)

    def take(self, uid):
        source, _, subname = uid.partition(":")
        if self.active == "axis" and self.set_value("axis", uid):
            return
        if source not in dict(self.sources):
            return
        self.set_value("source", source)
        if subname.startswith("Face"):
            try:
                key = face_token(self.d.active.shapes[source], subname)
                if not self.set_value("face", key):
                    raise ValueError("Choose a rectangular plane")
            except ValueError as exc:
                self.invalid(exc)

    def clear_protected(self):
        self.pins.clear()
        self.input_changed()

    def cell_at(self, pos):
        c = self.mesh.case
        p = _at(self.window.view, self.prepared.frame, pos)
        if p and 0 <= p[0] < c.w and 0 <= p[1] < c.h:
            return int(p[0] / self.mesh.dx), int(p[1] / self.mesh.dy)

    def place_from_view(self, pos):
        if self.optimizing and self.protect.isChecked() and self.mesh is not None:
            key = self.cell_at(pos)
            if key:
                x, y = key
                if not self.mesh.protected[x + self.mesh.case.nx * y]:
                    self.pin_grid = f"{self.mesh.case.nx}x{self.mesh.case.ny}"
                    self.pins.symmetric_difference_update([key])
                    self.input_changed()
            return True
        return False

    def prepare(self):
        self.reference_result = None
        self.notes.setText("")
        self.solve_button.setEnabled(False)
        self.refine_button.setEnabled(False)
        if self.value("remove"):
            self.mesh = None
            return native.plan(self.d, self.kind, "", None, original=self.original)
        self.update_faces()
        args = {k: self.value(k) for k in self.default if k != "protected"}
        if self.optimizing:
            args["protected"] = [list(k) for k in sorted(self.pins)]
            if self.pins:
                args["protected_grid"] = self.pin_grid
        if self.d.active.shapes.get(args["source"]) and self.d.active.shapes[args["source"]].Solids:
            args.pop("thickness", None)
        self.args = args
        name = self.value("name")
        c = native.plan(self.d, self.kind, name, args, original=self.original)
        self.prepared = native.prepare(
            c.model.parts[self.d.target], c.result.quantities, self.kind, args
        )
        self.mesh = Mesh(self.prepared.case)
        self.preview_key = {k: v for k, v in args.items() if k != "threshold"}
        if self.solved != self.preview_key:
            self.result = self.layout_result = self.refinement = None
            self.solved = None
        self.solve_button.setEnabled(True)
        if not self.optimizing and len(self.mesh.cells) <= 1024 and self.result is None:
            self.solve()
        if self.result is not None:
            if self.optimizing and self.value("snapshot"):
                body, self.reference_result = snapshot(self.mesh, self.prepared, self.layout_result)
                c = native.plan(
                    self.d, self.kind, name, args, original=self.original, reference=body
                )
            self.refine_button.setEnabled(not self.optimizing)
        return c

    def solve(self):
        if self.optimizing:
            self.layout_result = optimize(self.mesh, self.prepared.layout)
            self.result = self.layout_result.solution
        else:
            self.result = self.mesh.solve()
        self.refinement = None
        self.solved = self.preview_key

    def run(self):
        if self.mesh is None or self.value("remove"):
            return
        try:
            self.solve()
            self.refresh()
        except (ArithmeticError, ValueError, RuntimeError) as exc:
            self.invalid(exc)

    def refine(self):
        try:
            fine = self.mesh.refined()
            self.refinement = fine.solve()
            self.notes.setText(self.summary())
        except (ValueError, ArithmeticError, RuntimeError) as exc:
            self.notes.setText(str(exc))

    def field_data(self):
        if self.result is None:
            return None, ""
        key = self.field_choice.currentData()
        if key == "Material":
            return self.layout_result.densities, "density"
        if "displacement" in key.lower():
            avg = self.result.u[self.mesh.cells].mean(axis=1)
            if key == "Displacement":
                return np.linalg.norm(avg, axis=1), "mm"
            return avg[:, 0 if key.startswith("X") else 1], "mm"
        if key == "von Mises":
            return self.result.equivalent, "MPa"
        return self.result.stress[:, ["Stress X", "Stress Y", "Shear XY"].index(key)], "MPa"

    def summary(self):
        m = self.mesh
        c = m.case
        r = self.result
        lines = [f"Local {c.w:.5g} × {c.h:.5g} × {c.thickness:.5g} mm · {len(m.cells)} cells"]
        if self.optimizing:
            lines.append(
                f"{self.prepared.layout.protected.sum()} preserved · {len(self.pins)} marked"
            )
        if r is not None:
            x, y = r.reaction.sum(axis=0)
            lines.extend(
                [
                    f"Reaction ({x:.5g}, {y:.5g}) N",
                    f"Force residual {np.linalg.norm(r.force_residual):.3g} N",
                    f"Moment residual {r.moment_residual:.3g} N mm",
                    f"Load mean ({r.loaded_u[0]:.5g}, {r.loaded_u[1]:.5g}) mm",
                    f"Compliance {r.compliance:.6g} N mm",
                ]
            )
            if self.refinement:
                fine = self.refinement
                change = 100 * abs(r.compliance / fine.compliance - 1)
                lines.append(
                    f"{c.nx * 2} × {c.ny * 2} mesh · compliance {fine.compliance:.6g} N mm · change {change:.3g}%"
                )
            if self.layout_result:
                design = self.layout_result
                lines.append(
                    f"Baseline {design.history[0]:.6g} N mm · best step {design.best_step}/{len(design.history) - 1}"
                )
                lines.append(
                    "Density change below 0.005" if design.converged else "Iteration limit reached"
                )
                if self.reference_result:
                    binary = self.reference_result
                    fraction = np.mean(design.densities >= self.prepared.layout.threshold)
                    lines.append(
                        f"Reference fraction {fraction:.4g} · binary compliance {binary.compliance:.5g} N mm"
                    )
                    lines.append(
                        "Independent reference solid. Retained cells rechecked, excluded from default STEP."
                    )
            if r.small_strain_warning:
                lines.append("Center strain exceeds 1%. Review the small-strain assumption.")
        return "\n".join(lines)

    def status(self, c):
        if self.value("remove"):
            return "Remove this recipe. Independent references remain."
        self.notes.setText(self.summary())
        if not self.result:
            return "Review supports and loads, then run the study"
        if self.optimizing:
            r = self.layout_result
            return f"Density fraction {r.densities.mean():.5g} · compliance reduction {100 * (1 - self.result.compliance / r.history[0]):.4g}%"
        return f"Peak displacement {self.result.maximum:.6g} mm · center von Mises up to {self.result.equivalent.max():.5g} MPa"

    def refresh(self):
        super().refresh()
        if not self.building and self.change and not self.result and not self.value("remove"):
            self.ok.setEnabled(False)
            self.apply.setEnabled(False)
        self.overlay.probe = None
        self.window.view.update()

    def invalid(self, exc):
        self.mesh = None
        self.solve_button.setEnabled(False)
        self.refine_button.setEnabled(False)
        self.notes.setText("")
        super().invalid(exc)

    def after_commit(self, uid, close):
        if not close:
            self.building = True
            self.rebuild_saved("" if self.value("remove") else self.value("name").strip())
            self.original = self.saved.currentData() or None
            self.fields["remove"].setEnabled(bool(self.original))
            self.set_value("remove", False)
            if self.optimizing:
                self.set_value("snapshot", False)
            self.building = False
        super().after_commit(uid, close)

    def dispose(self):
        self.window.view.overlay = self.previous
        self.window.set_filter(self.original_filter)
        self.window.view.update()
