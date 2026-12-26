"""Staged geometry transfer and explicit mesh conversion in the shared viewport."""

from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from PySide6.QtWidgets import QFileDialog

from core.frames import ABS
from neutral_io import UNITS, staging
from neutral_io.transfer import SUFFIXES, export, plan_conversion, plan_import
from ui.editor import button, label
from ui.task import Task


def _summary(report):
    lines = [report["format"] + "   ·   " + report["units"]]
    for key, title in (
        ("definitions", "Definitions"),
        ("instances", "Instances"),
        ("solids", "Solids"),
        ("faces", "Faces"),
        ("triangles", "Triangles"),
        ("vertices", "Vertices"),
        ("unjoined_before", "Free edges on input"),
        ("boundary_edges", "Free edges"),
        ("open_length_mm", "Boundary length (mm)"),
        ("area_mm2", "Area (mm²)"),
        ("volume_mm3", "Volume (mm³)"),
        ("edges", "Curves"),
        ("chains", "Chains"),
        ("closed", "Closed chains"),
        ("length_mm", "Length (mm)"),
    ):
        value = report.get(key)
        if value is not None:
            lines.append(f"{title}    {value:,.8g}")
    if "watertight" in report:
        lines.append("Watertight edges" if report["watertight"] else "Open mesh")
    return "\n".join(lines + [""] + report.get("warnings", []))


