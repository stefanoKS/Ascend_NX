"""Start from the actual New dialog and leave the default cameras in charge.

Run python -IB -X utf8 docs/usability/check_new_model.py from the project root.
Add --typed to enter 20 mm for the circle diameter and stroke length, keeping
the same windows and automatic zoom. Use --chain for short Profile and Polyline
examples launched on 1366 x 768 and 1280 x 720 displays. Use --contacts for
five fixed screen pixels on and near a circle at 175% scale.
Each profile uses a new application process.
Mouse locations are generated from
the part, rounded to real screen pixels and checked against the Qt recipient.
"""
# The embedded interpreter initializes __main__ when FreeCAD first loads.
from sys import argv
if __name__ == "__main__" and argv[1:2] == ["--worker"]:
    import FreeCAD

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ROOT / ".runtime/checks"
CASES = (
    (1150, 745, 1.0, "en"),
    (1280, 720, 1.0, "ja"),
    (1366, 768, 1.0, "en"),
    (1560, 920, 1.0, "en"),
    (1720, 977, 1.0, "ja"),
    (1560, 920, 1.5, "en"),
    (1560, 920, 2.0, "ja"),
)


CHAINS = (
    (1366, 768, 1.0, "en", "polyline", 0),
    (1366, 768, 1.0, "en", "sketch_profile", 0),
    (1280, 720, 1.0, "ja", "polyline", 5),
    (1280, 720, 1.0, "ja", "sketch_profile", 5),
)


