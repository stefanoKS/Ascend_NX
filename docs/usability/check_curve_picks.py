"""Check how five curve choices change six commands using the same first click.

Run with the isolated offscreen profile in verification/README.md. Pass an
unused JSON file. The thirty native projects are created under a temporary path.
"""
import FreeCAD  # Initialize the pinned CAD runtime before Qt.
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
from core.frames import ABS, along
from core.model import Document
from ui.window import Window
from verification.base_trials import close_window, flush
from verification.snapshot import fingerprint


SEGMENTS = ((0, 0, 16, 0), (16, 0, 32, 0), (32, 0, 32, 12))
COUNTS = {"Single":1, "Tangent":2, "Connected":3, "Chain":2, "Feature":3}
TOOLS = ("extrude", "revolve", "composite", "sweep", "swept", "through_curves")


def add_sketch(doc, name, plane):
    return doc.create("sketch", name, plane=plane, elements=[
        dict(type="line", x=x, y=y, x2=x2, y2=y2) for x, y, x2, y2 in SEGMENTS])


def click(button):
    assert button.isEnabled() and button.isVisible(), button
    QTest.mouseClick(button, Qt.LeftButton)
    flush()


def pick(window, pos):
    view = window.view
    QTest.mouseClick(view, Qt.LeftButton, pos=view.project(pos).toPoint())
    flush()
    menu = getattr(window, "popup", None)
    if menu and menu.isVisible():
        first = next(a for a in menu.actions() if not a.isSeparator())
        QTest.mouseClick(menu, Qt.LeftButton, pos=menu.actionGeometry(first).center())
        flush()


def prepare(p, guide):
    if p.kind in ("extrude", "revolve"):
        assert p.set_value("output", "Sheet")
        if p.kind == "revolve":
            assert p.set_value("axis", "ABS.Y")
        assert p.set_value("end", 90 if p.kind == "revolve" else 2)
        return p.extent_rows["section"]
    if p.kind == "swept":
        assert p.set_value("guides", [guide]) and p.set_value("placement", "In place")
        return p.swept_rows["sections"]
    if p.kind == "sweep":
        assert p.set_value("guide", guide)
        return p.swept_rows["section"]
    if p.kind == "through_curves":
        return p.input_rows.rows["sections"]
    return p.path_step


def measure(shape, kind, count):
    assert shape.isValid() and not shape.Solids
    length = (16, 32, 44)[count-1]
    # Two straight-line segments have equal length. Verify the actual extents
    # before using length or area to distinguish the three selections.
    box = shape.optimalBoundingBox()
    radius = min(length, 32)
    depth = radius if kind == "revolve" else 0 if kind == "composite" else 2
    actual = (box.XMin, box.XMax, box.YMin, box.YMax, box.ZLength)
    expected = (0, radius, 0, max(length-32, 0), depth)
    assert max(abs(a-b) for a, b in zip(actual, expected)) < 1e-5, (actual, expected)
    if kind == "composite":
        assert abs(shape.Length - length) < 1e-6
        return round(shape.Length, 8)
    area = 2 * length
    if kind == "revolve":
        # Quarter disk plus the cylindrical wall if the return leg is included.
        area = pi * min(32, length)**2 / 4 + (pi * 32 * 12 / 2 if count == 3 else 0)
    assert abs(shape.Area - area) < 1e-5, (shape.Area, area)
    return round(shape.Area, 8)


def trial(kind, rule, path):
    print(kind, rule, flush=True)
    doc = Document()
    add_sketch(doc, "Path", "ABS.XY")
    guide = None
    if kind in ("swept", "sweep"):
        guide = doc.create("curve_line", "Guide", z2=2)
    if kind == "through_curves":
        plane = doc.add("plane", "Parallel", mode="offset", plane="ABS.XY", distance=2)
        add_sketch(doc, "Upper", plane)
    window = Window(doc)
    window.resize(1440, 900)
    window.show()
    window.view.orient(along((0, 0, 0), (1, -1, 2)) if kind == "through_curves" else ABS)
    window.view.fit()
    window.select("")
    flush()
    try:
        before = doc.state(), doc.depth
        window.command(kind)
        flush()
        p = window.editor
        row = prepare(p, guide)
        flush()
        key = row.key
        click(row.more)
        dialog = row.options_dialog
        dialog.rule.setCurrentIndex(dialog.rule.findData(rule))
        click(dialog.actions.button(QDialogButtonBox.Ok))
        assert window.intent.rule.currentData() == rule
        seeds = []
        for z in ([0, 2] if kind == "through_curves" else [0]):
            for x in ([8, 24] if rule == "Chain" else [8]):
                seeds.append((x, 0, z))
                pick(window, seeds[-1])
        if kind == "sweep":
            assert p.value("output") == "Solid"
            assert not p.change and not p.ok.isEnabled()
            assert "close" in p.feedback.text().lower()
            assert (doc.state(), doc.depth) == before
            assert p.set_value("output", "Sheet")
            flush()
        assert p.change and p.ok.isEnabled(), (p.feedback.text(), window.prompt.text())
        uid = p.change.uid
        count = COUNTS[rule]
        value = measure(p.change.model.parts[doc.target].shapes[uid], kind, count)
        assert (doc.state(), doc.depth) == before
        click(p.ok)
        assert window.editor is None and doc.depth == before[1] + 1
        measure(doc.active.shapes[uid], kind, count)
        after = doc.state(), doc.depth
        window.command("undo")
        flush()
        assert (doc.state(), doc.depth) == before
        window.command("redo")
        flush()
        assert (doc.state(), doc.depth) == after
        measure(doc.active.shapes[uid], kind, count)
        doc.save(path)
        other = Document.open(path)
        try:
            reopened = measure(other.active.shapes[uid], kind, count)
        finally:
            other.close()
        return dict(command=kind, field=key, rule=rule, clicks_mm=seeds,
                    input_segments=count, quantity="length_mm" if kind == "composite" else "area_mm2",
                    preview=value, reopened=reopened, undo_redo=True, solid_rejected=kind=="sweep")
    finally:
        if window.editor:
            window.cancel()
        close_window(window)


def run():
    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    source = fingerprint(ROOT)
    with TemporaryDirectory() as folder:
        cases = [trial(k, r, Path(folder)/f"{k}-{r}.FCStd") for k in TOOLS for r in COUNTS]
    assert source == fingerprint(ROOT)
    return dict(source_sha256=source, segments_xy_mm=SEGMENTS, cases=cases,
                method="Use a 2 mm sheet, a 90 degree revolution about Y, two parallel "
                       "sections 2 mm apart or a 2 mm guide with in-place sections. Chain Between ends on the second "
                       "line. Sweep Along Guide first rejects Solid, then accepts Sheet.",
                scope="Offscreen Qt clicks on one open three-segment sketch per section. "
                      "Form setters provide non-selection parameters and the sweep guide. "
                      "Compare extents and length or area in preview, on commit, after undo and redo "
                      "and after reopening. Branches and multiple curve owners are not covered.")


if __name__ == "__main__":
    target = Path(sys.argv[1])
    if target.exists() or target.suffix.lower() != ".json":
        raise ValueError("Use a new JSON file")
    result = run()
    with target.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(result, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print("Checked", len(result["cases"]), "curve choices")
