"""U21 · One visible part from inferred datum to an associative Studio Spline and two sheets."""
# Initialize the FreeCAD interpreter before binding local names.
import FreeCAD
import json
import math
from pathlib import Path
import sys

import Part
from PySide6.QtCore import QPoint, QPointF, QRect, Qt, qVersion
from PySide6.QtGui import QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QToolButton

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]
from core.cad_values import bounds
from core.model import Document
from verification.snapshot import fingerprint
from core.design import index
from core.templates import new_project
from ui.window import Window


POINTERS = []
ON_TARGET = None


def pump():
    QApplication.processEvents()
    QApplication.processEvents()


def pointer(target, pos=None, *, hover=False, modifiers=Qt.NoModifier):
    """Fail instead of delivering a synthetic press to a hidden or occluded target."""
    pump()
    pos = target.rect().center() if pos is None else pos
    assert target.isVisible() and target.isEnabled() and target.rect().contains(pos), (target, pos)
    QTest.mouseMove(target, pos)
    pump()
    recipient = QApplication.widgetAt(target.mapToGlobal(pos))
    assert recipient is target, (target, pos, recipient)
    if ON_TARGET is not None:
        ON_TARGET(target, pos, hover, modifiers)
    if not hover:
        POINTERS.append(recipient.metaObject().className())
        QTest.mousePress(recipient, Qt.LeftButton, modifiers, pos)
        QTest.mouseRelease(recipient, Qt.LeftButton, modifiers, pos)
        pump()


def type_value(field, text):
    pointer(field)
    field.selectAll()
    QTest.keyClicks(field, text)
    pump()


def choose(box, key):
    pointer(box)
    target = box.model().index(box.findData(key), 0)
    assert target.isValid()
    view = box.view()
    view.scrollTo(target)
    pointer(view.viewport(), view.visualRect(target).center())
    assert box.currentData() == key


