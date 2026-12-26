"""In-view location, influence region and signed height for Interactive Form."""

from FreeCAD import Vector
import Part
from PySide6.QtCore import QPointF
from PySide6.QtGui import QPolygonF

from core.frames import along
from modeling.surface.surface_jets import rectangular
from ui.editor import button
from ui.viewport.manipulator import Handle


class FormHandle(Handle):
    def __init__(self, axis, value, limits):
        super().__init__("translate", axis, value)
        self.limits = limits

    def draw(self, view):
        view.p.save()
        try:
            view.pen("#096e74", 1.6, True)
            view.p.drawPolyline(QPolygonF([view.project(p) for p in self.limits]))
        finally:
            view.p.restore()
        super().draw(view)


def mount(panel):
    def arm():
        panel.pick_form = True
        panel.window.display()
        panel.window.prompt.setText(
            "Pick a centre on the original sheet. The outer boundaries stay fixed."
        )

    panel.pick_form = False
    panel.center_button = button("Pick Form Centre", arm)
    panel.form.insertRow(2, panel.center_button)


def place(panel, pos):
    view = panel.window.view
    target = panel.value("target")
    try:
        shape = panel.d.active.shapes.get(target)
        if shape is None or len(shape.Faces) != 1:
            raise ValueError("Choose a single sheet first")
        face = shape.Faces[0]
        # Cast against the selected, undeformed face in Work Part coordinates.
        center = face.BoundBox.Center
        r = face.BoundBox.DiagonalLength + 1
        delta = QPointF(pos) - view.project(tuple(center))
        start = center + Vector(
            *view.camera.vector((delta.x() / view.scale, -delta.y() / view.scale, 0))
        )
        eye = Vector(*view.camera.z)
        cut = face.section(Part.makeLine(start - eye * r, start + eye * r))
        if not cut.Vertexes:
            raise ValueError("Pick inside the selected sheet")
        p = max((x.Point for x in cut.Vertexes), key=eye.dot)
        surface = rectangular(face)
        u, v = surface.parameter(p)
        if not 0 < u < 1 or not 0 < v < 1 or (surface.value(u, v) - p).Length > 1e-5:
            raise ValueError("Choose an interior point away from the boundary")
    except (ValueError, RuntimeError, Part.OCCError) as exc:
        panel.window.prompt.setText(str(exc))
        return True
    panel.pick_form = False
    panel.building = True
    try:
        for key, value in (("u_center", u), ("v_center", v)):
            panel.set_value(key, f"{value:.10g}")
    finally:
        panel.building = False
    panel.input_changed()
    panel.window.prompt.setText(
        "Drag the orange height grip. Resize the influence rectangle using the two radii."
    )
    return True


def bind(panel, change):
    panel.pick_form = False
    model = change.model.parts[panel.d.target]
    q = change.result.quantities
    source = rectangular(model.shapes[panel.value("target")].Faces[0])
    u, v, du, dv = [
        q.read(panel.value(k), None) for k in ("u_center", "v_center", "u_radius", "v_radius")
    ]
    p = source.value(u, v)
    moved = model.shapes[change.uid].Faces[0].Surface.value(u, v)
    height = q.read(panel.value("height"), "length")
    axis = along(tuple(p), tuple((moved - p) * (1 / height)))
    corners = (
        (u - du, v - dv),
        (u + du, v - dv),
        (u + du, v + dv),
        (u - du, v + dv),
        (u - du, v - dv),
    )
    limits = []
    for (a, b), (c, d) in zip(corners, corners[1:]):
        for i in range(17):
            limits.append(tuple(source.value(a + (c - a) * i / 16, b + (d - b) * i / 16)))
    panel.window.view.handle = FormHandle(axis, height, limits)
