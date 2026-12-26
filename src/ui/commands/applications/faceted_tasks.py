"""Point scans, field contours, scan fitting and cage editing in the shared view."""

from math import ceil

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QFileDialog

from core.design import index
from core.frames import add, dot, mul
from core.units import UNITS
from faceted.fields import CHOICES, CONSTRUCTION, DEFAULTS, NOTES
from ui.catalog import NAMES
from ui.editor import label, button
from ui.task import Task


_LABELS = {
    "cells": "Cells per side",
    "extent": "Half-width",
    "secondary": "Second radius",
    "weld": "Weld tolerance",
    "max_gap": "Max hole span",
    "slice_cloud": "Sample a section",
    "width": "Band width",
    "stride": "Sample stride",
    "units": "XYZ units",
    "iterations": "Refinements",
    "smoothing": "Smoothing",
    "points": "XYZ points",
}
_FITS = ("rapid_surface", "reverse_engineering")


def summary(kind, report):
    def coords(key):
        return ", ".join(f"{x:.5g}" for x in report[key])

    if kind == "point_cloud":
        return (
            f"{report['points']:,} of {report['total']:,} samples, {report['in_band']:,} in range\n"
            f"Min ({coords('low')}) mm\nMax ({coords('high')}) mm"
        )
    if kind == "lattice":
        return (
            f"{report['cells']} cells · {report['bars']} struts\n"
            f"Relative density {report['density']:.3%} · {report['volume']:.6g} mm³"
        )
    if kind == "subdivision_shape":
        return (
            f"{report['quads']} quads · {report['faces']} solid faces · {report['volume']:.6g} mm³"
        )
    if kind in _FITS:
        title = f"{report['points']} sample distances"
        if "normal" in report:
            title += f"\nNormal ({coords('normal')})"
        if "radius" in report:
            title += f"\nRadius {report['radius']:.6g} mm · axis ({coords('axis')})"
    elif kind == "mesh_repair":
        title = (
            f"{report['welded']} merged vertices · {report['removed']} removed triangles\n"
            f"{report['flipped']} reversed · {report['holes']} gaps filled\n"
            f"{report['sampled']} source samples to final boundary"
        )
    else:
        title = (
            f"{report['triangles']} triangles · {report['volume']:.6g} mm³\n"
            f"Grid pitch {report['spacing']:.5g} mm · sampled "
        )
        title += "first-order distance estimate" if "field_peak" in report else "field distance"
    return title + f"\nMax {report['maximum']:.6g} mm · RMS {report['rms']:.6g} mm"


