"""STEP and native project actions with explicit staging and loss reporting."""

import json
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QVBoxLayout,
    QFormLayout,
    QFileDialog,
    QMessageBox,
    QInputDialog,
    QCheckBox,
)
from core.model import Document
from core.organize import rename
from exchange.scope import products, visible_items
from exchange.audit import exclusions, exclusion_text, save_report
from .editor import combo, label
from . import transfer_progress


def summary(report):
    unit_text = (
        "mm → " + report["output_units"]
        if "output_units" in report
        else report["source_units"] + " → mm"
    )
    return (
        f"{report['schema']}   ·   {unit_text}\n"
        f"{report['definitions']} definitions   ·   {report['occurrences']} occurrences\n"
        f"{report['solids']} solids   ·   {report['sheets']} sheets\n"
        + (
            f"{report['curve_edges']} curve edges   ·   {report['curve_length_mm']:,.6f} mm\n"
            if report.get("curve_edges")
            else ""
        )
        + f"Material volume   {report['volume_mm3']:,.6f} mm³\n\n"
        + f"Repairs   {len(report.get('repairs', ()))}   ·   failed entities   {len(report.get('failed_entities', ()))}\n"
        + "\n".join(
            str(x)
            for x in [
                exclusion_text(report.get("excluded", {})),
                *report.get("repairs", ()),
                *report["warnings"],
                *report["losses"],
            ]
            if x
        )
    )


def show_report(w, data, *, accept=False):
    msg = QMessageBox(w)
    msg.setWindowTitle("STEP import" if accept else "STEP export verified")
    msg.setText(summary(data))
    msg.setDetailedText(json.dumps(data, indent=2, ensure_ascii=False))
    msg.setStandardButtons(QMessageBox.Ok | QMessageBox.Cancel if accept else QMessageBox.Ok)
    msg.setDefaultButton(QMessageBox.Ok)
    store = msg.addButton("Save report…", QMessageBox.ButtonRole.ActionRole)
    while True:
        result = msg.exec()
        if msg.clickedButton() is not store:
            return result == QMessageBox.Ok
        filename, _ = QFileDialog.getSaveFileName(
            w, "Save STEP report", "STEP-report.json", "JSON report (*.json)"
        )
        if filename:
            path = Path(filename)
            if path.suffix.lower() != ".json":
                path = Path(filename + ".json")
                if (
                    path.exists()
                    and QMessageBox.question(w, "Replace report?", str(path)) != QMessageBox.Yes
                ):
                    continue
            try:
                save_report(path, data)
            except (ValueError, OSError) as exc:
                QMessageBox.warning(w, "Report could not be saved", str(exc))


