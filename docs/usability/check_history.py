"""Replay the two-bore Part Navigator test with real Qt pointer events.

Use a fresh directory and an isolated offscreen profile with the pinned runtime.
The Guide assembly is a separate test. This example uses only a new part.
"""
import FreeCAD
from math import pi
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT), str(Path(__file__).parent)]
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from check_sections import capture
from core.frames import ABS
from tests.integration.test_history_pointer import HistoryPointer
from verification.snapshot import fingerprint


def exercise(t, out):
    w = t.w
    sketch, plate = t.plate()
    left = t.d.create("hole", "Left bore", target=plate, plane=plate + ".Top",
                      diameter=6, x=10, y=12.5)
    right = t.d.create("hole", "Right bore", target=left, plane=left + ".Top",
                       diameter=6, x=30, y=12.5)
    w.sync()
    w.select("")
    w.view.orient(ABS.offset((0, 0, 0), (.63, -.18, -.37)))
    w.view.fit()
    t.pump()
    rail = w.part_nav.timeline.slider
    result = {}
    def inspect(n, uid, bores):
        assert w.part_nav.current == uid and rail.value() == n
        assert set(t.d.active.outputs) == {uid}
        measured = t.d.active.shapes[uid].Volume
        assert abs(measured - (9000 - bores * 81 * pi)) < 1e-5
        result[str(n)] = round(measured, 6)

    inspect(4, right, 2)
    side = w.resources.stack
    width, viewport = side.width(), w.view.width()
    handle = side.handle
    grip = handle.rect().center()
    QTest.mousePress(handle, Qt.LeftButton, pos=grip)
    QTest.mouseMove(handle, grip + QPoint(80, 0))
    QTest.mouseRelease(handle, Qt.LeftButton, pos=grip)
    t.pump()
    assert (side.width(), w.view.width()) == (width + 80, viewport - 80)
    w.view.fit()
    t.header(w.tree, "Time Stamp")
    assert not w.tree.isColumnHidden(4)
    start = t.d.depth
    QTest.mouseClick(rail, Qt.LeftButton, Qt.ControlModifier, pos=rail.rect().center())
    t.pump()
    inspect(2, plate, 0)
    assert t.d.depth == start + 1
    capture(w, out, "U16-timeline")
    t.ctrl(left, 2)
    inspect(3, left, 1)
    capture(w, out, "U16-now")
    t.reopen()
    inspect(3, left, 1)
    t.ctrl(right, 4)
    inspect(4, right, 2)
    t.cell(w.tree, w.items[plate], 0)
    t.ctrl(right, 0)
    assert {v.data(0, Qt.UserRole) for v in w.tree.selectedItems()} == {plate, right}
    inspect(4, right, 2)
    assert sketch not in w.scene_ids
    before = t.d.state(), t.d.depth
    t.cell(w.tree, w.items[plate], 0, right=True)
    t.action("Show Sketch")
    assert sketch in w.scene_ids
    w.command("undo")
    assert sketch not in w.scene_ids and (t.d.state(), t.d.depth) == before
    w.command("redo")
    assert sketch in w.scene_ids
    t.reopen()
    inspect(4, right, 2)
    assert sketch in w.scene_ids
    t.cell(w.tree, w.items[sketch], 1)
    assert sketch not in w.scene_ids
    t.cell(w.tree, w.items[sketch], 1)
    assert w.scene_ids[sketch]["shape"].isEqual(t.d.active.shapes[sketch])
    w.select("")
    w.view.orient(ABS.offset((0, 0, 0), (.63, -.18, -.37)))
    w.view.fit()
    t.pump()
    capture(w, out, "U16-sketch")
    w.view.orient(ABS)
    w.view.fit()
    w.set_filter("curve")
    t.pump()
    point = w.view.project((20, 0, 0)).toPoint()
    QTest.mouseClick(w.view, Qt.LeftButton, pos=point)
    t.pump()
    assert w.view.selected == sketch
    w.set_filter("all")
    before = t.d.state(), t.d.depth
    QTest.mouseDClick(w.view, Qt.LeftButton, pos=point)
    t.pump()
    assert w.editor.uid == sketch and w.editor.mode_bar.isVisible()
    capture(w, out, "U16-edit")
    w.cancel()
    t.pump()
    assert (t.d.state(), t.d.depth) == before
    inspect(4, right, 2)
    return dict(volume_mm3=result, saved_position=3, sidebar_grew_px=80, ctrl_names_multi_select=True,
                restored_by_extrude=True, undo_redo=True, sketch_visible_after_reopen=True,
                show_cell_toggled_twice=True, curve_pick=True, double_click_sketch=True,
                cancel_unchanged=True)


def run(out):
    source = fingerprint(ROOT)
    out.mkdir(parents=True, exist_ok=False)
    HistoryPointer.setUpClass()
    case = HistoryPointer()
    try:
        case.setUp()
        try:
            checks = exercise(case, out)
        finally:
            case.tearDown()
    finally:
        case.doCleanups()
        HistoryPointer.tearDownClass()
    assert fingerprint(ROOT) == source
    record = dict(source_sha256=source, checks=checks, platform=case.app.platformName(),
                  scenario="40 × 25 × 9 mm plate and two 6 mm through bores.",
                  method="Ctrl-click the timeline, Now and Time Stamp. Reopen partway, then "
                         "restore the sketch and reopen again. Select the real sketch edge in "
                         "the graphics view and double-click it. Cancel without committing.")
    with (out / "measurements.json").open("x", encoding="utf8", newline="\n") as dest:
        json.dump(record, dest, indent=2, ensure_ascii=False)
        dest.write("\n")
    print("Verified the timeline and input sketch on", source)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