def exercise(folder, width, height, scale, language, mode=None, z=0, *, typed=False,
             viewport_input=None, contact_index=None):
    from math import dist, hypot, sqrt

    from part_flow import POINTERS, Window, pointer, pump, type_value
    from PySide6.QtCore import QPoint, QPointF, QTimer, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QDialogButtonBox, QToolButton
    from verification.snapshot import fingerprint

    app = QApplication.instance() or QApplication([])
    screen = app.primaryScreen()
    size = screen.availableGeometry().size()
    assert app.platformName() == "offscreen" and screen.devicePixelRatio() == scale
    source = fingerprint(ROOT)
    w = Window()
    theme = "dark" if language == "ja" else "light"
    w.appearance.apply(language, theme)
    w.resize(width, height)
    w.move(2, 2)
    if mode:
        w.showMaximized()
    else:
        w.show()
    w.activateWindow()
    pump()
    v = w.view

    def launch(key, tab=None):
        if tab:
            i = next(j for j in range(w.tabs.count()) if w.tabs.key(j) == tab)
            pointer(w.tabs, w.tabs.tabRect(i).center())
        button = next(b for b in w.findChildren(QToolButton, "tool_" + key) if b.isVisible())
        pointer(button)
        assert w.editor, w.prompt.text()
        return w.editor

    def point(x, y, z=5, *, hover=False):
        projected = v.project((x, y, z))
        if viewport_input is not None:
            viewport_input(v, projected, hover=hover)
        else:
            pointer(v, projected.toPoint(), hover=hover)

    def dimension(panel, key, x, y):
        """Enter a precise dimension while pointing at a deliberately different value."""
        if not typed:
            point(x, y)
            return
        state = d.state(), d.depth, len(panel.elements)
        point(x - 1, y, hover=True)
        field = panel.live.edits[key]
        assert app.focusWidget() is v and field.isVisible()
        for char in "20":
            QTest.keyClicks(app.focusWidget(), char)
            pump()
            assert (d.state(), d.depth, len(panel.elements)) == state
        assert app.focusWidget() is field and panel.live.locked()[key] == "20"
        assert w.grab().save(str(folder / (key + ".png")))
        QTest.keyClick(field, Qt.Key_Return)
        pump()
        assert len(panel.elements) == state[-1] + 1 and (d.state(), d.depth) == state[:2]

    def blank():
        pointer(v, QPoint(v.width() - 38, v.height() - 47))
        assert not v.selected

    def accept(panel):
        assert panel.change and panel.ok.isEnabled(), panel.feedback.text()
        uid = panel.change.uid
        pointer(panel.ok)
        assert w.editor is None
        return uid

    def camera():
        return v.camera, v.focus, QPointF(v.pan), v.scale

    def check_chain(mode, z):
        from verification.actions import reopened, undo_redo

        frames = {}
        def capture(name, target=None):
            # Include the task window at its real position. Other windows and
            # the desktop remain outside this test.
            from PySide6.QtGui import QPainter
            pump()
            image = w.grab()
            host = w.command_host
            if host.isVisible() and host.isWindow():
                painter = QPainter(image)
                try:
                    painter.drawPixmap(w.mapFromGlobal(host.mapToGlobal(QPoint())), host.grab())
                finally:
                    painter.end()
            assert image.save(str(folder / (name + ".png")))
            if target is not None:
                widget, where = target
                xy = widget.mapToGlobal(where)
                assert app.widgetAt(xy) is widget, (name, widget, app.widgetAt(xy))
                frames[name] = w.mapFromGlobal(xy).toTuple()
            else:
                frames[name] = None

        def key(number):
            QTest.keyClick(app.focusWidget(), number)
            pump()

        def pair(length, angle, name):
            for digit in length:
                QTest.keyClicks(app.focusWidget(), digit)
            key(Qt.Key_Tab)
            for digit in angle:
                QTest.keyClicks(app.focusWidget(), digit)
            field = app.focusWidget()
            assert field is p.live.edits["angle"]
            capture(name, (field, field.rect().center()))
            key(Qt.Key_Return)

        before = camera()
        p = launch("sketch")
        point(35 if z else 20, 22 if z else 13, z)
        pointer(p.ok)
        assert p.setup is None and p.frame().o[2] == z
        button = next(b for b in w.findChildren(QToolButton, "tool_" + mode) if b.isVisible())
        capture("tool", (button, button.rect().center()))
        launch(mode)
        point(0, 0, z)
        point(12, 0, z, hover=True)
        pair("12", "0", "first")
        point(12, 8, z, hover=True)
        pair("8", "90", "second")
        if mode == "polyline":
            btn = p.mode_bar.open_path
            capture("stop", (btn, btn.rect().center()))
            pointer(btn)
        else:
            capture("stop")
            key(Qt.Key_Escape)
        assert p.change and p.mode_bar.finish.isEnabled(), p.feedback.text()
        sketch = p.change.uid
        pointer(p.mode_bar.finish)
        assert not w.editor and camera() == before
        geometry = d.active.shapes[sketch]
        assert len(geometry.Edges) == 2 and abs(geometry.Length - 20) < 1e-6
        blank()

        state = d.state(), d.depth
        p = launch("extrude", "Home")
        assert p.value("output") == "Inferred" and p.collector.rule == "Infer"
        point(6, 0, z, hover=True)
        assert v.hover.partition(":")[0] == sketch, v.hover
        assert v.flags["labels"] and v.flags["wcs"]
        capture("pick", (v, v.project((6, 0, z)).toPoint()))
        shown = v.grab().toImage()
        assert shown.save(str(folder / "hover.png"))
        try:
            v.flags["labels"] = False
            bare = v.grab().toImage()
        finally:
            v.flags["labels"] = True
        assert shown == v.grab().toImage()
        a, b = v.project((0, 0, z)), v.project((12, 0, z))
        stroke = {(a + (b-a) * (i / 1200)).toPoint().toTuple() for i in range(1201)}
        changed = sum(shown.pixel(*pt) != bare.pixel(*pt) for pt in stroke)
        assert changed == 0, (changed, len(stroke))

        point(6, 0, z)
        assert p.change and p.proposed["output"] == "Sheet", p.feedback.text()
        preview = p.change.model.parts[d.target].shapes[p.change.uid]
        assert abs(preview.Area - 500) < 1e-6
        type_value(p.dimensions.boxes["end"][1], "5")
        key(Qt.Key_Return)
        assert (d.state(), d.depth) == state
        capture("end", (p.ok, p.ok.rect().center()))
        uid = accept(p)
        assert v.selected == uid
        assert ("100 mm²" in w.info.text()), w.info.text()
        capture("result")
        assert d.depth == state[1] + 1
        with reopened(d) as other:
            sheet = other.active.shapes[uid]
            assert sketch in other.active.parents[uid] and sheet.isValid()
            assert not sheet.Solids and len(sheet.Faces) == 2 and abs(sheet.Area - 100) < 1e-6
            assert abs(sheet.BoundBox.ZMin-z) < 1e-6 and abs(sheet.BoundBox.ZMax-z-5) < 1e-6
        undo_redo(d, state[0])
        assert fingerprint(ROOT) == source
        return dict(source_sha256=source, tool=mode, plane_z_mm=z, stroke_mm=[12, 8],
                    screen_px=[size.width(), size.height()], window_px=[w.width(), w.height()],
                    language=language, theme=theme, presses=len(POINTERS), frames=frames,
                    centerline_pixels=len(stroke), changed_by_captions=changed,
                    sheet_area_mm2=100, faces=2, solids=0, native_reopen=True, undo_redo=True)

    confirmed = []

    def model():
        dialog = app.activeModalWidget()
        try:
            assert dialog and dialog.objectName() == "newPart"
            assert dialog.templates.currentRow() == 0 and dialog.units.currentData() == "mm"
            pointer(dialog.actions.button(QDialogButtonBox.StandardButton.Ok))
            confirmed.append(True)
        except Exception as exc:
            confirmed.append(repr(exc))
            if dialog:
                dialog.reject()

    try:
        old = w.doc
        w.quick["new"].pressed.connect(lambda: QTimer.singleShot(0, model))
        pointer(w.quick["new"])
        d = w.doc
        assert confirmed == [True] and d is not old, confirmed
        if not mode:
            assert (w.width(), w.height()) == (width, height)
        csys, = d.nodes
        assert not v.visible("ABS") and not w.items["ABS"].isExpanded()
        assert w.items[csys].isExpanded() and v.displayed(csys + ".XY", "plane")
        depth = d.depth
        if mode and not z:
            return check_chain(mode, z)
        p = launch("plane")
        point(20, 13, 0, hover=True)
        assert v.hover == csys + ".XY"
        point(20, 13, 0)
        type_value(p.fields["distance"], "5 mm")
        ref = accept(p)
        assert d.active.frames[ref].o == (0., 0., 5.)
        blank()
        if mode:
            return check_chain(mode, z)
        before = camera()
        p = launch("sketch")
        point(35, 22)
        assert p.value("plane") == ref
        pointer(p.ok)
        assert p.setup is None and not w.command_host.isVisible()
        assert v.camera.z == p.frame().z and p.show_grid
        zoom = v.scale
        launch("circle")
        point(0, 0)
        dimension(p, "diameter", 10, 0)
        radius = p.solved[0]["diameter"] / 2
        assert abs(radius - 10) * zoom < 1
        launch("line")
        point(20, 0)
        start = p.clicks[0]
        if contact_index is not None:
            from contact_flow import check
            return check(w, folder, contact_index, source)
        for sign in (-1, 1):
            point(5, sign * sqrt(75), hover=True)
            xy, cue = p.overlay.cursor
            assert cue.startswith("Tangent") and xy[1] * sign > 0
            assert abs(hypot(*xy) - radius) < 1e-6
            assert abs(sum(a * (b - a) for a, b in zip(xy, start))) < 1e-6
        point(5, sqrt(75))
        assert any(r["type"] == "tangent" for r in p.relations)
        if viewport_input is not None:
            endpoint = p.solved[-1]
            assert dist((endpoint["x2"], endpoint["y2"]), xy) < 1e-6, "Tangent moved on press"
        launch("line")
        point(-10, -20)
        dimension(p, "length", 10, -20)
        line = p.solved[2]
        span = dist((line["x"], line["y"]), (line["x2"], line["y2"]))
        assert abs(span - 20) * zoom <= 1.001
        if typed:
            assert abs(radius - 10) < 1.e-7 and abs(span - 20) < 1.e-7
        launch("rectangle")
        point(23, 8)
        point(31, 19)
        assert p.change, p.feedback.text()
        sketch = p.change.uid
        pointer(p.mode_bar.finish)
        assert w.editor is None and camera() == before
        blank()
        assert sketch in w.scene_ids and len(d.active.shapes[sketch].Edges) == 7
        assert v.displayed(ref, "plane")
        assert w.grab().save(str(folder / "finished.png"))
        p = launch("studio_spline", "Curve")
        for i, (x, y, kind) in enumerate(((0, 0, "center"), (6, -8, "curve"), (0, -20, "mid"))):
            point(x, y, hover=True)
            assert p.grips.snap and p.grips.snap.kind == kind, (kind, p.grips.snap)
            preview = p.grips.snap.xyz
            point(x, y)
            assert len(p.grips.xyz) == i + 1
            if viewport_input is not None:
                assert dist(preview, p.grips.xyz[-1]) < 1e-6, "Spline point moved on press"
        spline = accept(p)
        cell = w.tree.indexFromItem(w.items[spline], 0)
        w.tree.scrollTo(cell)
        pump()
        pointer(w.tree.viewport(), w.tree.visualRect(cell).center())
        assert w.selected_id() == spline
        areas = []
        for kind, length in (("spline", d.active.shapes[spline].Length), ("line", span)):
            p = launch("extrude", "Home" if kind == "spline" else None)
            if kind == "line":
                point(6, -20)
            assert p.change and p.proposed["output"] == "Sheet", p.feedback.text()
            type_value(p.dimensions.boxes["end"][1], "5")
            uid = accept(p)
            sheet = d.active.shapes[uid]
            assert sheet.isValid() and not sheet.Solids
            assert abs(sheet.Area - length * 5) < 1e-4
            areas.append(round(sheet.Area, 8))
            blank()
        assert d.depth == depth + 5 and sketch not in w.scene_ids
        assert w.grab().save(str(folder / "sheets.png"))
        # Reopen the exact feature references. Keep dimensions in the sketch.
        from core.model import Document
        from core.design import index

        filename = str(folder / "New model.FCStd")
        d.save(filename)
        check = Document.open(filename)
        try:
            records = index(check.design[check.target]["features"])
            args = records[sketch]["args"]
            assert any(r["type"] == "tangent" and r.get("automatic") for r in args["relations"])
            refs = records[spline]["args"]["curve_snaps"]
            assert [r["kind"] for r in refs] == ["center", "curve", "mid"]
            assert all(r["owner"] == sketch for r in refs)
            if typed:
                assert {"diameter", "length"} <= {r["type"] for r in args["dimensions"]}
            assert abs(check.active.shapes[uid].Area - 5 * span) < 1.e-4
        finally:
            check.close()
        assert fingerprint(ROOT) == source
        return dict(source_sha256=source, width=width, height=height, scale=scale,
                    logical_px=[size.width(), size.height()], language=language, theme=theme,
                    viewport=[v.width(), v.height()], restored_camera=True, sketch_edges=7,
                    both_tangents=True, snaps=["center", "curve", "mid"],
                    model_zoom=round(before[-1], 8), sketch_zoom=round(zoom, 8),
                    radius_mm=round(radius, 8), line_mm=round(span, 8), sheet_areas_mm2=areas,
                    undo_steps=d.depth - depth, presses=len(POINTERS),
                    typed_dimensions=typed, native_reopen=True)
    except Exception:
        w.grab().save(str(folder / "failure.png"))
        raise
    finally:
        if app.activePopupWidget():
            app.activePopupWidget().close()
        while w.editor:
            w.cancel()
        w.doc.saved = w.doc.state()
        w.close()
        w.deleteLater()
        pump()


