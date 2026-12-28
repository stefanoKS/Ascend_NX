"""Compare a sheet and a solid wall using the same open sketch and Extrude."""

from math import isclose

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QToolButton

from core.templates import new_project
from verification.actions import reopened, undo_redo


def part():
    """Use the polyline from practice part 08, in millimeters."""
    doc = new_project()
    csys, = doc.nodes
    plane = doc.add("plane", "Datum Plane 1", mode="offset", plane=csys + ".XY", distance="5 mm")
    path = dict(type="polyline", closed=False, points=[[-10, -20], [2, -20], [2, -12]])
    doc.create("sketch", "Sketch 1", plane=plane, elements=[path])
    return doc


def exercise(window, folder, pointer, choose, type_value, pump):
    doc, view = window.doc, window.view
    sketch = doc.design[doc.target]["features"][0]["id"]
    assert isclose(doc.active.shapes[sketch].Length, 20)
    state, depth = doc.state(), doc.depth

    def unchanged():
        assert (doc.state(), doc.depth) == (state, depth)

    def capture(name):
        pump()
        image = window.grab()
        host = window.command_host
        if host.isVisible() and host.isWindow():
            painter = QPainter(image)
            try:
                painter.drawPixmap(window.mapFromGlobal(host.mapToGlobal(QPoint())), host.grab())
            finally:
                painter.end()
        assert image.save(str(folder / (name + ".png")))

    def start():
        button = next(b for b in window.findChildren(QToolButton, "tool_extrude") if b.isVisible())
        pointer(button)
        panel = window.editor
        assert panel.collector.rule == "Infer" and panel.value("output") == "Inferred"
        target = view.project((-4, -20, 5)).toPoint()
        pointer(view, target, hover=True)
        assert view.hover.partition(":")[0] == sketch
        pointer(view, target)
        assert panel.change and panel.proposed["output"] == "Sheet"
        type_value(panel.dimensions.boxes["end"][1], "5")
        QTest.keyClick(QApplication.focusWidget(), Qt.Key_Return)
        pump()
        sheet = panel.change.model.parts[doc.target].shapes[panel.change.uid]
        assert sheet.isValid() and len(sheet.Faces) == 2 and not sheet.Solids
        assert isclose(sheet.Area, 100)
        unchanged()
        return panel, sheet.Area

    def reveal(field):
        # Scroll programmatically, then verify the recipient of the actual press.
        panel.scroll.ensureWidgetVisible(field, 5, 38)
        pump()

    def verify_wall(solid):
        assert solid.isValid() and len(solid.Solids) == 1 and len(solid.Faces) == 8
        # The centered, mitered wall has a 20 mm² footprint and 42 mm perimeter.
        assert isclose(solid.Volume, (12 + 8) * 1 * 5)
        assert isclose(solid.Area, 2 * 20 + 42 * 5)
        box = solid.BoundBox
        limits = (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax)
        assert all(isclose(a, b, abs_tol=1e-6) for a, b in zip(limits, (-10, -20.5, 5, 2.5, -12, 10)))
        return [round(value, 7) for value in limits]

    panel, area = start()
    capture("sheet")
    body = panel.fields["output"]
    reveal(body)
    choose(body, "Solid")
    assert not panel.change and not panel.ok.isEnabled()
    rejected = panel.feedback.text()
    unchanged()
    pointer(panel.cancel)
    assert window.editor is None
    unchanged()

    # Clear the retained sketch selection to start the second command without a seed.
    pointer(view, QPoint(view.width() - 40, view.height() - 40))
    assert not view.selected
    panel, second_area = start()
    assert isclose(area, second_area)
    mode = panel.fields["offset_mode"]
    heading = panel.form.section_heading(mode)
    reveal(heading)
    if not mode.isVisible():
        pointer(heading)
    reveal(mode)
    choose(mode, "Symmetric")
    assert panel.proposed["output"] == "Solid"
    field = panel.fields["thickness"]
    reveal(field)
    type_value(field, "0")
    assert not panel.change and not panel.ok.isEnabled()
    invalid_wall = panel.feedback.text()
    unchanged()
    reveal(field)
    type_value(field, "1")
    assert panel.ok.isEnabled() and panel.change, panel.feedback.text()
    uid = panel.change.uid
    solid = panel.change.model.parts[doc.target].shapes[uid]
    limits = verify_wall(solid)
    assert panel.value("output") == "Inferred" and panel.proposed["output"] == "Solid"
    capture("wall")
    mode_text = mode.currentText()
    feedback = panel.feedback.text()
    unchanged()
    pointer(panel.ok)
    assert window.editor is None and doc.depth == depth + 1
    assert verify_wall(doc.active.shapes[uid]) == limits
    capture("result")
    with reopened(doc) as other:
        saved = other.design[other.target]["features"][-1]["args"]
        assert saved["output"] == "Solid" and saved["offset_mode"] == "Symmetric"
        assert sketch in other.active.parents[uid]
        assert saved["section"] == sketch and float(saved["thickness"]) == 1
        assert verify_wall(other.active.shapes[uid]) == limits
    undo_redo(doc, state)
    assert doc.depth == depth + 1 and verify_wall(doc.active.shapes[uid]) == limits
    return dict(legs_mm=[12, 8], end_mm=5, sheet_area_mm2=area, explicit_solid_error=rejected,
                offset_choice=mode_text, zero_wall_error=invalid_wall, total_thickness_mm=1,
                volume_mm3=round(solid.Volume, 7), area_mm2=round(solid.Area, 7),
                preview=feedback, bounds_mm=limits, solids=1, faces=8, undo_steps=doc.depth - depth,
                cancel_restored=True, undo_redo=True, native_reopen=True)