def exercise(w, out):
    d, v = w.doc, w.view
    log = {}
    def capture(name):
        pump()
        canvas = w.grab()
        if w.command_host.isVisible():
            host = w.command_host
            panel = host.grab()
            assert panel.save(str(out / (name + "-panel.png")))
            # A floating command is a separate Qt window. Draw its own capture
            # at its actual logical origin without an unrelated desktop image.
            if host.isWindow():
                painter = QPainter(canvas)
                try:
                    painter.drawPixmap(w.mapFromGlobal(host.mapToGlobal(QPoint())), panel)
                finally:
                    painter.end()
        assert canvas.save(str(out / (name + ".png")))

    def launch(key, tab=None):
        if tab:
            i = next(i for i in range(w.tabs.count()) if w.tabs.key(i)==tab)
            pointer(w.tabs, w.tabs.tabRect(i).center())
        button = next(b for b in w.findChildren(QToolButton,"tool_"+key) if b.isVisible())
        pointer(button)
        assert w.editor, w.prompt.text()
        return w.editor

    def point(x, y, z=5, *, hover=False):
        pos = v.project((x,y,z)).toPoint()
        pointer(v, pos, hover=hover)
        return pos

    def navigator(uid, column=0, modifiers=Qt.NoModifier):
        tree, item = w.tree, w.items[uid]
        cell = tree.indexFromItem(item, column)
        tree.scrollTo(cell)
        pump()
        pos = tree.visualRect(cell).center()
        assert tree.itemAt(pos) is item and tree.indexAt(pos).column() == column
        pointer(tree.viewport(), pos, modifiers=modifiers)
        if column == 0:
            assert w.selected_id() == uid

    def accept(p):
        assert p.change and p.ok.isEnabled(), (p.feedback.text(), w.prompt.text())
        uid = p.change.uid
        pointer(p.ok)
        assert w.editor is None, w.prompt.text()
        return uid

    def camera():
        return v.camera, v.focus, QPointF(v.pan), v.scale

    def check_dimensions(panel):
        pump()
        occupied = [w.command_host.frameGeometry()]
        for key in ("start", "end"):
            box, entry, _ = panel.dimensions.boxes[key]
            assert entry.isVisible() and v.rect().contains(box.geometry()), key
            area = QRect(box.mapToGlobal(QPoint()), box.size())
            assert not any(area.intersects(other) for other in occupied), (key, area, occupied)
            assert QApplication.widgetAt(entry.mapToGlobal(entry.rect().center())) is entry
            occupied.append(area)

    csys, = d.nodes
    depth = d.depth
    p = launch("plane")
    assert p.mode.currentData() == "inferred" and not p.change
    point(20, 13, 0, hover=True)
    assert v.hover == csys+".XY", v.hover
    point(20, 13, 0)
    assert p.plane_inputs.binding["plane"] == csys+".XY"
    type_value(p.fields["distance"], "5 mm")
    capture("01-plane")
    ref = accept(p)
    assert d.active.frames[ref].o == (0., 0., 5.)
    log["datum"] = dict(method="inferred", reference="Datum CSYS.XY", offset_mm=5)

    w.select("")
    before = camera()
    p = launch("sketch")
    assert p.setup.method.currentData() == "infer" and not p.ok.isEnabled()
    point(35,22)
    assert p.value("plane") == ref, (v.selected,w.prompt.text())
    capture("02-placement")
    pointer(p.ok)
    assert p.setup is None and not w.command_host.isVisible()
    assert v.overlay is p.overlay and not p.elements and not p.drawing
    assert p.show_grid and p.mode_bar.isVisible() and p.mode_bar.constraints.isVisible()
    assert p.frame().z == v.camera.z
    log["placement"] = dict(plane_z_mm=5, remaining_windows=0, active_tab=w.tabs.key(w.tabs.currentIndex()))
    v.scale = 10
    v.focus = p.frame().o
    v.pan = QPointF(v.width()%2/2, v.height()%2/2)
    v.update()
    pump()
    launch("circle")
    point(0,0)
    point(10,0)
    launch("line")
    point(20,0)
    for sign in (-1, 1):
        point(5, sign*math.sqrt(75), hover=True)
        target, hint = p.overlay.cursor
        assert hint.startswith("Tangent"), (target,hint)
        assert math.dist(target,(5,sign*math.sqrt(75))) < 1e-6
    capture("03-tangent")
    point(5, math.sqrt(75))
    assert any(r["type"]=="tangent" for r in p.relations)
    launch("line")
    point(-10,-20)
    point(10,-20)
    launch("rectangle")
    point(23,8)
    point(31,19)
    assert p.change, p.feedback.text()
    sketch = p.change.uid
    capture("03b-before-finish")
    pointer(p.mode_bar.finish)
    assert w.editor is None and camera() == before
    w.select("")
    pump()
    shape=d.active.shapes[sketch]
    assert len(shape.Edges)==7 and abs(bounds(shape).ZMin-5)<1.e-6
    assert v.displayed(ref, "plane") and v.displayed(csys+".XY", "plane")
    assert sketch in w.scene_ids
    capture("04-finished")
    log["sketch"] = dict(edges=7, restored_camera=True, shown_datums=True,
                         upper_y_mm=round(math.sqrt(75),9), relation="tangent")

    p = launch("studio_spline","Curve")
    assert p.grips.bar.mode == "infer" and not p.grips.xyz
    assert p.value("draw_plane") == "View" and str(p.value("degree")) == "5"
    for i, (x,y,kind) in enumerate(((0,0,"center"), (6,-8,"curve"), (0,-20,"mid"))):
        point(x,y,hover=True)
        hit=p.grips.snap
        assert hit and hit.kind==kind, (kind, hit, w.prompt.text())
        if not i:
            capture("05-center")
        point(x,y)
        assert len(p.grips.xyz) == i+1
    assert math.dist(p.grips.xyz[0], (0,0,5)) < 1e-6
    assert math.dist(p.grips.xyz[-1], (0,-20,5)) < 1e-6
    assert abs(math.dist(p.grips.xyz[1], (0,0,5))-10) < 1e-6
    log["spline"] = dict(rows=len(p.grips.xyz), kinds=["center","curve","mid"],
                         center_mm=list(p.grips.xyz[0]), z_mm=[round(row[2],8) for row in p.grips.xyz])
    capture("06-spline")
    spline = accept(p)
    assert sketch in d.active.parents[spline]
    curve = d.active.shapes[spline].Edges[0].Curve
    assert (curve.Degree, curve.NbPoles) == (5, 6)
    log["spline"].update(degree=curve.Degree, poles=curve.NbPoles,
                         length_mm=round(d.active.shapes[spline].Length, 9))
    navigator(spline)
    p = launch("extrude","Home")
    assert p.value("section")==spline and p.collector.rule=="Infer"
    assert float(p.value("end")) == 25
    assert p.value("output")=="Inferred" and p.proposed["output"]=="Sheet", p.feedback.text()
    check_dimensions(p)
    type_value(p.dimensions.boxes["end"][1], "5")
    assert p.change, p.feedback.text()
    check_dimensions(p)
    capture("07-spline-sheet")
    curved=accept(p)
    expected = d.active.shapes[spline].Length*5
    sheet = d.active.shapes[curved]
    assert not sheet.Solids and abs(sheet.Area-expected)<1e-4, (sheet.Area, expected)
    log["curved_sheet"] = dict(area_mm2=round(sheet.Area,6), expected_mm2=round(expected,6))

    w.select("")
    before, steps = d.state(), d.depth
    p = launch("extrude")
    assert not p.change and p.value("section")==""
    assert not p.section_options.isChecked() and not p.extent_rows["sections"].isVisible()
    capture("07b-extrude")
    row = p.extent_rows["section"]
    pointer(row.more)
    dialog = row.options_dialog
    assert dialog.isVisible() and dialog.rule.currentData() == "Infer"
    choose(dialog.rule, "Single")
    assert dialog.grab().save(str(out / "07c-options.png"))
    pointer(dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok))
    assert w.intent.rule.currentData() == "Single"
    assert p.section_options.isChecked() and p.extent_rows["section_keys"].isVisible()
    point(-5,-20)
    assert p.change, (p.feedback.text(),w.prompt.text())
    pointer(p.cancel)
    assert w.editor is None and (d.state(), d.depth) == (before, steps)
    w.select("")
    p = launch("extrude")
    assert not p.change and p.collector.rule == "Infer"
    point(-5, -20, hover=True)
    assert v.hover.startswith(sketch + ":Edge") and len(v.selection_marks) == 1, v.hover
    chosen = v.hover
    point(-5, -20)
    assert p.change and tuple(p.edge_hover.member_ids) == (chosen,), p.feedback.text()
    check_dimensions(p)
    type_value(p.dimensions.boxes["end"][1], "5")
    assert p.change, p.feedback.text()
    check_dimensions(p)
    log["callouts"] = dict(reachable=["start", "end"], limits_mm=[25, 5],
                           sections=["spline", "line"], covered=0)
    capture("08-open-line")
    flat=accept(p)
    face = d.active.shapes[flat]
    assert not face.Solids and abs(face.Area-100) < 1e-6,face.Area
    assert d.depth == depth+5, (d.depth, depth)
    log["line_sheet"] = dict(area_mm2=round(face.Area,6), width_mm=20, travel_mm=5,
                             solids=len(face.Solids), inferred="Single", explicit_cancel=True,
                             options_opened=True, edge_row_revealed=True)
    log["undo_count"] = d.depth-depth
    after=d.state()
    d.undo()
    assert flat not in d.active.shapes and len(d.active.shapes[sketch].Edges)==7
    d.redo()
    assert d.state()==after
    w.sync()
    w.select("")
    capture("09-complete")
    assert index(d.design[d.target]["features"])[flat]["args"]["output"]=="Sheet"
    # The plane eye and a retained section have different lifetimes. Check them
    # after a blank viewport pick, with no temporary selection highlight.
    assert w.items[ref].icon(1).isNull() and not v.displayed(ref, "plane")
    assert sketch not in w.scene_ids
    navigator(ref, 1)
    pointer(v, QPoint(v.width() - 35, v.height() - 32))
    assert not v.selected and v.displayed(ref, "plane") and not v.displayed(csys + ".XY", "plane")
    assert not w.items[ref].icon(1).isNull() and ref in v.candidates(v.project((-14,13,5)).toPoint())
    assert (d.state(), d.depth) == (after, depth + 5)
    navigator(sketch, 1)
    pointer(v, QPoint(v.width() - 35, v.height() - 32))
    assert sketch in w.scene_ids and w.records[sketch]["show_consumed"]
    assert d.depth == depth + 6
    capture("10-redisplay")
    visible = d.state()
    navigator(sketch, 2, Qt.ControlModifier)
    assert w.part_nav.current == sketch and set(w.scene_ids) == {sketch}
    assert d.depth == depth + 7 and w.part_nav.timeline.counter.text() == "1/4"
    capture("11-history")
    navigator(flat, 2, Qt.ControlModifier)
    assert w.part_nav.current == flat and w.part_nav.timeline.counter.text() == "4/4"
    assert {flat, curved, sketch} <= set(w.scene_ids) and d.depth == depth + 8
    for _ in range(2):
        w.command("undo")
    assert (d.state(), d.depth) == (visible, depth + 6)
    w.command("undo")
    assert (d.state(), d.depth) == (after, depth + 5) and sketch not in w.scene_ids
    w.command("redo")
    assert (d.state(), d.depth) == (visible, depth + 6) and sketch in w.scene_ids
    log["redisplay"] = dict(datum_session_only=True, sketch_undo_steps=1,
                            timeline_stations=[4, 1, 4], history_undone=True)
    log["verified_press_targets"] = len(POINTERS)
    d.save(str(out/"U21.FCStd"))
    d.export_step(str(out/"U21.step"), schema="AP242")
    return log