class NeutralTask(Task):
    def __init__(self, window, kind):
        super().__init__(window, kind, apply=False)
        self.action, self.format = kind.split("_", 1)
        self.scratch = None
        self.report = {}
        self.staged = None
        self.report_text = label("")
        self.report_text.setWordWrap(True)
        if self.action != "import":
            options = self._sources()
            selected = window.selected_id()
            initial = selected if selected in dict(options) else options[0][0] if options else ""
            self.field("target", initial, [("", "Select geometry"), *options], text="Source")
        if self.action == "convert":
            self.form.addRow(
                label(
                    "Checks one mesh for closure, intersections and positive volume before creating a faceted solid."
                )
            )
            self.ok.setText("Convert")
        else:
            writing = self.action == "export"
            self.field("path", "", text="File")
            self.form.addRow(
                button("Choose destination…" if writing else "Choose file…", self.browse)
            )
            if self.format == "dxf":
                self.field("plane", "ABS.XY", window.frame_options("plane"), text="Profile plane")
                self.form.addRow(
                    label("2D modeling curves only. Choose a plane containing the entire profile.")
                )
            if self.format == "iges":
                if not writing:
                    self.field("join", False, text="Join coincident boundaries")
                self.form.addRow(label("Surfaces of one part. Product structure stays in STEP."))
            elif self.format != "3mf" or writing:
                units = [(key, key) for key in UNITS]
                if not writing:
                    units.insert(0, ("", "Read header" if self.format == "dxf" else "Assign units"))
                self.field("unit", "mm" if writing else "", units, text="File units")
            if self.format in ("3mf", "stl"):
                if writing:
                    self.field("deflection", "0.1 mm", text="Deflection")
                    self.field("angle", "20 deg", text="Facet angle")
                    self.form.addRow(
                        label(
                            "These settings tessellate CAD surfaces. Existing mesh coordinates transfer directly."
                        )
                    )
                else:
                    self.form.addRow(
                        label(
                            "Imports reference meshes. Use Convert Mesh for a solid. Limit of 20,000 triangles per mesh."
                        )
                    )
                if self.format == "stl":
                    self.field("closed", True, text="Require watertight edges")
                    self.form.addRow(label("STL uses the assigned units and transfers one object."))
                elif writing:
                    self.form.addRow(
                        label(
                            "A product export includes hidden bodies. Shared definitions retain their rigid placements."
                        )
                    )
            if writing:
                self.field("replace", False, text="Replace an existing file")
                self.show_field("replace", False)
            self.ok.setText("Export" if writing else "Import")
        self.form.addRow(self.report_text)

    def _sources(self):
        options = []
        if self.format == "3mf":
            options = [("@work", "Work part and children"), ("@display", "Displayed product")]
        for fid, record in self.d.active.outputs.items():
            shape = self.d.active.shapes[fid]
            mesh = fid in self.d.active.facets
            if self.action == "convert":
                if not mesh:
                    continue
            elif self.format == "dxf":
                if shape.Faces or not shape.Edges:
                    continue
            elif not shape.Faces or (self.format == "iges" and mesh):
                continue
            options.append((fid, record["name"]))
        return options

    def take(self, uid):
        if "target" in self.fields:
            self.set_value("target", uid.split(":")[0])

    def browse(self):
        suffixes = SUFFIXES[self.format]
        pattern = self.format.upper() + " (" + " ".join("*" + s for s in suffixes) + ")"
        pick = (
            QFileDialog.getOpenFileName if self.action == "import" else QFileDialog.getSaveFileName
        )
        name, _ = pick(self, self.heading.text(), self.value("path"), pattern)
        if name:
            if self.action == "export" and not Path(name).suffix:
                name += suffixes[0]
            self.set_value("path", name)

    def _prepare_file(self):
        raw = self.value("path").strip()
        if not raw:
            raise ValueError("Choose a file")
        path = Path(raw).absolute()
        if path.suffix.lower() not in SUFFIXES[self.format]:
            raise ValueError("Use " + " or ".join(SUFFIXES[self.format]))
        values = self.inputs()
        frame = self.d.ref(values["plane"]) if "plane" in values else ABS
        if self.action == "import":
            return plan_import(
                self.d,
                path,
                unit=values.get("unit") or None,
                frame=frame,
                closed=values.get("closed", True),
                join=values.get("join", False),
            )
        if not path.parent.is_dir() or path.is_dir():
            raise ValueError("Choose a file in an existing directory")
        self.show_field("replace", path.exists())
        if path.exists() and not values["replace"]:
            raise ValueError("File already exists. Choose another name or confirm replacement")
        if self.scratch is None:
            self.scratch = TemporaryDirectory(prefix="neutral-preview-")
        self.staged = Path(self.scratch.name) / ("checked" + path.suffix)
        q = self.d.result.quantities
        report = export(
            self.d,
            self.staged,
            values["target"],
            unit=values.get("unit", "mm"),
            frame=frame,
            closed=values.get("closed", True),
            display_root=self.window.display_root,
            deflection=q.read(values.get("deflection", "0.1 mm"), "length"),
            angle=q.read(values.get("angle", "20 deg"), "angle"),
        )
        return path, report

    def prepare(self):
        self.report_text.clear()
        self.report = {}
        try:
            if self.action == "convert":
                change, self.report = plan_conversion(self.d, self.value("target"))
            else:
                change, self.report = self._prepare_file()
        except (OSError, RuntimeError, TypeError, IndexError, KeyError) as exc:
            raise ValueError(f"Geometry transfer failed. {exc}") from exc
        self.report_text.setText(_summary(self.report))
        return change

    def preview(self, change):
        if self.action != "export":
            super().preview(change)

    def status(self, change):
        if self.action == "export":
            return "Read-back verified. Export to save."
        return "Geometry checked. Confirm to add to the work part."

    def input_changed(self, *args):
        if not self.building and self.action == "export" and self.sender() is self.fields["path"]:
            self.fields["replace"].blockSignals(True)
            self.set_value("replace", False)
            self.fields["replace"].blockSignals(False)
        super().input_changed(*args)

    def apply_now(self, close=False):
        if self.action != "export":
            return super().apply_now(True)
        if not self.change or not self.staged:
            return
        if self.epoch != (self.d.owner, self.d.revision, self.d.work):
            return self.invalid("Stale export. Reopen the command.")
        path = self.change
        try:
            if path.exists() and not self.value("replace"):
                self.refresh()
                return
            with staging(path, path.suffix) as copy:
                copyfile(self.staged, copy)
        except OSError as exc:
            return self.invalid(f"Cannot save the exchange file. {exc}")
        self.window.cancel()
        self.window.prompt.setText("Verified and saved " + path.name)

    def dispose(self):
        if self.scratch is not None:
            self.scratch.cleanup()
            self.scratch = None
