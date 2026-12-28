"""Compare the U21 offset command with measured open-path NX examples.

Run from the project root using system Python. The fixture uses the pinned
modeling application and the recorded numbers. The replay does not run NX.
"""
from sys import argv

if __name__ == "__main__" and argv[1:2] == ["--worker"]:
    import FreeCAD

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = HERE / "evidence/U21-nx-offsets.json"


def capture_sides(panel, folder, measure):
    """Toggle the actual offset control and check both readings in both languages."""
    from hashlib import sha256
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QPainter
    from part_flow import pointer, pump

    win = panel.window
    host = win.command_host
    button = panel.fields["reverse_section"]
    group = panel.form.section_heading(panel.fields["offset_mode"])
    assert group is panel.form.section_heading(button)
    panel.scroll.ensureWidgetVisible(group, 0, 20)
    pump()
    if not group.isChecked():
        pointer(group)
    captures = {}
    for lang in ("en", "ja"):
        if lang == "ja":
            pointer(win.appearance.language_button)
            pointer(win.appearance.theme_button)
        assert win.appearance.language == lang
        for reversed_side in (False, True):
            panel.scroll.ensureWidgetVisible(button, 0, 66)
            pump()
            pos = QPoint(8, button.rect().center().y())
            assert button.isVisible() and button.isChecked() == reversed_side
            assert panel.change and panel.proposed.get("reverse_section", False) == reversed_side
            shape = panel.change.model.parts[win.doc.target].shapes[panel.change.uid]
            row = measure(shape)
            assert (row["volume_mm3"], row["area_mm2"]) == ((95, 238) if reversed_side else (105, 262))
            image = win.grab()
            if host.isWindow():
                painter = QPainter(image)
                try:
                    painter.drawPixmap(win.mapFromGlobal(host.mapToGlobal(QPoint())), host.grab())
                finally:
                    painter.end()
            key = lang + ("-reverse" if reversed_side else "-forward")
            file = folder / ("U21-wall-" + key + ".png")
            assert image.save(str(file))
            captures[key] = dict(file=file.name, sha256=sha256(file.read_bytes()).hexdigest(),
                                 target=win.mapFromGlobal(button.mapToGlobal(pos)).toTuple(),
                                 reverse=reversed_side, **row)
            pointer(button, pos)
        assert not button.isChecked()
    return captures


def examine(case, profile, folder):
    from core.cad_values import bounds
    from core.templates import new_project
    from part_flow import Window, pump
    from verification.actions import reopened, undo_redo

    doc = new_project()
    csys, = doc.nodes
    support = doc.add("plane", "Plane", mode="offset", plane=csys + ".XY", distance=5)
    points = [pt[:2] for pt in profile]
    if case["path_start_mm"] == profile[-1]:
        points.reverse()
    assert points[0] == case["path_start_mm"][:2]
    assert case["direction"] == ([1, 0, 0] if points[0] == [0, 0] else [0, -1, 0])
    assert case["extrude_z"] in (-1, 1)
    path = dict(type="polyline", closed=False, points=points)
    sketch = doc.create("sketch", "L", plane=support, elements=[path])
    win = Window(doc)
    win.resize(1440, 890)
    win.move(4, 4)
    win.show()
    win.activateWindow()
    pump()
    before, depth = doc.state(), doc.depth
    key = case["id"]
    mode = {"NoOffset": "Single", "SymmetricOffset": "Symmetric per side",
            "SingleOffset": "Single-Sided", "NonsymmetricOffset": "Two-Sided"}[case["offset"]]

    def shape_info(shape):
        assert shape.isValid()
        box = bounds(shape)
        result = dict(outcome="solid" if shape.Solids else "sheet",
                      faces=len(shape.Faces), edges=len(shape.Edges), vertices=len(shape.Vertexes),
                      area_mm2=round(shape.Area, 7),
                      bounds_mm=[round(value, 7) for value in
                                 (box.XMin, box.YMin, box.ZMin, box.XMax, box.YMax, box.ZMax)])
        if shape.Solids:
            assert len(shape.Solids) == 1
            result["volume_mm3"] = round(shape.Volume, 7)
        return result

    try:
        win.select(sketch)
        win.command("extrude")
        pump()
        panel = win.editor
        assert panel.value("output") == "Inferred" and panel.value("section") == sketch
        panel.set_value("end", "5")
        if case["request"] != "default":
            panel.set_value("output", case["request"])
        if case["extrude_z"] < 0:
            panel.set_value("reverse", True)
        panel.set_value("offset_mode", mode)
        a, b = case["values_mm"]
        if mode == "Two-Sided":
            panel.set_value("first_offset", str(a))
        if mode != "Single":
            panel.set_value("second_offset", str(b))
        pump()
        assert (doc.state(), doc.depth) == (before, depth)
        if key == "solid-request":
            assert not panel.change and not panel.ok.isEnabled() and case["outcome"] == "sheet"
            panel.cancel.click()
            pump()
            assert win.editor is None and (doc.state(), doc.depth) == (before, depth)
            return dict(id=key, outcome="rejected", match=False, cancel_restored=True,
                        note="Use Inferred for an unoffset open sheet. Explicit Solid requires closure or a wall.")
        assert panel.change and panel.ok.isEnabled(), (key, panel.feedback.text())
        uid = panel.change.uid
        preview = shape_info(panel.change.model.parts[doc.target].shapes[uid])
        if mode in ("Two-Sided", "Single-Sided"):
            assert panel.proposed["offset_follows_vector"] is True
        if key != "one-side":
            assert all(case.get(k) == value for k, value in preview.items()), (key, preview, case)
        else:
            assert case["outcome"] == "rejected" and preview["volume_mm3"] == 105
        images = capture_sides(panel, folder, shape_info) if key == "zero-one" else {}
        # Each side switch rebuilds a disposable preview with a new prospective ID.
        uid = panel.change.uid
        assert shape_info(panel.change.model.parts[doc.target].shapes[uid]) == preview
        assert (doc.state(), doc.depth) == (before, depth)
        panel.ok.click()
        pump()
        assert win.editor is None and doc.depth == depth + 1
        assert shape_info(doc.active.shapes[uid]) == preview
        with reopened(doc) as other:
            assert sketch in other.active.parents[uid]
            assert shape_info(other.active.shapes[uid]) == preview
        undo_redo(doc, before)
        assert shape_info(doc.active.shapes[uid]) == preview
        row = dict(id=key, **preview, native_reopen=True, undo_redo=True, match=key != "one-side")
        if images:
            row["images"] = images
        if key == "one-side":
            row["note"] = "Ascend accepts this extra open wall. Choose Two-Sided with start zero for the shared case."
        return row
    finally:
        while win.editor:
            win.cancel()
        doc.saved = doc.state()
        win.close()
        win.deleteLater()
        pump()


