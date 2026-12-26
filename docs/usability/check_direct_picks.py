"""Reproduce the direct-edit ellipsis checks on a two-bore plate.

Use the isolated offscreen environment in verification/README.md. The argument
must be an unused report path. All native projects are temporary.
"""
import FreeCAD  # Initialize the pinned CAD runtime before Qt.
import Part
import json
from math import pi
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox
from core.cad_values import center_of_mass
from core.design import packed_shape
from core.frames import along
from core.model import Document
from tests.face_options.test_faces import plate
from ui.window import Window
from verification.base_trials import close_window, flush
from verification.snapshot import fingerprint


def click(button):
    assert button.isEnabled() and button.isVisible(), button
    QTest.mouseClick(button, Qt.LeftButton)
    flush()


def check(shape, expected):
    assert shape.isValid() and len(shape.Solids) == 1
    shape.check(True)
    measured = sorted((center_of_mass(f).x, center_of_mass(f).y, f.Surface.Radius)
                      for f in shape.Faces if isinstance(f.Surface, Part.Cylinder))
    assert len(measured) == 2, measured
    for actual, required in zip(measured, expected):
        assert max(abs(a - b) for a, b in zip(actual, required)) < 1e-6, (actual, required)
    volume = (100 * 60 - pi * sum(r*r for _, _, r in expected)) * 10
    assert abs(shape.Volume - volume) < 1e-5
    return dict(walls_mm=measured, volume_mm3=shape.Volume)


def trial(kind, rule, path):
    print(kind, rule, flush=True)
    doc = Document()
    body = doc.create("imported", "Two bores", brep=packed_shape(plate()))
    w = Window(doc)
    w.resize(1480, 920)
    w.show()
    w.select(body)
    flush()
    try:
        before = doc.state(), doc.depth
        w.command(kind)
        flush()
        p = w.editor
        assert p.kind == kind and p.provisional_face
        row = p.collector.rows["face"]
        click(row.more)
        dialog = row.options_dialog
        dialog.rule.setCurrentIndex(dialog.rule.findData(rule))
        click(dialog.actions.button(QDialogButtonBox.Ok))
        assert w.intent.rule.currentData() == rule and not p.value("face")
        assert not p.ok.isEnabled()
        if kind == "pull_face":
            assert p.set_value("axis", "ABS.X")
        if kind == "move_face":
            assert p.set_value("motion", "XYZ")
            assert p.set_value("x", 2)
        else:
            assert p.set_value("distance", 2)
        view = w.view
        view.orient(along((0, 0, 0), (0, -1, 2)))
        view.fit()
        flush()
        # Click the rear wall halfway down the left bore, away from both rims.
        point = view.project((-25, 5, 5)).toPoint()
        QTest.mouseClick(view, Qt.LeftButton, pos=point)
        flush()
        menu = getattr(w, "popup", None)
        if menu and menu.isVisible():
            first = next(a for a in menu.actions() if not a.isSeparator())
            QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
            flush()
        count = 1 if rule == "Coaxial faces" else 2
        assert len(p.value("face")) == count, (p.value("face"), w.prompt.text())
        assert p.ok.isEnabled() and p.change, p.feedback.text()
        uid = p.change.uid
        expected = [(-25, 0, 5), (25, 0, 5)]
        for index in range(count):
            x, y, radius = expected[index]
            if kind == "offset_region":
                radius -= 2
            else:
                x += 2
            expected[index] = x, y, radius
        preview = check(p.change.model.parts[doc.target].shapes[uid], expected)
        assert (doc.state(), doc.depth) == before
        click(p.ok)
        assert w.editor is None and doc.depth == before[1] + 1
        check(doc.active.shapes[uid], expected)
        after = doc.state(), doc.depth
        w.command("undo")
        flush()
        assert (doc.state(), doc.depth) == before
        w.command("redo")
        flush()
        assert (doc.state(), doc.depth) == after
        check(doc.active.shapes[uid], expected)
        doc.save(path)
        reopened = Document.open(path)
        try:
            restored = check(reopened.active.shapes[uid], expected)
        finally:
            reopened.close()
        return dict(command=kind, rule=rule, selected_walls=count, preview=preview,
                    committed=True, undo_redo=True, reopened=restored)
    finally:
        if w.editor:
            w.cancel()
        close_window(w)


def run():
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    source = fingerprint(ROOT)
    cases = []
    with TemporaryDirectory() as directory:
        for key in ("move_face", "pull_face", "offset_region"):
            for rule in ("Coaxial faces", "Equal radius"):
                cases.append(trial(key, rule, Path(directory) / f"Bores{len(cases)}.FCStd"))
    assert fingerprint(ROOT) == source
    return dict(source_sha256=source, platform=app.platformName(), cases=cases,
                fixture="100 × 60 × 10 mm stock with two 5 mm radius bores at x = −25 and +25 mm.",
                procedure="Choose a rule in the row dialog. Set translation or normal offset "
                          "in the panel. Click the back wall of the left hole in the viewport. "
                          "Check both centers, radii and volume in preview, after OK, after "
                          "undo and redo, and after reopening the native file.",
                limits="Parameters use panel setters. The dialog, pick and OK use Qt mouse events. "
                       "The synthetic analytic model does not cover damaged or split imported faces.")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    if target.exists() or target.suffix.lower() != ".json":
        raise ValueError("Choose a new JSON file")
    result = run()
    with target.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print("Checked", len(result["cases"]), "direct-edit cases")