def run(out, language="en", theme="light", *, wall=False):
    if wall:
        from docs.usability import wall_flow
    app=QApplication.instance() or QApplication([])
    out.mkdir(exist_ok=False, parents=True)
    w=Window()
    w.replace(wall_flow.part() if wall else new_project())
    w.appearance.apply(language,theme)
    w.resize(1560,920)
    w.move(2,2)
    w.show()
    w.activateWindow()
    pump()
    w.view.fit()
    pump()
    try:
        # Store values while the screen wrapper is live. Qt can renew it during a dialog.
        screen = app.primaryScreen()
        size = screen.availableGeometry().size()
        profile = dict(language=language, theme=theme, platform=app.platformName(),
                       scale=screen.devicePixelRatio(), logical_px=[size.width(), size.height()])
        if wall:
            profile["checks"] = wall_flow.exercise(w, out, pointer, choose, type_value, pump)
            profile["presses"] = len(POINTERS)
        else:
            profile["checks"] = exercise(w, out)
        current = app.primaryScreen()
        if current.devicePixelRatio() != profile["scale"] or current.availableGeometry().size() != size:
            raise RuntimeError("Display changed during the part walk")
        return profile
    except Exception:
        w.grab().save(str(out/"failure.png"))
        if w.command_host.isVisible():
            w.command_host.grab().save(str(out/"failure-panel.png"))
        raise
    finally:
        if app.activePopupWidget():
            app.activePopupWidget().close()
        while w.editor:
            w.cancel()
        w.doc.saved=w.doc.state()
        w.close()
        w.deleteLater()
        pump()