def worker(folder):
    sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(HERE)]
    from PySide6.QtWidgets import QApplication
    from verification.snapshot import fingerprint

    app = QApplication.instance() or QApplication([])
    assert app.platformName() == "offscreen"
    source = fingerprint(ROOT)
    record = json.loads(SOURCE.read_text(encoding="utf8"))
    # Catch a changed reference before running the fixed millimeter fixture.
    assert record["part_units"] == "mm" and record["travel_mm"] == 5
    assert record["points_mm"] == [[0, 0, 5], [12, 0, 5], [12, 8, 5]]
    rows = []
    for case in record["cases"]:
        result = examine(case, record["points_mm"], folder)
        print(result["id"], result["outcome"], result["match"], flush=True)
        rows.append(result)
    results = {row["id"]: row for row in rows}
    assert len(rows) == len(results) == 14
    assert [r["id"] for r in rows if not r["match"]] == ["solid-request", "one-side"]
    # NX rejected its single offset here. The extra Ascend option should
    # yield exactly the wall produced by the shared two-sided 0 to 1 case.
    for field in ("outcome", "faces", "edges", "vertices", "bounds_mm", "volume_mm3", "area_mm2"):
        assert results["one-side"][field] == results["zero-one"][field], field
    assert source == fingerprint(ROOT)
    data = dict(source_sha256=source, reference=SOURCE.name, cases=rows,
                scope="Direct panel inputs with a synthetic sketch. Section reversal is reproduced by "
                      "using the measured path start. Compared the body type, counts, bounds, area and "
                      "solid volume. This does not measure physical clicks or arbitrary section shapes.")
    with (folder / "measurements.json").open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    if not __debug__:
        raise SystemExit("Keep assertions enabled.")
    checks = ROOT / ".runtime/checks"
    if sys.argv[1:2] == ["--worker"]:
        folder = Path(sys.argv[2]).resolve(strict=True)
        assert folder.is_relative_to(checks.resolve())
        worker(folder)
        return

    sys.path.insert(0, str(HERE))
    from check_part_flow import PYTHON, RUNTIME
    if not PYTHON.is_file():
        raise SystemExit("Prepare the pinned runtime first.")
    checks.mkdir(parents=True, exist_ok=True)
    folder = Path(mkdtemp(dir=checks, prefix="offsets-"))
    print("Offset measurements", folder, flush=True)
    with TemporaryDirectory(dir=checks) as home:
        plugins = RUNTIME / "lib/qt6/plugins"
        config = Path(home) / "screen.json"
        screen = dict(name="Review", x=0, y=0, width=1920, height=1080, logicalDpi=96,
                      logicalBaseDpi=96, dpr=1.0)
        config.write_text(json.dumps(dict(screens=[screen])), encoding="utf8")
        env = dict(os.environ, PATH=str(PYTHON.parent) + os.pathsep + os.environ["PATH"],
                   FREECAD_USER_HOME=home, APPDATA=home, LOCALAPPDATA=home, TEMP=home, TMP=home,
                   QT_PLUGIN_PATH=str(plugins), QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"),
                   QT_QPA_PLATFORM="offscreen:configfile=" + config.relative_to(ROOT).as_posix(),
                   QT_SCALE_FACTOR="1")
        subprocess.run([PYTHON, "-IB", "-X", "utf8", Path(__file__).resolve(), "--worker", folder],
                       cwd=ROOT, env=env, check=True, timeout=300)


if __name__ == "__main__":
    main()