def transfer(w, k, path=None):
    mask = "STEP model (*.step *.stp)"
    if k == "new_assembly":
        name, ok = QInputDialog.getText(
            w, "New Assembly", "Displayed assembly name", text="Assembly"
        )
        if not ok or not w.allow_replace():
            return
        doc = Document()
        try:
            doc.commit(rename(doc, "", name))
            doc.host.clearUndos()
            doc.saved = doc.state()
        except Exception:
            doc.close()
            raise
        w.replace(doc)
        return
    if k == "import_step":
        if not path:
            path, _ = QFileDialog.getOpenFileName(w, "Open STEP design", "", mask)
        if not path:
            return
        large = Path(path).stat().st_size >= transfer_progress.IMPORT_BYTES
        result = transfer_progress.import_step(w, path) if large else Document.from_step(path)
        if result is None:
            return
        doc, report = result
        try:
            if not show_report(w, report, accept=True) or not w.allow_replace():
                return
            from .shell.loading import opening
            with opening("Displaying the imported model", w, enabled=large):
                w.replace(doc)
            if doc.model.occurrences:
                w.prompt.setText("STEP assembly · Select a plate, then Seat Components to review shafts and bores")
            else:
                w.prompt.setText("STEP part · Double-click a planar or cylindrical face to drive its dimensions")
        finally:
            if doc is not w.doc:
                doc.close()
        return
    dialog = QDialog(w)
    dialog.setWindowTitle("Export STEP")
    outer = QVBoxLayout(dialog)
    heading = label("Export STEP", "heading")
    outer.addWidget(heading)
    scope = combo(
        [("displayed", "Displayed assembly"), ("work", "Work part"), ("selection", "Selection")]
    )
    scope.setObjectName("step_scope")
    protocol = combo(
        [
            ("AP214", "AP214 · Design"),
            ("AP242", "AP242 · Geometry and structure"),
            ("AP203", "AP203 · Configuration control"),
        ]
    )
    protocol.setObjectName("step_schema")
    units = combo([("mm", "Millimetres"), ("in", "Inches")])
    units.setObjectName("step_units")
    form = QFormLayout()
    form.addRow("Source", scope)
    form.addRow("Protocol", protocol)
    form.addRow("File units", units)
    outer.addLayout(form)
    protocol_note = label("")
    outer.addWidget(protocol_note)
    visible = QCheckBox("Visible bodies and components only")
    outer.addWidget(visible)
    curves = QCheckBox("Include model curves and sketch outlines")
    curves.setObjectName("step_curves")
    curves.setToolTip(
        "Transfer standalone edges and wires. Select a section in the navigator to include a consumed sketch."
    )
    outer.addWidget(curves)
    info = label("", "feedback")
    outer.addWidget(info)
    note = label(
        "Construction geometry and suppressed items are excluded. Save a native copy to keep editable history, expressions and assembly constraints. The export is reopened for verification."
    )
    outer.addWidget(note)
    report_box = QCheckBox("Save report next to the STEP file")
    outer.addWidget(report_box)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    outer.addWidget(buttons)
    ids = w.selected_ids()
    large = False

    def update():
        nonlocal large
        protocol_note.setText(
            {
                "AP214": "Shared products and body colors. Occurrence names and colors may change in other readers.",
                "AP242": "Geometry, shared products and body colors. Semantic PMI is excluded.",
                "AP203": "Configuration control design. Body colors will be omitted.",
            }[protocol.currentData()]
        )
        try:
            owner, graph, warnings = products(
                w.doc,
                scope.currentData(),
                visible.isChecked(),
                ids,
                display_root=w.display_root,
                visible=visible_items(w),
                include_curves=curves.isChecked(),
            )
            excluded = exclusion_text(
                exclusions(
                    w.doc,
                    scope.currentData(),
                    visible.isChecked(),
                    ids,
                    display_root=w.display_root,
                    visible=visible_items(w),
                    include_curves=curves.isChecked(),
                )
            )
            large = transfer_progress.large_export(graph)
            info.setText(
                f"{graph[owner]['name']}\n{len(graph)} definitions   ·   "
                + str(sum(len(p["bodies"]) for p in graph.values()))
                + (" geometry records" if curves.isChecked() else " body definitions")
                + ("\n" + excluded if excluded else "")
                + "".join("\n" + msg for msg in warnings)
            )
            buttons.button(QDialogButtonBox.Ok).setEnabled(True)
        except ValueError as exc:
            large = False
            info.setText(str(exc))
            buttons.button(QDialogButtonBox.Ok).setEnabled(False)

    scope.currentIndexChanged.connect(update)
    protocol.currentIndexChanged.connect(update)
    visible.toggled.connect(update)
    curves.toggled.connect(update)
    update()
    dialog.resize(456, 454)
    try:
        if not dialog.exec():
            return
        options = dict(
            scope=scope.currentData(),
            visible_only=visible.isChecked(),
            selection=ids,
            display_root=w.display_root,
            visible=visible_items(w),
            schema=protocol.currentData(),
            include_curves=curves.isChecked(),
            units=units.currentData(),
        )
        save_sidecar = report_box.isChecked()
    finally:
        dialog.deleteLater()
    dest, _ = QFileDialog.getSaveFileName(w, "Export STEP", w.part_name() + ".step", mask)
    if not dest:
        return
    path = Path(dest)
    if path.suffix.lower() not in (".stp", ".step"):
        path = Path(dest + ".step")
        if path.exists() and QMessageBox.question(w, "Replace?", str(path)) != QMessageBox.Yes:
            return
    if large:
        report = transfer_progress.export_step(w, path, options)
        if report is None:
            return
    else:
        report = w.doc.export_step(path, **options)
    if save_sidecar:
        out = path.with_suffix(path.suffix + ".json")
        if (
            not out.exists()
            or QMessageBox.question(w, "Overwrite report?", out.name) == QMessageBox.Yes
        ):
            try:
                save_report(out, report)
            except (ValueError, OSError) as exc:
                QMessageBox.warning(w, "STEP saved, report could not be saved", str(exc))
    show_report(w, report)
