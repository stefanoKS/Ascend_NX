"""Explicit display-only GLB review, integrated into the existing CAD window."""

from pathlib import Path

from PySide6.QtWidgets import QFileDialog

from core.frames import Frame
from lightweight import reader, transfer, writer
from ui.editor import label, button
from ui.task import Task


def lightweight_action(window, command):
    task = ImportTask(window) if command == "import_glb" else ExportTask(window)
    return window.install(task)


def describe(summary):
    note = (
        f"{summary.nodes} nodes · {summary.meshes} meshes · {summary.uses} placements\n"
        f"{summary.triangles:,} distinct triangles · {summary.expanded:,} placed · {summary.colors} materials"
    )
    if summary.skipped:
        note += f"\n{summary.skipped} hidden or unsupported outputs omitted"
    return note


class ImportTask(Task):
    def __init__(self, window):
        super().__init__(window, "import_glb", apply=False)
        self.scene = None
        self.source = label("Select one local binary glTF 2.0 scene.")
        self.browse = button("Choose GLB…", self.choose)
        self.form.addRow(self.browse)
        self.form.addRow(self.source)
        self.form.addRow(
            label(
                "Insert display-only facet references under the Work Part. GLB metres and Y up convert to millimetres and Z up. Rigid nodes keep their relative placements."
            )
        )
        for axis in "xyz":
            self.field(axis, "0 mm", text=axis.upper() + " offset")
        self.ok.setText("Insert")

    def choose(self):
        selected, _ = QFileDialog.getOpenFileName(
            self, "Choose a lightweight scene", "", "Binary glTF 2.0 (*.glb)"
        )
        if selected:
            self.load(selected)

    def load(self, path):
        self.scene = None
        self.source.setText(Path(path).name)
        try:
            self.scene = reader.read(path)
        except (ValueError, RuntimeError, OSError) as exc:
            self.invalid(exc)
            return
        self.input_changed()

    def prepare(self):
        if not self.scene:
            raise ValueError("Choose a GLB file to preview")
        offset = tuple(self.d.result.quantities.read(self.value(k), "length") for k in "xyz")
        return transfer.plan(self.d, self.scene, frame=Frame(offset))

    def status(self, change):
        return (
            describe(self.scene.report)
            + "\nPreview uses the loaded copy. No source files are required after insertion."
        )

    def after_commit(self, uid, close):
        super().after_commit("/".join(filter(None, (self.d.work, uid))), close)


class ExportTask(Task):
    def __init__(self, window):
        super().__init__(window, "export_glb", apply=False)
        self.ready = None
        model = self.d.model
        chosen = window.view.selected.partition("@")[0]
        scopes = [("", "Whole project")]
        for root, title in (
            (window.display_root, "Displayed assembly"),
            (self.d.work, "Work Part"),
            (chosen, "Selected branch"),
        ):
            if root in model.world and root not in dict(scopes):
                scopes.append((root, title + " · " + model.label(root)))
        self.field("scope", window.display_root, scopes, text="Export")
        self.field("visible", True, text="Visible bodies only")
        self.field("deflection", "0.2 mm", text="Chord deviation")
        self.field("angle", "20 deg", text="Angular limit")
        self.form.addRow(
            label(
                "GLB contains tessellated surfaces and shared rigid placements. The selected root becomes the local origin. Dimensions use metres and Y up. Keep the native or STEP file for exact CAD geometry."
            )
        )
        self.form.addRow(
            label(
                "Uses solved positions. Wire curves, sketches and datums are excluded. Clearing Visible bodies only includes hidden or unloaded geometry."
            )
        )
        self.review = button("Review triangle counts", self.build)
        self.form.addRow(self.review)
        self.ok.setText("Save GLB…")

    def settings(self):
        if (self.d.owner, self.d.revision, self.d.work) != self.epoch:
            raise ValueError("Design changed. Reopen Export GLB.")
        q = self.d.result.quantities
        chord = q.read(self.value("deflection"), "length")
        angle = q.read(self.value("angle"), "angle")
        visible = None
        if self.value("visible"):
            visible = frozenset(
                (item["path"], item["feature"]) for item in self.window.scene_ids.values()
            )
        if not 0 < angle < 3.141592653589793 or chord <= 1e-7:
            raise ValueError("Use positive deviation and an angle between 0° and 180°")
        return dict(root=self.value("scope"), visible=visible, deflection=chord, angle=angle)

    def refresh(self):
        if self.building:
            return
        self.ready = None
        try:
            self.settings()
        except ValueError as exc:
            self.invalid(exc)
            return
        self.ok.setEnabled(True)
        self.feedback.setText("Review the triangle counts or save the scene.")
        self.feedback.setStyleSheet("")

    def build(self):
        self.ready = None
        try:
            settings = self.settings()
            content, summary = writer.prepare(self.d, **settings)
            self.ready = (settings, content)
            self.feedback.setText(describe(summary) + f"\n{len(content) / 1024:.1f} KiB")
            self.feedback.setStyleSheet("")
            self.ok.setEnabled(True)
        except (RuntimeError, ValueError, ArithmeticError) as exc:
            self.invalid(exc)

    def apply_now(self, close=True):
        try:
            if not self.ready or self.ready[0] != self.settings():
                self.build()
            if not self.ready:
                return
            name = self.d.path.stem if self.d.path else "Review"
            path, _ = QFileDialog.getSaveFileName(
                self, "Export a lightweight scene", name + ".glb", "Binary glTF 2.0 (*.glb)"
            )
            if not path:
                return
            if self.ready[0] != self.settings():
                raise ValueError("The scene changed. Review triangle counts again.")
            saved = writer.write(path, self.ready[1])
            self.window.cancel()
            self.window.prompt.setText("Saved GLB review · " + saved.name)
        except (ValueError, RuntimeError, OSError, ArithmeticError) as exc:
            self.invalid(exc)