def main():
    if not __debug__:
        raise SystemExit("Enable assertions.")
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    flags = [k for k in ("--typed", "--chain", "--contacts") if k in sys.argv]
    if len(flags) > 1:
        raise SystemExit("Run each procedure separately.")
    contacts = "--contacts" in flags
    configs = CHAINS if "--chain" in sys.argv else CASES
    if contacts:
        configs = ((1380, 770, 1.75, "ja"),) * 5
    if sys.argv[1:2] == ["--worker"]:
        run = Path(sys.argv[2]).resolve(strict=True)
        assert run.is_relative_to(CHECKS.resolve())
        index = int(sys.argv[3])
        result = exercise(run, *configs[index], typed=contacts or "--typed" in sys.argv,
                          contact_index=index if contacts else None)
        (run / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf8")
        return
    from check_part_flow import RUNTIME, PYTHON, SCREENS, read

    CHECKS.mkdir(exist_ok=True, parents=True)
    parent = Path(mkdtemp(prefix="new-model-", dir=CHECKS))
    print("New Model report", parent, flush=True)
    plugins = RUNTIME / "lib/qt6/plugins"
    runs = []
    for index, (width, height, ratio, language, *chain) in enumerate(configs):
        case = parent / str(index)
        case.mkdir()
        with TemporaryDirectory(dir=case) as profile:
            config = Path(profile) / "screen.json"
            if contacts:
                x, y = 2560, 1440
            else:
                x, y = (width, height) if chain else next((a, b) for _, _, s, a, b in SCREENS if s == ratio)
            screen = dict(name="Review", x=0, y=0, width=x, height=y,
                          logicalDpi=96, logicalBaseDpi=96, dpr=1.0)
            config.write_text(json.dumps(dict(screens=[screen])), encoding="utf8")
            env = dict(os.environ, PATH=str(PYTHON.parent) + os.pathsep + os.environ["PATH"],
                       FREECAD_USER_HOME=profile, APPDATA=profile, LOCALAPPDATA=profile,
                       TEMP=profile, TMP=profile, QT_PLUGIN_PATH=str(plugins),
                       QT_QPA_PLATFORM_PLUGIN_PATH=str(plugins / "platforms"),
                       QT_QPA_PLATFORM="offscreen:configfile=" + config.relative_to(ROOT).as_posix(),
                       QT_SCALE_FACTOR=str(ratio))
            subprocess.run([str(PYTHON), "-IB", "-X", "utf8", str(Path(__file__).resolve()),
                            "--worker", str(case), str(index), *flags], cwd=ROOT, env=env,
                           check=True, timeout=300)
        runs.append(read(case / "result.json"))
        print(width, height, ratio, language, runs[-1]["presses"], flush=True)
    source, = {row.pop("source_sha256") for row in runs}
    report = dict(source_sha256=source, profiles=runs, typed=bool(flags),
                  scope="New Model dialog, untouched view scales, Qt offscreen pointer recipients. "
                        "Clicks round to the nearest logical pixel. Sheet areas are checked against "
                        "the resulting measured stroke or spline length times 5 mm travel.")
    if configs is CHAINS:
        report["scope"] = ("Extrude an open, two-leg profile. Compare pixels along the projected "
                           "12 mm leg with captions on and off. Check validity, support, undo, redo "
                           "and native reopen with a 5 mm sheet.")
    if contacts:
        report["scope"] = ("Five independent Japanese dark New Model runs. Use the 175% virtual "
                           "screen and the same physical pixel throughout the final hover, press "
                           "and release. Compare the live cue, solved line and native sketch. "
                           "Positions apply to this display and fixture only.")
    (parent / "summary.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    main()