class FacetedTask(Task):
    def __init__(self, window, kind, uid=None):
        super().__init__(window, kind, uid, apply=False)
        self.report = {}
        self.grab = None
        self.highlight = None
        self.records = index(self.d.design[self.d.target]["features"])
        original = self.records.get(uid, {})
        args = DEFAULTS[kind] | original.get("args", {})
        self.raw = args.pop("raw_mesh", None)
        self.keys = tuple(args)
        self.field("name", original.get("name", NAMES[kind]))
        self.form.addRow(label(NOTES[kind]))
        if kind == "point_cloud":
            self.form.addRow(button("Load XYZ or CSV…", self.load_points))
        elif kind == "mesh_repair":
            unit = self.raw["units"] if self.raw else ""
            self.field(
                "file_unit",
                unit,
                [("", "Assign units"), *((u, u) for u in CHOICES["units"])],
                text="STL units",
            )
            self.form.addRow(button("Load STL to repair…", self.load_mesh))
            self.file_info = label("")
            self.form.addRow(self.file_info)
        for key, value in args.items():
            options = CHOICES.get(key)
            if key in ("source", "target"):
                options = self.sources()
                available = dict(options)
                picked = window.selected_id()
                if not uid:
                    value = picked if picked in available else next(iter(available), "")
                options = [
                    ("", "Loaded STL" if kind == "mesh_repair" else "Select geometry"),
                    *options,
                ]
            elif key in ("plane", "frame"):
                options = window.frame_options("plane" if key == "plane" else "csys", uid)
            field = self.field(key, value, options, text=_LABELS.get(key))
            if key == "points":
                field.setFixedHeight(145)
        if kind in _FITS:
            self.form.addRow(
                label(
                    "Residuals range from blue at zero to red at the measured maximum. Hover over a sample for its distance."
                )
            )
        if kind == "mesh_repair":
            self.ok.setText("Repair and convert")
        if kind in _FITS or kind == "subdivision_shape":
            self.window.view.overlay = self

    def sources(self):
        options = []
        active = self.d.active
        for uid, rec in self.records.items():
            if uid == self.uid:
                break
            if uid not in active.shapes:
                continue
            if self.kind == "lattice":
                valid = bool(active.shapes[uid].Solids)
            elif self.kind == "mesh_repair":
                valid = uid in active.facets
            else:
                valid = rec["op"] == "point_cloud"
            if valid:
                options.append((uid, rec["name"]))
        options.reverse()
        options.sort(key=lambda item: item[0] not in active.outputs)
        return options

    def take(self, uid):
        for name in ("target", "source"):
            if name in self.fields:
                self.set_value(name, uid.split(":")[0])
                return
        super().take(uid)

    def load_points(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Measured points", "", "Point coordinates (*.xyz *.csv *.txt)"
        )
        if path:
            from faceted.scans import load_xyz, MAX_POINTS

            try:
                rows = load_xyz(path)
                self.set_value("stride", max(1, ceil(len(rows) / MAX_POINTS)))
                self.set_value("points", rows)
            except (OSError, ValueError) as exc:
                self.invalid(exc)

    def load_mesh(self):
        path, _ = QFileDialog.getOpenFileName(self, "STL to repair", "", "STL (*.stl)")
        if path:
            from faceted.repair import load_stl

            try:
                self.raw = load_stl(path, self.value("file_unit"))
                self.set_value("target", "")
                self.refresh()
            except (OSError, ValueError) as exc:
                self.invalid(exc)

    def prepare(self):
        args = {key: self.value(key) for key in self.keys}
        if self.kind == "point_cloud":
            for k in ("plane", "offset", "width"):
                self.show_field(k, args["slice_cloud"])
            if not args["slice_cloud"]:
                args["plane"] = "ABS.XY"
            rows = self.fields["points"].toPlainText().splitlines()
            args["points"] = [
                [float(val) for val in row.replace(",", " ").split()] for row in rows if row.strip()
            ]
        if self.kind == "implicit_geometry":
            self.show_field("secondary", args["field"] != "Sphere")
            self.show_field("separation", args["field"] not in ("Sphere", "Torus"))
        if self.kind == "mesh_repair":
            self.show_field("max_gap", args["fill_holes"])
            self.file_info.setText(
                f"{len(self.raw['triangles'])} loaded triangles" if self.raw else ""
            )
            if not args["target"] and self.raw:
                args["raw_mesh"] = dict(self.raw, units=self.value("file_unit"))
        return self.d.plan_feature(
            self.kind, self.value("name"), args, self.uid, construction=self.kind in CONSTRUCTION
        )

    def invalid(self, exc):
        self.report = {}
        self.highlight = None
        super().invalid(exc)

    def preview(self, change):
        self.report = dict(change.model.parts[self.d.target].facet_reports[change.uid])
        self.highlight = None
        super().preview(change)

    def status(self, change):
        return summary(self.kind, self.report)

    def dispose(self):
        view = self.window.view
        if view.overlay is self:
            view.overlay = None
        if view.placing is self:
            view.placing = None

    def _points(self):
        return self.report.get("samples", self.report.get("cage", ()))

    def _nearest(self, view, pos):
        hits = []
        for i, p in enumerate(self._points()):
            xyz = tuple(p.tolist())
            delta = view.project(xyz) - pos
            r = delta.x() ** 2 + delta.y() ** 2
            if r <= 100:
                hits.append((r, -dot(view.camera.z, xyz), i))
        return min(hits)[2] if hits else None

    def place_from_view(self, pos):
        if self.kind != "subdivision_shape":
            return False
        view = self.window.view
        idx = self._nearest(view, pos)
        if idx is None:
            return False
        self.grab = (idx, QPointF(pos), tuple(self.report["cage"][idx].tolist()))
        self.report["cage"] = self.report["cage"].copy()
        view.placing = self
        return True

    def move(self, view, pos, modifiers=None):
        if self.grab:
            idx, origin, point = self.grab
            delta = pos - origin
            shift = add(
                mul(view.camera.x, delta.x() / view.scale),
                mul(view.camera.y, -delta.y() / view.scale),
            )
            self.report["cage"][idx] = add(point, shift)
            view.update()
            return
        idx = self._nearest(view, pos)
        if idx != self.highlight:
            self.highlight = idx
            view.update()

    def end(self):
        if not self.grab:
            return
        i, _, start = self.grab
        self.grab = None
        moved = tuple(self.report["cage"][i].tolist())
        if moved == start:
            return
        frame = self.d.ref(self.value("frame"))
        local = frame.local_point(moved)
        rows = [list(row) for row in self.value("points")]
        old = frame.local_point(start)
        for n, x in enumerate(local):
            if abs(old[n] - x) > 1e-8:
                rows[i][n] = f"{x / UNITS[self.d.units][0]:.12g}"
        self.set_value("points", rows)

    def paint(self, view):
        if not self.report:
            return
        p = view.p
        p.save()
        try:
            points = [view.project(tuple(x.tolist())) for x in self._points()]
            cage = self.kind == "subdivision_shape"
            if cage:
                p.setPen(QPen(QColor("#2166a8"), 1.4, Qt.PenStyle.DashLine))
                for i in range(4):
                    j = (i + 1) % 4
                    for a, b in ((i, j), (i + 4, j + 4), (i, i + 4)):
                        p.drawLine(points[a], points[b])
            for i, pixel in enumerate(points):
                if cage:
                    color = QColor("#1985ba")
                else:
                    fraction = self.report["residual"][i] / max(self.report["maximum"], 1e-9)
                    color = QColor.fromHsvF(float((1 - fraction) * 0.62), 0.82, 0.88)
                p.setPen(QPen(QColor("#14283d") if i == self.highlight else QColor("white"), 1.2))
                p.setBrush(color)
                r = 7 if cage else 3.8
                p.drawEllipse(pixel, r, r)
                if cage:
                    p.setPen(QColor("#0e344e"))
                    p.drawText(pixel + QPointF(8, -8), str(i + 1))
            if not cage and self.highlight is not None:
                i = self.highlight
                view.tag(
                    points[i] + QPointF(8, -12),
                    f"{i + 1}   {self.report['residual'][i]:.6g} mm",
                    "#0e344e",
                )
        finally:
            p.restore()