def reopen(out):
    """Use a new process and the saved model, without the drawing window."""
    d = Document.open(str(out / "U21.FCStd"))
    try:
        sketch, spline, curved, flat = d.design[d.target]["features"]
        assert sketch.get("show_consumed") is True
        source = sketch["args"]["plane"]
        assert any(r["type"] == "tangent" and r["automatic"] for r in sketch["args"]["relations"])
        links = spline["args"]["curve_snaps"]
        assert [(i["kind"], i["owner"], i["row"]) for i in links] == [
            (name, sketch["id"], n) for n, name in enumerate(("center", "curve", "mid"), 1)
        ]
        assert "local_edge_v1" in json.loads(links[-1]["edge"])
        intent, = flat["args"]["section_intents"]
        assert intent["rule"] == "Single" and intent["seed"] == links[-1]["edge"]
        assert curved["args"]["section"] == spline["id"]
        assert flat["args"]["section"] == sketch["id"]
        assert curved["args"]["output"] == flat["args"]["output"] == "Sheet"

        def check_sheets(z):
            areas = []
            shape = d.active.shapes[spline["id"]]
            for feature, expected in ((curved, shape.Length * 5), (flat, 100)):
                sheet = d.active.shapes[feature["id"]]
                sheet.check(True)
                box = bounds(sheet)
                assert not sheet.Solids and len(sheet.Faces) == 1
                assert abs(box.ZMin - z) < 1e-6 and abs(box.ZMax - z - 5) < 1e-6
                assert abs(sheet.Area - expected) < 1e-4
                areas.append(round(sheet.Area, 6))
            return areas

        original = d.state(), d.depth
        areas = check_sheets(5)
        d.edit(source, distance=11)
        assert check_sheets(11) == areas and d.depth == original[1] + 1
        before = d.state(), d.depth
        # Another circle makes the original conic reference ambiguous.
        extra = dict(type="circle", x=40, y=0, diameter=4)
        try:
            d.revise(sketch["id"], elements=[*sketch["args"]["elements"], extra])
        except ValueError as exc:
            assert "ambiguous" in str(exc).lower(), str(exc)
        else:
            raise AssertionError("Ambiguous curve link was accepted")
        assert (d.state(), d.depth) == before and check_sheets(11) == areas
        d.undo()
        assert (d.state(), d.depth) == original and check_sheets(5) == areas
    finally:
        d.close()

    part = Part.read(str(out / "U21.step"))
    assert part.isValid() and not part.Solids and len(part.Shells) == len(part.Faces) == 2
    # The flat sheet and curved sheet meet along a line. They are separate bodies.
    for shell, area in zip(sorted(part.Shells, key=lambda s: s.Area), sorted(areas)):
        shell.check(True)
        assert abs(shell.Area - area) < 1e-5
        box = bounds(shell)
        assert abs(box.ZMin - 5) < 1e-6 and abs(box.ZMax - 10) < 1e-6
    assert part.Shells[0].distToShape(part.Shells[1])[0] < 1e-6
    return dict(areas_mm2=areas, original_z_mm=[5, 10], edited_z_mm=[11, 16],
                ambiguous_change_rejected=True, preserved_state_and_depth=True, edit_undone=True,
                step_shells=2, step_solids=0, checked_each_sheet=True, touching=True,
                sketch_redisplay_saved=True)


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) != 5 or sys.argv[1] not in ("draw", "reopen", "extend", "wall"):
        raise SystemExit("Run check_part_flow.py from the project root.")
    task, folder, language, theme = sys.argv[1:]
    output = Path(folder).resolve()
    if not output.is_relative_to((ROOT / ".runtime/checks").resolve()):
        raise ValueError("Use an isolated checks folder")
    before = fingerprint(ROOT)
    if task == "extend":
        from docs.usability.sheet_flow import check
        data = check(output, pointer, choose)
    elif task == "wall":
        data = run(output / "wall", language, theme, wall=True)
    else:
        data = run(output, language, theme) if task == "draw" else dict(checks=reopen(output))
    assert before == fingerprint(ROOT)
    record = dict(source_sha256=before, qt=qVersion(), occt=Part.OCC_VERSION, **data)
    with (output / (task + ".json")).open("x", encoding="utf8", newline="\n") as stream:
        json.dump(record, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(output.name, task, "passed", flush=True)
